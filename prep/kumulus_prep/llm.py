"""A minimal client for a language model behind an API, used only by the optional scripts that call one.

Two providers, chosen by ``LLM_PROVIDER`` in .env (see .env.example):

    anthropic          the Anthropic Messages API (ANTHROPIC_API_KEY, ANTHROPIC_MODEL)
    openai_compatible  any /chat/completions endpoint, e.g. a LiteLLM gateway (OPENAI_BASE_URL, OPENAI_MODEL,
                       OPENAI_API_KEY)

Who uses it: ``python -m kumulus_prep.read`` (the AI reading, B1) and ``python -m kumulus_prep.answers
--generate`` (Claude's texts, B1). The pipeline, the CI and the app never call a model.
"""

from __future__ import annotations

import json
import os
import urllib.request
from pathlib import Path

from .paths import ENV_FILE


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


def parse_json(text: str) -> dict:
    """Parse a model's answer as JSON, also when it is wrapped in a ```json code fence."""
    text = text.strip()
    if text.startswith("```"):
        text = text.split("\n", 1)[1].rsplit("```", 1)[0]
    return json.loads(text)


def complete(system: str, user: str, env: dict, max_tokens: int = 16000) -> tuple[str, str]:
    """Send one request (system prompt + one user message); return (the answer's text, the model name).

    Raises:
        SystemExit: the provider is unknown or its key/endpoint is not configured in .env.
    """
    provider = env.get("LLM_PROVIDER", "anthropic")
    if provider == "anthropic":
        if not env.get("ANTHROPIC_API_KEY"):
            raise SystemExit("ANTHROPIC_API_KEY is not set (.env, see .env.example).")
        model = env.get("ANTHROPIC_MODEL", "claude-opus-5-5")
        res = http_post("https://api.anthropic.com/v1/messages",
                        {"x-api-key": env["ANTHROPIC_API_KEY"], "anthropic-version": "2023-06-01"},
                        {"model": model, "max_tokens": max_tokens, "system": system,
                         "messages": [{"role": "user", "content": user}]})
        return "".join(c.get("text", "") for c in res.get("content", []) if c.get("type") == "text"), model
    if provider == "openai_compatible":
        if not env.get("OPENAI_BASE_URL") or not env.get("OPENAI_MODEL"):
            raise SystemExit("OPENAI_BASE_URL and OPENAI_MODEL must be set (.env, see .env.example).")
        model = env["OPENAI_MODEL"]
        res = http_post(env["OPENAI_BASE_URL"].rstrip("/") + "/chat/completions",
                        {"authorization": f"Bearer {env.get('OPENAI_API_KEY', '')}"},
                        {"model": model, "response_format": {"type": "json_object"},
                         "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]})
        return res["choices"][0]["message"]["content"], model
    raise SystemExit(f"LLM_PROVIDER must be 'anthropic' or 'openai_compatible', not {provider!r}.")
