"""What Lena's own messages state, read once: Dekra commissioned, paid and closed, payout promises, and whether
her last message says Dekra will get in touch.

The phrases are in rules.json ("signals": dekra_pending, paid_and_closed; "deadline_patterns": payout_promise).
Each statement keeps the message it is in and the words that state it, so a judge can cite them.
"""

from __future__ import annotations

from ..util import eur, matches_any, number, rx, snippet


def _first_statement(outbound: list[dict], patterns: list[str]) -> dict | None:
    """The first of Lena's messages (in time order) that states one of ``patterns``, with the words found.

    The patterns are tried as one alternation, so the words quoted are the earliest in the text.
    """
    alternation = rx("|".join(f"(?:{p})" for p in patterns))
    for m in outbound:
        found = alternation.search(m.get("body") or "")
        if found:
            return {"message_id": m["message_id"], "sent_at": m["sent_at"], "quote": found.group(0)}
    return None


def payout_promises(outbound: list[dict], P: dict) -> list[dict]:
    """Every transfer Lena promised ("€192 within five working days"), with the amount and the period."""
    out = []
    for m in outbound:
        body = m.get("body") or ""
        pm = rx(P["payout_promise"]).search(body)
        if pm:
            out.append({"message_id": m["message_id"], "sent_at": m["sent_at"], "eur": eur(pm.group(1)),
                        "working_days_text": pm.group(2), "working_days": number(pm.group(2)),
                        "quote": snippet(body, pm)})
    return out


def lena_section(outbound: list[dict], last_outbound: dict | None, rules: dict) -> dict:
    """The lena section of the case facts.

    Args:
        outbound: Lena's messages in time order (facts.access.outbound_messages).
        last_outbound: the customer section's ``last_outbound`` (her last message as of the snapshot), or None.
    """
    S = rules["signals"]
    return {
        "dekra_commissioned": _first_statement(outbound, S["dekra_pending"]),
        "paid_and_closed": _first_statement(outbound, S["paid_and_closed"]),
        "payout_promises": payout_promises(outbound, rules["deadline_patterns"]),
        # Her last message says Dekra will get in touch (an "in_review" claim is then waiting on Dekra).
        "last_message_says_dekra": matches_any(S["dekra_pending"], (last_outbound or {}).get("body")),
    }
