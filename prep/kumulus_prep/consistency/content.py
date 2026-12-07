"""Plausibility checks about what was said: forms against words, letters against the customer, beliefs
against the policy, figures against figures (checks 3, 8, 9, 11, 12)."""

from __future__ import annotations

from .entry import entry


def intake_vs_words(case: dict, sig: dict) -> list[dict]:
    """3: the intake form against the customer's own words (glass, drivable). The customer's words win.

    Args:
        case: the case section of the case facts (its ``intake_forms`` are the ticked forms, as fields).
    """
    out = []
    forms = list(case["intake_forms"].values())
    if not forms:
        return out
    if any(f["glass_broken"] == "no" for f in forms):
        if sig.get("intake_conflict"):
            out.append(entry(3, "glass", "form: Glass broken: no", sig["glass_evidence"], "conflict",
                             "the form says no broken glass, the customer writes otherwise"))
        else:
            out.append(entry(3, "glass", "form: Glass broken: no", "texts", "ok", "no text contradicts the form"))
    if any(f["drivable"] == "yes" for f in forms):
        res = "conflict" if sig.get("drivable") == "no" else "ok"
        out.append(entry(3, "drivable", "form: Drivable: yes", f"texts: {sig.get('drivable') or 'not said'}", res,
                         "the form says drivable, the customer says the car can't be driven" if res == "conflict"
                         else "no text contradicts the form"))
    return out


def lawyer_vs_customer(deadlines: list[dict]) -> list[dict]:
    """8: the claimant in a lawyer's letter against the other driver the customer named."""
    out = []
    for d in deadlines:
        if d["kind"] != "lawyer_response":
            continue
        data = d.get("data") or {}
        res = "conflict" if data.get("claimant_mismatch") else "ok"
        out.append(entry(8, "claimant", data.get("claimant"), data.get("named_other_driver"), res,
                         "the lawyer's claimant is not the driver the customer named (owner vs driver?)"
                         if res == "conflict" else "the claimant is the driver the customer named"))
    return out


def belief_vs_cover(sig: dict, cov: dict) -> list[dict]:
    """9: a customer who believes they are fully covered, against what the policy pays."""
    if not sig.get("full_cover_belief"):
        return []
    res = "conflict" if cov.get("covers_event") is False else "ok"
    return [entry(9, "cover", "customer: fully covered", cov.get("coverage"), res,
                  f"the customer believes they are fully covered; the policy is {cov.get('coverage')} and doesn't pay "
                  f"for this damage" if res == "conflict" else "the policy pays for this damage")]


def estimate_vs_assessor(deadlines: list[dict], T: dict) -> list[dict]:
    """11: the workshop's estimate against the assessor's figure (both net), R3's tolerance."""
    out = []
    for d in deadlines:
        if d["kind"] != "repair_approval":
            continue
        data = d.get("data") or {}
        res = "ok" if data.get("within_tolerance") else "conflict"
        out.append(entry(11, "amount", data.get("estimate_eur"), data.get("assessor_eur"), res,
                         f"estimate within {T['approval_tolerance_pct']} % of the assessor's figure (both net)"
                         if res == "ok" else f"estimate more than {T['approval_tolerance_pct']} % above the assessor"))
    return out


def rental_vs_ready(deadlines: list[dict]) -> list[dict]:
    """12: the last covered rental day against the date the car will be ready."""
    out = []
    for d in deadlines:
        if d["kind"] != "rental_limit":
            continue
        data = d.get("data") or {}
        last, ready = data.get("last_covered_day"), data.get("ready")
        if ready:
            out.append(entry(12, "date", last, ready, "conflict",
                             f"the car is ready around {ready}, after the last covered rental day {last}"))
        else:
            out.append(entry(12, "date", last, None, "info", "nobody has said when the car will be ready"))
    return out
