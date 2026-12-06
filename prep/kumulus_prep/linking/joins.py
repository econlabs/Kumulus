"""Every join of the run, made transparent (SPEC P12, P13): how each record is connected, with what score
and confidence, and whether anything is still open.

    policy links   claim -> policy: method (export / matched / unresolved), score with the points per
                   identifier, confidence, runner-up; export links are scored too, as a cross-check
    message links  message without a claim -> claim: both methods and whether they agree
    merges         duplicate claim -> kept claim (R4): channels, times, shared policy and event date
    call links     voice call -> claim (direct, via claim_id), cross-checked field by field (P13)

Every join gets a status: ``confirmed``, ``needs confirmation`` (a medium policy link, or two methods that
disagree) or ``open`` (nothing found). ``summary`` counts them; "open" must stay 0, and anything open goes
to Lena as a work item.
"""

from __future__ import annotations

from ..loader import Dataset
from ..util import district_of, iso, norm_name, norm_phone, norm_plate
from .models import ClaimGroup, PolicyMatch


def _points_text(points: list[dict]) -> str:
    """'plate +4; phone +4; name +2' (a fuzzy plate is marked with its note)."""
    return "; ".join(f"{p['identifier']} +{p['points']}" + (f" ({p['note']})" if p.get("note") else "")
                     for p in points)


def _policy_status(m: PolicyMatch) -> str:
    """confirmed (export, or matched with high confidence), needs confirmation (medium), open (unresolved)."""
    if m.method == "unresolved":
        return "open"
    return "needs confirmation" if m.method == "matched" and m.confidence != "high" else "confirmed"


def policy_links(ds: Dataset, matches: dict[str, PolicyMatch]) -> list[dict]:
    """One row per claim: its policy link with score, points, confidence, runner-up and status."""
    return [{"kind": "policy_link", "from": cid, "to": m.policy_id, "channel": ds.claims[cid]["channel"],
             "method": m.method, "score": m.score, "confidence": m.confidence, "points": m.points,
             "points_text": _points_text(m.points),
             "runner_up": {"policy_id": m.runner_up[0], "score": m.runner_up[1]} if m.runner_up else None,
             "notes": m.notes, "status": _policy_status(m)} for cid, m in matches.items()]


def message_links(orphan_links: list[dict]) -> list[dict]:
    """One row per message without a claim in the export: the methods tried and whether they agree."""
    rows = []
    for o in orphan_links:
        status = "open" if not o["claim_id"] else "needs confirmation" if o["methods_agree"] is False else "confirmed"
        rows.append({"kind": "message_link", "from": o["message_id"], "to": o["claim_id"], "method": o["method"],
                     "methods": o["methods"], "methods_agree": o["methods_agree"], "sender": o["sender"],
                     "sent_at": iso(o["sent_at"]), "notes": o["notes"], "status": status})
    return rows


def merges(ds: Dataset, groups: list[ClaimGroup]) -> list[dict]:
    """One row per merged duplicate: both claims, channels and times, the shared policy and event date."""
    rows = []
    for g in groups:
        kept = ds.claims[g.master]
        for dup in g.duplicates:
            c = ds.claims[dup]
            rows.append({"kind": "merge", "from": dup, "to": g.master, "method": "same policy and event date",
                         "policy_id": g.policy_id, "event_date": iso(kept["event_date"]),
                         "kept_channel": kept["channel"], "kept_opened_at": iso(kept["opened_at"]),
                         "merged_channel": c["channel"], "merged_opened_at": iso(c["opened_at"]),
                         "same_event_type": c["event_type"] == kept["event_type"],
                         "why_kept": "older claim kept (R4)", "status": "confirmed"})
    return rows


def _compare(a, b, norm=lambda v: v) -> str:
    """'equal', 'differs' or 'not captured' for one field of a call against its claim."""
    if a in (None, ""):
        return "not captured"
    return "equal" if norm(a) == norm(b) else "differs"


# What the voice agent captured, and the claim field it must match (with the normaliser for comparing).
CALL_FIELDS = {
    "name": ("captured_name", "reported_name", norm_name),
    "plate": ("captured_plate", "reported_plate", norm_plate),
    "phone": ("caller_phone", "reported_phone", norm_phone),
    "damage": ("captured_damage", "intake_summary", lambda v: v),
    "location": ("captured_location", "location", lambda v: v),
}


