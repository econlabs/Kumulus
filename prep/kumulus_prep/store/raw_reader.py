"""Read the raw layer back: the input of the pipeline, the import history, and rows "from the future".

The pipeline never reads the Excel file itself; it reads these tables, in import order and sheet order,
so a database built from xlsx, from CSV or from an append gives the same rows in the same order.
"""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path

from ..loader import TABS
from .raw_schema import table_columns


def read_raw(db_path: str | Path) -> dict[str, list[dict]]:
    """The 7 raw tabs as row dicts, in import and sheet order, without the ``_import``/``_row`` columns."""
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
    """The export file(s) the database was built from, joined with ' + ' (for meta.source)."""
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
    """Count rows with a timestamp later than ``moment`` ('YYYY-MM-DD HH:MM'), per tab and column.

    The pipeline works as of its snapshot; anything later is not yet visible to it. New data from the
    onsite session usually is later, so this is reported loudly instead of being silently ignored.
    """
    # Imported here: loader imports nothing from the store, but keeping the dependency local avoids a cycle
    # if that ever changes.
    from ..loader import TIMESTAMP_FIELDS
    con = sqlite3.connect(db_path)
    try:
        out = []
        for tab, cols in TIMESTAMP_FIELDS.items():
            have = table_columns(con, f"raw_{tab}")
            for c in cols:
                if c not in have:
                    continue
                # Text comparison works because every timestamp has the same 'YYYY-MM-DD HH:MM' form.
                n, latest = con.execute(f'SELECT COUNT(*), MAX("{c}") FROM "raw_{tab}" WHERE "{c}" > ?',
                                        (moment,)).fetchone()
                if n:
                    out.append({"tab": tab, "column": c, "rows": n, "latest": latest})
        return out
    finally:
        con.close()


def is_database(path: str | Path) -> bool:
    """True if ``--input`` names an existing SQLite file (.db/.sqlite) instead of an export."""
    path = Path(path)
    return path.is_file() and path.suffix.lower() in (".db", ".sqlite", ".sqlite3")
