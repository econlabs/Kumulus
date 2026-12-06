"""SQLite store (SPEC P16): Excel/CSV export -> SQLite, then the pipeline's results next to it.

Two layers in one file:

  raw_*   The 7 tabs and the README exactly as delivered. Values are not changed: text stays text
          (timestamps keep the sheet's 'YYYY-MM-DD HH:MM' strings), numbers stay numbers (integral
          floats are stored as integers, which is the same value), empty cells are NULL. Every row
          keeps the import it came from (`_import` -> import_log) and its row in that file (`_row`),
          so each record can be traced back to the exact Excel row.
          Primary and foreign keys are declared; dangling references are reported in `import_issues`,
          never silently dropped or "repaired".

  tool_*  What the pipeline derived: policy links with points, message links, duplicate merges,
          work items, deadlines, draft checks, the handbook ledger. Rebuilt on every run; the raw
          layer is never written by the pipeline.

New data during the onsite session:
  * a complete new export      -> `python -m kumulus_prep --input new.xlsx` builds a fresh database
  * extra rows (any tabs)      -> `python -m kumulus_prep --input export.xlsx --append extra.xlsx`
                                  (or `python -m kumulus_prep.store --db output/kumulus.db --append extra.xlsx`)
                                  adds new rows; a row whose key exists with different values is not
                                  overwritten but logged as a conflict in `import_issues`. CI appends every
                                  .xlsx in data/extra/ in name order.
"""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import hashlib
import json
import re
import sqlite3
import sys
from pathlib import Path

from .loader import TABS

# Natural keys of the sheet's tabs. voice_transcripts has no unique natural key (one call has two
# turns at the same second), so its rows are keyed by sheet row.
PRIMARY_KEYS = {
    "claims": "claim_id", "policies": "policy_id", "messages": "message_id",
    "attachments": "attachment_id", "ai_drafts": "draft_id", "voice_calls": "call_id",
}
FOREIGN_KEYS = [  # (tab, column, referenced tab, referenced column)
    ("claims", "policy_id", "policies", "policy_id"),
    ("messages", "claim_id", "claims", "claim_id"),
    ("attachments", "message_id", "messages", "message_id"),
    ("attachments", "claim_id", "claims", "claim_id"),
    ("ai_drafts", "claim_id", "claims", "claim_id"),
    ("ai_drafts", "in_reply_to", "messages", "message_id"),
    ("voice_calls", "claim_id", "claims", "claim_id"),
    ("voice_transcripts", "call_id", "voice_calls", "call_id"),
]


# ---------------------------------------------------------------------------------------------
# Reading the export without changing values
# ---------------------------------------------------------------------------------------------

def sql_value(value):
    """A cell as SQLite stores it. Only representation changes, never the value."""
    if value is None or (isinstance(value, str) and value == ""):
        return None
    if isinstance(value, float) and value.is_integer():
        return int(value)
    if isinstance(value, dt.datetime):
        return value.strftime("%Y-%m-%d %H:%M" if value.second == 0 else "%Y-%m-%d %H:%M:%S")
    if isinstance(value, dt.date):
        return value.isoformat()
    return value


def table_key(sheet: str) -> str:
    """The table suffix for a sheet name: raw_<key>. The 7 export tabs keep their names."""
    return re.sub(r"[^0-9A-Za-z_]+", "_", str(sheet)).strip("_").lower() or "sheet"


def _csv_tab(stem: str) -> str:
    known = [t for t in TABS if t in stem]
    if known:
        return max(known, key=len)
    return table_key(stem.rsplit(" - ", 1)[-1])


