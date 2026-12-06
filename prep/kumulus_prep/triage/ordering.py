"""Sort the work items into Lena's order and number them (``rank``).

The lanes follow ``rules.json -> lanes.order`` (D-2), review in the order of its sub-steps 5a-5e. Within a lane:

    today      strictly by the clock of the hard deadline (12:00, 17:12, 23:59)
    safety     the simple do-not-drive replies first, then those with more open (I13); then attention
    overdue,   by due day, then attention (injury, vulnerable, chasers ...), then due time
    review
    others     attention first, then due time
"""

from __future__ import annotations


def _sort_key(it: dict, lane_order: list[str], sub_order: list[str]) -> tuple:
    """The sort key of one item; see the module docstring."""
    due = it["next_due"]["due_at"] if it["next_due"] else "9999"
    # Review counts as one lane per sub-step (5a-5e), in the work plan's order.
    lane_idx = (lane_order.index(it["lane"]), sub_order.index(it["sub_lane"]) if it.get("sub_lane") else 0)
    if it["lane"] == "today":
        hard_due = it["next_hard_due"]["due_at"] if it["next_hard_due"] else due
        return (lane_idx, hard_due, 0, "", it["opened_at"])
    if it["lane"] == "safety":
        also = sum(1 for r in it["reasons"] if r.startswith("Also open:"))
        return (lane_idx, also > 0, -it["attention"], due, it["opened_at"])
    day = due[:10] if it["lane"] in ("overdue", "review") else ""
    return (lane_idx, day, -it["attention"], due, it["opened_at"])


def rank_items(items: list[dict], lane_order: list[str], sub_order: list[str]) -> None:
    """Sort ``items`` in place and set ``rank`` from 1 (lanes in ``lane_order``, review by ``sub_order``)."""
    items.sort(key=lambda it: _sort_key(it, lane_order, sub_order))
    for rank, it in enumerate(items, 1):
        it["rank"] = rank
