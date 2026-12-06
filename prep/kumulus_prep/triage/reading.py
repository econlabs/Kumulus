"""What the AI reading adds to an item (SPEC P17, I15), and what contradicting sources do (P14), applied
before and after the lane decision.

Before: deadlines and amounts that only the AI reading found are added to the item, and every inbound
text of the item (customer, workshop, lawyer, assessor) without a valid reading is listed as unread.

After: a lane that would let a reply go out without a person (batch), or put the item aside (no action,
follow-up), is changed to review when a text is unread or a deadline was found only by the AI. A more
urgent lane (today, safety, overdue) stays. The reasons say what the AI found that the rules didn't.
"""

from __future__ import annotations

from datetime import datetime

from ..deadlines import ai_deadlines

# Plain-language labels for the parameters the AI reading can add ("Found by the AI reading, not by the rules: ...").
AI_FINDINGS = {
    "glass_broken": "broken glass", "glass_partial": "broken mirror or light", "water_inside": "water inside",
    "drivable_no": "car can't be driven", "drivable_unknown": "unsure whether the car can be driven",
    "injury": "a person may be hurt", "police_involved": "police involved", "reported_before": "reported before",
    "callback_requested": "asks for a call", "full_cover_belief": "believes they have full cover",
    "leased": "leased car", "company_car": "company car", "business_use": "used for business",
    "vulnerable": "vulnerable customer", "items_inside": "belongings in the car", "needs_car": "needs the car",
    "frustration": "frustrated", "deadline": "a deadline in the text",
}

# Lanes that would send a reply without a person reading the text, or set the item aside.
_UNSEEN_LANES = ("batch", "no_action", "follow_up")


def unread_reason(unread: list[str]) -> str:
    """The reason shown when texts have no valid reading, e.g. 'Not read by the AI yet (MSG-10721) ...'."""
    ids = ", ".join(u.split(":", 1)[1] for u in unread)
    return (f"Not read by the AI yet ({ids}). An unread text never goes out in the batch: "
            "Lena reads it first.")


def add_reading_findings(ds, g, deadlines: list[dict], sig: dict, now: datetime) -> list[dict]:
    """Add the AI-only deadlines and amounts to the item and list its unread texts; returns the deadlines.

    Does nothing when the run uses the rules only (``reading_mode == "rules_only"``, the comparison run).
    """
    if ds.reading_mode == "rules_only":
        return deadlines
    extra, amounts = ai_deadlines(ds, g, deadlines, now)
    deadlines += extra   # in place: the item's one list of deadlines
    sig["amounts_read"] = [{"eur": v, "quote": q, "text": src} for v, q, src in amounts]
    reading = sig.setdefault("reading", {"texts": 0, "read": 0, "unread": [], "added_by_ai": [],
                                         "disagreements": []})
    if extra:
        reading["added_by_ai"] = list(dict.fromkeys(reading["added_by_ai"] + ["deadline"]))
    # An unread text of anyone (workshop, lawyer, assessor too) keeps the item out of the batch.
    inbound = [("message", m["message_id"]) for cid in g.members for m in ds.msgs_for(cid)
               if m["direction"] == "inbound" and m["sent_at"] <= now]
    inbound += [("call", c["call_id"]) for cid in g.members for c in [ds.call_by_claim.get(cid)]
                if c and c["started_at"] <= now]
    unread = [f"{s}:{r}" for s, r in inbound if (s, r) in ds.reading_units and (s, r) not in ds.readings]
    reading["unread"] = list(dict.fromkeys(reading["unread"] + unread))
    return deadlines


def apply_reading_to_lane(lane: str, reasons: list[str], sig: dict, deadlines: list[dict],
                          hard_now: list[dict], rules: dict) -> str:
    """Move the item to review where the reading says a person must look; extend ``reasons``; return the lane."""
    # An inbound text without a valid AI reading never goes out unseen.
    unread = sig.get("reading", {}).get("unread", [])
    if unread:
        if lane in _UNSEEN_LANES:
            lane = "review"
        reasons.append(unread_reason(unread))
    # A deadline only the AI found is hard and must be checked by a person (I15).
    ai_dl = [d for d in deadlines if d["kind"] == "text_deadline"]
    if ai_dl and lane in _UNSEEN_LANES:
        lane = "review"
    reasons += [f"{d['title']} ({d['due_at'].replace('T', ' ')}): {d['detail']}" for d in ai_dl
                if d not in hard_now]
    # Name what the reading found that the phrase rules missed, so Lena knows why the item is here.
    added = sig.get("reading", {}).get("added_by_ai", [])
    if added:
        labels = {i["id"]: i["label"] for i in rules["intents"]}
        reasons.append("Found by the AI reading, not by the rules: " + "; ".join(
            f"question \"{labels.get(a.split(':', 1)[1], a)}\"" if a.startswith("question:")
            else AI_FINDINGS.get(a, a) for a in added) + ".")
    return lane


def apply_conflicts_to_lane(lane: str, reasons: list[str], consistency: list[dict]) -> str:
    """P14: sources that contradict each other add the reason "Sources contradict: ..." and keep the item out
    of the batch (a batch item goes to review; every other lane already has a person look). Returns the lane."""
    conflicts = [e for e in consistency if e["result"] == "conflict"]
    if not conflicts:
        return lane
    reasons.append("Sources contradict: " + "; ".join(dict.fromkeys(e["why"] for e in conflicts)) + ".")
    return "review" if lane == "batch" else lane
