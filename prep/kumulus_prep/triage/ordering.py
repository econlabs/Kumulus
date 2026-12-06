"""Sort the work items into Lena's order and number them (``rank``).

The lanes follow ``rules.json -> lanes.order``. Within a lane:

    today      strictly by the clock of the hard deadline (12:00, 17:12, 23:59)
    safety     the simple do-not-drive replies first, then those with more open (I13); then attention
    overdue,   by due day, then attention (injury, vulnerable, chasers ...), then due time
    review
    others     attention first, then due time
"""

from __future__ import annotations


def _sort_key(it: dict, lane_order: list[str]) -> tuple:
    """The sort key of one item; see the module docstring."""
    due = it["next_due"]["due_at"] if it["next_due"] else "9999"
    lane_idx = lane_order.index(it["lane"])
    if it["lane"] == "today":
        hard_due = it["next_hard_due"]["due_at"] if it["next_hard_due"] else due
        return (lane_idx, hard_due, 0, "", it["opened_at"])
    if it["lane"] == "safety":
        also = sum(1 for r in it["reasons"] if r.startswith("Also open:"))
        return (lane_idx, also > 0, -it["attention"], due, it["opened_at"])
    day = due[:10] if it["lane"] in ("overdue", "review") else ""
    return (lane_idx, day, -it["attention"], due, it["opened_at"])


def rank_items(items: list[dict], lane_order: list[str]) -> None:
    """Sort ``items`` in place and set ``rank`` from 1."""
    items.sort(key=lambda it: _sort_key(it, lane_order))
    for rank, it in enumerate(items, 1):
        it["rank"] = rank
