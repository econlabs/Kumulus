"""Plausibility checks about who and what: the person and the car behind a claim (checks 1, 2, 5, 10).

They compare fields of the case facts (records, links, the brands and plates the customer named); no text is
read here.
"""

from __future__ import annotations

from ..linking.joins import call_checks
from ..util import norm_email, norm_name, norm_phone, norm_plate, osa_distance
from .entry import entry

# Claim field, policy field, normaliser, and how a difference is judged (info: has an innocent explanation).
_CLAIM_VS_POLICY = [
    ("name", "reported_name", "holder_name", norm_name),
    ("phone", "reported_phone", "holder_phone", norm_phone),
    ("email", "reported_email", "holder_email", norm_email),
    ("plate", "reported_plate", "plate", norm_plate),
]


def claim_vs_policy(facts: dict) -> list[dict]:
    """1: what was reported on each claim against its policy. A plate one character off was misheard (info);
    a reported name, phone or e-mail that isn't the holder's may be a family member (info); a plate further
    off is a conflict."""
    records = facts["records"]
    out = []
    for cid in facts["case"]["members"]:
        pid = records["links"][cid].policy_id
        if not pid:
            continue
        c, p = records["claims"][cid], records["policies"][pid]
        for field, cf, pf, norm in _CLAIM_VS_POLICY:
            if not c.get(cf):
                continue
            a, b = c[cf], p.get(pf)
            if norm(a) == norm(b):
                out.append(entry(1, field, a, b, "ok", f"{field} on {cid} matches the policy"))
            elif field == "plate" and osa_distance(norm(a), norm(b) or "") <= 1:
                out.append(entry(1, field, a, b, "info", f"plate on {cid} differs from the policy by one "
                                                         f"character: misheard, corrected from the policy"))
            elif field == "plate":
                out.append(entry(1, field, a, b, "conflict", f"plate on {cid} ({a}) is not the policy's ({b})"))
            else:
                out.append(entry(1, field, a, b, "info", f"{field} on {cid} is not the holder's"))
    return out


def voice_vs_claim(facts: dict, rules: dict) -> list[dict]:
    """2: what the voice agent captured against the claim, field by field (P13)."""
    records = facts["records"]
    out = []
    for cid in facts["case"]["members"]:
        call = records["calls"].get(cid)
        if not call:
            continue
        for field, result in call_checks(call, records["claims"][cid], records["links"], rules).items():
            if result == "not captured":
                continue
            res = {"equal": "ok", "district named differently": "info"}.get(result, "conflict")
            out.append(entry(2, field, f"call {call['call_id']}", cid, res, f"{field}: {result}"))
    return out


def duplicate_pairs(facts: dict) -> list[dict]:
    """5: a merged duplicate has the same policy, event date and event type as the kept claim."""
    case, claims = facts["case"], facts["records"]["claims"]
    master = case["master"]
    out = []
    kept = claims[master]
    for dup in case["duplicates"]:
        c = claims[dup]
        same = c["event_date"] == kept["event_date"] and c["event_type"] == kept["event_type"]
        out.append(entry(5, "event", dup, master, "ok" if same else "conflict",
                         f"{dup} and {master}: same policy, event date and type" if same else
                         f"{dup} and {master} were merged but name different events"))
    return out


def texts_vs_policy(facts: dict) -> list[dict]:
    """10: a car brand or plate the customer mentions must be the policy's car (a plate one character off
    counts as the same). The brands and plates were read from the customer's texts in Stage A (mentions)."""
    pol = facts["policy"]
    if not pol:
        return []
    out = []
    own_brand = pol["vehicle"].split()[0].lower()
    own_plate = norm_plate(pol["plate"])
    for t in facts["mentions"]:
        for brand in t["brands"]:
            ok = brand.lower() == own_brand
            out.append(entry(10, "brand", brand, pol["vehicle"], "ok" if ok else "conflict",
                             f"{t['ref']} mentions a {brand}" + ("" if ok else f"; the policy's car is a {pol['vehicle']}")))
        for plate in t["plates"]:
            ok = osa_distance(plate, own_plate) <= 1
            out.append(entry(10, "plate", plate, pol["plate"], "ok" if ok else "conflict",
                             f"{t['ref']} mentions plate {plate}" + ("" if ok else f"; the policy's is {pol['plate']}")))
    return out
