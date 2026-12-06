"""The AI readings of a run: which files are loaded, and the summary of what the reading found.

Files are loaded in this order (a later file replaces an earlier reading of the same text):
    1. the committed readings, prep/claude/message_readings.json
    2. '<name>.readings.json' next to every appended extra file (onsite data)
    3. any file given with --readings
"""

from __future__ import annotations

from pathlib import Path

from .. import read


def reading_files(append: list[str | Path] | None = None, extra: list[str | Path] | None = None) -> list[Path]:
    """The readings files to load, in order (see the module docstring)."""
    files = [read.READINGS_FILE]
    for a in append or []:
        a = Path(a)
        files.append(a.with_name(a.stem + ".readings.json") if a.is_file() else a / "readings.json")
    return files + [Path(x) for x in extra or []]


def reading_summary(ds, rules: dict, readers: list[dict], issues: list[dict], items: list[dict],
                    lanes_rules_only: dict[str, str]) -> dict:
    """``summary.reading``: how many texts were read, how rules and reading agree, and what changed lanes.

    Args:
        readers: who read each file; issues: invalid readings.
        items: the work items of the combined run; lanes_rules_only: their lanes with the rules alone.
    """
    rows = [r for rs in ds.reading_comparison.values() for r in rs]
    # Per finding: found by both, by the rules only, or by the reading only.
    by_param = {}
    for r in rows:
        c = by_param.setdefault(r["param"], {"both": 0, "rules_only": 0, "ai_only": 0})
        c["both" if r["rules"] and r["ai"] else "rules_only" if r["rules"] else "ai_only"] += 1
    # Question types without rule patterns: only the reading can set them.
    ai_only_types = {q["type"] for rd in ds.readings.values() for q in rd["params"].get("questions", [])
                     if not next(i for i in rules["intents"] if i["id"] == q["type"])["patterns"]}
    lane_changes = [{"work_item": it["id"], "rules_only": lanes_rules_only[it["id"]], "combined": it["lane"],
                     "added_by_ai": it["signals"].get("reading", {}).get("added_by_ai", [])}
                    for it in items if lanes_rules_only.get(it["id"]) != it["lane"]]
    unread = sorted({u for it in items for u in it["signals"].get("reading", {}).get("unread", [])})
    return {
        "version": rules["reading"]["version"], "readers": readers,
        "texts": len(ds.reading_units), "valid": len(ds.readings), "issues": issues,
        "texts_unread": unread,
        "comparison": dict(sorted(by_param.items())),
        "agreement": {"texts_compared": len(ds.reading_comparison),
                      "findings": len(rows), "both": sum(1 for r in rows if r["rules"] and r["ai"]),
                      "rules_only": sum(1 for r in rows if r["rules"] and not r["ai"]),
                      "ai_only": sum(1 for r in rows if r["ai"] and not r["rules"])},
        "question_types_only_ai_can_set": sorted(ai_only_types),
        "lane_changes": lane_changes,
        "work_items_with_ai_findings": sum(1 for it in items if it["signals"].get("reading", {}).get("added_by_ai")),
    }


def attach_readings_to_timeline(work_items: list[dict], ds, issues: list[dict]) -> None:
    """Put what the AI read next to each text in every timeline: read (with params), invalid, or unread."""
    invalid = {(i["source"], i["id"]): i for i in issues}
    for it in work_items:
        for entry in it["timeline"]:
            key = (entry["kind"], entry["id"])
            if key in ds.reading_units:
                r = ds.readings.get(key)
                entry["reading"] = ({"status": "read", "params": r["params"], "file": r["file"]} if r else
                                    {"status": "invalid", "problem": invalid[key]["problem"]} if key in invalid else
                                    {"status": "unread"})
