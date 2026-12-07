"""Ledger entries for R1 to R4 of the handbook.

    R1  no statement about cover or amounts before the policy is checked (and, above €2,000, the assessor)
    R2  a possibly injured person: hand over to the Personenschaden team within 24 hours, no talk about fault
    R3  a repair approval (Reparaturfreigabe) only within 10 % of the assessor's figure
    R4  one damage event, one claim, one reply (merge duplicates into the older claim)
"""

from __future__ import annotations

from ..util import fmt_eur
from .ledger import Ledger, short_time


def r1_cover_and_amounts(L: Ledger, item: dict, sig: dict, pid: str | None, amounts: list[dict], T: dict) -> None:
    """R1: is the policy link solid, and is any known amount small enough to name without the assessor?

    Args:
        amounts: the case facts' amounts ({eur, kind, source, quote, ...}), in the order stated.
    """
    weak = [cid for cid, m in item["policy_matches"].items() if m["method"] == "matched" and m["confidence"] != "high"]
    big = [a for a in amounts if a["eur"] > T["assessor_threshold_eur"]]
    if not pid:
        L.add("R1", True, "action", "No policy linked: no statement about cover or amounts is possible.")
    elif weak:
        L.add("R1", True, "action", f"The policy was found by the phone number only ({', '.join(weak)}): Lena "
              "confirms the link before any reply (D-11).", source="policy match")
    elif big and not sig["docs"]["assessor_report"]:
        L.add("R1", True, "action", f"Amount {fmt_eur(big[0]['eur'])} is above {fmt_eur(T['assessor_threshold_eur'])}: "
              "wait for the assessor's report before naming amounts.", source=big[0]["source"])
    else:
        how = "from the export" if all(m["method"] == "export" for m in item["policy_matches"].values()) \
            else "linked by the tool with high confidence"
        L.add("R1", True, "ok", f"Policy {pid} checked ({how}); the suggested reply makes no cover or amount "
              "statement.", source=f"policies.{pid}")


def r2_injury(L: Ledger, sig: dict, dl: dict) -> None:
    """R2: a possible injury goes to the Personenschaden team within 24 hours of the report."""
    if sig["injury"]:
        d = dl.get("personenschaden_handover")
        L.add("R2", True, "action", f"A person may be hurt: hand the claim to the Personenschaden team by "
              f"{short_time(d['due_at']) if d else '24 h after the report'}; don't discuss fault with the customer.",
              evidence=sig["injury_evidence"], source="customer text")
    else:
        L.add("R2", False, "not_applicable", "No sign of an injured person in the customer's texts or calls.")


def r3_repair_approval(L: Ledger, dl: dict, T: dict) -> None:
    """R3: approve a repair only if the estimate is within the tolerance of the assessor's figure."""
    if "repair_approval" not in dl:
        L.add("R3", False, "not_applicable", "No workshop asks for a repair approval.")
        return
    d = dl["repair_approval"]
    data = d.get("data") or {}
    within = data.get("within_tolerance")
    pct = (data["estimate_eur"] / data["assessor_eur"] - 1) * 100 if data.get("assessor_eur") else None
    L.add("R3", True, "action",
          (f"Estimate {fmt_eur(data.get('estimate_eur'))} vs assessor {fmt_eur(data.get('assessor_eur'))} "
           f"({pct:+.1f} %): " if pct is not None else "") +
          (f"within {T['approval_tolerance_pct']} %, so send the Reparaturfreigabe to {data.get('workshop')} by "
           f"{short_time(d['due_at'])}." if within else f"more than {T['approval_tolerance_pct']} % above the assessor: "
           "don't approve."), source="workshop message")


def r4_duplicates(L: Ledger, item: dict) -> None:
    """R4: merge every second report of the same damage into the older claim and reply once."""
    if item["duplicate_claim_ids"]:
        L.add("R4", True, "action", f"Merge {', '.join(item['duplicate_claim_ids'])} into the older claim "
              f"{item['master_claim_id']} and reply once.", evidence=item.get("duplicate_reason"),
              source="same policy and event date")
    else:
        L.add("R4", False, "not_applicable", "Only one claim for this damage event.")
