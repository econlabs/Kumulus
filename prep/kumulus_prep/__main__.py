"""Command line of the pipeline.

    python -m kumulus_prep --input "../data/Kumulus - Claims Export 14 July 2026.xlsx" --out output
    python -m kumulus_prep --input export.xlsx --append "../data/extra/new rows.xlsx" --out output
    python -m kumulus_prep --input output/kumulus.db --snapshot "2026-07-14 11:30" --out output

Runs the pipeline (build/run.py) and prints a short summary: the imports, the AI reading, any data later
than the snapshot, the queue clean-up, the lanes and today's hard deadlines.
"""

from __future__ import annotations

import argparse
import sys

from .build import run


def _parser() -> argparse.ArgumentParser:
    """The command-line options."""
    parser = argparse.ArgumentParser(prog="python -m kumulus_prep",
                                     description="Triage the Kumulus claims export into JSON for Lena's cockpit.")
    parser.add_argument("--input", required=True,
                        help="Claims export .xlsx, a folder with one CSV per tab, or an existing kumulus.db")
    parser.add_argument("--append", action="append", default=[], metavar="FILE",
                        help="Extra rows (.xlsx or CSV folder, any tabs) added after the import; repeatable. "
                             "Existing rows are never overwritten; differences are logged as conflicts.")
    parser.add_argument("--readings", action="append", default=[], metavar="FILE",
                        help="Extra readings file (AI reading of new texts); repeatable. The committed "
                             "prep/claude/message_readings.json and '<file>.readings.json' next to every "
                             "--append file are always used.")
    parser.add_argument("--workspace", default=None, metavar="FILE",
                        help="workspace.db downloaded from the app ('Download my work'): Lena's sent replies, "
                             "handovers, holds, closed cases and link decisions count in this run (P18)")
    parser.add_argument("--config", default=None, help="config.yaml (default: the one next to the package)")
    parser.add_argument("--rules", default=None, help="rules.json (default: the one next to the package)")
    parser.add_argument("--snapshot", default=None,
                        help="Override 'now', e.g. '2026-07-14 11:30'. Without it, the latest time in the names of "
                             "the --append files ('2026-07-14 1100 x.xlsx'), else config.yaml.")
    parser.add_argument("--out", default="output", help="Output folder (kumulus_data.json, report.md)")
    return parser


def main(argv: list[str] | None = None) -> int:
    """Run the pipeline with the given options and print the summary. Returns the exit code."""
    args = _parser().parse_args(argv)

    data = run(args.input, rules_path=args.rules, snapshot=args.snapshot, out_dir=args.out, append=args.append,
               readings=args.readings, config=args.config, workspace=args.workspace)
    # The moment the run works as of, and where it came from (P19).
    print(f"Snapshot {data['meta']['snapshot_at'].replace('T', ' ')} (from {data['meta']['snapshot_from']})")
    # Lena's work read back from the app (P18).
    w = data["meta"].get("workspace")
    if w:
        print(f"Workspace {w['file']} ({w['actions']} actions, made on data {w['data_version']}): "
              f"replies counted {w['replies_counted']}, deadlines met {w['deadlines_met']}, on hold {w['on_hold']}, "
              f"closed {w['closed']}, links rejected {w['links_rejected']}, claims split {w['claims_split']}")
        for label, rows in (("made after the snapshot, not counted yet", w["later"]),
                            ("not found in this data", w["not_found"]), ("not applied", w["not_applied"])):
            if rows:
                print(f"  {len(rows)} {label}: " + "; ".join(rows[:3]) + (" ..." if len(rows) > 3 else ""))
    # What was imported, and any problem with it.
    for imp in data["meta"]["imports"]:
        rows = ", ".join(f"{t} +{c['inserted']}" for t, c in imp["rows"].items() if c["inserted"])
        print(f"Import {imp['id']} ({imp['mode']}) {imp['file']}: {rows or 'no new rows'}; "
              f"{len(imp['issues'])} issue(s)")
        for i in imp["issues"]:
            print(f"  {i['kind']} {i['tab']}" + (f" row {i['row']}" if i["row"] else "") + f": {i['detail']}")
    # The AI reading: how many texts are read, and whether it changed any lane.
    rd = data["summary"]["reading"]
    print(f"AI reading: {rd['valid']} of {rd['texts']} texts read; {len(rd['issues'])} invalid; "
          f"{len(rd['texts_unread'])} texts unread; {len(rd['lane_changes'])} lane changes "
          f"against rules only")
    for i in rd["issues"]:
        print(f"  reading {i['source']} {i['id']}: {i['problem']}")
    # Rows later than the snapshot are not used; say so loudly.
    for a in data["meta"]["after_snapshot"]:
        print(f"WARNING {a['tab']}.{a['column']}: {a['rows']} row(s) later than the snapshot "
              f"{data['meta']['snapshot_at']} (latest {a['latest']}) are not used. Re-run with --snapshot.")
    # The result in three lines.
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
