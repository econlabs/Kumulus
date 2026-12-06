"""Deadline detectors. Each returns plain dicts so new detectors are easy to add for a changed situation."""

from __future__ import annotations

from datetime import date, datetime, time, timedelta

from .linking import ClaimGroup, PolicyMatch
from .loader import Dataset
from .signals import customer_emails, customer_texts, is_customer_message
from .util import (WorkCalendar, eur, fmt_eur, fold, humanize_delta, iso, next_weekday, number,
                   parse_day_month, parse_ts, rx)


def _deadline(kind: str, rule: str, due: datetime, hard: bool, title: str, detail: str, claim_id: str,
              now: datetime, **extra) -> dict:
    end_of_today = datetime.combine(now.date(), time(23, 59))
    state = "overdue" if due < now else "today" if due <= end_of_today else "upcoming"
    return {"kind": kind, "rule": rule, "due_at": iso(due), "hard": hard, "state": state,
            "countdown": humanize_delta(due, now), "title": title, "detail": detail,
            "claim_id": claim_id, **extra}


def detect_deadlines(ds: Dataset, group: ClaimGroup, matches: dict[str, PolicyMatch], signals: dict,
                     rules: dict, cal: WorkCalendar, now: datetime) -> list[dict]:
    P, T = rules["deadline_patterns"], rules["thresholds"]
    msgs = sorted((m for cid in group.members for m in ds.msgs_for(cid)), key=lambda m: m["sent_at"])
    emails = customer_emails(ds, group.members, matches)
    outbound = [m for m in msgs if m["direction"] == "outbound"]
    out = []

    # R3: workshop repair approval with a slot deadline -------------------------------
    for m in msgs:
        body = m.get("body") or ""
        a = rx(P["approval_by"]).search(body)
        if m["direction"] != "inbound" or not a:
            continue
        hh, mm = map(int, a.group(1).split(":"))
        due = datetime.combine(next_weekday(m["sent_at"], a.group(2), include_same_day=False), time(hh, mm))
        est_m = rx(P["estimate_amount"]).search(body)
        estimate = eur(est_m.group(1)) if est_m else None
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
            verdict = (f"Estimate {fmt_eur(estimate)} net vs assessor {fmt_eur(assessor)} "
                       f"({(ratio - 1) * 100:+.1f}%): {'within' if ratio <= 1 + tol else 'ABOVE'} the "
                       f"{T['approval_tolerance_pct']}% limit, so you "
                       f"{'may approve' if ratio <= 1 + tol else 'may not approve'} (R3).")
        else:
            verdict = "Compare the estimate with the assessor's figure before approving (R3)."
        detail = verdict
        if slot:
            detail += f" Booked slot: {slot.group(1)} at {slot.group(2)}."
        if fallback:
            detail += f" If the approval is late, the next free slot is {fallback.group(1)}."
        out.append(_deadline(
            "repair_approval", "R3", due, True,
            f"Send the repair approval (Reparaturfreigabe) to {m.get('author')} by {a.group(1)}",
            detail, m["claim_ref"], now, message_id=m["message_id"],
            assumption="Assumes the assessor's figure is net, like the estimate. If it is gross, the estimate "
                       "is about 17% higher and must not be approved.",
            data={"estimate_eur": estimate, "assessor_eur": assessor,
                  "ratio": round(ratio, 4) if ratio else None,
                  "within_tolerance": ratio is not None and ratio <= 1 + tol,
                  "workshop": m.get("author"), "workshop_address": m.get("sender_address"),
                  "slot": f"{slot.group(1)} at {slot.group(2)}" if slot else None,
                  "fallback_slot": fallback.group(1) if fallback else None}))

    # R2: possible bodily injury -> Personenschaden team within 24h -------------------
    if signals.get("injury"):
        reported = parse_ts(signals["injury_reported_at"])
        due = reported + timedelta(hours=T["personenschaden_handover_hours"])
        out.append(_deadline(
            "personenschaden_handover", "R2", due, True,
            "Hand the claim to the Personenschaden team",
            f"Customer wrote on {reported:%d.%m. %H:%M}: \"{signals['injury_message']}\" Do not discuss fault "
            f"with the customer (R2).", group.master, now))

    # Mobility cover: rental beyond 14 days needs team-lead approval before day 14 ends --
    for cid in group.members:
        note = ds.claims[cid].get("notes") or ""
        r = rx(P["rental_note"]).search(note)
        if not r:
            continue
        start = date(now.year, int(r.group(3)), int(r.group(2)))
        max_days = T["rental_max_days"]
        last_day = start + timedelta(days=max_days - 1 if T["rental_day_one_is_start_date"] else max_days)
        ready = None
        for m in msgs:
            rd = rx(P["ready_date"]).search(m.get("body") or "")
            if rd and is_customer_message(m, emails):
                ready = parse_day_month(rd.group(1), now.year)
        if ready is None or ready > last_day:
            extra = (f" The car will only be ready around {ready:%d %B}, {(ready - last_day).days} days later."
                     if ready else "")
            out.append(_deadline(
                "rental_limit", "MOB", datetime.combine(last_day, time(23, 59)), True,
                "Request written team-lead approval to extend the rental car",
                f"Rental with {r.group(1)} since {start:%d %B}; day {max_days} of the mobility cover is "
                f"{last_day:%d %B}.{extra} The approval must be requested before day {max_days} ends.",
                cid, now, data={"provider": r.group(1), "start": iso(start), "last_covered_day": iso(last_day),
                                "ready": iso(ready) if ready else None}))

    # Lawyer's claim letter (Anspruchsschreiben) ---------------------------------------
    customer_text = " ".join(t.text for t in customer_texts(ds, group.members, matches))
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
        mismatch = bool(other and fold(other.group(1)) != fold(claimant.group(1)))
        if mismatch:
            detail += (f" The customer named the other driver as {other.group(1)}, not {claimant.group(1)}: "
                       f"check who the claimant is (owner vs driver?) before confirming anything.")
        if amount and eur(amount.group(1)) and eur(amount.group(1)) > T["assessor_threshold_eur"]:
            detail += f" Above {fmt_eur(T['assessor_threshold_eur'])}: wait for an assessor's report (R1)."
        out.append(_deadline(
            "lawyer_response", "R1", due, True, "Answer the lawyer's claim letter (Anspruchsschreiben)",
            detail, m["claim_ref"], now, message_id=m["message_id"],
            data={"claimant": claimant.group(1), "named_other_driver": other.group(1) if other else None,
                  "claimant_mismatch": mismatch, "amount_eur": eur(amount.group(1)) if amount else None}))

    # Promised payout still pending ----------------------------------------------------
    statuses = {ds.claims[c]["status"] for c in group.members}
    for o in outbound:
        pm = rx(P["payout_promise"]).search(o.get("body") or "")
        if pm and "payout_pending" in statuses:
            n = number(pm.group(2)) or T["payout_promise_working_days_default"]
            due = cal.add_working_days(o["sent_at"], n)
            out.append(_deadline(
                "payout_promise", "Promise", due, False, "Check that the promised payout went out",
                f"On {o['sent_at']:%d.%m.} the customer was told: transfer {fmt_eur(eur(pm.group(1)))} within "
                f"{pm.group(2)} working days. Status is still payout_pending.", group.master, now))

    # R7: reply to the customer within one working day ------------------------------
    # A new claim (no reply yet) counts from when it was opened, e.g. a voice call without messages.
    since = None
    if not outbound:
        since = min(ds.claims[c]["opened_at"] for c in group.members)
        reason = f"New claim opened {since:%d.%m. %H:%M}, no reply yet."
    elif signals.get("unanswered_since") and not signals.get("no_reply_needed"):
        since = parse_ts(signals["unanswered_since"])
        reason = f"{signals['unanswered_count']} customer message(s) unanswered since {since:%d.%m. %H:%M}."
    if since:
        due = cal.add_working_days(since, T["reply_sla_working_days"])
        out.append(_deadline("reply_sla", "R7", due, False, "Reply to the customer", reason, group.master, now))

    out.sort(key=lambda d: d["due_at"])
    return out


