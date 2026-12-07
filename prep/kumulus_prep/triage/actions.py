"""The concrete steps for Lena on a work item, each with the handbook rule it follows (if any).

Examples: send the repair approval by 12:00 (step 1), merge a duplicate (R4), link a policy the tool
found, correct a misheard plate, attach a customer reply that went to noreply@ (R7), replace an AI draft
that breaks a rule, call a vulnerable customer, check that a promised payout was made, answer a lawyer.
"""

from __future__ import annotations

from .situation import Situation


def actions_for(facts: dict, f: Situation, lane: str, msgs: list[dict], draft_results: dict,
                customer: dict, unconfirmed: list[str] | None = None) -> list[dict]:
    """Return the list of actions ({type, rule, text, due_at?}) in the order Lena would do them.

    Args:
        facts: the case facts (claims, policy links and orphan replies of the case).
        unconfirmed: claims whose policy link Lena must confirm before any reply (D-11).
    """
    case, records = facts["case"], facts["records"]
    master = case["master"]
    sig = f.sig
    actions = []
    # Hard deadlines first: they are why the item is in step 1.
    for d in f.hard_now:
        actions.append({"type": d["kind"], "rule": d["rule"], "due_at": d["due_at"], "text": d["title"]})
    # Clean-up of the queue: duplicates, policy links, plates, unlinked customer replies.
    for dup in case["duplicates"]:
        actions.append({"type": "merge", "rule": "R4",
                        "text": f"Merge {dup} ({records['claims'][dup]['channel']}) into the older claim {master}."})
    for cid in case["members"]:
        pm = records["links"][cid]
        if pm.method == "matched":
            actions.append({"type": "link_policy", "rule": None,
                            "text": f"Link policy {pm.policy_id} to {cid} "
                                    f"({pm.confidence} confidence: {', '.join(sorted(set(pm.evidence)))})."})
        if cid in (unconfirmed or []):
            actions.append({"type": "confirm_link", "rule": "D-11",
                            "text": f"Confirm the policy link {pm.policy_id} for {cid} before any reply: it was found "
                                    f"by {', '.join(sorted(set(pm.evidence)))} only."})
        if pm.plate_discrepancy:
            actions.append({"type": "fix_plate", "rule": None,
                            "text": f"Correct the plate on {cid}: {pm.plate_discrepancy['reported']} -> "
                                    f"{pm.plate_discrepancy['policy']}."})
    for m in f.orphans:
        actions.append({"type": "link_message", "rule": "R7",
                        "text": f"Attach {m['message_id']} ({m['sent_at']:%d.%m.}) to {m['claim_ref']}; "
                                f"the customer replied to noreply@kumulus.de."})
    # An overdue reply: what to do before replying (from the message), then the reply itself.
    if lane == "overdue":
        for m in msgs:
            for step in m.get("before_sending", []):
                actions.append({"type": "before_reply", "rule": None, "text": step + "."})
        actions.append({"type": "reply", "rule": "R7",
                        "text": "Reply to the customer and set the status to what happens next."})
    # AI drafts: discard those on a duplicate claim, replace those that break a rule.
    for dr in draft_results.values():
        if dr["claim_id"] != master:
            actions.append({"type": "discard_draft", "rule": "R4",
                            "text": f"Discard AI draft {dr['draft_id']} (duplicate claim {dr['claim_id']})."})
        elif dr["verdict"] != "ok":
            top = ", ".join(fl["id"] for fl in dr["flags"] if fl["severity"] == "block") or \
                  ", ".join(fl["id"] for fl in dr["flags"])
            actions.append({"type": "replace_draft", "rule": None,
                            "text": f"Don't send AI draft {dr['draft_id']} as it is ({top}); "
                                    f"use the suggested reply."})
    # People who should hear a voice.
    if sig["vulnerable"] or (sig["callback_requested"] and f.is_storm):
        actions.append({"type": "call", "rule": None, "text": f"Call the customer ({customer['phone']})."})
    if lane == "no_action" and "reopened" in f.statuses.values() and sig["thanks_only"]:
        actions.append({"type": "close", "rule": None, "text": "Close the claim again; no reply needed."})
    for _ in f.payout:
        actions.append({"type": "check_payout", "rule": None, "text": "Check that the payout was made."})
    for d in f.lawyer:
        actions.append({"type": "lawyer", "rule": "R1", "due_at": d["due_at"],
                        "text": f"Answer {d['claim_id']}'s lawyer letter by {d['due_at'][:10]}: verify the "
                                f"claimant, get the assessor's figure, then decide on liability."})
    if lane == "batch":
        actions.append({"type": "send", "rule": None, "text": "Approve the suggested reply in the batch."})
    return actions
