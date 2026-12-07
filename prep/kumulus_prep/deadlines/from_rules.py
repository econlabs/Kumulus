"""Deadlines a handbook rule computes from a time in the case facts (Stage B: no text is read here).

    injury handover (R2)   24 hours after the customer reported a possible injury
    rental day 14 (MOB)    end of the last covered rental day, if the car won't be ready before
    reply (R7)             one working day after the claim was opened (no reply yet) or after the first
                           unanswered customer message
"""

from __future__ import annotations

from datetime import datetime, time, timedelta

from ..util import WorkCalendar, iso, parse_ts
from .record import make_deadline, record_ref, source


def injury_handover(signals: dict, master: str, T: dict, now: datetime) -> list[dict]:
    """R2: a possible injury goes to the Personenschaden team within 24 hours of the report."""
    if not signals.get("injury"):
        return []
    reported = parse_ts(signals["injury_reported_at"])
    due = reported + timedelta(hours=T["personenschaden_handover_hours"])
    # Mixed: a text says someone may be hurt; the handbook sets 24 hours from the report.
    origin = record_ref(signals["injury_source"]) if signals.get("injury_source") else "messages"
    return [make_deadline(
        "personenschaden_handover", "R2", due, True,
        "Hand the claim to the Personenschaden team",
        f"Customer wrote on {reported:%d.%m. %H:%M}: \"{signals['injury_message']}\" Do not discuss fault "
        f"with the customer (R2).", master, now,
        src=source("mixed", origin, signals.get("injury_evidence")),
        why=f"R2: possible injury reported {reported:%d.%m. %H:%M}, + {T['personenschaden_handover_hours']} hours.")]


def rental_limits(rental: dict, T: dict, now: datetime) -> list[dict]:
    """MOB: a rental beyond the covered days needs written team-lead approval before the last day ends.

    Args:
        rental: the rental section of the case facts (rentals from the claim notes, the customer's ready date).
    """
    out = []
    ready_fact = rental["ready_date"]
    ready = ready_fact["date"] if ready_fact else None
    for r in rental["rentals"]:
        start = r["start"]
        max_days = T["rental_max_days"]
        # config.yaml decides whether the pick-up day is day 1 (assumption 2).
        last_day = start + timedelta(days=max_days - 1 if T["rental_day_one_is_start_date"] else max_days)
        if ready is None or ready > last_day:
            extra = (f" The car will only be ready around {ready:%d %B}, {(ready - last_day).days} days later."
                     if ready else "")
            out.append(make_deadline(
                "rental_limit", "MOB", datetime.combine(last_day, time(23, 59)), True,
                "Request written team-lead approval to extend the rental car",
                f"Rental with {r['provider']} since {start:%d %B}; day {max_days} of the mobility cover is "
                f"{last_day:%d %B}.{extra} The approval must be requested before day {max_days} ends.",
                r["claim_id"], now,
                # Mixed: the claim note gives the start; the handbook gives 14 days and "before day 14 ends".
                src=source("mixed", "claims.notes", r["quote"]),
                why=f"Mobility cover: rental since {start:%d.%m.}, day {max_days} is {last_day:%d.%m.}, "
                    f"approval needed before it ends (23:59).",
                data={"provider": r["provider"], "start": iso(start), "last_covered_day": iso(last_day),
                      "ready": iso(ready) if ready else None}))
    return out


def reply_deadline(outbound: list[dict], opened_at: datetime, signals: dict, master: str, T: dict,
                   cal: WorkCalendar, now: datetime) -> list[dict]:
    """R7: reply within one working day of a new claim (no reply yet) or of the first unanswered message.

    Args:
        outbound: Lena's messages on the case (any time); none means no reply yet.
        opened_at: when the case's first claim was opened.
    """
    since = None
    n = T["reply_sla_working_days"]
    if not outbound:
        # A new claim with no reply yet counts from when it was opened, e.g. a voice call without messages.
        since = opened_at
        reason = f"New claim opened {since:%d.%m. %H:%M}, no reply yet."
        src = source("computed", "claims.opened_at")
        why = f"R7: claim opened {since:%d.%m. %H:%M}, no reply yet, + {n} working day{'s' if n != 1 else ''}."
    elif signals.get("unanswered_since") and not signals.get("no_reply_needed"):
        since = parse_ts(signals["unanswered_since"])
        reason = f"{signals['unanswered_count']} customer message(s) unanswered since {since:%d.%m. %H:%M}."
        src = source("computed", f"messages.{signals['unanswered_first_id']}")
        why = (f"R7: the customer's message of {since:%d.%m. %H:%M} is unanswered, "
               f"+ {n} working day{'s' if n != 1 else ''}.")
    if not since:
        return []
    due = cal.add_working_days(since, n)
    return [make_deadline("reply_sla", "R7", due, False, "Reply to the customer", reason, master, now,
                          src=src, why=why)]
