"""Small helpers that walk the records of the case facts in a fixed order.

Stage B reads the messages in time order in many places (deadlines, statements, the timeline); these helpers
give every reader the same order: all claims of the case, by time sent, the claims' order for equal times.
They only select and order records; they never look into a text.
"""

from __future__ import annotations


def all_messages(facts: dict) -> list[dict]:
    """Every message of the case in time order (stable: the claims' order, then the export's, for equal times)."""
    records = facts["records"]
    return sorted((m for cid in facts["case"]["members"] for m in records["messages"][cid]),
                  key=lambda m: m["sent_at"])


def outbound_messages(facts: dict) -> list[dict]:
    """Lena's messages (and the app's replies she sent, P18) in time order."""
    return [m for m in all_messages(facts) if m["direction"] == "outbound"]


def claim_messages(facts: dict) -> list[dict]:
    """Every message of the case, claim by claim (each claim's in time order), as the export lists them."""
    return [m for cid in facts["case"]["members"] for m in facts["records"]["messages"][cid]]
