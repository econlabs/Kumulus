"""Command line for the AI reading.

    python -m kumulus_prep.read --db output/kumulus.db --check claude/message_readings.json   # validate a file
    python -m kumulus_prep.read --db output/kumulus.db --todo        # texts without a valid reading, as JSON
    python -m kumulus_prep.read --db output/kumulus.db --from-notes notes.json   # build the file, no API call
    python -m kumulus_prep.read --db output/kumulus.db --dry-run     # print the prompt
    python -m kumulus_prep.read --db output/kumulus.db --missing-only   # read the rest via API (.env)
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
from pathlib import Path

from ..paths import EXTRA_DATA_DIR
from ..util import load_rules
from ..llm import load_env
from .api import read_with_api
from .files import READINGS_FILE, finalize, load_readings
from .prompt import prompt
from .units import text_units


def _parser() -> argparse.ArgumentParser:
    """The command-line options."""
    ap = argparse.ArgumentParser(prog="python -m kumulus_prep.read",
                                 description="Read inbound texts into the readings file, or check one.")
    ap.add_argument("--db", required=True, help="SQLite database built by the pipeline (output/kumulus.db)")
    ap.add_argument("--rules", default=None)
    ap.add_argument("--out", default=str(READINGS_FILE), help="readings file to write (default: the committed one)")
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--check", metavar="FILE", help="only check a readings file against the data")
    mode.add_argument("--from-notes", metavar="FILE",
                      help="build the readings file from readings written by hand or in a chat "
                           "(same JSON as the model's answer), no API call")
    mode.add_argument("--dry-run", action="store_true", help="print the prompt and what would be read, no API call")
    mode.add_argument("--todo", action="store_true",
                      help="print the texts that have no valid reading yet (committed file and "
                           "data/extra/*.readings.json), as the same JSON the API would get")
    ap.add_argument("--missing-only", action="store_true", help="keep valid readings, read only the rest")
    ap.add_argument("--reader", default="chat:claude-opus-5-5", help="for --from-notes: kind:model")
    ap.add_argument("--batch-size", type=int, default=20)
    ap.add_argument("--limit", type=int, default=None)
    return ap


def _check(path: Path, units: dict, rules: dict) -> int:
    """--check: print every problem of a readings file; exit code 1 if there is any."""
    valid, issues, _ = load_readings([path], units, rules)
    for i in issues:
        print(f"{i['source']} {i['id']}: {i['problem']}")
    print(f"{len(valid)} valid readings, {len(issues)} problems, {len(units) - len(valid)} of {len(units)} "
          f"texts without a valid reading")
    return 1 if issues else 0


def _todo(units: dict, rules: dict) -> int:
    """--todo: print the texts without a valid reading (committed file and onsite files) as JSON."""
    files = [READINGS_FILE] + sorted(EXTRA_DATA_DIR.glob("*.readings.json"))
    valid, _, _ = load_readings(files, units, rules)
    todo = [{"source": u["source"], "id": u["id"], "sent_at": u["at"], "text": u["raw_text"]}
            for k, u in units.items() if k not in valid]
    print(json.dumps({"texts": todo}, ensure_ascii=False, indent=1))
    print(f"{len(todo)} texts without a valid reading", file=sys.stderr)
    return 0


def _from_notes(notes_path: Path, out: Path, reader_arg: str, missing_only: bool, units: dict, rules: dict) -> dict:
    """--from-notes: build the readings file from readings written in a chat or by hand (no API call)."""
    notes = json.loads(notes_path.read_text(encoding="utf-8"))
    kind, _, model = reader_arg.partition(":")
    reader = {"kind": kind, "model": model or None, "prompt_version": rules["reading"]["version"],
              "read_at": dt.date.today().isoformat()}
    if kind == "chat":
        reader["note"] = ("Read by the model in a chat session, following reading_prompt.md and the parameters in "
                          "rules.json; written to this file without any API call.")
    previous = None
    if missing_only and out.exists():
        valid, _, _ = load_readings([out], units, rules)
        previous = {k: {"params": v["params"]} for k, v in valid.items()}
    return finalize(notes.get("readings", []), units, reader, rules, previous)


def main(argv: list[str] | None = None) -> int:
    """Run the chosen mode. Returns the exit code."""
    args = _parser().parse_args(argv)
    rules = load_rules(args.rules)
    units = text_units(args.db)

    # Modes that only look: check a file, list what is unread, print the prompt.
    if args.check:
        return _check(Path(args.check), units, rules)
    if args.todo:
        return _todo(units, rules)
    if args.dry_run:
        print(prompt(rules))
        print(f"--- {len(units)} texts would be read ({sum(1 for k in units if k[0] == 'message')} messages, "
              f"{sum(1 for k in units if k[0] == 'call')} calls)")
        return 0

    # Modes that write the readings file: from chat notes, or through the API.
    out = Path(args.out)
    if args.from_notes:
        doc = _from_notes(Path(args.from_notes), out, args.reader, args.missing_only, units, rules)
    else:
        doc = read_with_api(Path(args.db), out, rules, load_env(), args.missing_only, args.batch_size, args.limit)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(doc, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    # Validate what was written, so a problem shows immediately and not only in the next pipeline run.
    valid, issues, _ = load_readings([out], units, rules)
    for i in issues:
        print(f"{i['source']} {i['id']}: {i['problem']}")
    print(f"Wrote {out}: {len(doc['readings'])} readings, {len(valid)} valid, {len(issues)} problems; "
          f"{len(units) - len(valid)} of {len(units)} texts without a valid reading.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