def read_export(path: Path) -> tuple[dict[str, list[tuple[int, dict]]], list, dict[str, str]]:
    """Every sheet (or CSV file) of an export as (row number in the file, {column: value}) per tab, the
    README lines, and the original sheet name per tab. Sheets the pipeline doesn't know are read too:
    everything in the file goes into the database."""
    path = Path(path)
    data, readme, names = {}, [], {}
    if path.is_dir():
        for f in sorted(path.glob("*.csv")):
            tab = _csv_tab(f.stem)
            with open(f, encoding="utf-8-sig", newline="") as fh:
                rows = list(csv.reader(fh))
            if not rows:
                continue
            header = [str(h).strip() if h is not None else "" for h in rows[0]]
            data[tab] = [(i, {h: sql_value(v) for h, v in zip(header, r) if h})
                         for i, r in enumerate(rows[1:], start=2) if any(c.strip() for c in r)]
            names[tab] = f.name
        return data, readme, names

    import openpyxl

    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    for sheet in wb.sheetnames:
        if sheet == "README":
            for i, values in enumerate(wb[sheet].iter_rows(values_only=True), start=1):
                cells = [str(v) for v in values if v not in (None, "")]
                if cells:
                    readme.append((i, " | ".join(cells)))
            continue
        rows = wb[sheet].iter_rows(values_only=True)
        try:
            header = [str(h).strip() if h is not None else "" for h in next(rows)]
        except StopIteration:
            continue
        out = []
        for i, values in enumerate(rows, start=2):
            record = {h: sql_value(v) for h, v in zip(header, values) if h}
            if any(v is not None for v in record.values()):
                out.append((i, record))
        tab = sheet if sheet in TABS else table_key(sheet)
        data[tab] = out
        names[tab] = sheet
    return data, readme, names


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    files = sorted(path.glob("*.csv")) if path.is_dir() else [path]
    for f in files:
        h.update(f.read_bytes())
    return h.hexdigest()


# ---------------------------------------------------------------------------------------------
# Schema
# ---------------------------------------------------------------------------------------------

def _create_raw_table(con: sqlite3.Connection, tab: str, columns: list[str]) -> None:
    pk = PRIMARY_KEYS.get(tab)
    cols = ['"_import" INTEGER NOT NULL REFERENCES import_log(id)', '"_row" INTEGER NOT NULL']
    for c in columns:
        cols.append(f'"{c}"' + (" PRIMARY KEY" if c == pk else ""))
    fks = [f'FOREIGN KEY ("{col}") REFERENCES "raw_{ref}" ("{refcol}")'
           for t, col, ref, refcol in FOREIGN_KEYS if t == tab and col in columns]
    con.execute(f'CREATE TABLE IF NOT EXISTS "raw_{tab}" ({", ".join(cols + fks)})')
    con.execute(f'CREATE UNIQUE INDEX IF NOT EXISTS "raw_{tab}_source" ON "raw_{tab}" ("_import", "_row")')


def _base_schema(con: sqlite3.Connection) -> None:
    con.executescript("""
        CREATE TABLE IF NOT EXISTS import_log (
            id INTEGER PRIMARY KEY, file TEXT NOT NULL, sha256 TEXT NOT NULL, mode TEXT NOT NULL,
            imported_at TEXT NOT NULL, rows_json TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS import_issues (
            id INTEGER PRIMARY KEY, import_id INTEGER REFERENCES import_log(id), kind TEXT NOT NULL,
            tab TEXT, row INTEGER, detail TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS raw_readme (line INTEGER PRIMARY KEY, text TEXT NOT NULL);
    """)


def _columns(con: sqlite3.Connection, table: str) -> list[str]:
    return [r[1] for r in con.execute(f'PRAGMA table_info("{table}")')]


# ---------------------------------------------------------------------------------------------
# Import (full) and append
# ---------------------------------------------------------------------------------------------

def import_export(source: str | Path, db_path: str | Path) -> dict:
    """Build a fresh database from a complete export. Returns the import summary."""
    source, db_path = Path(source), Path(db_path)
    data, readme, names = read_export(source)
    missing = [t for t in TABS if t not in data]
    if missing:
        raise ValueError(f"{source.name}: missing tabs {missing}")
    db_path.parent.mkdir(parents=True, exist_ok=True)
    if db_path.exists():
        db_path.unlink()
    con = sqlite3.connect(db_path)
    try:
        _base_schema(con)
        notes = _prepare_tables(con, data, names)
        return _insert(con, source, "full", data, readme, notes)
    finally:
        con.close()


