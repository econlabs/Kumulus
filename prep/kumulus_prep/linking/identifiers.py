"""What can identify the customer or the car behind a claim, and an index of the policies by the same keys.

Identifiers of a claim come from what was reported on the claim, from the customer's own messages (the
sender's e-mail or phone, plates and policy numbers in the text) and from the voice agent (caller's phone,
captured name, plate and policy number). All are normalised (util.normalise) before comparing.
"""

from __future__ import annotations

import re
from collections import defaultdict

from ..loader import Dataset
from ..util import PLATE_RX, norm_email, norm_name, norm_phone, norm_plate

CLAIM_ID_RX = re.compile(r"KS-\d{2}-\d{6}")
POLICY_NO_RX = re.compile(r"KV-\d{7}")


def claim_identifiers(ds: Dataset, claim_id: str) -> dict[str, dict[str, str]]:
    """{plate, phone, email, name, policy_no: {normalised value: the value as written}} for one claim.

    The normalised value is compared; the written one is shown in the points breakdown (P12).
    """
    c = ds.claims[claim_id]
    ids = {"plate": {}, "phone": {}, "email": {}, "name": {}, "policy_no": {}}

    def add(kind, norm, written):
        """Add a value if there is one; the first way it was written is kept."""
        if norm:
            ids[kind].setdefault(norm, str(written).strip())

    # What was reported on the claim itself.
    add("plate", norm_plate(c.get("reported_plate")), c.get("reported_plate"))
    add("phone", norm_phone(c.get("reported_phone")), c.get("reported_phone"))
    add("email", norm_email(c.get("reported_email")), c.get("reported_email"))
    add("name", norm_name(c.get("reported_name")), c.get("reported_name"))

    # The customer's own messages: sender address, plates and policy numbers in subject and body.
    for m in ds.msgs_for(claim_id):
        if m["direction"] != "inbound":
            continue
        sender = m.get("sender_address") or ""
        add("email", norm_email(sender), sender)
        if sender.startswith("+"):
            add("phone", norm_phone(sender), sender)
        text = " ".join(filter(None, [m.get("subject"), m.get("body")]))
        for pm in PLATE_RX.finditer(text):
            add("plate", norm_plate("".join(pm.groups())), pm.group(0))
        for pno in POLICY_NO_RX.findall(text):
            add("policy_no", pno, pno)

    # The voice agent's call for this claim.
    call = ds.call_by_claim.get(claim_id)
    if call:
        add("phone", norm_phone(call.get("caller_phone")), call.get("caller_phone"))
        add("name", norm_name(call.get("captured_name")), call.get("captured_name"))
        add("plate", norm_plate(call.get("captured_plate")), call.get("captured_plate"))
        add("policy_no", call.get("captured_policy_id"), call.get("captured_policy_id"))
    return ids


class PolicyIndex:
    """Policies by normalised plate, phone, e-mail and name, for scoring candidates quickly."""

    def __init__(self, ds: Dataset):
        self.by = {k: defaultdict(set) for k in ("plate", "phone", "email", "name")}
        self.plates = {}
        for pid, p in ds.policies.items():
            plate = norm_plate(p.get("plate"))
            self.plates[pid] = plate
            self.by["plate"][plate].add(pid)
            self.by["phone"][norm_phone(p.get("holder_phone"))].add(pid)
            self.by["email"][norm_email(p.get("holder_email"))].add(pid)
            self.by["name"][norm_name(p.get("holder_name"))].add(pid)
        self.policy_ids = set(ds.policies)
        self.rows = ds.policies   # the policies as written, for the points breakdown
