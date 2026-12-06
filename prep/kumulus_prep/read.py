"""Reading inbound texts (SPEC P17): what a language model reads from each text, checked by Python.

One reading per text unit: every inbound message with text and every voice call transcript. A reading holds the
raw text, its SHA-256 and the parameters the text states (glass, injury, drivable, questions ...), each with a
verbatim quote. The parameters and their values are defined in rules.json ("reading"); the instructions are in
prep/claude/reading_prompt.md. Both are the same for every reader.

Who reads:
  * For the case (B2): Claude read the texts in the chat session and wrote the readings; they are committed in
    prep/claude/message_readings.json. No API call anywhere.
  * Later (B1): this module calls a model through the API with the same prompt and writes the same file:
        python -m kumulus_prep.read --db output/kumulus.db --missing-only
    It needs .env (see .env.example). The pipeline, the CI and the app never call a model; they only read the file.

Python never trusts a reading blindly: unknown parameters or values, a quote that isn't in the text, or a text that
changed since it was read (hash) make the reading invalid. An inbound text (customer, workshop, lawyer, assessor) without a valid reading is
treated as unread, and an unread text never goes to the batch or to "no action" (see triage).
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
import sqlite3
import sys
import urllib.request
from pathlib import Path

from .util import load_rules

CLAUDE_DIR = Path(__file__).resolve().parent.parent / "claude"
READINGS_FILE = CLAUDE_DIR / "message_readings.json"
PROMPT_FILE = CLAUDE_DIR / "reading_prompt.md"
ENV_FILE = Path(__file__).resolve().parents[2] / ".env"
SCHEMA = "kumulus-message-readings/1"


def norm(text: str) -> str:
    return " ".join((text or "").split())


def sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


# ---------------------------------------------------------------------------------------------
# Text units
# ---------------------------------------------------------------------------------------------

def text_units(db_path: str | Path) -> dict[tuple[str, str], dict]:
    """Every text that can be read, keyed (source, id), in import order. The raw text comes from the raw_* tables
    unchanged; a call is its transcript, one line per turn ("Caller: ...")."""
    con = sqlite3.connect(db_path)
    try:
        units = {}
        for mid, cid, at, channel, author, body in con.execute(
                "SELECT message_id, claim_id, sent_at, channel, author, body FROM raw_messages "
                "WHERE direction = 'inbound' AND body IS NOT NULL AND TRIM(body) <> '' ORDER BY _import, _row"):
            units[("message", mid)] = {"source": "message", "id": mid, "claim_id": cid, "at": at,
                                       "channel": channel, "author": author, "raw_text": body,
                                       "text_sha256": sha256(body)}
        for call_id, cid, at in con.execute(
                "SELECT call_id, claim_id, started_at FROM raw_voice_calls ORDER BY _import, _row"):
            turns = con.execute("SELECT speaker, text FROM raw_voice_transcripts WHERE call_id = ? "
                                "ORDER BY CAST(t_seconds AS REAL), _import, _row", (call_id,)).fetchall()
            if not turns:
                continue
            text = "\n".join(f"{speaker}: {t}" for speaker, t in turns)
            units[("call", call_id)] = {"source": "call", "id": call_id, "claim_id": cid, "at": at,
                                        "channel": "voice", "author": None, "raw_text": text,
                                        "text_sha256": sha256(text)}
        return units
    finally:
        con.close()


# ---------------------------------------------------------------------------------------------
# Prompt (the same for the chat reading and the API)
# ---------------------------------------------------------------------------------------------

def prompt(rules: dict) -> str:
    R = rules["reading"]
    lines = [PROMPT_FILE.read_text(encoding="utf-8").rstrip(), "", "## Parameters", ""]
    for name, values in R["params"].items():
        lines.append(f"- `{name}`: " + "; ".join(f"`{v}` = {means.rstrip('.')}" for v, means in values.items()))
    lines += ["", "## Lists (each entry with a quote)", ""]
    lines += [f"- `{name}`: {text}" for name, text in R["lists"].items()]
    lines += ["", "## Question types", ""]
    lines += [f"- `{i['id']}`: {i['label']}" for i in rules["intents"]]
    lines += ["", f"Quotes: at most {R['quote_max_chars']} characters."]
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------------------------------------
# Validation
# ---------------------------------------------------------------------------------------------

DEADLINE_RX = __import__("re").compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}$")


def _valid_dt(value: str) -> bool:
    try:
        dt.datetime.strptime(value, "%Y-%m-%dT%H:%M")
        return True
    except ValueError:
        return False


def _check_quote(quote, raw_text: str, max_chars: int) -> str | None:
    if not isinstance(quote, str) or not quote.strip():
        return "empty quote"
    if len(quote) > max_chars:
        return f"quote longer than {max_chars} characters"
    if norm(quote) not in norm(raw_text):
        return f"quote not found in the text: {quote!r}"
    return None


def check_reading(reading: dict, unit: dict | None, rules: dict) -> list[str]:
    """Everything wrong with one reading; empty list = valid."""
    R = rules["reading"]
    if unit is None:
        return ["no such text in the data"]
    errors = []
    if reading.get("text_sha256") and reading["text_sha256"] != unit["text_sha256"]:
        errors.append("the text changed since it was read (hash differs)")
    params = reading.get("params")
    if not isinstance(params, dict):
        return errors + ["params missing"]
    types = {i["id"] for i in rules["intents"]}
    for name, val in params.items():
        if name in ("deadlines", "amounts"):
            if not isinstance(val, list):
                errors.append(f"{name} must be a list")
                continue
            for entry in val:
                v = entry.get("value") if isinstance(entry, dict) else None
                if name == "deadlines" and not (isinstance(v, str) and DEADLINE_RX.match(v) and _valid_dt(v)):
                    errors.append(f"deadlines: value must be YYYY-MM-DDTHH:MM, not {v!r}")
                    continue
                if name == "amounts" and not (isinstance(v, (int, float)) and not isinstance(v, bool) and v > 0):
                    errors.append(f"amounts: value must be a positive number of euros, not {v!r}")
                    continue
                e = _check_quote(entry.get("quote"), unit["raw_text"], R["quote_max_chars"])
                if e:
                    errors.append(f"{name}: {e}")
            continue
        if name == "questions":
            if not isinstance(val, list):
                errors.append("questions must be a list")
                continue
            for q in val:
                if not isinstance(q, dict) or q.get("type") not in types:
                    errors.append(f"unknown question type: {q.get('type') if isinstance(q, dict) else q!r}")
                    continue
                e = _check_quote(q.get("quote"), unit["raw_text"], R["quote_max_chars"])
                if e:
                    errors.append(f"questions/{q['type']}: {e}")
            continue
        if name not in R["params"]:
            errors.append(f"unknown parameter: {name}")
            continue
        if not isinstance(val, dict) or val.get("value") not in R["params"][name]:
            errors.append(f"{name}: value not allowed: {val.get('value') if isinstance(val, dict) else val!r}")
            continue
        e = _check_quote(val.get("quote"), unit["raw_text"], R["quote_max_chars"])
        if e:
            errors.append(f"{name}: {e}")
    return errors


def load_readings(paths: list[Path], units: dict, rules: dict) -> tuple[dict, list[dict], list[dict]]:
    """Valid readings keyed (source, id), the problems found, and the readers of each file. Later files replace
    earlier readings of the same text (an onsite file can correct the committed one)."""
    valid, issues, readers = {}, [], []
    for path in paths:
        path = Path(path)
        if not path.exists():
            continue
        try:
            doc = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            issues.append({"file": path.name, "source": None, "id": None, "problem": f"not valid JSON: {exc}"})
            continue
        readers.append({"file": path.name, **(doc.get("reader") or {}), "reading_version": doc.get("reading_version"),
                        "readings": len(doc.get("readings", []))})
        seen = set()
        for r in doc.get("readings", []):
            key = (r.get("source"), r.get("id"))
            if key in seen:
                issues.append({"file": path.name, "source": key[0], "id": key[1], "problem": "read twice in one file"})
                valid.pop(key, None)
                continue
            seen.add(key)
            errors = check_reading(r, units.get(key), rules)
            if errors:
                issues.append({"file": path.name, "source": key[0], "id": key[1], "problem": "; ".join(errors)})
                valid.pop(key, None)
                continue
            valid[key] = {"source": key[0], "id": key[1], "params": r["params"], "file": path.name}
    return valid, issues, readers


def finalize(outputs: list[dict], units: dict, reader: dict, rules: dict, previous: dict | None = None) -> dict:
    """The committed file: the reader's output plus the raw text and its hash, in the order of the data."""
    by_key = {(o.get("source"), o.get("id")): o for o in outputs}
    readings = []
    for key, unit in units.items():
        out = by_key.get(key)
        if out is None and previous:
            out = previous.get(key)
        if out is None:
            continue
        readings.append({"source": unit["source"], "id": unit["id"], "claim_id": unit["claim_id"],
                         "at": unit["at"], "text_sha256": unit["text_sha256"], "raw_text": unit["raw_text"],
                         "params": out.get("params", {})})
    return {"schema": SCHEMA, "reading_version": rules["reading"]["version"], "reader": reader,
            "readings": readings}


