"""Load the two configuration files and merge them into the ``rules`` dict every module reads (SPEC I12).

Two files, two kinds of content:

    prep/rules.json   the rules: phrase lists, intents, checks, handbook texts, lanes, autonomy policy,
                      matching weights and the schema of the AI reading. No numbers that one might tune.
    prep/config.yaml  every number and switch: the case setting (snapshot, calendar), the handbook's
                      numbers (24 h, 10 %, €2,000 ...) and the decisions where the handbook is silent
                      ("remind after 7 days" ...), each commented with its source.

The pipeline code keeps reading ``rules["snapshot"]``, ``rules["calendar"]`` and ``rules["thresholds"]``;
since I12 their values come only from config.yaml. ``load_rules`` refuses a rules.json that still carries
them, so a number can never live in two places.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from ..paths import PREP_DIR

# The two files the pipeline reads unless a test or the command line names others.
DEFAULT_RULES = PREP_DIR / "rules.json"
DEFAULT_CONFIG = PREP_DIR / "config.yaml"


def load_config(path: str | Path | None = None) -> dict:
    """Read config.yaml (numbers, switches and the case setting) as a plain dict.

    Args:
        path: another config file, e.g. for a test that turns "remind after 7 days" into 14 days.
            Defaults to ``prep/config.yaml``.
    """
    # Imported here so that modules which never load the config (the store, the readers) don't need PyYAML.
    import yaml
    with open(path or DEFAULT_CONFIG, encoding="utf-8") as fh:
        return yaml.safe_load(fh)


def config_notes(path: str | Path | None = None) -> dict[str, str]:
    """The comment of every key in config.yaml ({key: comment}), so the app can show where a value comes from.

    A comment is the text after '#' on the key's line, plus comment-only lines that follow it at a deeper
    indent (continuations). YAML parsers drop comments, so the file is read line by line here.
    """
    notes: dict[str, str] = {}
    last_key, key_indent = None, 0
    for line in Path(path or DEFAULT_CONFIG).read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        indent = len(line) - len(line.lstrip())
        m = re.match(r"^\s*([A-Za-z_][\w]*):\s*([^#]*?)\s*(?:#\s*(.*))?$", line)
        if m and stripped and not stripped.startswith("#"):
            last_key, key_indent = m.group(1), indent
            if m.group(3):
                notes[last_key] = m.group(3).strip()
            continue
        # A comment-only line indented deeper than its key continues that key's comment.
        if stripped.startswith("#") and last_key in notes and indent > key_indent:
            notes[last_key] += " " + stripped.lstrip("#").strip()
        elif stripped:
            last_key = None
    return notes


def load_rules(path: str | Path | None = None, config: str | Path | dict | None = None) -> dict:
    """Return rules.json merged with config.yaml: the single ``rules`` dict the whole pipeline uses.

    Args:
        path: another rules file; defaults to ``prep/rules.json``.
        config: another config file, or an already loaded config dict; defaults to ``prep/config.yaml``.

    Raises:
        ValueError: rules.json still contains ``snapshot``, ``calendar`` or ``thresholds``, or config.yaml
            names the same key in ``handbook`` and in ``decisions``.
    """
    with open(path or DEFAULT_RULES, encoding="utf-8") as fh:
        rules = json.load(fh)
    cfg = config if isinstance(config, dict) else load_config(config)

    # A number must live in exactly one file: refuse the old layout instead of silently preferring one.
    for key in ("snapshot", "calendar", "thresholds"):
        if key in rules:
            raise ValueError(f"rules.json must not contain '{key}'; it lives in config.yaml")

    # The case setting: when "now" is, when Lena's day starts, who she is, which time zone the sheet uses.
    case = cfg["case"]
    rules["snapshot"] = {"at": case["snapshot"], "workday_start": case["workday_start"],
                         "handler": case["handler"], "timezone": case["timezone"]}
    rules["calendar"] = cfg["calendar"]

    # Handbook numbers and our own decisions share one namespace for the code (rules["thresholds"][...]),
    # so the same key in both sections would be ambiguous.
    overlap = set(cfg["handbook"]) & set(cfg["decisions"])
    if overlap:
        raise ValueError(f"config.yaml names {sorted(overlap)} twice")
    rules["thresholds"] = {**cfg["handbook"], **cfg["decisions"]}

    # Which keys came from which section, so the app and the report can say "handbook" or "our decision",
    # and each key's comment from the file (where the value comes from); none for a config passed as a dict.
    rules["config"] = {"handbook": sorted(cfg["handbook"]), "decisions": sorted(cfg["decisions"]),
                       "notes": {} if isinstance(config, dict) else config_notes(config)}
    return rules
