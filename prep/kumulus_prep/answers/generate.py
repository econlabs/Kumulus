"""Optional (B1): let a model write the texts through the API instead of Claude in the chat session.

``python -m kumulus_prep.answers --generate`` sends the contexts in batches with the same instructions Claude
followed (prep/claude/prompts/answers.md) and collects the answers in the notes format; the command line then
writes the answers file exactly as for ``--from-notes``. A text that a check blocks is asked for once more on
its own. Needs .env; never run by the pipeline, the CI or the app.
"""

from __future__ import annotations

import json
import sys

from .. import llm
from ..paths import CLAUDE_DIR
from .merge import check_answer

PROMPT_FILE = CLAUDE_DIR / "prompts" / "answers.md"


def _ask(system: str, batch: list[dict], env: dict) -> tuple[list[dict], str]:
    """One request for a batch of contexts; returns the answers and the model name."""
    payload = json.dumps({"targets": [{k: v for k, v in c.items() if k != "input_hash"} for c in batch]},
                         ensure_ascii=False, default=str)
    text, model = llm.complete(system, payload, env)
    return llm.parse_json(text).get("answers", []), model


def generate(p, current: dict[str, dict], env: dict, batch_size: int = 5) -> tuple[list[dict], str | None]:
    """Write a text for every target through the API; returns (notes, model)."""
    system = PROMPT_FILE.read_text(encoding="utf-8")
    by_id = {it["id"]: it for it in p.items}
    todo = list(current.values())
    notes, model = [], None
    for i in range(0, len(todo), batch_size):
        got, model = _ask(system, todo[i:i + batch_size], env)
        for a in got:
            ctx = current.get(a.get("key"))
            if not ctx:
                continue
            # One retry, on its own, for a text the checks block.
            flags = check_answer(a.get("text", ""), by_id.get(ctx.get("work_item")), ctx.get("to"), p, p.rules)
            if any(f["severity"] == "block" and not f.get("gate") for f in flags):
                again, _ = _ask(system, [ctx], env)
                a = next((x for x in again if x.get("key") == a["key"]), a)
            notes.append(a)
        print(f"wrote {min(i + batch_size, len(todo))}/{len(todo)}", file=sys.stderr)
    return notes, model
