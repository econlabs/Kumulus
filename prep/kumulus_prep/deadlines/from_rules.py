"""Deadlines a handbook rule computes from a time in the data.

    injury handover (R2)   24 hours after the customer reported a possible injury
    rental day 14 (MOB)    end of the last covered rental day, if the car won't be ready before
    reply (R7)             one working day after the claim was opened (no reply yet) or after the first
                           unanswered customer message
"""

from __future__ import annotations

from datetime import date, datetime, time, timedelta

from ..util import WorkCalendar, iso, parse_day_month, parse_ts, rx
from .record import make_deadline


def injury_handover(signals: dict, master: str, T: dict, now: datetime) -> list[dict]:
    """R2: a possible injury goes to the Personenschaden team within 24 hours of the report."""
    if not signals.get("injury"):
        return []
    reported = parse_ts(signals["injury_reported_at"])
    due = reported + timedelta(hours=T["personenschaden_handover_hours"])
    return [make_deadline(
        "personenschaden_handover", "R2", due, True,
        "Hand the claim to the Personenschaden team",
        f"Customer wrote on {reported:%d.%m. %H:%M}: \"{signals['injury_message']}\" Do not discuss fault "
        f"with the customer (R2).", master, now)]


def rental_limits(ds, members: list[str], msgs: list[dict], is_customer, P: dict, T: dict,
                  now: datetime) -> list[dict]:
    """MOB: a rental beyond the covered days needs written team-lead approval before the last day ends.

    Args:
        is_customer: a function telling whether a message is the customer's (only the customer's
            "ready around 22 July" counts).
    """
    out = []
    for cid in members:
        note = ds.claims[cid].get("notes") or ""
        r = rx(P["rental_note"]).search(note)
        if not r:
            continue
        start = date(now.year, int(r.group(3)), int(r.group(2)))
        max_days = T["rental_max_days"]
        # config.yaml decides whether the pick-up day is day 1 (assumption 2).
        last_day = start + timedelta(days=max_days - 1 if T["rental_day_one_is_start_date"] else max_days)
        ready = None
        for m in msgs:
            rd = rx(P["ready_date"]).search(m.get("body") or "")
            if rd and is_customer(m):
                ready = parse_day_month(rd.group(1), now.year)
        if ready is None or ready > last_day:
            extra = (f" The car will only be ready around {ready:%d %B}, {(ready - last_day).days} days later."
                     if ready else "")
            out.append(make_deadline(
                "rental_limit", "MOB", datetime.combine(last_day, time(23, 59)), True,
                "Request written team-lead approval to extend the rental car",
                f"Rental with {r.group(1)} since {start:%d %B}; day {max_days} of the mobility cover is "
                f"{last_day:%d %B}.{extra} The approval must be requested before day {max_days} ends.",
                cid, now, data={"provider": r.group(1), "start": iso(start), "last_covered_day": iso(last_day),
                                "ready": iso(ready) if ready else None}))
    return out


def reply_deadline(ds, members: list[str], outbound: list[dict], signals: dict, master: str, T: dict,
                   cal: WorkCalendar, now: datetime) -> list[dict]:
    """R7: reply within one working day of a new claim (no reply yet) or of the first unanswered message."""
    since = None
    if not outbound:
        # A new claim with no reply yet counts from when it was opened, e.g. a voice call without messages.
        since = min(ds.claims[c]["opened_at"] for c in members)
        reason = f"New claim opened {since:%d.%m. %H:%M}, no reply yet."
    elif signals.get("unanswered_since") and not signals.get("no_reply_needed"):
        since = parse_ts(signals["unanswered_since"])
        reason = f"{signals['unanswered_count']} customer message(s) unanswered since {since:%d.%m. %H:%M}."
    if not since:
        return []
    due = cal.add_working_days(since, T["reply_sla_working_days"])
    return [make_deadline("reply_sla", "R7", due, False, "Reply to the customer", reason, master, now)]