def append_export(source: str | Path, db_path: str | Path) -> dict:
    """Add the rows of an extra file (any subset of tabs, also new ones) to an existing database."""
    source, db_path = Path(source), Path(db_path)
    if not db_path.exists():
        raise FileNotFoundError(f"{db_path} doesn't exist; run a full import first")
    data, readme, names = read_export(source)
    con = sqlite3.connect(db_path)
    try:
        notes = _prepare_tables(con, data, names)
        return _insert(con, source, "append", data, readme, notes)
    finally:
        con.close()


def _prepare_tables(con: sqlite3.Connection, data: dict, names: dict) -> list[tuple]:
    """Create missing tables and columns. Nothing in the file is dropped; what the pipeline doesn't
    use is stored as well and reported, so it is visible rather than silently ignored."""
    notes = []
    for tab, rows in data.items():
        columns = list(dict.fromkeys(c for _, r in rows for c in r))
        exists = con.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?",
                             (f"raw_{tab}",)).fetchone()
        if not exists:
            _create_raw_table(con, tab, columns)
            if tab not in TABS:
                notes.append(("unknown_tab", tab, None,
                              f"Sheet '{names.get(tab, tab)}' ({len(rows)} rows) stored as raw_{tab}; "
                              "the pipeline doesn't use it yet."))
            continue
        existing = _columns(con, f"raw_{tab}")
        for c in columns:
            if c not in existing:
                con.execute(f'ALTER TABLE "raw_{tab}" ADD COLUMN "{c}"')
                notes.append(("new_column", tab, None,
                              f"Column '{c}' added to raw_{tab}; the pipeline doesn't use it yet."))
    return notes


def _insert(con: sqlite3.Connection, source: Path, mode: str, data: dict, readme: list,
            notes: list[tuple] | None = None) -> dict:
    now = dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    cur = con.execute("INSERT INTO import_log (file, sha256, mode, imported_at, rows_json) VALUES (?,?,?,?,?)",
                      (source.name, _sha256(source), mode, now, "{}"))
    import_id = cur.lastrowid
    counts, issues = {}, list(notes or [])
    for tab, rows in data.items():
        pk = PRIMARY_KEYS.get(tab)
        inserted = identical = conflicts = 0
        for row_no, record in rows:
            if pk and record.get(pk) is not None:
                old = con.execute(f'SELECT * FROM "raw_{tab}" WHERE "{pk}" = ?', (record[pk],)).fetchone()
                if old:
                    cols = _columns(con, f"raw_{tab}")
                    old_rec = {c: v for c, v in zip(cols, old) if c not in ("_import", "_row")}
                    if all(old_rec.get(c) == v for c, v in record.items()):
                        identical += 1
                    else:
                        conflicts += 1
                        diff = {c: [old_rec.get(c), v] for c, v in record.items() if old_rec.get(c) != v}
                        issues.append(("conflict", tab, row_no,
                                       f"{pk}={record[pk]} already exists with other values; kept the existing row. "
                                       f"Differences: {json.dumps(diff, ensure_ascii=False, default=str)}"))
                    continue
            if mode == "append" and not pk:
                dup = con.execute(f'SELECT 1 FROM "raw_{tab}" WHERE ' +
                                  " AND ".join(f'"{c}" IS ?' for c in record), tuple(record.values())).fetchone()
                if dup:
                    identical += 1
                    continue
            cols = ['"_import"', '"_row"'] + [f'"{c}"' for c in record]
            con.execute(f'INSERT INTO "raw_{tab}" ({", ".join(cols)}) VALUES ({", ".join("?" * len(cols))})',
                        (import_id, row_no, *record.values()))
            inserted += 1
        counts[tab] = {"inserted": inserted, "identical": identical, "conflicts": conflicts}
    for line, text in readme:
        con.execute("INSERT OR IGNORE INTO raw_readme (line, text) VALUES (?, ?)", (line, text))

    # dangling references: reported, never repaired (only rows of this import; earlier ones are logged already)
    for table, rowid, parent, fk_index in con.execute("PRAGMA foreign_key_check").fetchall():
        if not table.startswith("raw_"):
            continue
        tab = table.removeprefix("raw_")
        fk = [f for f in FOREIGN_KEYS if f[0] == tab]
        row = con.execute(f'SELECT * FROM "{table}" WHERE rowid = ?', (rowid,)).fetchone()
        cols = _columns(con, table)
        rec = dict(zip(cols, row))
        if rec.get("_import") != import_id:
            continue
        detail = "; ".join(f"{c} = {rec.get(c)!r} has no row in raw_{ref}" for t, c, ref, rc in fk
                           if rec.get(c) is not None and not con.execute(
                               f'SELECT 1 FROM "raw_{ref}" WHERE "{rc}" = ?', (rec.get(c),)).fetchone())
        if ("dangling_reference", tab, rec.get("_row"), detail) not in issues:
            issues.append(("dangling_reference", tab, rec.get("_row"), detail or f"reference to {parent}"))
    con.executemany("INSERT INTO import_issues (import_id, kind, tab, row, detail) VALUES (?,?,?,?,?)",
                    [(import_id, *i) for i in issues])
    con.execute("UPDATE import_log SET rows_json = ? WHERE id = ?", (json.dumps(counts), import_id))
    con.commit()
    return {"import_id": import_id, "mode": mode, "file": source.name, "rows": counts,
            "issues": [dict(zip(("kind", "tab", "row", "detail"), i)) for i in issues]}


