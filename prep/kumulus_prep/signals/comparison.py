"""Per text and parameter: did the phrase rules find it, did the AI reading state it, or both?

This is the evidence for How it works ("the reading catches what the rules miss") and for the report:
482 findings on the case data, most found by both. Only texts with a valid reading are compared.
Questions are compared for the types that have rule patterns (``status``, ``next_steps`` and ``other``
exist only in the reading).
"""

from __future__ import annotations

from .texts import PHONE_NOTE_PREFIX, TextItem, search

# (name in the comparison, reading parameter, values that count as "found", rule list in rules.json)
COMPARE = [
    ("glass_broken", "glass", {"broken"}, "glass_broken"),
    ("glass_partial", "glass", {"partial"}, "glass_partial"),
    ("water_inside", "water_inside", {"yes"}, "water_inside"),
    ("not_drivable", "drivable", {"no"}, "not_drivable"),
    ("drivable_unknown", "drivable", {"unknown"}, "drivable_unknown"),
    ("injury", "injury", {"yes"}, "injury"),
    ("police_involved", "police_involved", {"yes"}, "police_involved"),
    ("frustration", "frustration", {"yes"}, "frustration"),
    ("reported_before", "reported_before", {"yes"}, "reported_before"),
    ("needs_car", "needs_car", {"yes"}, "needs_car"),
    ("vulnerable", "vulnerable", {"yes"}, "vulnerable"),
    ("callback_requested", "callback_requested", {"yes"}, "callback"),
    ("full_cover_belief", "full_cover_belief", {"yes"}, "full_cover_belief"),
    ("leased", "leased", {"yes"}, "leased"),
    ("company_car", "company_car", {"yes"}, "company_car"),
    ("business_use", "business_use", {"yes"}, "business_use"),
    ("items_inside", "items_inside", {"yes"}, "items_inside"),
]


def _unit_items(unit: dict) -> list[TextItem]:
    """The customer's words of one text unit: a message body, or the caller's turns of a call."""
    if unit["source"] == "call":
        lines = [ln.split(": ", 1)[1] for ln in unit["raw_text"].split("\n") if ln.startswith("Caller: ")]
    else:
        lines = [PHONE_NOTE_PREFIX.sub("", unit["raw_text"])]
    return [TextItem(None, unit["source"], unit["id"], unit["channel"], t) for t in lines]


def _rule_evidence(S: dict, rule: str, its: list[TextItem], broken_hit: str | None) -> str | None:
    """The sentence where the rule list for ``rule`` matches, with the same special cases as the signals."""
    if rule == "glass_partial":
        # Broken glass wins over a broken mirror, as in the signals.
        return None if broken_hit else search(S["glass_partial"], its)[1]
    if rule == "injury":
        return search(S["injury"], its, negations=S["injury_negations"])[1]
    if rule == "police_involved":
        return search(S["police_involved"] + S["police_ref"], its)[1]
    return search(S[rule], its)[1]


def reading_comparison(units: dict, readings: dict, rules: dict) -> dict:
    """{(source, id): [{text, claim_id, param, rules, ai, rules_evidence, ai_quote}]} for every read text."""
    S = rules["signals"]
    out = {}
    for key, unit in units.items():
        r = readings.get(key)
        if not r:
            continue
        its = _unit_items(unit)
        params = r["params"]
        rows = []
        text_id = f"{key[0]}:{key[1]}"
        # Single-valued parameters.
        broken_hit = search(S["glass_broken"], its)[1]
        for name, param, values, rule in COMPARE:
            ev = _rule_evidence(S, rule, its, broken_hit)
            ai = param in params and params[param]["value"] in values
            if ev or ai:
                rows.append({"text": text_id, "claim_id": unit["claim_id"], "param": name,
                             "rules": bool(ev), "ai": ai, "rules_evidence": ev,
                             "ai_quote": params[param]["quote"] if ai else None})
        # Lists: deadlines and amounts (found by the rules if a deadline or amount pattern matches).
        P = rules["deadline_patterns"]
        for name, pats in (("deadline", [P["approval_by"], P["lawyer_deadline"]]), ("amount", rules["checks"]["amount"])):
            ev = search(pats, its)[1]
            entries = params.get(name + "s", [])
            if ev or entries:
                rows.append({"text": text_id, "claim_id": unit["claim_id"], "param": name,
                             "rules": bool(ev), "ai": bool(entries), "rules_evidence": ev,
                             "ai_quote": "; ".join(e["quote"] for e in entries) or None})
        # Questions, for the types the rules can find.
        ai_types = {q["type"]: q["quote"] for q in params.get("questions", [])}
        for spec in rules["intents"]:
            if not spec["patterns"]:
                continue
            ev = search(spec["patterns"], its)[1]
            ai = spec["id"] in ai_types
            if ev or ai:
                rows.append({"text": text_id, "claim_id": unit["claim_id"],
                             "param": f"question:{spec['id']}", "rules": bool(ev), "ai": ai,
                             "rules_evidence": ev, "ai_quote": ai_types.get(spec["id"])})
        out[key] = rows
    return out
