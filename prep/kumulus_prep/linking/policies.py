"""Link every claim to its policy.

A claim the export already links keeps that policy (method ``export``); the identifiers are still scored as
a cross-check, and a note says when nothing confirms the link or another policy fits better. A claim without
a policy is linked by the tool (method ``matched``) when the best candidate reaches the medium confidence
and leads the runner-up by the ambiguity margin; otherwise it stays ``unresolved``. Weights, confidence
thresholds and the margin are in rules.json ("matching").
"""

from __future__ import annotations

from collections import defaultdict

from ..loader import Dataset
from ..util import fold, osa_distance
from .identifiers import PolicyIndex, claim_identifiers
from .models import PolicyMatch


# Which policy field each identifier is compared with, for the points breakdown.
_POLICY_FIELD = {"plate": "plate", "phone": "holder_phone", "email": "holder_email", "name": "holder_name"}


def score_candidates(ids: dict[str, dict], index: PolicyIndex, rules: dict) -> dict[str, dict]:
    """Score every policy that shares an identifier with the claim.

    Returns {policy_id: {score, evidence, fuzzy, points}}; ``points`` is the breakdown shown on screen (P12):
    [{identifier, on_claim, on_policy, points, note}], one entry per identifier that matched.
    """
    w = rules["matching"]["weights"]
    max_dist = rules["matching"]["plate_fuzzy_max_distance"]
    cands: dict[str, dict] = defaultdict(lambda: {"score": 0, "evidence": [], "fuzzy": None, "points": []})

    def award(pid: str, kind: str, on_claim: str, on_policy: str, points: int, evidence: str, note=None):
        """Add points to a candidate, with the evidence text and the breakdown entry."""
        cands[pid]["score"] += points
        cands[pid]["evidence"].append(evidence)
        cands[pid]["points"].append({"identifier": kind, "on_claim": on_claim, "on_policy": on_policy,
                                     "points": points, "note": note})

    # A policy number the customer stated is the strongest identifier.
    for pno, written in ids["policy_no"].items():
        if pno in index.policy_ids:
            award(pno, "policy_no", written, pno, w["stated_policy_no"],
                  f"policy number {pno} stated by the customer")
    # Exact matches of plate, phone, e-mail and name.
    exact_plate_hits = set()
    for kind, label in (("plate", "plate"), ("phone", "phone"), ("email", "e-mail"), ("name", "name")):
        for value, written in ids[kind].items():
            for pid in index.by[kind].get(value, ()):
                award(pid, kind, written, index.rows[pid].get(_POLICY_FIELD[kind]), w[kind],
                      f"{label} matches the policy")
                if kind == "plate":
                    exact_plate_hits.add(pid)
    # Fuzzy plate (voice transcription errors): only for policies without an exact plate hit, same district letter.
    for value, written in ids["plate"].items():
        for pid, plate in index.plates.items():
            if pid in exact_plate_hits or not plate:
                continue
            if len(plate) > 3 and plate[0] == value[0] and osa_distance(plate, value) <= max_dist:
                if cands[pid]["fuzzy"] is None:
                    cands[pid]["fuzzy"] = (value, plate)
                    award(pid, "plate", written, index.rows[pid].get("plate"), w["plate_fuzzy"],
                          "plate differs by one character", note="one character differs")
    return dict(cands)


def confidence_rule(rules: dict) -> str:
    """The confidence rule in words, shown next to every link: 'high >= 6, medium >= 4, lead >= 1 point'."""
    m = rules["matching"]
    return (f"high \u2265 {m['confidence']['high']} points, medium \u2265 {m['confidence']['medium']} points, "
            f"lead over the runner-up \u2265 {m['ambiguity_margin']} point")


def _confidence(score: int, rules: dict) -> str:
    """'high', 'medium' or 'low' by the thresholds in rules.json."""
    c = rules["matching"]["confidence"]
    return "high" if score >= c["high"] else "medium" if score >= c["medium"] else "low"


def _match_claim(ds: Dataset, cid: str, c: dict, cands: dict, rules: dict) -> PolicyMatch:
    """The link of one claim: from the export, matched by the tool, or unresolved."""
    margin = rules["matching"]["ambiguity_margin"]
    ranked = sorted(cands.items(), key=lambda kv: -kv[1]["score"])
    best = ranked[0] if ranked else None
    runner = (ranked[1][0], ranked[1][1]["score"]) if len(ranked) > 1 else None

    if c.get("policy_id") and c["policy_id"] in ds.policies:
        pid = c["policy_id"]
        info = cands.get(pid, {"score": 0, "evidence": [], "fuzzy": None, "points": []})
        # Linked in the export; the identifiers are scored as a cross-check (P12).
        match = PolicyMatch(cid, pid, "export", "high", info["score"], info["evidence"], points=info["points"],
                            runner_up=next(((p, i["score"]) for p, i in ranked if p != pid), None))
        if info["score"] == 0:
            match.notes.append("Linked in the export, but no plate, phone, e-mail or name confirms it.")
        if best and best[0] != pid and best[1]["score"] > info["score"]:
            match.notes.append(f"Identifiers fit {best[0]} better than the linked policy.")
        return match
    if best and best[1]["score"] >= rules["matching"]["confidence"]["medium"] and \
            (runner is None or runner[1] <= best[1]["score"] - margin):
        pid, info = best
        return PolicyMatch(cid, pid, "matched", _confidence(info["score"], rules), info["score"],
                           info["evidence"], runner_up=runner, points=info["points"])
    match = PolicyMatch(cid, None, "unresolved", "low", best[1]["score"] if best else 0,
                        best[1]["evidence"] if best else [], runner_up=runner,
                        points=best[1]["points"] if best else [])
    match.notes.append("No unique policy found; check manually.")
    return match


def _add_notes(ds: Dataset, c: dict, match: PolicyMatch, cands: dict) -> None:
    """Notes about a linked policy: a misheard plate to correct, a reported name that isn't the holder's."""
    if match.policy_id and cands.get(match.policy_id, {}).get("fuzzy"):
        captured, plate = cands[match.policy_id]["fuzzy"]
        pol_plate = ds.policies[match.policy_id]["plate"]
        reported = c.get("reported_plate") or captured
        match.plate_discrepancy = {"reported": reported, "policy": pol_plate}
        src = "voice agent" if c["channel"] == "voice" else "intake"
        match.notes.append(f"Plate on the claim ({reported}) differs from the policy ({pol_plate}) by one "
                           f"character or a swapped pair, likely a {src} transcription error. "
                           f"Correct it on the claim.")
    if match.policy_id and c.get("reported_name"):
        holder = ds.policies[match.policy_id]["holder_name"]
        if fold(holder) != fold(c["reported_name"]):
            match.notes.append(f"Reported name '{c['reported_name']}' differs from the holder '{holder}'.")


def resolve_policies(ds: Dataset, rules: dict) -> dict[str, PolicyMatch]:
    """The policy link of every claim: {claim_id: PolicyMatch}."""
    index = PolicyIndex(ds)
    out = {}
    for cid, c in ds.claims.items():
        cands = score_candidates(claim_identifiers(ds, cid), index, rules)
        match = _match_claim(ds, cid, c, cands, rules)
        match.rule = confidence_rule(rules)
        _add_notes(ds, c, match, cands)
        out[cid] = match
    return out
