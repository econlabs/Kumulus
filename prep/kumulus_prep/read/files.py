"""Readings files: load and validate them, and build the committed file from a reader's output.

The committed file is prep/claude/message_readings.json (schema ``kumulus-message-readings/1``). Onsite,
readings of new texts go next to the extra data as ``data/extra/<name>.readings.json``; files are loaded in
order and a later file replaces an earlier reading of the same text, so an onsite file can correct the
committed one.
"""

from __future__ import annotations

import json
from pathlib import Path

from ..paths import CLAUDE_DIR
from .validate import check_reading

READINGS_FILE = CLAUDE_DIR / "message_readings.json"
SCHEMA = "kumulus-message-readings/1"


def load_readings(paths: list[Path], units: dict, rules: dict) -> tuple[dict, list[dict], list[dict]]:
    """Load readings files in order and keep the valid readings.

    Returns:
        valid: {(source, id): {source, id, params, file}} for every text with a valid reading.
        issues: [{file, source, id, problem}] for every reading that failed a check (or a broken file).
        readers: per file, who read it (kind, model, ...) and how many readings it holds.
    """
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
            # The same text twice in one file is ambiguous: neither reading counts.
            if key in seen:
                issues.append({"file": path.name, "source": key[0], "id": key[1], "problem": "read twice in one file"})
                valid.pop(key, None)
                continue
            seen.add(key)
            errors = check_reading(r, units.get(key), rules)
            # An invalid reading also removes a valid one from an earlier file: in doubt, a person reads.
            if errors:
                issues.append({"file": path.name, "source": key[0], "id": key[1], "problem": "; ".join(errors)})
                valid.pop(key, None)
                continue
            valid[key] = {"source": key[0], "id": key[1], "params": r["params"], "file": path.name}
    return valid, issues, readers


def finalize(outputs: list[dict], units: dict, reader: dict, rules: dict, previous: dict | None = None) -> dict:
    """Build the file to commit: the reader's output plus the raw text and its hash, in the order of the data.

    Args:
        outputs: readings as the reader returned them ({source, id, params}).
        units: all texts (``text_units``); texts without an output (and no previous reading) are left out.
        reader: who read ({kind, model, prompt_version, read_at, ...}).
        previous: readings to keep for texts the reader didn't read this time (``--missing-only``).
    """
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
