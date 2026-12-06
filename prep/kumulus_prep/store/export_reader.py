"""Read a claims export (an .xlsx workbook or a folder with one CSV per tab) without changing any value.

The result is what the importer writes into the raw_* tables: per tab a list of (row number in the
file, {column: value}). Only the representation changes where SQLite needs it (an empty string becomes
NULL, 12.0 becomes 12, a datetime becomes the sheet's 'YYYY-MM-DD HH:MM' text); the value never does.
Sheets the pipeline doesn't know are read as well: everything in the file goes into the database.
"""

from __future__ import annotations

import csv
import datetime as dt
import hashlib
import re
from pathlib import Path

from ..loader import TABS


def sql_value(value):
    """Return a cell as SQLite stores it. Only the representation changes, never the value."""
    # Empty cells: None from openpyxl, '' from CSV. Both are "no value".
    if value is None or (isinstance(value, str) and value == ""):
        return None
    # 12.0 and 12 are the same number; SQLite and the JSON keep it as an integer.
    if isinstance(value, float) and value.is_integer():
        return int(value)
    # openpyxl returns datetimes for date cells; keep the sheet's text form (seconds only if there are any).
    if isinstance(value, dt.datetime):
        return value.strftime("%Y-%m-%d %H:%M" if value.second == 0 else "%Y-%m-%d %H:%M:%S")
    if isinstance(value, dt.date):
        return value.isoformat()
    return value


def table_key(sheet: str) -> str:
    """The table suffix for a sheet name (raw_<key>): letters, digits and underscores in lower case.

    The 7 export tabs already have such names and keep them.
    """
    return re.sub(r"[^0-9A-Za-z_]+", "_", str(sheet)).strip("_").lower() or "sheet"


def _csv_tab(stem: str) -> str:
    """Which tab a CSV file holds, from its file name ('Kumulus - Claims Export - claims' -> 'claims').

    Google Sheets names a downloaded tab '<workbook> - <tab>.csv'. A known tab name anywhere in the stem
    wins (the longest one, so 'voice_transcripts' beats 'voice_calls'); otherwise the part after the last
    ' - ' becomes the table key.
    """
    known = [t for t in TABS if t in stem]
    if known:
        return max(known, key=len)
    return table_key(stem.rsplit(" - ", 1)[-1])


def _read_csv_folder(path: Path) -> tuple[dict, list, dict]:
    """Read every CSV in a folder as one tab each; see ``read_export`` for the return value."""
    data, names = {}, {}
    for f in sorted(path.glob("*.csv")):
        tab = _csv_tab(f.stem)
        # utf-8-sig drops the byte-order mark Excel writes at the start of a CSV.
        with open(f, encoding="utf-8-sig", newline="") as fh:
            rows = list(csv.reader(fh))
        if not rows:
            continue
        header = [str(h).strip() if h is not None else "" for h in rows[0]]
        # Row numbers start at 2 (row 1 is the header), as in the spreadsheet; fully empty rows are skipped.
        data[tab] = [(i, {h: sql_value(v) for h, v in zip(header, r) if h})
                     for i, r in enumerate(rows[1:], start=2) if any(c.strip() for c in r)]
        names[tab] = f.name
    # A CSV download has no README sheet.
    return data, [], names


def _read_workbook(path: Path) -> tuple[dict, list, dict]:
    """Read every sheet of an .xlsx workbook; see ``read_export`` for the return value."""
    import openpyxl

    data, readme, names = {}, [], {}
    # data_only=True gives the cached values of formulas, i.e. what a person sees in the sheet.
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    for sheet in wb.sheetnames:
        # The README sheet is prose, not a table: keep each non-empty line with its row number.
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
            continue  # an empty sheet
        out = []
        for i, values in enumerate(rows, start=2):
            # Columns without a header are not part of the table; rows without any value are skipped.
            record = {h: sql_value(v) for h, v in zip(header, values) if h}
            if any(v is not None for v in record.values()):
                out.append((i, record))
        tab = sheet if sheet in TABS else table_key(sheet)
        data[tab] = out
        names[tab] = sheet
    return data, readme, names


def read_export(path: Path) -> tuple[dict[str, list[tuple[int, dict]]], list, dict[str, str]]:
    """Read an export file or CSV folder completely.

    Returns:
        data: per tab, a list of (row number in the file, {column: value}).
        readme: the README sheet as (row number, text) lines; empty for CSV folders.
        names: the original sheet (or file) name per tab, for messages to the user.
    """
    path = Path(path)
    return _read_csv_folder(path) if path.is_dir() else _read_workbook(path)


def file_sha256(path: Path) -> str:
    """SHA-256 of an export: of the file, or of all CSVs of a folder in name order (for import_log)."""
    h = hashlib.sha256()
    files = sorted(path.glob("*.csv")) if path.is_dir() else [path]
    for f in files:
        h.update(f.read_bytes())
    return h.hexdigest()
