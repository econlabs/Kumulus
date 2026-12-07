"""The lane decision: which step of Lena's work plan an item belongs to, and why (in plain words).

Lanes (labels and order in rules.json, decisions in SPEC sections 3 and 4):

    today      a hard deadline is due today or overdue (repair approval, injury handover, rental day 14)
    overdue    the customer has been waiting longer than the handbook allows (R7) or than Lena promised (a
               payout that is late, I32)
    safety     the car must not be driven (broken glass or water inside, R5): first, whatever else is open (I13)
    batch      a standard hail reply that every check passes: Lena approves all of them at once
    review     needs a person: not covered, injury, a call, a question the handbook doesn't answer, a lawyer ...
    follow_up  nothing to send today, but something stalls (unpaid invoice, silent customer, no news from Dekra)
    no_action  waiting on others within their time, or the customer only said thank you

The first rule that applies wins; the AI reading can afterwards move an item out of the batch (reading.py).
Every switch and number comes from config.yaml via ``rules["thresholds"]``.
"""

from __future__ import annotations

from datetime import datetime

from .situation import Situation


def decide_lane(f: Situation, rules: dict, now: datetime) -> tuple[str, list[str]]:
    """Return (lane, reasons) for one item. Hard deadlines, then do-not-drive, then orphans and the rest."""
    reasons: list[str] = []
    if f.hard_now:
        # Step 1: name every hard deadline that is due, with its time and whether it is already late.
        reasons += [f"{d['title']} (due {d['due_at'][11:]} {'today' if d['state'] == 'today' else 'OVERDUE'})"
                    for d in f.hard_now]
        return "today", reasons
    T = rules["thresholds"]
    # Physical risk first for storm and older claims (I13): before orphan overdue and follow-up stalls.
    if f.sig["must_not_drive"] and T.get("do_not_drive_first"):
        return _do_not_drive_first(f, T, now)
    if f.orphans:
        # The customer answered long ago, but to noreply@, so the claim still waits on them: overdue.
        first = min(f.orphans, key=lambda m: m["sent_at"])
        reasons.append(f"The customer answered on {first['sent_at']:%d.%m.} by replying to the noreply "
                       f"notification. The reply was never linked, so the claim still says "
                       f"'waiting on customer' ({(now - first['sent_at']).days} days).")
        return "overdue", reasons
    if f.is_storm:
        return _storm_lane(f, T, reasons)
    return _older_claim_lane(f, T, reasons)


def _do_not_drive_first(f: Situation, T: dict, now: datetime) -> tuple[str, list[str]]:
    """Safety lane for any claim that must not be driven, with other open points kept as 'Also open:'."""
    sig = f.sig
    also_open = _also_open_while_safety(f, T, now)
    reasons = ["Broken glass" + (" and water inside" if sig["water_inside"] else "") +
               ": the car must not be driven; offer Klarsicht (R5). Comes first (do_not_drive_first)."]
    if sig["intake_conflict"]:
        reasons.append(sig["intake_conflict"])
    for line in also_open:
        reasons.append(f"Also open: {line}")
    return "safety", reasons


