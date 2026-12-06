"""What a check needs to know about the claim a text is about.

``coverage_context`` answers the cover questions (which cover the event needs, which the policy has, does it
pay, which deductible, is there mobility cover); ``draft_context`` adds the claim, the signals, the time, the
reply channel, whether the claim is a duplicate, and the hard deadlines due today.
"""

from __future__ import annotations

from datetime import datetime

from ..linking import ClaimGroup, PolicyMatch
from ..loader import Dataset


def coverage_context(ds: Dataset, claim_id: str, policy_id: str | None, rules: dict) -> dict:
    """{event_type, required_cover, coverage, covers_event, deductible, deductible_kind, mobility_cover}.

    ``covers_event`` is None when it can't be decided (no policy, or an event type without a cover rule).
    """
    cov = rules["coverage"]
    event = ds.claims[claim_id]["event_type"]
    required = cov["event_requires"].get(event)
    policy = ds.policies.get(policy_id) if policy_id else None
    coverage = policy["coverage"] if policy else None
    covers = None
    if coverage and required:
        # Covers are ordered (Haftpflicht < Teilkasko < Vollkasko); a higher cover includes the lower ones.
        covers = cov["levels"][coverage] >= cov["levels"][required]
    field = cov["deductible_field"].get(required) if required else None
    deductible = policy.get(field) if policy and field else None
    return {"event_type": event, "required_cover": required, "coverage": coverage, "covers_event": covers,
            "deductible": deductible, "deductible_kind": required if field else None,
            "mobility_cover": policy.get("mobility_cover") if policy else None}


def draft_context(ds: Dataset, claim_id: str, group: ClaimGroup | None, matches: dict[str, PolicyMatch],
                  signals: dict, rules: dict, now: datetime, reply_channel: str | None = None,
                  deadlines: list[dict] | None = None) -> dict:
    """Everything ``check_draft`` reads, for a text on ``claim_id`` (possibly a duplicate within ``group``)."""
    policy_id = matches[claim_id].policy_id or (group.policy_id if group else None)
    ctx = coverage_context(ds, claim_id, policy_id, rules)
    ctx.update({
        "claim_id": claim_id, "policy_id": policy_id, "signals": signals, "now": now,
        "reply_channel": reply_channel,
        "is_duplicate": bool(group and claim_id != group.master),
        "master": group.master if group else claim_id,
        "hard_deadlines_today": [d for d in (deadlines or []) if d["hard"] and d["state"] in ("today", "overdue")],
    })
    return ctx
