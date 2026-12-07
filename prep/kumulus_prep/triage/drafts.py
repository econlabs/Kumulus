"""Check every pending AI draft of a work item against the handbook (the drafts the AI wants to send).

Each draft is checked with the context the AI had (the claim, the policy, what the customer said, the
deadlines). The result per draft: its flags (rule, severity, evidence) and the verdict (ok, needs a fix,
or must not be sent) with the category of reply it is.
"""

from __future__ import annotations

from datetime import datetime

from ..checks import check_draft, classify, draft_context, verdict
from ..util import iso


def check_pending_drafts(facts: dict, sig: dict, rules: dict, now: datetime, deadlines: list[dict],
                         pending: list[dict]) -> dict[str, dict]:
    """Return {draft_id: {draft_id, claim_id, reply_channel, created_at, text, flags, verdict, ...}}.

    Args:
        facts: the case facts; the context of each draft comes from them (Stage B).
        pending: the case's pending drafts (records).
    """
    results = {}
    for d in pending:
        ctx = draft_context(facts, d["claim_id"], sig, rules, now, d["reply_channel"], deadlines)
        flags = check_draft(d["draft_text"], ctx, rules)
        v = verdict(flags, classify(d["draft_text"], rules), rules)
        results[d["draft_id"]] = {"draft_id": d["draft_id"], "claim_id": d["claim_id"],
                                  "reply_channel": d["reply_channel"], "created_at": iso(d["created_at"]),
                                  "text": d["draft_text"], "flags": flags, **v}
    return results
