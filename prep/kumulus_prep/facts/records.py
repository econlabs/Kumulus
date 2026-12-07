"""The sources of one case as structured records: claims, policies, policy links, messages with their files,
orphan replies, calls with their transcripts, AI drafts and Lena's work.

A record is the export's row (or workspace.db's), never re-typed. A message record is a copy of the message row
with three things added in Stage A: its files, whether the customer wrote it, and what its text states that a
later check needs (it says photos are attached; it names a document the customer sent). The export rows stay
unchanged.
"""

from __future__ import annotations

from ..linking import ClaimGroup, PolicyMatch
from ..loader import Dataset
from ..signals import customer_emails, is_customer_message
from ..util import matches_any


def message_record(m: dict, files: list[dict], from_customer: bool, S: dict) -> dict:
    """One message as a record: the row, its files, who wrote it, and the statements read in its text.

    Args:
        S: rules.json "signals" (the phrase lists photos_said_attached and sent_items).
    """
    body = m.get("body") or ""
    return {
        **m,
        "files": files,
        "from_customer": from_customer,
        # "Photos attached" in the text, checked against the files later (consistency check 16).
        "says_photos_attached": matches_any(S["photos_said_attached"], body),
        # Documents the text names (sketch, certificate, police report, reference), in rules.json order.
        "names_sent": [item["id"] for item in S["sent_items"] if matches_any(item["patterns"], body)],
    }


def case_records(ds: Dataset, g: ClaimGroup, matches: dict[str, PolicyMatch], orphans: list[dict],
                 rules: dict) -> dict:
    """The sources of one claim group, structured (see the module docstring).

    Args:
        orphans: customer replies without a claim in the export that the tool linked to a claim of the group.
    """
    S = rules["signals"]
    emails = customer_emails(ds, g.members, matches)

    def record(m: dict) -> dict:
        return message_record(m, ds.atts_by_msg.get(m["message_id"], []), is_customer_message(m, emails), S)

    # Every policy a claim of the group points to (a duplicate may point to its own), and the group's.
    policy_ids = [pid for pid in dict.fromkeys([g.policy_id] + [matches[c].policy_id for c in g.members]) if pid]
    calls = {}
    for cid in g.members:
        call = ds.call_by_claim.get(cid)
        if call:
            calls[cid] = {**call, "transcript": ds.transcripts.get(call["call_id"], [])}
    return {
        "claims": {cid: ds.claims[cid] for cid in g.members},
        "policies": {pid: ds.policies[pid] for pid in policy_ids if pid in ds.policies},
        "links": {cid: matches[cid] for cid in g.members},
        # Per claim, in time order (the export's order for equal times).
        "messages": {cid: [record(m) for m in ds.msgs_for(cid)] for cid in g.members},
        "orphans": [record(m) for m in orphans],
        "calls": calls,
        "drafts": {cid: ds.drafts_by_claim.get(cid, []) for cid in g.members},
        # Lena's work read back from workspace.db (P18), or None: structured rows, filtered by the judges per case.
        "workspace": ds.workspace,
    }
