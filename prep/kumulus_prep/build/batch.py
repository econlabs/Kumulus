"""What every reply in the batch has in common (SPEC 12.1), criterion by criterion, for Lena to read before she
approves the batch.

The lane decision (``triage/lanes.py``) puts a storm reply into the batch only when nothing needs a person. This
module states that decision as a list and counts each criterion over the batch items, so the screen shows what the
pipeline checked instead of a hand-written promise:

    kind "all"    must hold for every batch item; a criterion that doesn't is a bug and fails the tests
    kind "info"   counts something worth knowing (reports that were merged into one reply)

The labels live in rules.json (``lanes.batch_criteria``); the tests behind them are business rules and stay here.
"""

from __future__ import annotations

from collections import Counter
from typing import Callable

# The order of policy link confidences (matching in rules.json; the batch minimum is in config.yaml).
_CONFIDENCE_RANK = {"low": 0, "medium": 1, "high": 2}


def _customer_reply(it: dict) -> dict | None:
    """The prepared reply to the customer, or None."""
    return next((m for m in it["suggested_messages"] if m["to"] == "customer"), None)


def _policy_linked(it: dict, thresholds: dict) -> bool:
    """Every claim of the item has its policy from the export or a link at the batch's minimum confidence (D-11)."""
    minimum = _CONFIDENCE_RANK[thresholds["batch_min_link_confidence"]]
    return all(m["method"] == "export" or (m["method"] == "matched" and _CONFIDENCE_RANK.get(m["confidence"], 0) >= minimum)
               for m in it["policy_matches"].values())


def _no_open_question(it: dict, _thresholds: dict) -> bool:
    """The reply has no [[LENA]] part and no step to do before sending."""
    reply = _customer_reply(it)
    return reply is not None and not reply["slots"] and not reply["before_sending"]


def _passes_every_check(it: dict, _thresholds: dict) -> bool:
    """The reply's check found nothing, and the autonomy policy would let it go out without a person."""
    reply = _customer_reply(it)
    return (reply is not None and reply["check"] is not None and not reply["check"]["flags"]
            and reply["check"]["verdict"] == "ok" and reply["check"]["auto_send_eligible"])


# Criterion id -> test on a work item (as written to kumulus_data.json) and the thresholds from config.yaml.
TESTS: dict[str, Callable[[dict, dict], bool]] = {
    "policy_linked": _policy_linked,
    "covered": lambda it, _t: it["coverage_check"]["covers_event"] is True,
    "no_glass_or_water": lambda it, _t: not it["signals"]["must_not_drive"] and not it["signals"]["water_inside"],
    "no_mirror_or_light": lambda it, _t: not it["signals"]["glass_partial"],
    "no_person_needed": lambda it, _t: not (it["signals"]["injury"] or it["signals"]["vulnerable"]
                                            or it["signals"]["callback_requested"]),
    "no_open_question": _no_open_question,
    "passes_every_check": _passes_every_check,
    "every_text_read": lambda it, _t: not (it["signals"].get("reading") or {}).get("unread"),
    "no_contradiction": lambda it, _t: not any(e["result"] == "conflict" for e in it["consistency"]),
    "merged": lambda it, _t: bool(it["duplicate_claim_ids"]),
}


def batch_summary(work_items: list[dict], rules: dict) -> dict:
    """The batch for the screen: how many replies, per reply channel, and how many items meet each criterion.

    Returns ``{"count", "by_channel", "criteria": [{"id", "kind", "label", "holds"}], "auto_send_allowed"}``;
    ``auto_send_allowed`` says whether the autonomy policy would let the AI send the batch alone (rules.json).
    """
    batch = [it for it in work_items if it["lane"] == "batch"]
    thresholds = rules["thresholds"]
    criteria = [{**c, "holds": sum(1 for it in batch if TESTS[c["id"]](it, thresholds))}
                for c in rules["lanes"]["batch_criteria"]["criteria"]]
    return {
        "count": len(batch),
        "by_channel": dict(Counter(it["reply_channel"] for it in batch).most_common()),
        "criteria": criteria,
        "auto_send_allowed": "batch" in rules["autonomy"]["auto_send_lanes"],
    }
