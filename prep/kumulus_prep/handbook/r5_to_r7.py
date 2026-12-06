"""Ledger entries for R5 to R7 of the handbook.

    R5  broken glass or water inside: the car must not be driven; offer Klarsicht Autoglas
    R6  have the damage assessed by Dekra if it may exceed €2,000 or the cost is unclear
    R7  reply to the customer within one working day
"""

from __future__ import annotations

import re

from ..util import fmt_eur
from .ledger import Ledger, short_time

# Lena's messages that show Dekra is already commissioned, or that the claim was paid and closed.
DEKRA_RX = re.compile(r"Dekra will contact you|I have asked Dekra|asked Dekra to assess", re.I)
PAID_RX = re.compile(r"Everything has been paid|has been paid and I have closed|closed your claim", re.I)


def r5_do_not_drive(L: Ledger, sig: dict) -> None:
    """R5: does the do-not-drive rule apply (and until when)?"""
    if sig["must_not_drive"]:
        what = "Water inside" if sig["water_inside"] and not sig["glass_broken"] else "Glass broken"
        L.add("R5", True, "action", f"{what}: tell the customer not to drive and offer Klarsicht Autoglas, which "
              "repairs at the customer's address.", evidence=sig["glass_evidence"] or sig["water_evidence"],
              source="customer text or intake")
    elif sig["glass_repaired"]:
        L.add("R5", True, "ok", "The glass has been repaired (invoice received), so R5 no longer applies.",
              source="attachments (Rechnung)")
    elif sig["glass_partial"]:
        L.add("R5", False, "not_applicable", "Only mirror or light glass is broken; R5 is not applied to that "
              "(config.yaml: mirror_glass_counts_as_broken_glass = false).", evidence=sig["glass_partial_evidence"])
    else:
        L.add("R5", False, "not_applicable", "No broken glass and no water inside reported.")


def r6_assessment(L: Ledger, item: dict, sig: dict, cov: dict, amounts: list, T: dict) -> None:
    """R6: is an assessment needed, already commissioned, or done? Decided per item, not per event type."""
    limit = fmt_eur(T["assessor_threshold_eur"])
    statuses = set(item["statuses"].values())
    outbound = [e for e in item["timeline"] if e["kind"] == "message" and e["direction"] == "outbound"]
    dekra_msg = next((e for e in outbound if DEKRA_RX.search(e["body"] or "")), None)
    paid_msg = next((e for e in outbound if PAID_RX.search(e["body"] or "")), None)
    if cov["event_type"] == "Theft":
        L.add("R6", False, "not_applicable", "The car was stolen: there is nothing to assess.")
    elif sig["docs"]["assessor_report"]:
        L.add("R6", True, "ok", f"Assessor's report received ({short_time(sig['docs']['assessor_report'])}).",
              source="attachments (Gutachten)")
    elif "waiting_on_assessor" in statuses:
        L.add("R6", True, "ok", "Dekra is already commissioned (status waiting_on_assessor).", source="claims.status")
    elif dekra_msg:
        L.add("R6", True, "ok", f"Dekra is already commissioned (Lena's message of {short_time(dekra_msg['at'])}).",
              evidence=DEKRA_RX.search(dekra_msg["body"]).group(0), source=f"messages.{dekra_msg['id']}")
    elif paid_msg:
        L.add("R6", True, "ok", f"Paid and closed (Lena's message of {short_time(paid_msg['at'])}).",
              evidence=PAID_RX.search(paid_msg["body"]).group(0), source=f"messages.{paid_msg['id']}")
    elif cov["event_type"] == "Glass":
        L.add("R6", True, "ok", "Glass damage goes to the glass partner Klarsicht Autoglas (R5), which bills Kumulus "
              "directly; no assessment needed.", source="event type Glass")
    elif amounts:
        # The largest known amount decides.
        amount, src = max(amounts)
        if amount > T["assessor_threshold_eur"]:
            L.add("R6", True, "action", f"Known amount {fmt_eur(amount)} is above {limit}: have the damage assessed "
                  "(Dekra) before anything is confirmed or paid.", source=src)
        else:
            L.add("R6", True, "ok", f"Known amount {fmt_eur(amount)} is below {limit}: no assessment needed.",
                  source=src)
    elif sig["docs"]["invoice"]:
        L.add("R6", True, "ok", "Repair invoice received: the cost is known.", source="attachments (Rechnung)")
    else:
        L.add("R6", True, "action", f"No amount is known, so the cost is unclear: send the car to Dekra for "
              f"assessment.{' Hail damage can only be judged by an assessor.' if item['storm'] else ''}",
              source="no amount in the data")


def r7_reply(L: Ledger, sig: dict, dl: dict) -> None:
    """R7: is a reply owed, and by when?"""
    if "reply_sla" in dl:
        d = dl["reply_sla"]
        late = d["state"] == "overdue"
        L.add("R7", True, "action", f"{d['detail']} Reply due {short_time(d['due_at'])}{' (overdue)' if late else ''}.",
              source="claims.opened_at" if "opened" in d["detail"] else "messages (first unanswered)")
        return
    if sig["thanks_only"]:
        why = "The customer only said thank you: no reply owed."
    elif sig["no_reply_needed"]:
        why = "The customer's last message is information without a question: no reply owed."
    elif sig["unanswered_since"] is None:
        why = "Kumulus sent the last message; the claim waits on the customer or a third party."
    else:
        why = "No reply owed."
    L.add("R7", False, "not_applicable", why)
