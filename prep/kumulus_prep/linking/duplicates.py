"""Group the claims of one damage event (R4: one damage event, one claim, one reply).

Claims with the same policy and the same event date are one event. The oldest claim is kept (the work
item's id); the others are merged into it, with a reason naming the channels they came in on. Claims
without a policy can't be grouped and stay on their own.
"""

from __future__ import annotations

from collections import defaultdict

from ..loader import Dataset
from .models import ClaimGroup, PolicyMatch


def group_claims(ds: Dataset, matches: dict[str, PolicyMatch], split: dict[str, str] | None = None) -> list[ClaimGroup]:
    """One group per real damage event, sorted by the opening time of the kept claim.

    Args:
        split: claims Lena split from their case ("not the same damage", P18) with the note to show; each
            becomes a group of its own, whatever its policy and event date say.
    """
    split = split or {}
    buckets = defaultdict(list)
    for cid, c in ds.claims.items():
        pid = matches[cid].policy_id
        if cid in split:
            key = ("split", cid)
        else:
            key = (pid, c.get("event_date")) if pid else ("unresolved", cid)
        buckets[key].append(cid)

    groups = []
    for members in buckets.values():
        # The oldest claim first; the claim id breaks a tie in time.
        members.sort(key=lambda cid: (ds.claims[cid]["opened_at"], cid))
        master = members[0]
        reason = None
        if len(members) > 1:
            channels = [ds.claims[m]["channel"] for m in members]
            reason = (f"Same policy and event date, reported {len(members)} times via "
                      f"{', '.join(channels)}. Merge into the oldest claim {master} (R4).")
        groups.append(ClaimGroup(group_id=master, master=master, members=members,
                                 policy_id=matches[master].policy_id, reason=reason, split_note=split.get(master)))
    groups.sort(key=lambda g: ds.claims[g.master]["opened_at"])
    return groups
