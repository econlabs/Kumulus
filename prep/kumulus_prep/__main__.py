"""CLI: python -m kumulus_prep --input "Kumulus - Claims Export 14 July 2026.xlsx" --out output"""

from __future__ import annotations

import argparse
import sys

from .build import run


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Triage the Kumulus claims export into JSON for Lena's cockpit.")
    parser.add_argument("--input", required=True,
                        help="Claims export .xlsx, a folder with one CSV per tab, or an existing kumulus.db")
    parser.add_argument("--rules", default=None, help="rules.json (default: the one next to the package)")
    parser.add_argument("--snapshot", default=None, help="Override 'now', e.g. '2026-07-14 11:30'")
    parser.add_argument("--out", default="output", help="Output folder (kumulus_data.json, report.md)")
    args = parser.parse_args(argv)

    data = run(args.input, rules_path=args.rules, snapshot=args.snapshot, out_dir=args.out)
    q, lanes = data["summary"]["queue"], data["summary"]["lanes"]
    print(f"{q['claims']} claims -> {q['work_items']} work items "
          f"({q['duplicate_claims_merged']} duplicates merged, {q['policies_linked_by_tool']} policies linked, "
          f"{q['orphan_messages_linked']} orphan messages linked)")
    print("Lanes: " + ", ".join(f"{k} {v['work_items']}" for k, v in lanes.items()))
    print("Deadlines today: " + "; ".join(
        f"{d['due_at'][11:]} {d['claim_id']} {d['title']}" for d in data["deadlines"] if d["state"] == "today"))
    db = data["meta"].get("database")
    print(f"Wrote {args.out}/kumulus_data.json and {args.out}/report.md" + (f"; database {args.out}/{db}" if db else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
