"""What lawyers wrote: claim letters (Anspruchsschreiben) with their period, claimant and amount, and the other
driver the customer named, to check the claimant against.

A letter counts when the text names both a period ("within 14 days") and a claimant ("we represent Carla
Schulz"). The phrases are in rules.json ("deadline_patterns").
"""

from __future__ import annotations

from ..util import eur, rx, snippet


def lawyer_letters(messages: list[dict], P: dict) -> list[dict]:
    """Every inbound claim letter, in time order."""
    out = []
    for m in messages:
        body = m.get("body") or ""
        period = rx(P["lawyer_deadline"]).search(body)
        claimant = rx(P["lawyer_claimant"]).search(body)
        if m["direction"] != "inbound" or not (period and claimant):
            continue
        amount = rx(P["lawyer_amount"]).search(body)
        out.append({
            "message_id": m["message_id"], "claim_id": m["claim_ref"], "sent_at": m["sent_at"],
            "author": m.get("author"), "period_days": int(period.group(1)), "period_text": period.group(1),
            "claimant": claimant.group(1), "amount_stated": bool(amount),
            "amount_eur": eur(amount.group(1)) if amount else None,
            "amount_quote": snippet(body, amount) if amount else None, "quote": snippet(body, period),
        })
    return out


def lawyer_section(messages: list[dict], customer_text: str, rules: dict) -> dict:
    """The lawyer section of the case facts.

    Args:
        customer_text: every text of the customer, joined (the other driver they named is in one of them).
    """
    P = rules["deadline_patterns"]
    other = rx(P["other_driver"]).search(customer_text)
    return {"letters": lawyer_letters(messages, P), "other_driver_named": other.group(1) if other else None}
