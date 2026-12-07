"""Which texts Claude writes (SPEC 15.1), found from the work items after triage.

    question     one per question type that customers asked (the clusters of "answer once")
    today        every message of a step-1 item (customer and internal: workshop, Personenschaden team, team lead)
    overdue      the reply to a customer who has waited too long (R7); a late payout's reply (I32) stays the template,
                 because its one open point, what happened to the transfer, is Lena's to say
    not_covered  the reply to a storm customer whose policy doesn't cover the damage (Haftpflicht only)
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class Target:
    """One text Claude writes: its key, kind, and where it goes (item and recipient), if it is an item text."""
    key: str
    kind: str                 # question | today | overdue | not_covered
    item_id: str | None = None
    to: str | None = None     # customer | workshop | personenschaden_team | team_lead
    intent: str | None = None


def find_targets(items: list[dict]) -> list[Target]:
    """All targets in a stable order: questions first (by type), then item texts in the work plan's order."""
    out = []
    intents = sorted({q["id"] for it in items for q in it.get("open_questions", [])})
    out += [Target(f"question:{i}", "question", intent=i) for i in intents]
    for it in items:
        if it["lane"] == "today":
            out += [Target(f"item:{it['id']}:{m['to']}", "today", it["id"], m["to"]) for m in it["suggested_messages"]]
        elif it["lane"] == "overdue" or _older_safety_waiting(it):
            # Older glass cases in safety (do_not_drive_first) still need the overdue-style reply when the
            # customer was waiting on a noreply link; keep the same Claude target key as before.
            out += [Target(f"item:{it['id']}:customer", "overdue", it["id"], "customer")
                    for m in it["suggested_messages"] if m["to"] == "customer" and _owed_reply(m)]
        elif it["storm"] and it["coverage_check"]["covers_event"] is False:
            out += [Target(f"item:{it['id']}:customer", "not_covered", it["id"], "customer")
                    for m in it["suggested_messages"] if m["to"] == "customer"]
    return out


def _owed_reply(m: dict) -> bool:
    """True for the R7 reply (its basis names R7 first, replies.follow_up_reply); false for a late payout's reply,
    which rests on Lena's promise instead (replies.late_payout_reply, I32)."""
    return bool(m["basis"]) and m["basis"][0].startswith("R7")


def _older_safety_waiting(it: dict) -> bool:
    """True for a non-storm safety item whose other open point is a long-waiting customer (noreply orphan)."""
    if it["lane"] != "safety" or it.get("storm"):
        return False
    for reason in it.get("reasons") or []:
        if "noreply" in reason:
            return True
    return False