# ---------------------------------------------------------------------------------------------
# Reading the raw layer back (input for the pipeline)
# ---------------------------------------------------------------------------------------------

def read_raw(db_path: str | Path) -> dict[str, list[dict]]:
    """The raw tabs as row dicts, in import and sheet order, without the `_import`/`_row` columns."""
    con = sqlite3.connect(db_path)
    con.row_factory = sqlite3.Row
    try:
        out = {}
        for tab in TABS:
            rows = con.execute(f'SELECT * FROM "raw_{tab}" ORDER BY "_import", "_row"').fetchall()
            out[tab] = [{k: r[k] for k in r.keys() if k not in ("_import", "_row")} for r in rows]
        return out
    finally:
        con.close()


def source_files(db_path: str | Path) -> str:
    """The export file(s) the database was built from, for meta.source."""
    con = sqlite3.connect(db_path)
    try:
        files = [r[0] for r in con.execute("SELECT file FROM import_log ORDER BY id")]
    finally:
        con.close()
    return " + ".join(files) if files else Path(db_path).name


def imports(db_path: str | Path) -> list[dict]:
    """Every import into the database with its row counts and issues (for meta.imports and the report)."""
    con = sqlite3.connect(db_path)
    try:
        out = []
        for iid, file, sha, mode, at, rows in con.execute(
                "SELECT id, file, sha256, mode, imported_at, rows_json FROM import_log ORDER BY id"):
            issues = [dict(zip(("kind", "tab", "row", "detail"), r)) for r in con.execute(
                "SELECT kind, tab, row, detail FROM import_issues WHERE import_id = ? ORDER BY id", (iid,))]
            out.append({"id": iid, "file": file, "sha256": sha, "mode": mode, "imported_at": at,
                        "rows": json.loads(rows), "issues": issues})
        return out
    finally:
        con.close()


def rows_after(db_path: str | Path, moment: str) -> list[dict]:
    """Rows with a timestamp later than `moment` ('YYYY-MM-DD HH:MM'), per tab and column.

    The pipeline works as of its snapshot; anything later is not yet visible to it. New data from the
    onsite session usually is later, so this is reported loudly instead of being silently ignored."""
    from .loader import TIMESTAMP_FIELDS
    con = sqlite3.connect(db_path)
    try:
        out = []
        for tab, cols in TIMESTAMP_FIELDS.items():
            have = _columns(con, f"raw_{tab}")
            for c in cols:
                if c not in have:
                    continue
                n, latest = con.execute(f'SELECT COUNT(*), MAX("{c}") FROM "raw_{tab}" WHERE "{c}" > ?',
                                        (moment,)).fetchone()
                if n:
                    out.append({"tab": tab, "column": c, "rows": n, "latest": latest})
        return out
    finally:
        con.close()


def is_database(path: str | Path) -> bool:
    path = Path(path)
    return path.is_file() and path.suffix.lower() in (".db", ".sqlite", ".sqlite3")


