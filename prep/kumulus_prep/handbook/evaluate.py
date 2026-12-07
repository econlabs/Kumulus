"""``evaluate`` runs every rule of the ledger for one work item, in order; ``summarize`` counts over all items."""

from __future__ import annotations

from .covers import cover, deductible, items_inside, mobility
from .ledger import LEDGER, STATUSES, Ledger
from .r1_to_r4 import r1_cover_and_amounts, r2_injury, r3_repair_approval, r4_duplicates
from .r5_to_r7 import r5_do_not_drive, r6_assessment, r7_reply


def evaluate(item: dict, rules: dict) -> list[dict]:
    """The 11 ledger entries of one work item (as exported: ``policy`` is the plain policy dict, ``facts`` the
    case facts as JSON).

    Raises:
        AssertionError: a rule was skipped or evaluated twice (every rule must be evaluated exactly once).
    """
    T = rules["thresholds"]
    sig, cov, pol = item["signals"], item["coverage_check"], item.get("policy") or {}
    pid = pol.get("policy_id")
    dl = {d["kind"]: d for d in item["deadlines"]}
    facts = item["facts"]
    amounts = facts["amounts"]   # every amount the data states (facts/amounts.py)
    L = Ledger(item)

    # The cover section, then R1 to R7, in the order of LEDGER.
    cover(L, cov, pid)
    deductible(L, cov, pid)
    items_inside(L, sig)
    mobility(L, item, cov, pid, dl, T)
    r1_cover_and_amounts(L, item, sig, pid, amounts, T)
    r2_injury(L, sig, dl)
    r3_repair_approval(L, dl, T)
    r4_duplicates(L, item)
    r5_do_not_drive(L, sig)
    r6_assessment(L, item, sig, cov, facts["lena"], amounts, T)
    r7_reply(L, sig, dl)

    order = [r for r, _, _ in LEDGER]
    assert [e["rule"] for e in L.entries] == order, "every handbook rule must be evaluated once"
    return L.entries


def summarize(items: list[dict]) -> dict:
    """Counts per rule and status over all work items: {rule: {title, applies, violation, action, ok, ...}}."""
    out = {}
    for rule, title, _ in LEDGER:
        counts = {s: 0 for s in STATUSES}
        applies = 0
        for it in items:
            e = next(x for x in it["rule_checks"] if x["rule"] == rule)
            counts[e["status"]] += 1
            applies += e["applies"]
        out[rule] = {"title": title, "applies": applies, **counts}
    return out
