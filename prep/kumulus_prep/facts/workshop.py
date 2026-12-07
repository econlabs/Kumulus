"""What workshops wrote: repair approval requests ("by 12:00 on Tuesday", the estimate, the booked slot), and
the assessor's figure that Lena passed on to the workshop.

The phrases are in rules.json ("deadline_patterns"). Whether the estimate is within the tolerance and when the
approval is due are judged later (deadlines/), from these facts.
"""

from __future__ import annotations

from ..util import eur, rx, snippet


def approval_requests(messages: list[dict], P: dict) -> list[dict]:
    """Every inbound message that asks for the repair approval by a time, in time order."""
    out = []
    for m in messages:
        body = m.get("body") or ""
        a = rx(P["approval_by"]).search(body)
        if m["direction"] != "inbound" or not a:
            continue
        est = rx(P["estimate_amount"]).search(body)
        slot = rx(P["repair_slot"]).search(body)
        fallback = rx(P["next_slot"]).search(body)
        out.append({
            "message_id": m["message_id"], "claim_id": m["claim_ref"], "sent_at": m["sent_at"],
            "workshop": m.get("author"), "workshop_address": m.get("sender_address"),
            "by_time": a.group(1), "by_weekday": a.group(2), "quote": snippet(body, a),
            "estimate_eur": eur(est.group(1)) if est else None, "estimate_quote": snippet(body, est) if est else None,
            "slot": {"day": slot.group(1), "time": slot.group(2)} if slot else None,
            "fallback_slot": fallback.group(1) if fallback else None,
        })
    return out


def assessor_figure(outbound: list[dict], P: dict) -> dict | None:
    """The assessor's figure in Lena's messages; the latest message that names one wins."""
    found = None
    for m in outbound:
        body = m.get("body") or ""
        am = rx(P["assessor_amount"]).search(body)
        if am:
            found = {"message_id": m["message_id"], "sent_at": m["sent_at"], "eur": eur(am.group(1)),
                     "quote": snippet(body, am)}
    return found


def workshop_section(messages: list[dict], outbound: list[dict], rules: dict) -> dict:
    """The workshop section of the case facts (messages and outbound in time order)."""
    P = rules["deadline_patterns"]
    return {"approval_requests": approval_requests(messages, P), "assessor_figure": assessor_figure(outbound, P)}
