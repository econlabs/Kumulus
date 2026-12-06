"""Schema of the raw layer: one raw_<tab> table per sheet, plus import_log, import_issues and raw_readme.

The columns are whatever the sheet has (all untyped, so a value is stored exactly as read). Two extra
columns trace every row back to its source: ``_import`` (which import, see import_log) and ``_row`` (the row
number in that file). Natural keys become primary keys and the sheet's references become foreign keys, so
SQLite itself can report references that point nowhere.
"""

from __future__ import annotations

import sqlite3

# Natural keys of the sheet's tabs. voice_transcripts has no unique natural key (one call has two turns at
# the same second), so its rows are identified by import and sheet row only.
PRIMARY_KEYS = {
    "claims": "claim_id", "policies": "policy_id", "messages": "message_id",
    "attachments": "attachment_id", "ai_drafts": "draft_id", "voice_calls": "call_id",
}

# References between the tabs: (tab, column, referenced tab, referenced column).
FOREIGN_KEYS = [
    ("claims", "policy_id", "policies", "policy_id"),
    ("messages", "claim_id", "claims", "claim_id"),
    ("attachments", "message_id", "messages", "message_id"),
    ("attachments", "claim_id", "claims", "claim_id"),
    ("ai_drafts", "claim_id", "claims", "claim_id"),
    ("ai_drafts", "in_reply_to", "messages", "message_id"),
    ("voice_calls", "claim_id", "claims", "claim_id"),
    ("voice_transcripts", "call_id", "voice_calls", "call_id"),
]


def create_raw_table(con: sqlite3.Connection, tab: str, columns: list[str]) -> None:
    """Create raw_<tab> with the sheet's columns, its primary key and its foreign keys (if not there yet)."""
    pk = PRIMARY_KEYS.get(tab)
    cols = ['"_import" INTEGER NOT NULL REFERENCES import_log(id)', '"_row" INTEGER NOT NULL']
    for c in columns:
        cols.append(f'"{c}"' + (" PRIMARY KEY" if c == pk else ""))
    # Only the references whose column exists in this sheet; an extra file may carry a subset of columns.
    fks = [f'FOREIGN KEY ("{col}") REFERENCES "raw_{ref}" ("{refcol}")'
           for t, col, ref, refcol in FOREIGN_KEYS if t == tab and col in columns]
    con.execute(f'CREATE TABLE IF NOT EXISTS "raw_{tab}" ({", ".join(cols + fks)})')
    # (import, row) identifies the source of every record and must be unique.
    con.execute(f'CREATE UNIQUE INDEX IF NOT EXISTS "raw_{tab}_source" ON "raw_{tab}" ("_import", "_row")')


def create_base_schema(con: sqlite3.Connection) -> None:
    """Create the bookkeeping tables: which file was imported when, what was wrong with it, the README."""
    con.executescript("""
        -- One row per import: the file, its hash, full or append, when, and rows per tab (JSON).
        CREATE TABLE IF NOT EXISTS import_log (
            id INTEGER PRIMARY KEY, file TEXT NOT NULL, sha256 TEXT NOT NULL, mode TEXT NOT NULL,
            imported_at TEXT NOT NULL, rows_json TEXT NOT NULL);
        -- Everything noteworthy about an import: conflicts, dangling references, unknown sheets, new columns.
        CREATE TABLE IF NOT EXISTS import_issues (
            id INTEGER PRIMARY KEY, import_id INTEGER REFERENCES import_log(id), kind TEXT NOT NULL,
            tab TEXT, row INTEGER, detail TEXT NOT NULL);
        -- The README sheet, one row per non-empty line.
        CREATE TABLE IF NOT EXISTS raw_readme (line INTEGER PRIMARY KEY, text TEXT NOT NULL);
    """)


def table_columns(con: sqlite3.Connection, table: str) -> list[str]:
    """The column names of a table, in table order."""
    return [r[1] for r in con.execute(f'PRAGMA table_info("{table}")')]
