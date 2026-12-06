"""Deadlines someone wrote in a message: a workshop's approval slot, a lawyer's period, Lena's payout promise.

The phrase patterns are in rules.json ("deadline_patterns"); the numbers (10 % tolerance, 14 days for a
lawyer if the letter names none, 5 working days for a payout) are in config.yaml.
"""

from __future__ import annotations

from datetime import datetime, time, timedelta

from ..util import WorkCalendar, eur, fmt_eur, fold, next_weekday, number, rx, snippet
from .record import make_deadline, source


def repair_approval(msgs: list[dict], outbound: list[dict], P: dict, T: dict, now: datetime) -> list[dict]:
    """R3: a workshop asks for the repair approval by a time; compare its estimate with the assessor's figure."""
    out = []
    for m in msgs:
        body = m.get("body") or ""
        a = rx(P["approval_by"]).search(body)
        if m["direction"] != "inbound" or not a:
            continue
        # "by 12:00 on Tuesday": the next such weekday after the message, at that time.
        hh, mm = map(int, a.group(1).split(":"))
        due = datetime.combine(next_weekday(m["sent_at"], a.group(2), include_same_day=False), time(hh, mm))
        est_m = rx(P["estimate_amount"]).search(body)
        estimate = eur(est_m.group(1)) if est_m else None
        # The assessor's figure is in Lena's own message to the workshop (the latest one wins).
        assessor = None
        for o in outbound:
            am = rx(P["assessor_amount"]).search(o.get("body") or "")
            if am:
                assessor = eur(am.group(1))
        ratio = estimate / assessor if estimate and assessor else None
        tol = T["approval_tolerance_pct"] / 100
        slot = rx(P["repair_slot"]).search(body)
        fallback = rx(P["next_slot"]).search(body)
        if ratio is not None:
            # P9: both figures are net (confirmed by the case owner), so they compare directly.
            verdict = (f"Estimate {fmt_eur(estimate)} vs assessor {fmt_eur(assessor)}, both net (confirmed): "
                       f"{(ratio - 1) * 100:+.1f}%, {'within' if ratio <= 1 + tol else 'ABOVE'} the "
                       f"{T['approval_tolerance_pct']}% limit, so you "
                       f"{'may approve' if ratio <= 1 + tol else 'may not approve'} (R3).")
        else:
            verdict = "Compare the estimate with the assessor's figure before approving (R3)."
        detail = verdict
        if slot:
            detail += f" Booked slot: {slot.group(1)} at {slot.group(2)}."
        if fallback:
            detail += f" If the approval is late, the next free slot is {fallback.group(1)}."
        out.append(make_deadline(
            "repair_approval", "R3", due, True,
            f"Send the repair approval (Reparaturfreigabe) to {m.get('author')} by {a.group(1)}",
            detail, m["claim_ref"], now, message_id=m["message_id"],
            src=source("text", f"messages.{m['message_id']}", snippet(body, a)),
            why=f"R3: {m.get('author')} keeps the repair slot until {a.group(1)} on {a.group(2)} "
                f"(message of {m['sent_at']:%d.%m. %H:%M}).",
            data={"estimate_eur": estimate, "assessor_eur": assessor,
                  "ratio": round(ratio, 4) if ratio else None,
                  "within_tolerance": ratio is not None and ratio <= 1 + tol,
                  "workshop": m.get("author"), "workshop_address": m.get("sender_address"),
                  "slot": f"{slot.group(1)} at {slot.group(2)}" if slot else None,
                  "fallback_slot": fallback.group(1) if fallback else None}))
    return out


def lawyer_letters(msgs: list[dict], customer_text: str, P: dict, T: dict, now: datetime) -> list[dict]:
    """A lawyer's claim letter (Anspruchsschreiben) with a period; check the claimant against the customer's words."""
    out = []
    for m in msgs:
        body = m.get("body") or ""
        dl = rx(P["lawyer_deadline"]).search(body)
        claimant = rx(P["lawyer_claimant"]).search(body)
        if m["direction"] != "inbound" or not (dl and claimant):
            continue
        due = m["sent_at"] + timedelta(days=int(dl.group(1)))
        amount = rx(P["lawyer_amount"]).search(body)
        other = rx(P["other_driver"]).search(customer_text)
        detail = (f"{m.get('author')} claims {fmt_eur(eur(amount.group(1))) if amount else 'an amount'} for "
                  f"{claimant.group(1)} and asks to confirm liability within {dl.group(1)} days.")
        # The customer named another driver than the lawyer's claimant: owner vs driver? Check before anything.
        mismatch = bool(other and fold(other.group(1)) != fold(claimant.group(1)))
        if mismatch:
            detail += (f" The customer named the other driver as {other.group(1)}, not {claimant.group(1)}: "
                       f"check who the claimant is (owner vs driver?) before confirming anything.")
        if amount and eur(amount.group(1)) and eur(amount.group(1)) > T["assessor_threshold_eur"]:
            detail += f" Above {fmt_eur(T['assessor_threshold_eur'])}: wait for an assessor's report (R1)."
        out.append(make_deadline(
            "lawyer_response", "R1", due, True, "Answer the lawyer's claim letter (Anspruchsschreiben)",
            detail, m["claim_ref"], now, message_id=m["message_id"],
            src=source("text", f"messages.{m['message_id']}", snippet(body, dl)),
            why=f"The lawyer's letter of {m['sent_at']:%d.%m.} asks for an answer within {dl.group(1)} days.",
            data={"claimant": claimant.group(1), "named_other_driver": other.group(1) if other else None,
                  "claimant_mismatch": mismatch, "amount_eur": eur(amount.group(1)) if amount else None}))
    return out


def payout_promises(outbound: list[dict], statuses: set[str], master: str, P: dict, T: dict, cal: WorkCalendar,
                    now: datetime) -> list[dict]:
    """Lena promised a transfer within n working days and the claim is still payout_pending (soft deadline)."""
    out = []
    for o in outbound:
        pm = rx(P["payout_promise"]).search(o.get("body") or "")
        if pm and "payout_pending" in statuses:
            n = number(pm.group(2)) or T["payout_promise_working_days_default"]
            due = cal.add_working_days(o["sent_at"], n)
            out.append(make_deadline(
                "payout_promise", "Promise", due, False, "Check that the promised payout went out",
                f"On {o['sent_at']:%d.%m.} the customer was told: transfer {fmt_eur(eur(pm.group(1)))} within "
                f"{pm.group(2)} working days. Status is still payout_pending.", master, now,
                src=source("text", f"messages.{o['message_id']}", snippet(o.get("body") or "", pm)),
                why=f"Lena promised on {o['sent_at']:%d.%m. %H:%M} to transfer within {n} working days."))
    return out