# ---------------------------------------------------------------------------------------------
# API (B1): never used by the pipeline, the CI or the app
# ---------------------------------------------------------------------------------------------

def load_env(path: Path = ENV_FILE) -> dict:
    env = dict(os.environ)
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                env.setdefault(k.strip(), v.strip().strip('"').strip("'"))
    return env


def _http_post(url: str, headers: dict, body: dict, timeout: int = 180) -> dict:
    req = urllib.request.Request(url, data=json.dumps(body).encode("utf-8"),
                                 headers={"content-type": "application/json", **headers}, method="POST")
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _parse_json(text: str) -> dict:
    text = text.strip()
    if text.startswith("```"):
        text = text.split("\n", 1)[1].rsplit("```", 1)[0]
    return json.loads(text)


def call_model(system: str, batch: list[dict], env: dict) -> tuple[list[dict], str]:
    """Send one batch of texts; return the readings and the model name."""
    payload = json.dumps({"texts": [{"source": u["source"], "id": u["id"], "sent_at": u["at"], "text": u["raw_text"]}
                                    for u in batch]},
                         ensure_ascii=False)
    provider = env.get("LLM_PROVIDER", "anthropic")
    if provider == "anthropic":
        if not env.get("ANTHROPIC_API_KEY"):
            raise SystemExit("ANTHROPIC_API_KEY is not set (.env, see .env.example).")
        model = env.get("ANTHROPIC_MODEL", "claude-opus-5-5")
        res = _http_post("https://api.anthropic.com/v1/messages",
                         {"x-api-key": env["ANTHROPIC_API_KEY"], "anthropic-version": "2023-06-01"},
                         {"model": model, "max_tokens": 16000, "system": system,
                          "messages": [{"role": "user", "content": payload}]})
        text = "".join(c.get("text", "") for c in res.get("content", []) if c.get("type") == "text")
    elif provider == "openai_compatible":
        if not env.get("OPENAI_BASE_URL") or not env.get("OPENAI_MODEL"):
            raise SystemExit("OPENAI_BASE_URL and OPENAI_MODEL must be set (.env, see .env.example).")
        model = env["OPENAI_MODEL"]
        res = _http_post(env["OPENAI_BASE_URL"].rstrip("/") + "/chat/completions",
                         {"authorization": f"Bearer {env.get('OPENAI_API_KEY', '')}"},
                         {"model": model, "response_format": {"type": "json_object"},
                          "messages": [{"role": "system", "content": system}, {"role": "user", "content": payload}]})
        text = res["choices"][0]["message"]["content"]
    else:
        raise SystemExit(f"LLM_PROVIDER must be 'anthropic' or 'openai_compatible', not {provider!r}.")
    return _parse_json(text).get("readings", []), model