# AI reading (P17, review point 3) ------------------------------------------------------------------------
TEXT_KINDS = {"repair_approval", "lawyer_response", "payout_promise", "rental_limit", "personenschaden_handover"}


def ai_deadlines(ds: Dataset, group: ClaimGroup, deadlines: list[dict], now: datetime) -> tuple[list[dict], list]:
    """Deadlines the AI reading found in an inbound text that no rule recognised. They become hard deadlines
    ("check it"), so a deadline in a new wording can't be missed. Returns (new deadlines, amounts read)."""
    found, amounts = [], []
    texts = [("message", m["message_id"], m) for cid in group.members for m in ds.msgs_for(cid)
             if m["direction"] == "inbound" and m["sent_at"] <= now]
    texts += [("call", c["call_id"], c) for cid in group.members
              for c in [ds.call_by_claim.get(cid)] if c and c["started_at"] <= now]
    known = [parse_ts(d["due_at"]) for d in deadlines if d["kind"] in TEXT_KINDS]
    for source, ref, row in texts:
        reading = ds.readings.get((source, ref))
        if not reading:
            continue
        for a in reading["params"].get("amounts", []):
            amounts.append((float(a["value"]), a["quote"], f"{source}:{ref}"))
        for e in reading["params"].get("deadlines", []):
            due = parse_ts(e["value"])
            if any(abs((due - k).total_seconds()) <= 3600 or (due.date() == k.date() and due.time() == time(23, 59))
                   for k in known):
                continue
            who = row.get("author") or ("caller" if source == "call" else "sender")
            sent = row.get("sent_at") or row.get("started_at")
            found.append(_deadline(
                "text_deadline", "AI", due, True, "Deadline in the text, found by the AI reading: check it",
                f"{who} wrote on {sent:%d.%m. %H:%M}: \"{e['quote']}\". No rule recognised this deadline; "
                f"confirm it and act.", row.get("claim_ref") or row.get("claim_id"), now,
                message_id=ref if source == "message" else None, source={"type": "ai_reading", "text": f"{source}:{ref}"}))
    return found, amounts
