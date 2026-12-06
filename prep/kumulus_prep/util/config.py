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
from pathlib import Path

# The package lives in prep/kumulus_prep/util/, so the default files are three levels up, in prep/.
PREP_DIR = Path(__file__).resolve().parent.parent.parent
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

    # Which keys came from which section, so the app and the report can say "handbook" or "our decision".
    rules["config"] = {"handbook": sorted(cfg["handbook"]), "decisions": sorted(cfg["decisions"])}
    return rules
