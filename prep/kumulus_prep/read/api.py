"""The optional API reader (B1): send the texts to a language model and get readings back.

Never used by the pipeline, the CI or the app; only by ``python -m kumulus_prep.read`` when someone runs it
with a key in .env. Two providers, chosen by ``LLM_PROVIDER`` in .env:

    anthropic          the Anthropic Messages API (ANTHROPIC_API_KEY, ANTHROPIC_MODEL)
    openai_compatible  any /chat/completions endpoint, e.g. a LiteLLM gateway (OPENAI_BASE_URL, OPENAI_MODEL,
                       OPENAI_API_KEY)

Texts go out in batches; a reading that fails the checks is asked for once more on its own. The result has
the same format as the readings Claude wrote in the chat, so the pipeline can't tell them apart (and doesn't
need to: it checks both the same way).
"""

from __future__ import annotations

import datetime as dt
import json
import os
import sys
import urllib.request
from pathlib import Path

from ..paths import ENV_FILE
from .files import finalize, load_readings
from .prompt import prompt
from .units import text_units
from .validate import check_reading


def load_env(path: Path = ENV_FILE) -> dict:
    """The process environment plus the keys from .env (the environment wins); quotes around values removed."""
    env = dict(os.environ)
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                env.setdefault(k.strip(), v.strip().strip('"').strip("'"))
    return env


def http_post(url: str, headers: dict, body: dict, timeout: int = 180) -> dict:
    """POST a JSON body and return the JSON answer. Tests replace this function with a stub."""
    req = urllib.request.Request(url, data=json.dumps(body).encode("utf-8"),
                                 headers={"content-type": "application/json", **headers}, method="POST")
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _parse_json(text: str) -> dict:
    """Parse the model's answer as JSON, also when it is wrapped in a ```json code fence."""
    text = text.strip()
    if text.startswith("```"):
        text = text.split("\n", 1)[1].rsplit("```", 1)[0]
    return json.loads(text)


def call_model(system: str, batch: list[dict], env: dict) -> tuple[list[dict], str]:
    """Send one batch of texts with the reading prompt; return the readings and the model name.

    Raises:
        SystemExit: the provider is unknown or its key/endpoint is not configured in .env.
    """
    # The user message is the same JSON that ``--todo`` prints: {"texts": [{source, id, sent_at, text}]}.
    payload = json.dumps({"texts": [{"source": u["source"], "id": u["id"], "sent_at": u["at"], "text": u["raw_text"]}
                                    for u in batch]},
                         ensure_ascii=False)
    provider = env.get("LLM_PROVIDER", "anthropic")
    if provider == "anthropic":
        if not env.get("ANTHROPIC_API_KEY"):
            raise SystemExit("ANTHROPIC_API_KEY is not set (.env, see .env.example).")
        model = env.get("ANTHROPIC_MODEL", "claude-opus-5-5")
        res = http_post("https://api.anthropic.com/v1/messages",
                        {"x-api-key": env["ANTHROPIC_API_KEY"], "anthropic-version": "2023-06-01"},
                        {"model": model, "max_tokens": 16000, "system": system,
                         "messages": [{"role": "user", "content": payload}]})
        text = "".join(c.get("text", "") for c in res.get("content", []) if c.get("type") == "text")
    elif provider == "openai_compatible":
        if not env.get("OPENAI_BASE_URL") or not env.get("OPENAI_MODEL"):
            raise SystemExit("OPENAI_BASE_URL and OPENAI_MODEL must be set (.env, see .env.example).")
        model = env["OPENAI_MODEL"]
        res = http_post(env["OPENAI_BASE_URL"].rstrip("/") + "/chat/completions",
                        {"authorization": f"Bearer {env.get('OPENAI_API_KEY', '')}"},
                        {"model": model, "response_format": {"type": "json_object"},
                         "messages": [{"role": "system", "content": system}, {"role": "user", "content": payload}]})
        text = res["choices"][0]["message"]["content"]
    else:
        raise SystemExit(f"LLM_PROVIDER must be 'anthropic' or 'openai_compatible', not {provider!r}.")
    return _parse_json(text).get("readings", []), model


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
