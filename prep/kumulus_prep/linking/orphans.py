"""Link messages that have no claim in the export (or name a claim that isn't in the data).

Customers who reply to the noreply@ notification send messages without a claim. Two methods, in order:
a claim number in the subject or body, else the sender's e-mail or phone belonging to a policy holder
whose claim was opened before the message (the latest such claim if there are several). The message gets
``claim_ref`` and ``link_method``; the link is reported with any doubts in its notes.
"""

from __future__ import annotations

from collections import defaultdict

from ..loader import Dataset
from ..util import norm_email, norm_phone
from .identifiers import CLAIM_ID_RX
from .models import PolicyMatch


def link_orphan_messages(ds: Dataset, matches: dict[str, PolicyMatch]) -> list[dict]:
    """Link every message without a claim and return one record per such message (linked or not)."""
    # Claims per policy, and policies per holder address, to follow sender -> policy -> claim.
    claims_by_policy = defaultdict(list)
    for cid, m in matches.items():
        if m.policy_id:
            claims_by_policy[m.policy_id].append(cid)
    pol_by_email = defaultdict(set)
    pol_by_phone = defaultdict(set)
    for pid, p in ds.policies.items():
        pol_by_email[norm_email(p.get("holder_email"))].add(pid)
        pol_by_phone[norm_phone(p.get("holder_phone"))].add(pid)

    links = []
    for msg in sorted(ds.messages.values(), key=lambda m: m["sent_at"]):
        if msg.get("claim_ref"):
            continue
        text = " ".join(filter(None, [msg.get("subject"), msg.get("body")]))
        sender = msg.get("sender_address") or ""
        claim_id, method, notes = None, None, []
        if msg.get("claim_id"):
            notes.append(f"The export names claim {msg['claim_id']}, which isn't in the data.")

        # 1. A claim number the customer wrote.
        named = [c for c in CLAIM_ID_RX.findall(text) if c in ds.claims]
        if named:
            claim_id, method = named[0], "claim number in the subject"
        else:
            # 2. The sender is a policy holder with a claim opened before the message.
            pids = pol_by_email.get(norm_email(sender), set()) | pol_by_phone.get(norm_phone(sender), set())
            candidates = [c for pid in pids for c in claims_by_policy.get(pid, [])]
            candidates = [c for c in candidates if ds.claims[c]["opened_at"] <= msg["sent_at"]]
            if len(candidates) == 1:
                claim_id, method = candidates[0], "sender address matches the policyholder"
            elif len(candidates) > 1:
                claim_id = max(candidates, key=lambda c: ds.claims[c]["opened_at"])
                method = "sender address matches the policyholder (latest of several claims)"
                notes.append(f"Several claims for this sender: {', '.join(candidates)}.")

        if claim_id:
            pid = matches[claim_id].policy_id
            holder_email = norm_email(ds.policies[pid]["holder_email"]) if pid else None
            if holder_email and norm_email(sender) and holder_email != norm_email(sender):
                notes.append("Sender address is not the policyholder's address.")
            msg["claim_ref"] = claim_id
            msg["link_method"] = method
        links.append({
            "message_id": msg["message_id"], "claim_id": claim_id, "method": method,
            "sent_at": msg["sent_at"], "sender": sender, "recipient": msg.get("recipient_address"),
            "via_noreply": (msg.get("recipient_address") or "").startswith("noreply@"),
            "notes": notes,
        })
    # The messages-per-claim index must now include the linked messages.
    ds.reindex_messages()
    return links