# ---------------------------------------------------------------------------------------------
# Derived layer
# ---------------------------------------------------------------------------------------------

TOOL_SCHEMA = """
DROP VIEW IF EXISTS v_unread_texts;
DROP TABLE IF EXISTS tool_reading_comparison; DROP TABLE IF EXISTS tool_message_readings;
DROP TABLE IF EXISTS tool_text_units;
CREATE TABLE tool_text_units (
    source TEXT NOT NULL, id TEXT NOT NULL, claim_id TEXT, at TEXT, text_sha256 TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('read', 'invalid', 'unread')), file TEXT, problem TEXT,
    PRIMARY KEY (source, id));
CREATE TABLE tool_message_readings (
    source TEXT NOT NULL, id TEXT NOT NULL, param TEXT NOT NULL, value TEXT NOT NULL, quote TEXT NOT NULL,
    FOREIGN KEY (source, id) REFERENCES tool_text_units (source, id));
CREATE TABLE tool_reading_comparison (
    text TEXT NOT NULL, claim_id TEXT, param TEXT NOT NULL, rules INTEGER NOT NULL, ai INTEGER NOT NULL,
    rules_evidence TEXT, ai_quote TEXT);
CREATE VIEW v_unread_texts AS SELECT * FROM tool_text_units WHERE status <> 'read';
DROP VIEW IF EXISTS v_claim_overview; DROP VIEW IF EXISTS v_open_links; DROP VIEW IF EXISTS v_unlinked_messages;
DROP VIEW IF EXISTS v_policies_with_several_events;
DROP TABLE IF EXISTS tool_rule_checks; DROP TABLE IF EXISTS tool_deadlines; DROP TABLE IF EXISTS tool_draft_checks;
DROP TABLE IF EXISTS tool_work_item_claims; DROP TABLE IF EXISTS tool_work_items; DROP TABLE IF EXISTS tool_message_links;
DROP TABLE IF EXISTS tool_policy_links; DROP TABLE IF EXISTS tool_run;

CREATE TABLE tool_run (key TEXT PRIMARY KEY, value TEXT);

CREATE TABLE tool_policy_links (
    claim_id TEXT PRIMARY KEY REFERENCES raw_claims(claim_id),
    policy_id TEXT REFERENCES raw_policies(policy_id),
    method TEXT NOT NULL CHECK (method IN ('export', 'matched', 'unresolved')),
    confidence TEXT, score INTEGER, evidence_json TEXT, notes_json TEXT, runner_up_json TEXT,
    plate_reported TEXT, plate_policy TEXT);

CREATE TABLE tool_message_links (
    message_id TEXT PRIMARY KEY REFERENCES raw_messages(message_id),
    claim_id TEXT REFERENCES raw_claims(claim_id),
    method TEXT, via_noreply INTEGER, sent_at TEXT, sender TEXT, notes_json TEXT);

CREATE TABLE tool_work_items (
    work_item_id TEXT PRIMARY KEY REFERENCES raw_claims(claim_id),
    policy_id TEXT REFERENCES raw_policies(policy_id),
    storm INTEGER NOT NULL, event_type TEXT, lane TEXT NOT NULL, rank INTEGER NOT NULL,
    attention INTEGER, next_due_at TEXT, next_due_rule TEXT, headline TEXT, coverage_line TEXT,
    reasons_json TEXT, tags_json TEXT);

CREATE TABLE tool_work_item_claims (
    claim_id TEXT PRIMARY KEY REFERENCES raw_claims(claim_id),
    work_item_id TEXT NOT NULL REFERENCES tool_work_items(work_item_id),
    role TEXT NOT NULL CHECK (role IN ('kept', 'merged')), duplicate_reason TEXT);

CREATE TABLE tool_deadlines (
    id INTEGER PRIMARY KEY,
    work_item_id TEXT NOT NULL REFERENCES tool_work_items(work_item_id),
    claim_id TEXT REFERENCES raw_claims(claim_id),
    kind TEXT NOT NULL, rule TEXT, due_at TEXT NOT NULL, hard INTEGER NOT NULL, state_at_snapshot TEXT,
    title TEXT, detail TEXT, message_id TEXT REFERENCES raw_messages(message_id));

CREATE TABLE tool_draft_checks (
    draft_id TEXT PRIMARY KEY REFERENCES raw_ai_drafts(draft_id),
    work_item_id TEXT NOT NULL REFERENCES tool_work_items(work_item_id),
    verdict TEXT NOT NULL, category TEXT, flags_json TEXT NOT NULL);

CREATE TABLE tool_rule_checks (
    work_item_id TEXT NOT NULL REFERENCES tool_work_items(work_item_id),
    rule TEXT NOT NULL, applies INTEGER NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('violation', 'action', 'ok', 'not_applicable')),
    why TEXT NOT NULL, evidence TEXT, source TEXT, drafts_breaking_json TEXT,
    PRIMARY KEY (work_item_id, rule));

CREATE VIEW v_claim_overview AS
SELECT c.claim_id, c.opened_at, c.channel, c.event_type, c.status,
       l.policy_id, l.method AS link_method, l.confidence AS link_confidence, l.score AS link_score,
       wc.work_item_id, wc.role, w.lane, w.next_due_at, w.next_due_rule
FROM raw_claims c
LEFT JOIN tool_policy_links l ON l.claim_id = c.claim_id
LEFT JOIN tool_work_item_claims wc ON wc.claim_id = c.claim_id
LEFT JOIN tool_work_items w ON w.work_item_id = wc.work_item_id;

CREATE VIEW v_open_links AS
SELECT claim_id, method, confidence, score FROM tool_policy_links
WHERE method = 'unresolved' OR (method = 'matched' AND confidence <> 'high');

CREATE VIEW v_unlinked_messages AS
SELECT m.message_id, m.claim_id AS export_claim_id, m.sender_address, m.subject FROM raw_messages m
LEFT JOIN raw_claims c ON c.claim_id = m.claim_id
LEFT JOIN tool_message_links l ON l.message_id = m.message_id
WHERE c.claim_id IS NULL AND l.claim_id IS NULL;

CREATE VIEW v_policies_with_several_events AS
SELECT policy_id, COUNT(*) AS work_items FROM tool_work_items
WHERE policy_id IS NOT NULL GROUP BY policy_id HAVING COUNT(*) > 1;
"""


