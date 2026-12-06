"""Read a workspace.db into plain records: what Lena did, without what she undid.

The file is opened read-only (``mode=ro``), so reading it never changes it. Every row gets the two things the
pipeline needs to place it: ``at`` (the simulated time it counts from) and ``claim_ids`` (every claim of the case
when Lena acted, from its action). Where the row belongs in this run is decided later (``resolve.py``).
"""

from __future__ import annotations

import json
import sqlite3
from dataclasses import dataclass, field
from pathlib import Path

# The tables of workspace.db; the app creates the file from this same text.
SCHEMA_FILE = Path(__file__).resolve().parent / "schema.sql"

# The schema version this pipeline reads (app_session 'schema').
SCHEMA_VERSION = "1"


@dataclass
class Workspace:
    """What Lena did, as the pipeline needs it. Lists hold one dict per row; undone rows are never in them."""
    file: str
    data_version: str | None                             # the data the work was done on
    actions: int                                         # actions that still stand (undo actions not counted)
    messages: list[dict] = field(default_factory=list)   # sent replies, messages to others, logged calls
    handovers: list[dict] = field(default_factory=list)  # app_internal
    states: list[dict] = field(default_factory=list)     # on hold, closed, handled ...
    links: list[dict] = field(default_factory=list)      # confirmed or rejected policy links
    splits: list[dict] = field(default_factory=list)     # "not the same damage" on a merged case
    # Filled when the workspace is applied to a run (resolve.py, links.py, case.py):
    later: list[str] = field(default_factory=list)       # made after the run's snapshot: not counted yet
    not_found: list[str] = field(default_factory=list)   # rows whose claims are not in this data
    not_applied: list[str] = field(default_factory=list)  # a deadline named that this action can't meet


def _claim_ids(raw: str | None) -> list[str]:
    """The claim_ids column (a JSON list) as a Python list; anything unreadable counts as empty."""
    try:
        ids = json.loads(raw or "[]")
    except json.JSONDecodeError:
        return []
    return [str(c) for c in ids] if isinstance(ids, list) else []


def _rows(con: sqlite3.Connection, sql: str, at_column: str) -> list[dict]:
    """Rows of one query as dicts, with ``at`` (when the row counts) and ``claim_ids`` (from its action)."""
    out = []
    for r in con.execute(sql):
        row = dict(r)
        row["at"] = row[at_column]
        row["claim_ids"] = _claim_ids(row.pop("action_claim_ids", None))
        out.append(row)
    return out


def read_workspace(path: str | Path) -> Workspace:
    """Read a workspace.db written by the app.

    Raises:
        FileNotFoundError: the file doesn't exist (sqlite would otherwise fail with a vague message).
        ValueError: the file was written with another schema version than this pipeline reads.
    """
    path = Path(path)
    if not path.is_file():
        raise FileNotFoundError(f"workspace file not found: {path}")
    con = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    try:
        session = {r["key"]: r["value"] for r in con.execute("SELECT key, value FROM app_session")}
        if session.get("schema", SCHEMA_VERSION) != SCHEMA_VERSION:
            raise ValueError(f"{path.name} has workspace schema {session['schema']}; "
                             f"this pipeline reads schema {SCHEMA_VERSION}")
        actions = con.execute("SELECT count(*) FROM app_actions WHERE undone = 0 AND type <> 'undo'").fetchone()[0]
        ws = Workspace(file=path.name, data_version=session.get("data_version"), actions=actions)

        # Each table joined with its action: a row counts only while neither it nor its action is undone.
        ws.messages = _rows(con, """
            SELECT m.*, a.claim_ids AS action_claim_ids FROM app_messages m JOIN app_actions a ON a.id = m.action_id
            WHERE m.undone = 0 AND a.undone = 0 ORDER BY m.sent_at_sim, m.id""", "sent_at_sim")
        ws.handovers = _rows(con, """
            SELECT h.*, a.claim_ids AS action_claim_ids FROM app_internal h JOIN app_actions a ON a.id = h.action_id
            WHERE h.undone = 0 AND a.undone = 0 ORDER BY h.sent_at_sim, h.id""", "sent_at_sim")
        ws.states = _rows(con, """
            SELECT s.*, a.claim_ids AS action_claim_ids FROM app_item_state s JOIN app_actions a ON a.id = s.action_id
            WHERE a.undone = 0 ORDER BY s.updated_at_sim""", "updated_at_sim")
        ws.links = _rows(con, """
            SELECT l.*, a.at_sim, a.claim_ids AS action_claim_ids FROM app_link_decisions l
            JOIN app_actions a ON a.id = l.action_id WHERE a.undone = 0 ORDER BY a.at_sim""", "at_sim")
        ws.splits = _rows(con, """
            SELECT id AS action_id, work_item_id, claim_id, at_sim, payload_json, claim_ids AS action_claim_ids
            FROM app_actions WHERE type = 'split' AND undone = 0 AND claim_id IS NOT NULL ORDER BY at_sim""", "at_sim")
        for s in ws.splits:
            s["reason"] = json.loads(s.pop("payload_json") or "{}").get("reason") or "not the same damage"
        return ws
    finally:
        con.close()
