"""Deadlines only the AI reading found (SPEC I15, review point 3 of 6 Dec).

Stage A lists every deadline the reading found in a text (facts/reading.py). Here, a deadline that no rule
recognised (not within an hour of a deadline the other detectors found, nor the same day at 23:59) becomes a hard
deadline "check it", so a deadline in a new wording can't be missed.
"""

from __future__ import annotations

from datetime import datetime, time

from ..util import parse_ts
from .record import make_deadline, source

# Deadlines that come from a text, so an AI deadline close to one of them is the same deadline.
TEXT_KINDS = {"repair_approval", "lawyer_response", "payout_promise", "rental_limit", "personenschaden_handover"}


def ai_deadlines(found: list[dict], deadlines: list[dict], now: datetime) -> list[dict]:
    """The hard deadlines the reading found and no rule did.

    Args:
        found: the reading section's deadlines (facts/reading.py), in the order of the texts.
        deadlines: the deadlines the rules found for the case.
    """
    known = [parse_ts(d["due_at"]) for d in deadlines if d["kind"] in TEXT_KINDS]
    out = []
    for e in found:
        due = e["due"]
        # Within an hour of a known text deadline, or "end of that day": the rules already have it.
        if any(abs((due - k).total_seconds()) <= 3600 or (due.date() == k.date() and due.time() == time(23, 59))
               for k in known):
            continue
        is_message = e["text_kind"] == "message"
        out.append(make_deadline(
            "text_deadline", "AI", due, True, "Deadline in the text, found by the AI reading: check it",
            f"{e['who']} wrote on {e['sent_at']:%d.%m. %H:%M}: \"{e['quote']}\". No rule recognised this deadline; "
            f"confirm it and act.", e["claim_id"], now,
            message_id=e["ref"] if is_message else None,
            src=source("text", f"{'messages' if is_message else 'voice_calls'}.{e['ref']}", e["quote"],
                       found_by="ai_reading"),
            why=f"AI reading of {e['who']}'s text of {e['sent_at']:%d.%m. %H:%M}: a deadline no rule recognised."))
    return out
