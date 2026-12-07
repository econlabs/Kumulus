"""Write the pipeline's results (the JSON's content) into the tool_* tables of kumulus.db.

The raw tables are never touched. After writing, SQLite's foreign-key check must find no derived row that
points to a claim, message, draft or policy that doesn't exist; otherwise the run fails.
"""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path

from ..facts.export import SECTIONS
from .tool_schema import TOOL_SCHEMA


def _j(value):
    """A value as JSON text for a *_json column; None stays NULL."""
    return json.dumps(value, ensure_ascii=False, default=str) if value is not None else None


def write_results(db_path: str | Path, data: dict, reading: dict | None = None) -> None:
    """Rebuild the tool_* tables from the pipeline output.

    Args:
        db_path: the database the raw layer was imported into.
        data: the content of kumulus_data.json.
        reading: the AI-reading bundle (units, valid readings, issues, comparison), if the run has one.

    Raises:
        ValueError: a derived row references a raw row that doesn't exist.
    """
    con = sqlite3.connect(db_path)
    try:
        con.executescript(TOOL_SCHEMA)
        if reading:
            _write_reading(con, reading)
        # meta: strings as they are, everything else as JSON.
        con.executemany("INSERT INTO tool_run VALUES (?, ?)", [(k, _j(v) if not isinstance(v, str) else v)
                                                              for k, v in data["meta"].items()])
        _write_links(con, data)
        _write_joins(con, data.get("joins", {}))
        for it in data["work_items"]:
            _write_work_item(con, it)
        con.commit()
        # Raw rows with dangling references were reported at import; here only the derived tables count.
        problems = [p for p in con.execute("PRAGMA foreign_key_check").fetchall() if p[0].startswith("tool_")]
        if problems:
            raise ValueError(f"tool tables reference rows that don't exist: {problems[:5]}")
    finally:
        con.close()


def _write_links(con: sqlite3.Connection, data: dict) -> None:
    """Policy link per claim (with score, evidence and runner-up) and the links of the orphan messages."""
    for cid, c in data["claims"].items():
        m = c["policy_match"]
        pd = m.get("plate_discrepancy") or {}
        con.execute("INSERT INTO tool_policy_links VALUES (?,?,?,?,?,?,?,?,?,?)",
                    (cid, m["policy_id"], m["method"], m["confidence"], m["score"], _j(m["evidence"]),
                     _j(m["notes"]), _j(m["runner_up"]), pd.get("reported"), pd.get("policy")))
    for o in data["orphan_messages"]:
        con.execute("INSERT INTO tool_message_links VALUES (?,?,?,?,?,?,?)",
                    (o["message_id"], o["claim_id"], o["method"], int(o["via_noreply"]), o["sent_at"],
                     o["sender"], _j(o["notes"])))


def _write_joins(con: sqlite3.Connection, joins: dict) -> None:
    """Every join (P12): kind, from, to, method, score, confidence, points, runner-up, status, details."""
    for r in joins.get("policy_links", []):
        ru = r["runner_up"]
        con.execute("INSERT INTO tool_joins VALUES (?,?,?,?,?,?,?,?,?,?)",
                    (r["kind"], r["from"], r["to"], r["method"], r["score"], r["confidence"], r["points_text"],
                     f"{ru['policy_id']} ({ru['score']})" if ru else None, r["status"], _j(r["points"])))
    for r in joins.get("message_links", []):
        con.execute("INSERT INTO tool_joins VALUES (?,?,?,?,?,?,?,?,?,?)",
                    (r["kind"], r["from"], r["to"], r["method"], None, None, None, None, r["status"],
                     _j({"methods": r["methods"], "agree": r["methods_agree"]})))
    for r in joins.get("merges", []) + joins.get("call_links", []):
        detail = {k: v for k, v in r.items() if k not in ("kind", "from", "to", "method", "status")}
        con.execute("INSERT INTO tool_joins VALUES (?,?,?,?,?,?,?,?,?,?)",
                    (r["kind"], r["from"], r["to"], r["method"], None, None, None, None, r["status"], _j(detail)))


def _write_work_item(con: sqlite3.Connection, it: dict) -> None:
    """One work item: its row, its claims (kept and merged), case facts, deadlines, draft checks, plausibility
    findings and handbook ledger."""
    nd = it["next_due"] or {}
    con.execute("INSERT INTO tool_work_items VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (it["id"], (it.get("policy") or {}).get("policy_id"), int(it["storm"]), it["event_type"],
                 it["lane"], it.get("sub_lane"), it["rank"], it["attention"], nd.get("due_at"), nd.get("rule"),
                 it["headline"], it["coverage_line"], _j(it["reasons"]), _j(it["tags"])))
    for cid in it["claim_ids"]:
        role = "kept" if cid == it["master_claim_id"] else "merged"
        con.execute("INSERT INTO tool_work_item_claims VALUES (?,?,?,?)",
                    (cid, it["id"], role, it["duplicate_reason"] if role == "merged" else None))
    # The case facts, one row per section (the schema and as_of are the same for every section of a run).
    for section in SECTIONS:
        con.execute("INSERT INTO tool_case_facts VALUES (?,?,?)", (it["id"], section, _j(it["facts"][section])))
    for d in it["deadlines"]:
        con.execute("INSERT INTO tool_deadlines (work_item_id, claim_id, kind, rule, due_at, hard, "
                    "state_at_snapshot, title, detail, message_id, source_type, source_from, quote, why) "
                    "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                    (it["id"], d["claim_id"], d["kind"], d["rule"], d["due_at"], int(d["hard"]),
                     d["state"], d["title"], d["detail"], d.get("message_id"), d["source"]["type"],
                     d["source"]["from"], d["source"]["quote"], d["why"]))
    for dr in it["ai_drafts"]:
        con.execute("INSERT INTO tool_draft_checks VALUES (?,?,?,?,?)",
                    (dr["draft_id"], it["id"], dr["verdict"], dr["category"], _j(dr["flags"])))
    for e in it.get("consistency", []):
        con.execute("INSERT INTO tool_consistency VALUES (?,?,?,?,?,?,?,?)",
                    (it["id"], e["check"], e["name"], e["field"], None if e["a"] is None else str(e["a"]),
                     None if e["b"] is None else str(e["b"]), e["result"], e["why"]))
    for e in it.get("rule_checks", []):
        con.execute("INSERT INTO tool_rule_checks VALUES (?,?,?,?,?,?,?,?,?,?)",
                    (it["id"], e["rule"], int(e["applies"]), e["status"], e["case_status"], e["case_why"], e["why"],
                     e["evidence"], e["source"], _j(e["drafts_breaking"])))


def _write_reading(con: sqlite3.Connection, reading: dict) -> None:
    """The AI reading: status per text, one row per stated parameter, and the comparison with the rules."""
    invalid = {(i["source"], i["id"]): i for i in reading["issues"]}
    for key, unit in reading["units"].items():
        r = reading["valid"].get(key)
        status = "read" if r else "invalid" if key in invalid else "unread"
        con.execute("INSERT INTO tool_text_units VALUES (?,?,?,?,?,?,?,?)",
                    (key[0], key[1], unit["claim_id"], unit["at"], unit["text_sha256"], status,
                     (r or invalid.get(key) or {}).get("file"), invalid.get(key, {}).get("problem")))
        for name, val in (r["params"] if r else {}).items():
            # Lists become one row per entry: question:<type>, deadline, amount.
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
