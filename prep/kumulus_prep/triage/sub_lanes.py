"""Review sub-steps (SPEC P3, D5, D-10) and the policy-link gate (P10, D-11).

Review is not one kind of work, so it is split into the sub-steps of the work plan (order and labels in
rules.json ``lanes.review_sub_lanes``):

    5a confirm_link  a standard reply whose policy was found by one identifier only: Lena confirms the link
    5b questions     questions the handbook doesn't answer, and decisions (a broken mirror or light, I16)
    5c not_covered   Haftpflicht only: the own car is not covered
    5d call          the customer asked for a call, or is vulnerable
    5e lawyer        a lawyer's claim letter (Anspruchsschreiben)

When several apply, the precedence decides (lawyer > not covered > call > questions): the step whose work
dominates. The link gate: a policy link below ``batch_min_link_confidence`` (config.yaml) never goes out in
the batch. Such a batch item moves to 5a; every item with such a link gets the action "Confirm the policy
link", and its customer messages carry the block flag LINK_UNCONFIRMED until Lena confirms (the app lifts it).
"""

from __future__ import annotations

from .facts import ItemFacts

# Policy-link confidence, lowest first.
_CONFIDENCE_RANK = {"low": 0, "medium": 1, "high": 2}


def unconfirmed_links(g, matches, rules: dict) -> list[str]:
    """Claim ids of the item whose tool-made policy link is below the confidence the batch requires."""
    minimum = _CONFIDENCE_RANK[rules["thresholds"]["batch_min_link_confidence"]]
    return [cid for cid in g.members
            if matches[cid].method == "matched" and _CONFIDENCE_RANK.get(matches[cid].confidence, 0) < minimum]


def link_gate_reason(unconfirmed: list[str], matches) -> str:
    """The reason shown on a gated item: which link, found how, and why Lena confirms it first."""
    parts = [f"{matches[c].policy_id} for {c} ({', '.join(sorted(set(matches[c].evidence)))})" for c in unconfirmed]
    return ("Policy link found by one identifier only (medium confidence): " + "; ".join(parts) +
            ". The reply names car and plate, so Lena confirms the link before it goes out (D-11).")


def assign_sub_lane(lane: str, reasons: list[str], f: ItemFacts, unconfirmed: list[str], matches,
                    rules: dict) -> tuple[str, str | None]:
    """Return (lane, sub_lane) after the link gate; sub_lane is None outside review. Extends ``reasons``."""
    if unconfirmed and lane == "batch":
        reasons.append(link_gate_reason(unconfirmed, matches))
        return "review", "confirm_link"
    if lane != "review":
        return lane, None
    # D-10: the sub-step whose work dominates.
    applies = {
        "lawyer": any(d["kind"] == "lawyer_response" for d in f.deadlines),
        "not_covered": not f.cov["covers_event"],
        "call": bool(f.sig["callback_requested"] or f.sig["vulnerable"]),
        "questions": True,
    }
    return lane, next(s for s in rules["lanes"]["review_sub_lanes"]["precedence"] if applies[s])


def link_gate_flag(unconfirmed: list[str], matches) -> dict:
    """The block flag on every customer message of an item with an unconfirmed link (lifted in the app)."""
    return {"id": "LINK_UNCONFIRMED", "severity": "block", "rule": "D-11",
            "message": "Confirm the policy link first: " + link_gate_reason(unconfirmed, matches),
            "evidence": None, "gate": True}
