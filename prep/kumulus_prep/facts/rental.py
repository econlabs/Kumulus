"""Rental cars: the rentals the claim notes record (provider, start date), and the date the customer says the car
will be ready ("ready around 22 July").

The phrases are in rules.json ("deadline_patterns": rental_note, ready_date). How many days the mobility cover
pays, and whether the approval is needed, are judged later (deadlines/), from these facts.
"""

from __future__ import annotations

from datetime import date, datetime

from ..util import parse_day_month, rx


def rental_section(claims: dict[str, dict], messages: list[dict], rules: dict, now: datetime) -> dict:
    """The rental section of the case facts.

    Args:
        claims: the case's claim rows by id, in the group's order.
        messages: every message of the case in time order (records, with ``from_customer``).
        now: the snapshot; a note's day and month are read in its year.
    """
    P = rules["deadline_patterns"]
    rentals = []
    for cid, claim in claims.items():
        r = rx(P["rental_note"]).search(claim.get("notes") or "")
        if r:
            rentals.append({"claim_id": cid, "provider": r.group(1),
                            "start": date(now.year, int(r.group(3)), int(r.group(2))), "quote": r.group(0)})
    # Only the customer's own "ready around ..." counts; the latest one wins.
    ready = None
    for m in messages:
        rd = rx(P["ready_date"]).search(m.get("body") or "")
        if rd and m["from_customer"]:
            ready = {"date": parse_day_month(rd.group(1), now.year), "message_id": m["message_id"],
                     "quote": rd.group(0)}
    return {"rentals": rentals, "ready_date": ready}