def call_checks(call: dict, claim: dict, matches: dict[str, PolicyMatch], rules: dict) -> dict[str, str]:
    """Each captured field against the claim: equal, differs, not captured, or district named differently."""
    checks = {f: _compare(call.get(a), claim.get(b), norm) for f, (a, b, norm) in CALL_FIELDS.items()}
    # A policy number the caller stated must be the policy the claim is linked to.
    checks["policy_no"] = _compare(call.get("captured_policy_id"), matches[claim["claim_id"]].policy_id)
    # Same street, district named differently ('Messestadt Riem' vs 'Riem'): the same place.
    aliases = rules["districts"]["aliases"]
    if checks["location"] == "differs" and \
            district_of(call.get("captured_location"), aliases) == district_of(claim.get("location"), aliases) and \
            call["captured_location"].split(",")[0] == claim["location"].split(",")[0]:
        checks["location"] = "district named differently"
    return {f: checks[f] for f in ("name", "plate", "phone", "damage", "policy_no", "location")}


def call_links(ds: Dataset, matches: dict[str, PolicyMatch], rules: dict) -> list[dict]:
    """P13: every call joins its claim directly (claim_id); what the voice agent captured is checked against it."""
    rows = []
    for call in ds.calls.values():
        c = ds.claims.get(call["claim_id"])
        if not c:
            rows.append({"kind": "call_link", "from": call["call_id"], "to": None, "method": "claim_id",
                         "checks": {}, "status": "open"})
            continue
        checks = call_checks(call, c, matches, rules)
        rows.append({"kind": "call_link", "from": call["call_id"], "to": c["claim_id"], "method": "claim_id",
                     "checks": checks, "status": "confirmed" if "differs" not in checks.values() else
                     "needs confirmation"})
    return rows


def joins_summary(links: list[dict], msgs: list[dict], merged: list[dict], calls: list[dict]) -> dict:
    """Counts per kind and status; ``open`` and ``needs_confirmation`` over all joins."""
    def by_status(rows):
        """{'confirmed': n, 'needs confirmation': n, 'open': n}."""
        return {s: sum(1 for r in rows if r["status"] == s) for s in ("confirmed", "needs confirmation", "open")}

    every = links + msgs + merged + calls
    return {
        "policy_links": {**by_status(links),
                         "by_method": {k: sum(1 for r in links if (r["method"], r["confidence"]) in v) for k, v in {
                             "export": {("export", "high")}, "matched_high": {("matched", "high")},
                             "matched_medium": {("matched", "medium")},
                             "unresolved": {("unresolved", "low"), ("unresolved", "medium"),
                                            ("unresolved", "high")}}.items()},
                         "export_confirmed_by_identifiers": sum(1 for r in links if r["method"] == "export"
                                                                and r["score"] > 0)},
        "message_links": {**by_status(msgs),
                          "two_methods_agree": sum(1 for r in msgs if r["methods_agree"] is True),
                          "one_method": sum(1 for r in msgs if r["to"] and r["methods_agree"] is None)},
        "merges": {**by_status(merged), "same_event_type": sum(1 for r in merged if r["same_event_type"])},
        "call_links": {**by_status(calls), "fields": {
            f: {v: sum(1 for r in calls if r["checks"].get(f) == v) for v in
                ("equal", "differs", "not captured", "district named differently")}
            for f in ("name", "plate", "phone", "damage", "policy_no", "location")}},
        "open": sum(1 for r in every if r["status"] == "open"),
        "needs_confirmation": sum(1 for r in every if r["status"] == "needs confirmation"),
    }


def build_joins(ds: Dataset, matches: dict[str, PolicyMatch], orphan_links: list[dict], groups: list[ClaimGroup],
                rules: dict) -> dict:
    """All join rows and their summary: {policy_links, message_links, merges, call_links, summary}."""
    links, msgs = policy_links(ds, matches), message_links(orphan_links)
    merged, calls = merges(ds, groups), call_links(ds, matches, rules)
    return {"policy_links": links, "message_links": msgs, "merges": merged, "call_links": calls,
            "summary": joins_summary(links, msgs, merged, calls)}
