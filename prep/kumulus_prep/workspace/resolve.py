"""Decide which of Lena's rows count in this run, and on which claim each one lives.

Two rules, applied once before anything else uses the workspace:

    time    a row counts only if it was made by the run's snapshot. Work done later in the simulated morning
            is listed as "made after the snapshot" and counts when the pipeline runs with a later snapshot
            (the same rule as for export rows, which are never used before their time).
    place   every row gets a ``home``: the claim it was written on. A case is then found by the claims it
            holds, so a row still finds its case when new data makes another claim the kept one (I18). If that
            claim is not in the data at all, any other claim of the case will do; with none, the row is listed
            as "not found", never dropped silently.
"""

from __future__ import annotations

from datetime import datetime

from ..util import parse_ts
from .reader import Workspace

# The lists of a Workspace that hold rows, and how each kind of row is named in the report.
_KINDS = {
    "messages": lambda r: f"{'call' if r['channel'] == 'call' else 'message'} {r['id']}",
    "handovers": lambda r: f"handover {r['id']} to {r['to_team']}",
    "states": lambda r: f"{r['state'].replace('_', ' ')} on {r['work_item_id']}",
    "links": lambda r: f"link decision ({r['decision']}) on {r['claim_id']}",
    "splits": lambda r: f"split of {r['claim_id']} from {r['work_item_id']}",
}


def _home(row: dict, claims: dict) -> str | None:
    """The claim a row lives on: its own claim, else the case's id, else any claim of the case that exists."""
    for cid in (row.get("claim_id"), row.get("work_item_id"), *row["claim_ids"]):
        if cid and cid in claims:
            return cid
    return None


def resolve(ws: Workspace, claims: dict, now: datetime) -> Workspace:
    """Keep the rows that count at ``now`` and give each its ``home`` claim (in place; returns ``ws``).

    Args:
        ws: the workspace as read from workspace.db.
        claims: the claims of this run, keyed by claim id (``Dataset.claims``).
        now: the run's snapshot.
    """
    for kind, label in _KINDS.items():
        kept = []
        for row in getattr(ws, kind):
            if parse_ts(row["at"]) > now:
                ws.later.append(f"{label(row)} at {row['at'].replace('T', ' ')}")
                continue
            home = _home(row, claims)
            if home is None:
                ids = ", ".join(dict.fromkeys(c for c in (row.get("claim_id"), row.get("work_item_id"),
                                                          *row["claim_ids"]) if c))
                ws.not_found.append(f"{label(row)} (claims {ids})")
                continue
            kept.append({**row, "home": home})
        setattr(ws, kind, kept)
    return ws
