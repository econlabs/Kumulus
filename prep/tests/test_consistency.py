"""Plausibility checks between sources (SPEC P14): the counts of section 16.3, and what a conflict does."""

from __future__ import annotations

from support import data  # noqa: E402  (support puts prep/ on the path)


def _by_check():
    """{check number: summary row}."""
    return {c["check"]: c for c in data()["summary"]["consistency"]}


def test_counts_per_check():
    """16.3: what each check finds on the export."""
    c = _by_check()
    assert (c[1]["info"], c[1]["conflict"]) == (6, 0)          # 6 plates misheard, nothing else differs
    assert (c[2]["info"], c[2]["conflict"]) == (3, 0)          # 3 districts named differently
    assert c[3]["conflict"] == 2                               # "Glass broken: no" vs "glass all over the seats"
    assert (c[4]["ok"], c[4]["info"]) == (210, 1)              # 210 storm claims; 1 other claim on the storm day
    assert (c[5]["ok"], c[5]["conflict"]) == (21, 0)
    assert c[6]["conflict"] == 11                              # "waiting on customer" though the customer answered
    assert c[7]["conflict"] == 3                               # payouts promised, still payout_pending
    assert c[8]["conflict"] == 4                               # the lawyer's claimant isn't the named driver
    assert c[9]["conflict"] == 1                               # believes in full cover, policy doesn't pay
    assert c[10]["conflict"] == 0 and c[10]["ok"] == 125       # 61 brands and 64 plates, all the policy's car
    assert (c[11]["ok"], c[12]["conflict"], c[13]["conflict"]) == (1, 1, 0)
    assert (c[15]["ok"], c[15]["info"], c[15]["conflict"]) == (583, 6, 0)
    assert (c[16]["info"], c[16]["conflict"]) == (6, 0)        # photos came in a separate message


def test_a_conflict_is_explained_and_never_in_the_batch():
    """P14: every item with a conflict says "Sources contradict: ..." and is not in the batch."""
    items = data()["work_items"]
    with_conflict = [it for it in items if any(e["result"] == "conflict" for e in it["consistency"])]
    assert len(with_conflict) == 22                        # 2 + 11 + 3 + 4 + 1 + 1, one conflict each
    for it in with_conflict:
        assert it["lane"] != "batch"
        assert any(r.startswith("Sources contradict: ") for r in it["reasons"]), it["id"]
