"""Check one reading against its text and the schema in rules.json; any problem makes it invalid.

A reading is valid only if every stated parameter is known and has an allowed value, every quote is
non-empty, short enough and really occurs in the text (whitespace-insensitive), the lists hold
well-formed deadlines ('YYYY-MM-DDTHH:MM') and positive euro amounts, and the text hasn't changed since
it was read (same SHA-256).
"""

from __future__ import annotations

import datetime as dt
import re

from .units import norm

DEADLINE_RX = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}$")


def _valid_dt(value: str) -> bool:
    """True if the string is a real date and time ('2026-02-30T10:00' passes the regex but is not)."""
    try:
        dt.datetime.strptime(value, "%Y-%m-%dT%H:%M")
        return True
    except ValueError:
        return False


def _check_quote(quote, raw_text: str, max_chars: int) -> str | None:
    """Return what is wrong with a quote, or None if it is fine."""
    if not isinstance(quote, str) or not quote.strip():
        return "empty quote"
    if len(quote) > max_chars:
        return f"quote longer than {max_chars} characters"
    if norm(quote) not in norm(raw_text):
        return f"quote not found in the text: {quote!r}"
    return None


def _check_list(name: str, val, raw_text: str, max_chars: int) -> list[str]:
    """Problems of a ``deadlines`` or ``amounts`` list: entry format and quotes."""
    if not isinstance(val, list):
        return [f"{name} must be a list"]
    errors = []
    for entry in val:
        v = entry.get("value") if isinstance(entry, dict) else None
        if name == "deadlines" and not (isinstance(v, str) and DEADLINE_RX.match(v) and _valid_dt(v)):
            errors.append(f"deadlines: value must be YYYY-MM-DDTHH:MM, not {v!r}")
            continue
        # bool is a subclass of int in Python, so True would otherwise count as 1 euro.
        if name == "amounts" and not (isinstance(v, (int, float)) and not isinstance(v, bool) and v > 0):
            errors.append(f"amounts: value must be a positive number of euros, not {v!r}")
            continue
        e = _check_quote(entry.get("quote"), raw_text, max_chars)
        if e:
            errors.append(f"{name}: {e}")
    return errors


def _check_questions(val, raw_text: str, max_chars: int, types: set[str]) -> list[str]:
    """Problems of the ``questions`` list: known question types and quotes."""
    if not isinstance(val, list):
        return ["questions must be a list"]
    errors = []
    for q in val:
        if not isinstance(q, dict) or q.get("type") not in types:
            errors.append(f"unknown question type: {q.get('type') if isinstance(q, dict) else q!r}")
            continue
        e = _check_quote(q.get("quote"), raw_text, max_chars)
        if e:
            errors.append(f"questions/{q['type']}: {e}")
    return errors


def check_reading(reading: dict, unit: dict | None, rules: dict) -> list[str]:
    """Everything wrong with one reading; an empty list means the reading is valid.

    Args:
        reading: {source, id, text_sha256?, params: {...}} as in the readings file.
        unit: the text it claims to read (from ``text_units``), or None if no such text exists.
        rules: the merged rules; ``rules["reading"]`` holds the parameters, ``rules["intents"]`` the question types.
    """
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
            errors += _check_list(name, val, unit["raw_text"], R["quote_max_chars"])
            continue
        if name == "questions":
            errors += _check_questions(val, unit["raw_text"], R["quote_max_chars"], types)
            continue
        # A single-valued parameter: {"value": <allowed value>, "quote": <verbatim text>}.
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