def write_results(db_path: str | Path, data: dict, reading: dict | None = None) -> None:
    """Write the pipeline's results into the tool_* tables (raw tables are not touched)."""
    con = sqlite3.connect(db_path)
    try:
        con.executescript(TOOL_SCHEMA)
        if reading:
            _write_reading(con, reading)
        j = lambda v: json.dumps(v, ensure_ascii=False, default=str) if v is not None else None
        meta = data["meta"]
        con.executemany("INSERT INTO tool_run VALUES (?, ?)", [(k, j(v) if not isinstance(v, str) else v)
                                                              for k, v in meta.items()])
        for cid, c in data["claims"].items():
            m = c["policy_match"]
            pd = m.get("plate_discrepancy") or {}
            con.execute("INSERT INTO tool_policy_links VALUES (?,?,?,?,?,?,?,?,?,?)",
                        (cid, m["policy_id"], m["method"], m["confidence"], m["score"], j(m["evidence"]),
                         j(m["notes"]), j(m["runner_up"]), pd.get("reported"), pd.get("policy")))
        for o in data["orphan_messages"]:
            con.execute("INSERT INTO tool_message_links VALUES (?,?,?,?,?,?,?)",
                        (o["message_id"], o["claim_id"], o["method"], int(o["via_noreply"]), o["sent_at"],
                         o["sender"], j(o["notes"])))
        for it in data["work_items"]:
            nd = it["next_due"] or {}
            con.execute("INSERT INTO tool_work_items VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                        (it["id"], (it.get("policy") or {}).get("policy_id"), int(it["storm"]), it["event_type"],
                         it["lane"], it["rank"], it["attention"], nd.get("due_at"), nd.get("rule"),
                         it["headline"], it["coverage_line"], j(it["reasons"]), j(it["tags"])))
            for cid in it["claim_ids"]:
                role = "kept" if cid == it["master_claim_id"] else "merged"
                con.execute("INSERT INTO tool_work_item_claims VALUES (?,?,?,?)",
                            (cid, it["id"], role, it["duplicate_reason"] if role == "merged" else None))
            for d in it["deadlines"]:
                con.execute("INSERT INTO tool_deadlines (work_item_id, claim_id, kind, rule, due_at, hard, "
                            "state_at_snapshot, title, detail, message_id) VALUES (?,?,?,?,?,?,?,?,?,?)",
                            (it["id"], d["claim_id"], d["kind"], d["rule"], d["due_at"], int(d["hard"]),
                             d["state"], d["title"], d["detail"], d.get("message_id")))
            for dr in it["ai_drafts"]:
                con.execute("INSERT INTO tool_draft_checks VALUES (?,?,?,?,?)",
                            (dr["draft_id"], it["id"], dr["verdict"], dr["category"], j(dr["flags"])))
            for e in it.get("rule_checks", []):
                con.execute("INSERT INTO tool_rule_checks VALUES (?,?,?,?,?,?,?,?)",
                            (it["id"], e["rule"], int(e["applies"]), e["status"], e["why"], e["evidence"],
                             e["source"], j(e["drafts_breaking"])))
        con.commit()
        # raw rows with dangling references are reported at import; here only the derived tables count
        problems = [p for p in con.execute("PRAGMA foreign_key_check").fetchall() if p[0].startswith("tool_")]
        if problems:
            raise ValueError(f"tool tables reference rows that don't exist: {problems[:5]}")
    finally:
        con.close()


