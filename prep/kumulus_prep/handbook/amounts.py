"""Amounts the data states for one damage event, with where each comes from.

Sources: the workshop's estimate and the assessor's figure (repair approval), a lawyer's claim, the amount
in Lena's payout promise, and every amount the AI reading found in a text (P17). An amount the reading
found that is already known (within 50 cents) counts once. R1 and R6 compare them with €2,000.
"""

from __future__ import annotations

import re

AMOUNT_RX = re.compile(r"€\s?([\d,]+(?:\.\d{2})?)")


def known_amounts(item: dict) -> list[tuple[float, str]]:
    """[(euros, source)] for the item, in the order found."""
    found = []
    for d in item["deadlines"]:
        data = d.get("data") or {}
        for key in ("estimate_eur", "assessor_eur", "amount_eur"):
            if data.get(key):
                found.append((float(data[key]), f"{d['kind']}.{key}"))
        if d["kind"] == "payout_promise":
            m = AMOUNT_RX.search(d["detail"])
            if m:
                found.append((float(m.group(1).replace(",", "")), "payout promise (Lena's message)"))
    for a in item["signals"].get("amounts_read", []):
        if not any(abs(a["eur"] - f[0]) < 0.5 for f in found):
            found.append((float(a["eur"]), f"AI reading of {a['text']}: \"{a['quote']}\""))
    return found
