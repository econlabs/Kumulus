"""The case section of the case facts: the damage event as the claims state it.

Plain fields of the claims table, gathered for the whole group (master and duplicates): ids, event, place,
statuses, channels and times, and each claim's intake form as fields (facts/intake.py). Whether the event belongs to the storm is read from config.yaml's storm (event
type and day), so every judge uses the same answer.
"""

from __future__ import annotations

from ..linking import ClaimGroup
from ..loader import Dataset
from ..util import district_of, iso
from .intake import intake_form


def case_section(ds: Dataset, g: ClaimGroup, rules: dict) -> dict:
    """The case section of one claim group (see the package docstring)."""
    master = ds.claims[g.master]
    storm = rules["storm"]
    claims = [ds.claims[c] for c in g.members]
    return {
        "group_id": g.group_id,
        "master": g.master,
        "members": list(g.members),
        "duplicates": g.duplicates,
        "duplicate_reason": g.reason,
        "split_note": g.split_note,
        "policy_id": g.policy_id,
        "event_type": master["event_type"],
        "event_date": master["event_date"],
        "storm": master["event_type"] == storm["event_type"] and iso(master["event_date"]) == storm["event_date"],
        "location": master.get("location"),
        "district": district_of(master.get("location"), rules["districts"]["aliases"]),
        "statuses": {c["claim_id"]: c["status"] for c in claims},
        "channels": [c["channel"] for c in claims],
        "opened_at": min(c["opened_at"] for c in claims),
        "last_activity_at": max(c["last_activity_at"] for c in claims),
        # Only claims reported with the ticked form (not a call or a free text).
        "intake_forms": {c["claim_id"]: form for c in claims if (form := intake_form(c.get("intake_summary")))},
    }
