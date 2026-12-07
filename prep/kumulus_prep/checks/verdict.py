"""The category of a text and its verdict.

Category (first that fits): coverage_or_amount, then the categories in rules.json ``checks.categories``
(closure, approval, document_request, status_update, acknowledgement), else other. The autonomy policy in
rules.json lists the categories the AI may send alone. The app classifies with the same list (P6).

Verdict: ``block`` if any flag blocks, ``review`` if any warns, else ``ok``. ``auto_send_eligible`` is true
only for an ``ok`` text of an allowed category in an allowed lane.
"""

from __future__ import annotations

import re

from ..util import first_match

SEVERITY_ORDER = {"block": 0, "warn": 1, "info": 2}

# A resend quotes Lena's own earlier message. R1 flags on that wording are not new promises: she already
# sent them. The app's live checks use the same set (web/src/domain/checks.ts).
RESEND_R1_FLAG_IDS = frozenset({
    "COVER_STATEMENT", "COVER_WRONG", "COVER_WITHOUT_POLICY",
    "DEDUCTIBLE_IGNORED", "NO_COST_WITHOUT_POLICY",
    "AMOUNT", "NOT_COVERED_STATEMENT",
})


def strip_resend_r1_flags(flags: list[dict]) -> list[dict]:
    """Drop R1 cover/amount flags when the text is a resend of Lena's own message."""
    kept: list[dict] = []
    for flag in flags:
        if flag["id"] not in RESEND_R1_FLAG_IDS:
            kept.append(flag)
    return kept


def classify(text: str, rules: dict) -> str:
    """The category of a text; anything about cover or amounts comes first, whatever else it says."""
    C = rules["checks"]
    if first_match(C["cover_statement"] + C["no_cost_promise"] + C["amount"] + C["negative_cover"], text):
        return "coverage_or_amount"
    for c in C["categories"]:
        if re.search(c["pattern"], text or "", re.IGNORECASE):
            return c["category"]
    return "other"


def verdict(flags: list[dict], category: str, rules: dict, lane: str | None = None) -> dict:
    """{verdict, category, auto_send_eligible} for a checked text (``lane`` None = not part of a work plan)."""
    severities = {f["severity"] for f in flags}
    v = "block" if "block" in severities else "review" if "warn" in severities else "ok"
    auto = rules["autonomy"]
    eligible = (v == "ok" and category in auto["allowed_categories"]
                and (lane is None or lane in auto["auto_send_lanes"]))
    return {"verdict": v, "category": category, "auto_send_eligible": eligible}