def _also_open_while_safety(f: Situation, T: dict, now: datetime) -> list[str]:
    """Reasons that would put the item elsewhere if the car could be driven; shown under safety."""
    also_open: list[str] = []
    sig, cov = f.sig, f.cov
    if f.orphans:
        first = min(f.orphans, key=lambda m: m["sent_at"])
        also_open.append(
            f"The customer answered on {first['sent_at']:%d.%m.} by replying to the noreply "
            f"notification. The reply was never linked, so the claim still says "
            f"'waiting on customer' ({(now - first['sent_at']).days} days).")
        return also_open
    if f.is_storm:
        if not f.has_policy:
            also_open.append("No policy could be matched.")
        if cov["covers_event"] is False:
            also_open.append(f"Only {cov['coverage']}: hail damage to the own car is not covered.")
        if sig["injury"]:
            also_open.append(f"A person may be hurt: \"{sig['injury_evidence']}\" (R2).")
        if sig["vulnerable"]:
            also_open.append(f"Vulnerable customer: \"{sig['vulnerable']}\"")
        if sig["callback_requested"]:
            also_open.append("Asked to be called back.")
        if f.lena_intents:
            also_open.append("Questions the handbook doesn't answer: " +
                             "; ".join(i["label"] for i in f.lena_intents))
        if sig["glass_partial"] and not sig["must_not_drive"] and T.get("partial_glass_out_of_batch"):
            also_open.append(
                f"Mirror or light broken (\"{sig['glass_partial_evidence']}\"). The handbook doesn't "
                f"say whether that counts as broken glass (R5).")
        return also_open
    # Older claim: surface the stall or overdue reply that safety preempted.
    if f.lawyer:
        for d in f.lawyer:
            also_open.append(f"{d['title']}: due {d['due_at'][:10]}. {d['detail']}")
        return also_open
    if sig["injury"]:
        also_open.append(f"A person may be hurt: \"{sig['injury_evidence']}\" (R2).")
        return also_open
    if f.sla and f.sla["state"] == "overdue":
        also_open.append(f"{f.sla['detail']} Reply due {f.sla['due_at'].replace('T', ' ')}.")
        return also_open
    if f.payout:
        for d in f.payout:
            also_open.append(d["detail"])
        return also_open
    if f.invoice_days is not None and f.invoice_days >= T["stale_days_invoice_unpaid"]:
        also_open.append(
            f"Invoice received on {sig['docs']['invoice'][:10]} ({f.invoice_days} days ago), but the "
            f"claim is still {', '.join(sorted(set(f.statuses.values())))}.")
        return also_open
    if f.unread_days is not None and f.unread_days >= T["unread_app_message_days"]:
        also_open.append(
            f"Lena's app message from {f.last_out['at'][:10]} was never opened "
            f"({f.unread_days} days). Resend it by e-mail.")
        return also_open
    if f.silent_days is not None and f.silent_days >= T["remind_customer_after_days"]:
        also_open.append(
            f"The customer hasn't answered Lena's message of {f.last_out['at'][:10]} for "
            f"{f.silent_days} days.")
        return also_open
    if f.stale_days >= T["stale_days_waiting_on_third_party"] and (
            any(s in ("waiting_on_assessor", "waiting_on_shop") for s in f.statuses.values())
            or f.dekra_pending):
        who = ("Dekra" if "waiting_on_assessor" in f.statuses.values() or f.dekra_pending
               else "the workshop or Klarsicht")
        also_open.append(f"No news from {who} for {f.stale_days} days.")
        return also_open
    return also_open


def _storm_lane(f: Situation, T: dict, reasons: list[str]) -> tuple[str, list[str]]:
    """A hailstorm claim: safety, review or batch. Every point that needs a person becomes a reason."""
    sig, cov = f.sig, f.cov
    # Lena has replied and the customer hasn't written since (read back from her workspace, P18): nothing new.
    if f.last_out and not sig["unanswered_count"]:
        reasons.append(f"Lena replied on {f.last_out['at'].replace('T', ' ')}; nothing new from the customer since.")
        return "no_action", reasons
    # Collect everything that keeps a reply out of the batch.
    if not f.has_policy:
        reasons.append("No policy could be matched.")
    if cov["covers_event"] is False:
        reasons.append(f"Only {cov['coverage']}: hail damage to the own car is not covered.")
    if sig["injury"]:
        reasons.append(f"A person may be hurt: \"{sig['injury_evidence']}\" (R2).")
    if sig["vulnerable"]:
        reasons.append(f"Vulnerable customer: \"{sig['vulnerable']}\"")
    if sig["callback_requested"]:
        reasons.append("Asked to be called back.")
    if f.lena_intents:
        reasons.append("Questions the handbook doesn't answer: " +
                       "; ".join(i["label"] for i in f.lena_intents))
    if sig["glass_partial"] and not sig["must_not_drive"] and T.get("partial_glass_out_of_batch"):
        # Review point 4 (6 Dec, I16): in doubt, a person decides; never in the batch.
        reasons.append(f"Mirror or light broken (\"{sig['glass_partial_evidence']}\"). The handbook doesn't "
                       f"say whether that counts as broken glass (R5), so this reply isn't sent in the "
                       f"batch: Lena decides whether to tell the customer not to drive "
                       f"(config.yaml: partial_glass_out_of_batch, mirror_glass_counts_as_broken_glass).")

    # do_not_drive_first is handled in decide_lane before this function. Reached only when the switch is off.
    if reasons:
        return "review", reasons
    if sig["must_not_drive"]:
        # Only reached with do_not_drive_first switched off: a do-not-drive reply with nothing else open.
        reasons.append("Broken glass" + (" and water inside" if sig["water_inside"] else "") +
                       ": the car must not be driven; offer Klarsicht (R5).")
        if sig["intake_conflict"]:
            reasons.append(sig["intake_conflict"])
        return "safety", reasons
    reasons.append("Standard hail claim: policy checked, no glass, no open questions.")
    if sig["glass_partial"]:
        # Only reached when partial_glass_out_of_batch is switched off: say so, so nobody wonders.
        reasons.append(f"Mirror or light broken (\"{sig['glass_partial_evidence']}\"); sent in the batch "
                       f"because config.yaml says partial_glass_out_of_batch: false.")
    return "batch", reasons


