"""Deadlines only the AI reading found (SPEC I15, review point 3 of 6 Dec).

Every inbound text with a valid reading may list deadlines ('YYYY-MM-DDTHH:MM' with a quote) and amounts.
A deadline that no rule recognised (not within an hour of a deadline the text detectors found, nor the
same day at 23:59) becomes a hard deadline "check it", so a deadline in a new wording can't be missed.
The amounts are returned too; the handbook ledger counts them for R1 and R6.
"""

from __future__ import annotations

from datetime import datetime, time

from ..linking import ClaimGroup
from ..loader import Dataset
from ..util import parse_ts
from .record import make_deadline, source

# Deadlines that come from a text, so an AI deadline close to one of them is the same deadline.
TEXT_KINDS = {"repair_approval", "lawyer_response", "payout_promise", "rental_limit", "personenschaden_handover"}


def ai_deadlines(ds: Dataset, group: ClaimGroup, deadlines: list[dict], now: datetime) -> tuple[list[dict], list]:
    """Return (new hard deadlines, amounts read as (euros, quote, 'source:id'))."""
    found, amounts = [], []
    texts = [("message", m["message_id"], m) for cid in group.members for m in ds.msgs_for(cid)
             if m["direction"] == "inbound" and m["sent_at"] <= now]
    texts += [("call", c["call_id"], c) for cid in group.members
              for c in [ds.call_by_claim.get(cid)] if c and c["started_at"] <= now]
    known = [parse_ts(d["due_at"]) for d in deadlines if d["kind"] in TEXT_KINDS]
    for kind, ref, row in texts:
        reading = ds.readings.get((kind, ref))
        if not reading:
            continue
        for a in reading["params"].get("amounts", []):
            amounts.append((float(a["value"]), a["quote"], f"{kind}:{ref}"))
        for e in reading["params"].get("deadlines", []):
            due = parse_ts(e["value"])
            # Within an hour of a known text deadline, or "end of that day": the rules already have it.
            if any(abs((due - k).total_seconds()) <= 3600 or (due.date() == k.date() and due.time() == time(23, 59))
                   for k in known):
                continue
            who = row.get("author") or ("caller" if kind == "call" else "sender")
            sent = row.get("sent_at") or row.get("started_at")
            found.append(make_deadline(
                "text_deadline", "AI", due, True, "Deadline in the text, found by the AI reading: check it",
                f"{who} wrote on {sent:%d.%m. %H:%M}: \"{e['quote']}\". No rule recognised this deadline; "
                f"confirm it and act.", row.get("claim_ref") or row.get("claim_id"), now,
                message_id=ref if kind == "message" else None,
                src=source("text", f"{'messages' if kind == 'message' else 'voice_calls'}.{ref}", e["quote"],
                           found_by="ai_reading"),
                why=f"AI reading of {who}'s text of {sent:%d.%m. %H:%M}: a deadline no rule recognised."))
    return found, amounts
