"""Deadlines and the work plan: hard deadlines, lane decisions and their order, the review rules of 6 Dec (I13-I17), the clock."""

from __future__ import annotations

import re

from support import INPUT, data  # noqa: E402  (support puts prep/ on the path)
from kumulus_prep.build import run  # noqa: E402


def test_three_hard_deadlines_today():
    today = [(x["claim_id"], x["kind"], x["due_at"]) for x in data()["deadlines"] if x["hard"] and x["state"] == "today"]
    assert today == [
        ("KS-26-104234", "repair_approval", "2026-07-14T12:00"),
        ("KS-26-104111", "personenschaden_handover", "2026-07-14T17:12"),
        ("KS-26-104413", "rental_limit", "2026-07-14T23:59"),
    ]
    approval = next(x for x in data()["deadlines"] if x["kind"] == "repair_approval")
    assert approval["data"]["within_tolerance"] is True


def test_lawyer_letters_flag_the_claimant_mismatch():
    letters = [x for x in data()["deadlines"] if x["kind"] == "lawyer_response"]
    assert len(letters) == 4
    assert all(x["data"]["claimant_mismatch"] for x in letters)
    assert sorted(x["due_at"][:10] for x in letters) == ["2026-07-17", "2026-07-23", "2026-07-23", "2026-07-24"]


def test_today_lane_is_first_and_ordered_by_time():
    first = data()["work_items"][:3]
    assert [it["lane"] for it in first] == ["today"] * 3
    assert [it["id"] for it in first] == ["KS-26-104234", "KS-26-104111", "KS-26-104413"]


def test_not_covered_storm_cars_go_to_review():
    """Never in the batch; review, or safety first when the car must not be driven (review point 1)."""
    lanes = []
    for it in data()["work_items"]:
        if it["storm"] and it["coverage_check"]["covers_event"] is False:
            expected = "safety" if it["signals"]["must_not_drive"] else "review"
            assert it["lane"] == expected, it["id"]
            # The template says "cannot", Claude's text (P5) "can't"; both state the same.
            assert re.search(r"can(no|')t pay for the hail damage", it["suggested_messages"][0]["text"])
            lanes.append(it["lane"])
    assert (lanes.count("review"), lanes.count("safety")) == (20, 8)


def test_do_not_drive_comes_first():
    """Every car that must not be driven is in step 2 (safety), storm and older; the simple ones first."""
    items = data()["work_items"]
    safety = [w for w in items if w["lane"] == "safety"]
    assert all(w["lane"] in ("safety", "today") for w in items if w["signals"]["must_not_drive"])
    more = [any(r.startswith("Also open:") for r in w["reasons"]) for w in sorted(safety, key=lambda w: w["rank"])]
    # 46 = 41 storm + 5 older; 25 of them carry another open point under "Also open:".
    assert (len(safety), sum(more)) == (46, 25)
    assert more == sorted(more)                       # the ones with nothing else open come first
    for w in safety:
        text = next(m["text"] for m in w["suggested_messages"] if m["to"] == "customer")
        assert "don't drive" in text or "not drive" in text, w["id"]


def test_overdue_is_never_hidden_by_a_later_hard_deadline():
    items = data()["work_items"]
    assert sum(1 for w in items if (w["next_due"] or {}).get("state") == "overdue") == 21
    for w in items:
        if w["deadlines"]:
            assert w["next_due"]["due_at"] == min(d["due_at"] for d in w["deadlines"])
    today = [w for w in items if w["lane"] == "today"]
    assert [w["next_hard_due"]["due_at"][11:] for w in today] == ["12:00", "17:12", "23:59"]


def test_partial_glass_never_goes_out_in_the_batch():
    items = data()["work_items"]
    partial = [w for w in items if w["storm"] and w["signals"]["glass_partial"] and not w["signals"]["must_not_drive"]]
    assert len(partial) == 16 and all(w["lane"] != "batch" for w in partial)
    # 58 = 61 without the 3 replies whose policy link Lena confirms first (P10).
    assert sum(1 for w in items if w["lane"] == "batch") == 58


def test_older_claims_that_stalled_are_followed_up():
    by_id = {w["id"]: w for w in data()["work_items"]}
    expect = {
        "KS-26-109391": "Invoice received", "KS-26-109472": "Invoice received", "KS-26-109406": "Invoice received",
        "KS-26-108097": "No news from Dekra",
        "KS-26-106402": "hasn't answered", "KS-26-106289": "hasn't answered", "KS-26-106643": "hasn't answered",
        "KS-26-106250": "hasn't answered",
    }
    for wid, text in expect.items():
        assert by_id[wid]["lane"] == "follow_up" and text in by_id[wid]["reasons"][0], (wid, by_id[wid]["reasons"])
    assert by_id["KS-26-108340"]["lane"] == "no_action"   # Dekra contact only 4 days ago


def test_config_decides_the_follow_up_threshold():
    from kumulus_prep.util import load_config
    cfg = load_config()
    cfg["decisions"]["remind_customer_after_days"] = 14
    items = {w["id"]: w for w in run(INPUT, out_dir=None, config=cfg)["work_items"]}
    reminded = [wid for wid in ("KS-26-106402", "KS-26-106289", "KS-26-106643", "KS-26-106250")
                if items[wid]["lane"] == "follow_up"]
    assert reminded == ["KS-26-106402", "KS-26-106289"]     # 21 and 17 days; 10 and 7 days wait


LATE_PAYOUTS = ("KS-26-108613", "KS-26-108637", "KS-26-108874")


def test_late_payouts_keep_the_customer_waiting_too_long():
    """I32: a payout Lena promised that is late is step 3, with a reply about the transfer, not a follow-up."""
    by_id = {w["id"]: w for w in data()["work_items"]}
    for wid in LATE_PAYOUTS:
        item = by_id[wid]
        reply = next(m for m in item["suggested_messages"] if m["to"] == "customer")
        assert item["lane"] == "overdue" and item["reasons"][0].startswith("On "), (wid, item["reasons"])
        assert "make the transfer within five working days" in reply["text"]
        assert reply["before_sending"] == ["Check that the payout was made"] and reply["approval_mode"] == "fill_in"


def test_config_can_keep_late_payouts_in_follow_up():
    from kumulus_prep.util import load_config
    cfg = load_config()
    cfg["decisions"]["late_payout_waits_too_long"] = False
    items = {w["id"]: w for w in run(INPUT, out_dir=None, config=cfg)["work_items"]}
    assert all(items[wid]["lane"] == "follow_up" for wid in LATE_PAYOUTS)


def test_reopened_thank_you_needs_no_action():
    reopened = [it for it in data()["work_items"] if "reopened" in it["statuses"].values()]
    assert len(reopened) == 4 and all(it["lane"] == "no_action" for it in reopened)


def test_snapshot_override_moves_the_clock():
    late = data("2026-07-14 12:30")
    approval = next(x for x in late["deadlines"] if x["kind"] == "repair_approval")
    assert approval["state"] == "overdue"
