"""Import an export into the raw layer: a full import builds a fresh database, an append adds new rows.

Rules that keep the data unchanged and every change visible:

* A full import deletes the old database file and imports every tab; all 7 known tabs must be present.
* An append adds the rows of an extra file (any subset of tabs, also new sheets or new columns). A row
  whose primary key already exists is never overwritten: identical rows are counted, differing rows are
  logged as a ``conflict`` with the differences. Rows of tabs without a primary key are skipped when an
  identical row already exists.
* Unknown sheets become their own raw_<name> table, unknown columns are added; both are reported.
* References that point nowhere (a message for a claim that isn't in the data) are reported as
  ``dangling_reference``; the pipeline later treats such a message as an orphan and links it.
"""

from __future__ import annotations

import datetime as dt
import json
import sqlite3
from pathlib import Path

from ..loader import TABS
from .export_reader import file_sha256, read_export
from .raw_schema import FOREIGN_KEYS, PRIMARY_KEYS, create_base_schema, create_raw_table, table_columns

# An issue as stored in import_issues: (kind, tab, row number in the file or None, detail text).
Issue = tuple


def import_export(source: str | Path, db_path: str | Path) -> dict:
    """Build a fresh database from a complete export and return the import summary.

    Raises:
        ValueError: one of the 7 tabs the pipeline needs is missing from the export.
    """
    source, db_path = Path(source), Path(db_path)
    data, readme, names = read_export(source)
    missing = [t for t in TABS if t not in data]
    if missing:
        raise ValueError(f"{source.name}: missing tabs {missing}")
    # A full import always starts from an empty file, so no row of an older export survives.
    db_path.parent.mkdir(parents=True, exist_ok=True)
    if db_path.exists():
        db_path.unlink()
    con = sqlite3.connect(db_path)
    try:
        create_base_schema(con)
        notes = _prepare_tables(con, data, names)
        return _insert(con, source, "full", data, readme, notes)
    finally:
        con.close()


def append_export(source: str | Path, db_path: str | Path) -> dict:
    """Add the rows of an extra file (any subset of tabs, also new ones) to an existing database.

    Raises:
        FileNotFoundError: there is no database yet; an append needs a full import first.
    """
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


def _prepare_tables(con: sqlite3.Connection, data: dict, names: dict) -> list[Issue]:
    """Create missing raw tables and columns, and return notes about what the pipeline doesn't use yet.

    Nothing in the file is dropped: an unknown sheet or column is stored as well and reported, so it is
    visible rather than silently ignored.
    """
    notes = []
    for tab, rows in data.items():
        # Every column that occurs in any row of this tab, in first-seen order.
        columns = list(dict.fromkeys(c for _, r in rows for c in r))
        exists = con.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?",
                             (f"raw_{tab}",)).fetchone()
        if not exists:
            create_raw_table(con, tab, columns)
            if tab not in TABS:
                notes.append(("unknown_tab", tab, None,
                              f"Sheet '{names.get(tab, tab)}' ({len(rows)} rows) stored as raw_{tab}; "
                              "the pipeline doesn't use it yet."))
            continue
        # The table exists (an append): add columns the extra file brings along.
        existing = table_columns(con, f"raw_{tab}")
        for c in columns:
            if c not in existing:
                con.execute(f'ALTER TABLE "raw_{tab}" ADD COLUMN "{c}"')
                notes.append(("new_column", tab, None,
                              f"Column '{c}' added to raw_{tab}; the pipeline doesn't use it yet."))
    return notes


def _insert_tab(con: sqlite3.Connection, import_id: int, mode: str, tab: str, rows: list,
                issues: list[Issue]) -> dict:
    """Insert the rows of one tab; existing keys are never overwritten. Returns the counts for import_log."""
    pk = PRIMARY_KEYS.get(tab)
    inserted = identical = conflicts = 0
    for row_no, record in rows:
        # A row with a known primary key: identical -> count it, different -> log a conflict, keep the old row.
        if pk and record.get(pk) is not None:
            old = con.execute(f'SELECT * FROM "raw_{tab}" WHERE "{pk}" = ?', (record[pk],)).fetchone()
            if old:
                cols = table_columns(con, f"raw_{tab}")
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
        # Tabs without a primary key (transcripts): when appending, skip a row that is already there verbatim.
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
    return {"inserted": inserted, "identical": identical, "conflicts": conflicts}


def _dangling_references(con: sqlite3.Connection, import_id: int, issues: list[Issue]) -> None:
    """Append a ``dangling_reference`` issue for every row of this import whose reference points nowhere.

    Rows of earlier imports were reported when they were imported. Nothing is repaired here.
    """
    for table, rowid, parent, _fk_index in con.execute("PRAGMA foreign_key_check").fetchall():
        if not table.startswith("raw_"):
            continue
        tab = table.removeprefix("raw_")
        fk = [f for f in FOREIGN_KEYS if f[0] == tab]
        row = con.execute(f'SELECT * FROM "{table}" WHERE rowid = ?', (rowid,)).fetchone()
        rec = dict(zip(table_columns(con, table), row))
        if rec.get("_import") != import_id:
            continue
        # Name each reference of the row that has no target, e.g. "claim_id = 'KS-26-999999' has no row in raw_claims".
        detail = "; ".join(f"{c} = {rec.get(c)!r} has no row in raw_{ref}" for t, c, ref, rc in fk
                           if rec.get(c) is not None and not con.execute(
                               f'SELECT 1 FROM "raw_{ref}" WHERE "{rc}" = ?', (rec.get(c),)).fetchone())
        # A row with two broken references appears twice in foreign_key_check; report it once.
        if ("dangling_reference", tab, rec.get("_row"), detail) not in issues:
            issues.append(("dangling_reference", tab, rec.get("_row"), detail or f"reference to {parent}"))


def _insert(con: sqlite3.Connection, source: Path, mode: str, data: dict, readme: list,
            notes: list[Issue] | None = None) -> dict:
    """Log the import, insert all tabs and the README, report dangling references, commit.

    Returns:
        {"import_id", "mode", "file", "rows": {tab: counts}, "issues": [{kind, tab, row, detail}]}
    """
    now = dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    cur = con.execute("INSERT INTO import_log (file, sha256, mode, imported_at, rows_json) VALUES (?,?,?,?,?)",
                      (source.name, file_sha256(source), mode, now, "{}"))
    import_id = cur.lastrowid
    counts, issues = {}, list(notes or [])
    for tab, rows in data.items():
        counts[tab] = _insert_tab(con, import_id, mode, tab, rows, issues)
    # README lines keep their line number; an append with the same README changes nothing.
    for line, text in readme:
        con.execute("INSERT OR IGNORE INTO raw_readme (line, text) VALUES (?, ?)", (line, text))
    _dangling_references(con, import_id, issues)
    con.executemany("INSERT INTO import_issues (import_id, kind, tab, row, detail) VALUES (?,?,?,?,?)",
                    [(import_id, *i) for i in issues])
    con.execute("UPDATE import_log SET rows_json = ? WHERE id = ?", (json.dumps(counts), import_id))
    con.commit()
    return {"import_id": import_id, "mode": mode, "file": source.name, "rows": counts,
            "issues": [dict(zip(("kind", "tab", "row", "detail"), i)) for i in issues]}
