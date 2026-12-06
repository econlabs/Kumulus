"""Command line for the Claude-written texts.

    python -m kumulus_prep.answers --export-context contexts.json    # what Claude writes from (one per target)
    python -m kumulus_prep.answers --from-notes notes.json            # build claude/claude_answers.json
    python -m kumulus_prep.answers --check                            # are the committed texts current and clean?
    python -m kumulus_prep.answers --generate                         # optional (B1): via the API, needs .env

Claude writes the texts in the chat session from the exported contexts (no API call) and keeps them in a notes
file: {"answers": [{"key", "text", "handbook_gap", "basis"}]}. ``--from-notes`` adds the current input hash of
every target and writes the committed file; ``--check`` reports stale or blocked texts.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
import tempfile
from pathlib import Path

from ..build.run import prepare
from ..paths import DEFAULT_EXPORT
from ..llm import load_env
from .context import contexts
from .generate import generate
from .merge import ANSWERS_FILE, check_answer, load_answers
from .targets import find_targets


def _parser() -> argparse.ArgumentParser:
    """The command-line options."""
    ap = argparse.ArgumentParser(prog="python -m kumulus_prep.answers", description=__doc__.split("\n")[0])
    ap.add_argument("--input", default=str(DEFAULT_EXPORT), help="the export (default: the case file)")
    mode = ap.add_mutually_exclusive_group(required=True)
    mode.add_argument("--export-context", metavar="FILE", help="write the context of every target")
    mode.add_argument("--from-notes", metavar="FILE", help="build the answers file from Claude's notes")
    mode.add_argument("--check", action="store_true", help="check the answers file against the current data")
    mode.add_argument("--generate", action="store_true",
                      help="optional (B1): let a model write the texts through the API (needs .env)")
    ap.add_argument("--out", default=str(ANSWERS_FILE), help="answers file (default: the committed one)")
    ap.add_argument("--written-with", default="Claude Opus 5.5 (claude.ai development session)")
    return ap


def main(argv: list[str] | None = None) -> int:
    """Run the chosen mode. Returns the exit code (1 if --check finds a problem)."""
    args = _parser().parse_args(argv)
    with tempfile.TemporaryDirectory() as tmp:
        p = prepare(args.input, out_dir=tmp)
        targets = find_targets(p.items)
        current = contexts(targets, p.items, p.rules)
        by_id = {it["id"]: it for it in p.items}

        if args.export_context:
            Path(args.export_context).write_text(json.dumps({"targets": list(current.values())}, ensure_ascii=False,
                                                            indent=1, default=str), encoding="utf-8")
            print(f"{len(current)} targets: " + ", ".join(f"{k} {sum(1 for t in targets if t.kind == k)}"
                                                         for k in ("question", "today", "overdue", "not_covered")))
            return 0

        if args.from_notes or args.generate:
            if args.generate:
                notes_list, model = generate(p, current, load_env())
                notes = {"answers": notes_list}
                args.written_with = f"{model} via the API (python -m kumulus_prep.answers --generate)"
            else:
                notes = json.loads(Path(args.from_notes).read_text(encoding="utf-8"))
            answers = []
            for n in notes["answers"]:
                if n.get("key") not in current:
                    continue
                ctx = current[n["key"]]
                entry = {"key": n["key"], "text": n["text"], "handbook_gap": bool(n.get("handbook_gap")),
                         "basis": n.get("basis", []), "input_hash": ctx["input_hash"]}
                # Optional: the steps before sending (item texts) and the call guide (answer to "please call me").
                entry.update({k: n[k] for k in ("before_sending", "guide") if k in n})
                answers.append(entry)
            doc = {"schema": "kumulus-claude-answers/1", "prompt_version": "1", "written_with": args.written_with,
                   "written_on": dt.date.today().isoformat(), "answers": answers}
            Path(args.out).write_text(json.dumps(doc, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
            print(f"Wrote {args.out}: {len(answers)} answers.")
            args.check = True

        # --check (also after --from-notes): every text current and free of block flags.
        doc = load_answers(args.out)
        problems = 0
        for a in doc.get("answers", []):
            ctx = current.get(a["key"])
            if ctx is None or ctx["input_hash"] != a["input_hash"]:
                problems += 1
                print(f"{a['key']}: stale (the context changed)" if ctx else f"{a['key']}: no such target")
                continue
            flags = check_answer(a["text"], by_id.get(ctx.get("work_item")), ctx.get("to"), p, p.rules)
            blocks = [f["id"] for f in flags if f["severity"] == "block" and not f.get("gate")]
            warns = [f["id"] for f in flags if f["severity"] == "warn"]
            if blocks:
                problems += 1
                print(f"{a['key']}: BLOCK {blocks} warn {warns}")
            elif warns:
                print(f"{a['key']}: warn {warns}")
        missing = [k for k in current if k not in {a["key"] for a in doc.get("answers", [])}]
        print(f"{len(doc.get('answers', []))} answers, {problems} problem(s); {len(missing)} targets without a text")
        return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
