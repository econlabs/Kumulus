"""The optional API reader (B1): send the texts to a language model and get readings back.

Never used by the pipeline, the CI or the app; only by ``python -m kumulus_prep.read`` when someone runs it
with a key in .env. The provider (Anthropic or an OpenAI-compatible endpoint) is chosen in .env; the request
itself is made by ``kumulus_prep.llm``.

Texts go out in batches; a reading that fails the checks is asked for once more on its own. The result has
the same format as the readings Claude wrote in the chat, so the pipeline can't tell them apart (and doesn't
need to: it checks both the same way).
"""

from __future__ import annotations

import datetime as dt
import json
import sys
from pathlib import Path

from .. import llm
from .files import finalize, load_readings
from .prompt import prompt
from .units import text_units
from .validate import check_reading


def call_model(system: str, batch: list[dict], env: dict) -> tuple[list[dict], str]:
    """Send one batch of texts with the reading prompt; return the readings and the model name.

    Raises:
        SystemExit: the provider is unknown or its key/endpoint is not configured in .env.
    """
    # The user message is the same JSON that ``--todo`` prints: {"texts": [{source, id, sent_at, text}]}.
    payload = json.dumps({"texts": [{"source": u["source"], "id": u["id"], "sent_at": u["at"], "text": u["raw_text"]}
                                    for u in batch]},
                         ensure_ascii=False)
    text, model = llm.complete(system, payload, env)
    return llm.parse_json(text).get("readings", []), model


def read_with_api(db_path: Path, out: Path, rules: dict, env: dict, missing_only: bool, batch_size: int,
                  limit: int | None = None) -> dict:
    """Read the texts of a database through the API and return the readings file content (not yet written).

    Args:
        out: the existing readings file; with ``missing_only`` its valid readings are kept and not re-read.
        batch_size: texts per request.
        limit: read at most this many texts (for a trial run).
    """
    units = text_units(db_path)
    previous = {}
    if missing_only and out.exists():
        valid, _, _ = load_readings([out], units, rules)
        previous = {k: {"params": v["params"]} for k, v in valid.items()}
    todo = [u for k, u in units.items() if k not in previous][:limit]
    system = prompt(rules)
    outputs, model = [], None
    for i in range(0, len(todo), batch_size):
        batch = todo[i:i + batch_size]
        got, model = call_model(system, batch, env)
        # One retry per text whose reading doesn't pass the checks, sent on its own.
        for r in got:
            key = (r.get("source"), r.get("id"))
            if key in units and check_reading(r, units[key], rules):
                again, _ = call_model(system, [units[key]], env)
                r.update(next((a for a in again if (a.get("source"), a.get("id")) == key), r))
        outputs += got
        print(f"read {min(i + batch_size, len(todo))}/{len(todo)}", file=sys.stderr)
    reader = {"kind": "api", "provider": env.get("LLM_PROVIDER", "anthropic"), "model": model,
              "prompt_version": rules["reading"]["version"], "read_at": dt.date.today().isoformat()}
    return finalize(outputs, units, reader, rules, previous)
