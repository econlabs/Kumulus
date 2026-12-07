"""What a check needs to know about the claim a text is about (Stage B: from the case facts only).

``coverage_context`` answers the cover questions (which cover the event needs, which the policy has, does it
pay, which deductible, is there mobility cover); ``draft_context`` adds the case, the customer's facts, the time,
the reply channel, whether the claim is a duplicate, and the hard deadlines due today.
"""

from __future__ import annotations

from datetime import datetime


def coverage_context(claim: dict, policy: dict | None, rules: dict) -> dict:
    """{event_type, required_cover, coverage, covers_event, deductible, deductible_kind, mobility_cover}.

    ``covers_event`` is None when it can't be decided (no policy, or an event type without a cover rule).

    Args:
        claim: the claim record (its event type decides the cover needed).
        policy: the policy record linked to it, or None.
    """
    cov = rules["coverage"]
    event = claim["event_type"]
    required = cov["event_requires"].get(event)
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


def draft_context(facts: dict, claim_id: str, signals: dict, rules: dict, now: datetime,
                  reply_channel: str | None = None, deadlines: list[dict] | None = None) -> dict:
    """Everything ``check_draft`` reads, for a text on ``claim_id`` (possibly a duplicate within the case).

    Args:
        facts: the case facts (facts/); the claim's own policy link, else the case's policy, decides the cover.
        signals: what the customer told us as of the text (the case facts' customer section).
    """
    case, records = facts["case"], facts["records"]
    policy_id = records["links"][claim_id].policy_id or case["policy_id"]
    ctx = coverage_context(records["claims"][claim_id], records["policies"].get(policy_id) if policy_id else None,
                           rules)
    ctx.update({
        "claim_id": claim_id, "policy_id": policy_id, "signals": signals, "now": now,
        "reply_channel": reply_channel,
        "is_duplicate": claim_id != case["master"],
        "master": case["master"],
        "hard_deadlines_today": [d for d in (deadlines or []) if d["hard"] and d["state"] in ("today", "overdue")],
    })
    return ctx
