"""Lena's decisions that change links and groups, applied before the claims are grouped into cases.

    confirmed link   the link she checked lifts the D-11 gate: the reply may go out in the batch again
    rejected link    the claim has no policy: its case asks the customer for the policy (I18), and it is never
                     merged with another claim by that policy
    split            "not the same damage" on a merged case: the claim becomes a case of its own (R4, I18)
"""

from __future__ import annotations

from .reader import Workspace


def apply_link_decisions(matches: dict, ws: Workspace | None) -> int:
    """Unlink every policy link Lena rejected (in place). Returns how many links were rejected."""
    n = 0
    for row in ws.links if ws else []:
        m = matches.get(row["claim_id"])
        if row["decision"] != "rejected" or not m or not m.policy_id:
            continue
        m.notes.append(f"Lena rejected the link to {m.policy_id} on {row['at'].replace('T', ' ')}: "
                       f"policy not found, ask the customer.")
        m.policy_id, m.method, m.confidence = None, "unresolved", "low"
        m.rule = "Lena rejected the link (I18): ask the customer for the policy."
        n += 1
    return n


def confirmed_links(ws: Workspace | None) -> set[str]:
    """Claim ids whose policy link Lena confirmed: they no longer need confirming (D-11)."""
    return {row["claim_id"] for row in (ws.links if ws else []) if row["decision"] == "confirmed"}


def split_claims(ws: Workspace | None) -> dict[str, str]:
    """Claims Lena split from their case, with the note the new case shows (claim id -> note)."""
    return {row["claim_id"]: f"Split by Lena from {row['work_item_id']} on {row['at'].replace('T', ' ')}: "
                             f"{row['reason']}."
            for row in (ws.splits if ws else [])}