def _write_reading(con: sqlite3.Connection, reading: dict) -> None:
    invalid = {(i["source"], i["id"]): i for i in reading["issues"]}
    for key, unit in reading["units"].items():
        r = reading["valid"].get(key)
        status = "read" if r else "invalid" if key in invalid else "unread"
        con.execute("INSERT INTO tool_text_units VALUES (?,?,?,?,?,?,?,?)",
                    (key[0], key[1], unit["claim_id"], unit["at"], unit["text_sha256"], status,
                     (r or invalid.get(key) or {}).get("file"), invalid.get(key, {}).get("problem")))
        for name, val in (r["params"] if r else {}).items():
            if name == "questions":
                rows = [(f"question:{q['type']}", "yes", q["quote"]) for q in val]
            elif name in ("deadlines", "amounts"):
                rows = [(name[:-1], str(e["value"]), e["quote"]) for e in val]
            else:
                rows = [(name, val["value"], val["quote"])]
            for param, value, quote in rows:
                con.execute("INSERT INTO tool_message_readings VALUES (?,?,?,?,?)", (key[0], key[1], param, value, quote))
    for rows in reading["comparison"].values():
        for c in rows:
            con.execute("INSERT INTO tool_reading_comparison VALUES (?,?,?,?,?,?,?)",
                        (c["text"], c["claim_id"], c["param"], int(c["rules"]), int(c["ai"]),
                         c["rules_evidence"], c["ai_quote"]))


# ---------------------------------------------------------------------------------------------
# CLI for --append
# ---------------------------------------------------------------------------------------------

def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Import an export into the SQLite store, or append extra rows.")
    parser.add_argument("--db", required=True, help="SQLite file, e.g. output/kumulus.db")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--import", dest="full", help="complete export (.xlsx or CSV folder): builds a fresh database")
    group.add_argument("--append", help="extra rows (.xlsx or CSV folder, any tabs): adds new rows only")
    args = parser.parse_args(argv)
    result = import_export(args.full, args.db) if args.full else append_export(args.append, args.db)
    for tab, c in result["rows"].items():
        print(f"{tab:18} inserted {c['inserted']:4}  identical {c['identical']:4}  conflicts {c['conflicts']:3}")
    for i in result["issues"]:
        print(f"ISSUE {i['kind']} {i['tab']}" + (f" row {i['row']}" if i["row"] else "") + f": {i['detail']}")
    print(f"{'Imported' if args.full else 'Appended'} {result['file']} into {args.db}. "
          f"Re-run: python -m kumulus_prep --input {args.db} --out output")
    return 0


if __name__ == "__main__":
    sys.exit(main())