def read_with_api(db_path: Path, out: Path, rules: dict, env: dict, missing_only: bool, batch_size: int,
                  limit: int | None = None) -> dict:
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
        for r in got:  # one retry per text whose reading doesn't pass the checks
            key = (r.get("source"), r.get("id"))
            if key in units and check_reading(r, units[key], rules):
                again, _ = call_model(system, [units[key]], env)
                r.update(next((a for a in again if (a.get("source"), a.get("id")) == key), r))
        outputs += got
        print(f"read {min(i + batch_size, len(todo))}/{len(todo)}", file=sys.stderr)
    reader = {"kind": "api", "provider": env.get("LLM_PROVIDER", "anthropic"), "model": model,
              "prompt_version": rules["reading"]["version"], "read_at": dt.date.today().isoformat()}
    return finalize(outputs, units, reader, rules, previous)


# ---------------------------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------------------------

def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Read inbound texts into the readings file, or check one.")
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
    args = ap.parse_args(argv)
    rules = load_rules(args.rules)
    units = text_units(args.db)

    if args.check:
        valid, issues, _ = load_readings([Path(args.check)], units, rules)
        for i in issues:
            print(f"{i['source']} {i['id']}: {i['problem']}")
        print(f"{len(valid)} valid readings, {len(issues)} problems, {len(units) - len(valid)} of {len(units)} "
              f"texts without a valid reading")
        return 1 if issues else 0
    if args.todo:
        files = [READINGS_FILE] + sorted((Path(__file__).resolve().parents[2] / "data" / "extra").glob("*.readings.json"))
        valid, _, _ = load_readings(files, units, rules)
        todo = [{"source": u["source"], "id": u["id"], "sent_at": u["at"], "text": u["raw_text"]}
                for k, u in units.items() if k not in valid]
        print(json.dumps({"texts": todo}, ensure_ascii=False, indent=1))
        print(f"{len(todo)} texts without a valid reading", file=sys.stderr)
        return 0
    if args.dry_run:
        print(prompt(rules))
        print(f"--- {len(units)} texts would be read ({sum(1 for k in units if k[0] == 'message')} messages, "
              f"{sum(1 for k in units if k[0] == 'call')} calls)")
        return 0

    out = Path(args.out)
    if args.from_notes:
        notes = json.loads(Path(args.from_notes).read_text(encoding="utf-8"))
        kind, _, model = args.reader.partition(":")
        reader = {"kind": kind, "model": model or None, "prompt_version": rules["reading"]["version"],
                  "read_at": dt.date.today().isoformat()}
        if kind == "chat":
            reader["note"] = ("Read by the model in a chat session, following reading_prompt.md and the parameters in "
                              "rules.json; written to this file without any API call.")
        previous = None
        if args.missing_only and out.exists():
            valid, _, _ = load_readings([out], units, rules)
            previous = {k: {"params": v["params"]} for k, v in valid.items()}
        doc = finalize(notes.get("readings", []), units, reader, rules, previous)
    else:
        doc = read_with_api(Path(args.db), out, rules, load_env(), args.missing_only, args.batch_size, args.limit)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(doc, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    valid, issues, _ = load_readings([out], units, rules)
    for i in issues:
        print(f"{i['source']} {i['id']}: {i['problem']}")
    print(f"Wrote {out}: {len(doc['readings'])} readings, {len(valid)} valid, {len(issues)} problems; "
          f"{len(units) - len(valid)} of {len(units)} texts without a valid reading.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
