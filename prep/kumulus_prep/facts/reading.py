"""What the AI reading found in the case's texts that the phrase rules may not: deadlines and amounts, and which
inbound texts have no valid reading yet (SPEC P17, I15).

Only texts sent by the snapshot count, from anyone (customer, workshop, lawyer, assessor) and every voice call.
In the rules-only comparison run the reading is left out entirely (None).
"""

from __future__ import annotations

from datetime import datetime

from ..linking import ClaimGroup
from ..loader import Dataset
from ..util import parse_ts


def reading_section(ds: Dataset, g: ClaimGroup, now: datetime) -> dict | None:
    """The reading section of the case facts, or None in the rules-only run."""
    if ds.reading_mode == "rules_only":
        return None
    texts = [("message", m["message_id"], m) for cid in g.members for m in ds.msgs_for(cid)
             if m["direction"] == "inbound" and m["sent_at"] <= now]
    texts += [("call", c["call_id"], c) for cid in g.members for c in [ds.call_by_claim.get(cid)]
              if c and c["started_at"] <= now]
    deadlines, amounts = [], []
    for kind, ref, row in texts:
        reading = ds.readings.get((kind, ref))
        if not reading:
            continue
        sent = row.get("sent_at") or row.get("started_at")
        for a in reading["params"].get("amounts", []):
            amounts.append({"eur": float(a["value"]), "quote": a["quote"], "text": f"{kind}:{ref}", "sent_at": sent})
        for e in reading["params"].get("deadlines", []):
            deadlines.append({
                "due": parse_ts(e["value"]), "quote": e["quote"], "text_kind": kind, "ref": ref,
                "who": row.get("author") or ("caller" if kind == "call" else "sender"),
                "sent_at": sent,
                "claim_id": row.get("claim_ref") or row.get("claim_id"),
            })
    # An inbound text without a valid reading (the reading file doesn't have it, or its hash changed).
    unread = [f"{kind}:{ref}" for kind, ref, _ in texts if (kind, ref) in ds.reading_units and (kind, ref) not in ds.readings]
    return {"deadlines": deadlines, "amounts": amounts, "unread": unread}


def add_unread_to_customer(customer: dict, reading: dict | None) -> None:
    """Note in the customer section's reading summary which texts are still unread (they keep the item out of
    the batch). The amounts and deadlines the reading found stay in the reading section.

    The customer section is the one the app shows as ``signals``; its ``reading`` part may already exist
    (combine.py sets it when the reading added a signal).
    """
    if reading is None:
        return
    summary = customer.setdefault("reading", {"texts": 0, "read": 0, "unread": [], "added_by_ai": [],
                                              "disagreements": []})
    summary["unread"] = list(dict.fromkeys(summary["unread"] + reading["unread"]))
