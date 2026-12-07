"""Every euro amount the data states for a damage event, in one list (R1 and R6 compare them with €2,000).

Sources, each with its kind, the message that states it and the words: the workshop's estimate, the assessor's
figure Lena passed on, a lawyer's claim, the amount Lena promised to transfer, and every amount the AI reading
found in a text. The amounts the phrase rules found come first, in the order they were stated; then the amounts
only the AI reading found (one already listed, within 50 cents, counts once).

Before 7 Dec the amounts were collected from the deadlines, so an amount disappeared from R1 and R6 once its
deadline was met (Lena answered the lawyer) and never counted when no deadline came of it (a payout promise on a
claim no longer payout_pending). Now an amount the data states always counts.
"""

from __future__ import annotations

# Where an amount comes from, as the handbook ledger names its source.
SOURCES = {
    "workshop_estimate": "repair_approval.estimate_eur",
    "assessor_figure": "repair_approval.assessor_eur",
    "lawyer_claim": "lawyer_response.amount_eur",
    "payout_promise": "payout promise (Lena's message)",
}


def _stated(eur, kind: str, statement: dict, quote: str) -> dict:
    """One amount a phrase rule found, with the message and the words that state it."""
    return {"eur": float(eur), "kind": kind, "source": SOURCES[kind], "quote": quote,
            "text": f"message:{statement['message_id']}", "sent_at": statement["sent_at"]}


def amount_list(workshop: dict, lawyer: dict, lena: dict, reading: dict | None) -> list[dict]:
    """[{eur, kind, source, quote, text, sent_at}]: the phrase rules' amounts by time, then the AI's.

    ``text`` is the text that states the amount ("message:MSG-11019", "call:CALL-0042").
    """
    found = [_stated(r["estimate_eur"], "workshop_estimate", r, r["estimate_quote"])
             for r in workshop["approval_requests"] if r["estimate_eur"]]
    figure = workshop["assessor_figure"]
    if figure and figure["eur"]:
        found.append(_stated(figure["eur"], "assessor_figure", figure, figure["quote"]))
    found += [_stated(letter["amount_eur"], "lawyer_claim", letter, letter["amount_quote"])
              for letter in lawyer["letters"] if letter["amount_eur"]]
    found += [_stated(p["eur"], "payout_promise", p, p["quote"]) for p in lena["payout_promises"] if p["eur"]]
    # Stable: two amounts of the same message keep the order above (estimate before assessor).
    found.sort(key=lambda a: a["sent_at"])
    for a in (reading or {}).get("amounts", []):
        if not any(abs(a["eur"] - f["eur"]) < 0.5 for f in found):
            found.append({"eur": float(a["eur"]), "kind": "ai_reading",
                          "source": f"AI reading of {a['text']}: \"{a['quote']}\"", "quote": a["quote"],
                          "text": a["text"], "sent_at": a["sent_at"]})
    return found