def _older_claim_lane(f: Situation, T: dict, reasons: list[str]) -> tuple[str, list[str]]:
    """A claim from before the storm: review, overdue, follow-up or nothing to do, in this order of checks."""
    sig, statuses, last_out = f.sig, f.statuses, f.last_out
    if f.lawyer:
        reasons += [f"{d['title']}: due {d['due_at'][:10]}. {d['detail']}" for d in f.lawyer]
        return "review", reasons
    if sig["injury"]:
        reasons.append(f"A person may be hurt: \"{sig['injury_evidence']}\" (R2).")
        return "review", reasons
    if "reopened" in statuses.values() and sig["thanks_only"]:
        reasons.append("Reopened only because the customer said thank you after the claim was closed.")
        return "no_action", reasons
    if f.sla and f.sla["state"] == "overdue":
        reasons.append(f"{f.sla['detail']} Reply due {f.sla['due_at'].replace('T', ' ')}.")
        return "overdue", reasons
    if f.payout:
        reasons += [d["detail"] for d in f.payout]
        # I32: a payout Lena promised that is late keeps the customer waiting too long (config.yaml switch).
        return ("overdue" if T.get("late_payout_waits_too_long") else "follow_up"), reasons
    # I17: older claims that stall. Each threshold is in config.yaml.
    if f.invoice_days is not None and f.invoice_days >= T["stale_days_invoice_unpaid"]:
        reasons.append(f"Invoice received on {sig['docs']['invoice'][:10]} ({f.invoice_days} days ago), but the "
                       f"claim is still {', '.join(sorted(set(statuses.values())))}. Pay it and close "
                       f"the claim (config.yaml: stale_days_invoice_unpaid).")
        return "follow_up", reasons
    if f.unread_days is not None and f.unread_days >= T["unread_app_message_days"]:
        reasons.append(f"Lena's app message from {last_out['at'][:10]} was never opened "
                       f"({f.unread_days} days). Resend it by e-mail.")
        return "follow_up", reasons
    if f.silent_days is not None and f.silent_days >= T["remind_customer_after_days"]:
        reasons.append(f"The customer hasn't answered Lena's message of {last_out['at'][:10]} for "
                       f"{f.silent_days} days. Send a reminder (config.yaml: remind_customer_after_days).")
        return "follow_up", reasons
    if f.stale_days >= T["stale_days_waiting_on_third_party"] and (
            any(s in ("waiting_on_assessor", "waiting_on_shop") for s in statuses.values()) or f.dekra_pending):
        who = ("Dekra" if "waiting_on_assessor" in statuses.values() or f.dekra_pending
               else "the workshop or Klarsicht")
        reasons.append(f"No news from {who} for {f.stale_days} days." +
                       (" The status says in_review, but Lena's last message says Dekra will get in touch."
                        if f.dekra_pending else ""))
        return "follow_up", reasons
    reasons.append(f"Waiting ({', '.join(sorted(set(statuses.values())))}); nothing new.")
    return "no_action", reasons
