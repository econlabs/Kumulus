"""Lena's sent replies and logged calls, added to the run's messages as outbound messages on their claims.

Only messages to the customer are added: they answer the customer, so R7 is met, the reply deadline goes and
"waiting for a reply" ends, exactly as for a reply in the export. A message to anyone else (the lawyer, I10)
does not answer the customer; it counts only for the deadline it names (``case.py``).

The messages are added to the run's ``Dataset`` in memory; the raw tables are never written.
"""

from __future__ import annotations

from ..util import parse_ts
from .reader import Workspace

# The app's channel names where the export uses another word.
_CHANNEL = {"call": "phone"}


def add_sent_messages(ds, ws: Workspace | None) -> int:
    """Add Lena's messages to the customer (already resolved to a claim) to ``ds``. Returns how many."""
    n = 0
    for m in ws.messages if ws else []:
        if m["to_party"] != "customer":
            continue
        ds.messages[m["id"]] = {
            "message_id": m["id"], "claim_id": m["home"], "claim_ref": m["home"], "link_method": "workspace",
            "direction": "outbound", "channel": _CHANNEL.get(m["channel"], m["channel"]),
            "author": "Lena Huber", "sender_address": None, "recipient_address": m.get("recipient"),
            "subject": m.get("subject"), "body": m["body"], "sent_at": parse_ts(m["sent_at_sim"]),
            "read_by_customer_at": None, "attachment_count": 0}
        n += 1
    if n:
        ds.reindex_messages()
    return n
