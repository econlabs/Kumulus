"""Deadlines from what someone wrote, as the case facts record it: a workshop's approval slot (R3), a lawyer's
period, Lena's payout promise.

Stage B: the words were read in Stage A (facts/workshop.py, lawyer.py, lena.py); here the handbook's numbers turn
them into deadlines (10 % tolerance, a lawyer's period, 5 working days for a payout, all from config.yaml).
"""

from __future__ import annotations

from datetime import datetime, time, timedelta

from ..util import WorkCalendar, fmt_eur, fold, next_weekday
from .record import make_deadline, source


def repair_approval(workshop: dict, T: dict, now: datetime) -> list[dict]:
    """R3: a workshop asks for the repair approval by a time; compare its estimate with the assessor's figure."""
    out = []
    figure = workshop["assessor_figure"]
    assessor = figure["eur"] if figure else None
    tol = T["approval_tolerance_pct"] / 100
    for r in workshop["approval_requests"]:
        # "by 12:00 on Tuesday": the next such weekday after the message, at that time.
        hh, mm = map(int, r["by_time"].split(":"))
        due = datetime.combine(next_weekday(r["sent_at"], r["by_weekday"], include_same_day=False), time(hh, mm))
        estimate = r["estimate_eur"]
        ratio = estimate / assessor if estimate and assessor else None
        if ratio is not None:
            # P9: both figures are net (confirmed by the case owner), so they compare directly.
            within = ratio <= 1 + tol
            detail = (f"Estimate {fmt_eur(estimate)} vs assessor {fmt_eur(assessor)}, both net (confirmed): "
                      f"{(ratio - 1) * 100:+.1f}%, {'within' if within else 'ABOVE'} the "
                      f"{T['approval_tolerance_pct']}% limit, so you {'may approve' if within else 'may not approve'} (R3).")
        else:
            detail = "Compare the estimate with the assessor's figure before approving (R3)."
        if r["slot"]:
            detail += f" Booked slot: {r['slot']['day']} at {r['slot']['time']}."
        if r["fallback_slot"]:
            detail += f" If the approval is late, the next free slot is {r['fallback_slot']}."
        out.append(make_deadline(
            "repair_approval", "R3", due, True,
            f"Send the repair approval (Reparaturfreigabe) to {r['workshop']} by {r['by_time']}",
            detail, r["claim_id"], now, message_id=r["message_id"],
            src=source("text", f"messages.{r['message_id']}", r["quote"]),
            why=f"R3: {r['workshop']} keeps the repair slot until {r['by_time']} on {r['by_weekday']} "
                f"(message of {r['sent_at']:%d.%m. %H:%M}).",
            data={"estimate_eur": estimate, "assessor_eur": assessor,
                  "ratio": round(ratio, 4) if ratio else None,
                  "within_tolerance": ratio is not None and ratio <= 1 + tol,
                  "workshop": r["workshop"], "workshop_address": r["workshop_address"],
                  "slot": f"{r['slot']['day']} at {r['slot']['time']}" if r["slot"] else None,
                  "fallback_slot": r["fallback_slot"]}))
    return out


def lawyer_letters(lawyer: dict, T: dict, now: datetime) -> list[dict]:
    """A lawyer's claim letter (Anspruchsschreiben) with a period; check the claimant against the customer's words."""
    out = []
    other = lawyer["other_driver_named"]
    limit = T["assessor_threshold_eur"]
    for letter in lawyer["letters"]:
        claimant, amount = letter["claimant"], letter["amount_eur"]
        due = letter["sent_at"] + timedelta(days=letter["period_days"])
        detail = (f"{letter['author']} claims {fmt_eur(amount) if letter['amount_stated'] else 'an amount'} for "
                  f"{claimant} and asks to confirm liability within {letter['period_text']} days.")
        # The customer named another driver than the lawyer's claimant: owner vs driver? Check before anything.
        mismatch = bool(other and fold(other) != fold(claimant))
        if mismatch:
            detail += (f" The customer named the other driver as {other}, not {claimant}: "
                       f"check who the claimant is (owner vs driver?) before confirming anything.")
        if amount and amount > limit:
            detail += f" Above {fmt_eur(limit)}: wait for an assessor's report (R1)."
        out.append(make_deadline(
            "lawyer_response", "R1", due, True, "Answer the lawyer's claim letter (Anspruchsschreiben)",
            detail, letter["claim_id"], now, message_id=letter["message_id"],
            src=source("text", f"messages.{letter['message_id']}", letter["quote"]),
            why=f"The lawyer's letter of {letter['sent_at']:%d.%m.} asks for an answer within {letter['period_text']} days.",
            data={"claimant": claimant, "named_other_driver": other,
                  "claimant_mismatch": mismatch, "amount_eur": amount}))
    return out


def payout_promises(lena: dict, statuses: dict, master: str, T: dict, cal: WorkCalendar,
                    now: datetime) -> list[dict]:
    """Lena promised a transfer within n working days and the claim is still payout_pending (soft deadline)."""
    if "payout_pending" not in statuses.values():
        return []
    out = []
    for p in lena["payout_promises"]:
        n = p["working_days"] or T["payout_promise_working_days_default"]
        due = cal.add_working_days(p["sent_at"], n)
        out.append(make_deadline(
            "payout_promise", "Promise", due, False, "Check that the promised payout went out",
            f"On {p['sent_at']:%d.%m.} the customer was told: transfer {fmt_eur(p['eur'])} within "
            f"{p['working_days_text']} working days. Status is still payout_pending.", master, now,
            src=source("text", f"messages.{p['message_id']}", p["quote"]),
            why=f"Lena promised on {p['sent_at']:%d.%m. %H:%M} to transfer within {n} working days."))
    return out
