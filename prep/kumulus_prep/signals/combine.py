"""Combine the rule signals with the AI reading (SPEC P17): OR to raise attention, AND to lower it.

Raising attention needs one source: if the reading says "broken glass" and the rules missed it, the item
gets "broken glass" (and the finding is listed in ``reading.added_by_ai``). Lowering attention needs both:
a message counts as "no reply needed" or "thank you only" only if the rules and the reading agree.
Texts without a valid reading are listed as unread; the triage keeps such items out of the batch.
"""

from __future__ import annotations

from ..loader import Dataset
from ..util import iso
from .texts import TextItem

# Yes/no parameters the reading can switch on, and parameters whose value is the quote itself.
_FLAG_PARAMS = ("police_involved", "reported_before", "callback_requested", "full_cover_belief", "leased",
                "company_car", "business_use")
_QUOTE_PARAMS = ("vulnerable", "items_inside")


def _norm(text: str | None) -> str:
    """Lower case with single spaces, for comparing two quotes of the same need."""
    return " ".join((text or "").lower().split())


def apply_readings(sig: dict, ds: Dataset, items: list[TextItem], open_items: list[TextItem], unanswered: list,
                   rules: dict, docs: dict, intake_no_glass: bool, rule_hits: dict) -> None:
    """Update ``sig`` in place with what the valid readings of the group's texts state, and add ``sig["reading"]``.

    Args:
        items: all customer texts; open_items: those still unanswered (for open questions).
        unanswered: the unanswered customer messages (for "no reply needed").
        docs: the documents found (an invoice ends "must not drive").
        intake_no_glass: the intake form said "Glass broken: no" (a reading of broken glass contradicts it).
        rule_hits: the rules' frustration and callback hits, so the reading doesn't count the same text twice.
    """
    # Each text (message or call) once, with the time it first appears.
    first_at: dict = {}
    for i in items + open_items:
        if i.source in ("message", "call"):
            first_at.setdefault((i.source, i.ref), i.at)
    keys = list(first_at)
    readings = {k: ds.readings[k] for k in keys if k in ds.readings}
    unread = [k for k in keys if k not in readings]
    added: list[str] = []

    def hits(param: str, values: set) -> list[tuple]:
        """(text key, quote) for every reading that states ``param`` with one of ``values``, earliest text first."""
        return [(k, r["params"][param]["quote"]) for k, r in sorted(readings.items(), key=lambda kv: first_at[kv[0]])
                if param in r["params"] and r["params"][param]["value"] in values]

    # Damage and safety.
    g = hits("glass", {"broken"})
    if g and not sig["glass_broken"]:
        sig.update(glass_broken=True, glass_evidence=g[0][1], glass_partial=False, glass_partial_evidence=None)
        added.append("glass_broken")
        if intake_no_glass:
            sig["intake_conflict"] = f"Intake form says 'Glass broken: no', but the customer wrote: \"{g[0][1]}\""
    p = hits("glass", {"partial"})
    if p and not sig["glass_broken"] and not sig["glass_partial"]:
        sig.update(glass_partial=True, glass_partial_evidence=p[0][1])
        added.append("glass_partial")
    w = hits("water_inside", {"yes"})
    if w and not sig["water_inside"]:
        sig.update(water_inside=True, water_evidence=w[0][1])
        added.append("water_inside")
    # Drivable: the most cautious statement of rules and reading wins (no < unknown < yes < nobody said).
    rank = {"no": 0, "unknown": 1, "yes": 2, None: 3}
    for value in ("no", "unknown", "yes"):
        if hits("drivable", {value}):
            if rank[value] < rank[sig["drivable"]]:
                sig["drivable"] = value
                if value != "yes":
                    added.append(f"drivable_{value}")
            break
    inj = hits("injury", {"yes"})
    if inj and not sig["injury"]:
        k, quote = inj[0]
        sig.update(injury=True, injury_evidence=quote,
                   injury_message=" ".join(ds.reading_units[k]["raw_text"].split()),
                   injury_reported_at=iso(first_at[k]), injury_source=f"{k[0]}:{k[1]}")
        added.append("injury")

    # People and circumstances.
    for param in _FLAG_PARAMS:
        if hits(param, {"yes"}) and not sig[param]:
            sig[param] = True
            added.append(param)
    for param in _QUOTE_PARAMS:
        h = hits(param, {"yes"})
        if h and not sig[param]:
            sig[param] = h[0][1]
            added.append(param)
    for _, quote in hits("needs_car", {"yes"}):
        # The same need quoted by the rules already (one quote contains the other) is not added twice.
        if not any(_norm(quote) in _norm(s) or _norm(s) in _norm(quote) for s in sig["needs_car"]):
            sig["needs_car"].append(quote)
            added.append("needs_car")
    rule_units = {(i.source, i.ref) for i, _ in rule_hits["frustration"]}
    for k, quote in hits("frustration", {"yes"}):
        if k not in rule_units:
            sig["frustration"] += 1
            sig["frustration_evidence"] = (sig["frustration_evidence"] + [quote])[:3]
            added.append("frustration")

    # Open questions: only from texts that are still unanswered, one per type.
    labels = {i["id"]: i["label"] for i in rules["intents"]}
    have = {i["id"] for i in sig["intents"]}
    open_keys = sorted({(i.source, i.ref) for i in open_items if i.source in ("message", "call")},
                       key=lambda k: first_at[k])
    for k in open_keys:
        for q in readings.get(k, {}).get("params", {}).get("questions", []):
            if q["type"] not in have:
                sig["intents"].append({"id": q["type"], "label": labels[q["type"]], "evidence": q["quote"],
                                       "at": iso(first_at[k]), "source": "ai"})
                have.add(q["type"])
                added.append(f"question:{q['type']}")

    # Lowering attention needs both: a message counts as "no reply needed" only if the reading says so too.
    for m in unanswered:
        r = readings.get(("message", m["message_id"]))
        if not (r and r["params"].get("reply_needed", {}).get("value") == "no"):
            sig["no_reply_needed"] = False
            sig["thanks_only"] = False

    # R5 again, now with what the reading added.
    T = rules["thresholds"]
    sig["must_not_drive"] = bool(sig["glass_broken"] or sig["water_inside"] or (
        sig["glass_partial"] and T.get("mirror_glass_counts_as_broken_glass"))) and not docs["invoice"]
    sig["glass_repaired"] = bool(sig["glass_broken"]) and bool(docs["invoice"])
    sig["reading"] = {
        "texts": len(keys), "read": len(readings),
        "unread": [f"{src}:{rid}" for src, rid in unread],
        "added_by_ai": list(dict.fromkeys(added)),
        "disagreements": [d for k in keys for d in ds.reading_comparison.get(k, []) if d["rules"] != d["ai"]],
    }
