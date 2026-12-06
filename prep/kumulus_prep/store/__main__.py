"""Command line for the store: import an export into a fresh database, or append extra rows.

    python -m kumulus_prep.store --db output/kumulus.db --import "Kumulus - Claims Export 14 July 2026.xlsx"
    python -m kumulus_prep.store --db output/kumulus.db --append "../data/extra/new rows.xlsx"

Prints the rows per tab (inserted, identical, conflicts) and every issue, then the command that re-runs the
pipeline from the database.
"""

from __future__ import annotations

import argparse
import sys

from .importer import append_export, import_export


def main(argv: list[str] | None = None) -> int:
    """Parse the arguments, run the import or append, and print the summary. Returns the exit code."""
    parser = argparse.ArgumentParser(prog="python -m kumulus_prep.store",
                                     description="Import an export into the SQLite store, or append extra rows.")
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
