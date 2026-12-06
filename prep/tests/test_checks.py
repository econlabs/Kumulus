"""Text checks against the handbook: the AI drafts, our suggested replies, single rules, working days."""

from __future__ import annotations

import re

from support import data, _ids  # noqa: E402  (support puts prep/ on the path)
from kumulus_prep.util import WorkCalendar, load_rules, parse_ts  # noqa: E402


def test_every_storm_draft_is_blocked():
    storm = [d for it in data()["work_items"] if it["storm"] for d in it["ai_drafts"]]
    assert len(storm) == 210 and all(d["verdict"] == "block" for d in storm)


def test_checks_agree_with_lena_history():
    lb = data()["summary"]["lena_baseline"]
    assert lb["handled_drafts"] == 91
    assert lb["recall_on_lena_changes"] == 1.0
    assert lb["checker_vs_lena"]["flagged_but_sent_unchanged"] <= 1   # an amount Lena confirmed herself


def test_suggested_replies_never_carry_blocking_flags():
    for it in data()["work_items"]:
        for m in it["suggested_messages"]:
            if m["to"] == "customer" and m.get("origin") != "resend_of_lena_message":
                # The link gate (LINK_UNCONFIRMED, D-11) is about the data, not the text; Lena lifts it in the app.
                assert not [f for f in m["check"]["flags"] if f["severity"] == "block" and not f.get("gate")], \
                    (it["id"], m["check"])


def test_batch_replies_are_safe_to_send():
    batch = [it for it in data()["work_items"] if it["lane"] == "batch"]
    assert batch
    for it in batch:
        (m,) = [m for m in it["suggested_messages"] if m["to"] == "customer"]
        assert m["approval_mode"] == "batch" and it["auto_send_eligible"]
        assert "€" not in m["text"] and "[[LENA" not in m["text"]
        assert not re.search(r"\bcovered\b|taken care of|won't have to pay", m["text"], re.I)
        assert "Dekra" in m["text"] and it["coverage_check"]["covers_event"] is True
        assert not it["signals"]["must_not_drive"]


def test_glass_items_tell_customer_not_to_drive():
    for it in data()["work_items"]:
        if it["storm"] and it["signals"]["must_not_drive"]:
            text = it["suggested_messages"][0]["text"]
            assert "don't drive the car" in text and "Klarsicht" in text


def test_check_cover_on_liability_only_policy():
    assert "COVER_WRONG" in _ids("Good news: hail damage is covered by your car insurance.",
                                 coverage="Haftpflicht", covers_event=False)


def test_check_deductible_ignored():
    assert "DEDUCTIBLE_IGNORED" in _ids("Hail damage is covered, so you won't have to pay for the repair yourself.")


def test_check_glass_rule():
    ids = _ids("Thank you, an assessor will contact you.", signals={"must_not_drive": True})
    assert {"NO_DRIVE_WARNING", "KLARSICHT_MISSING"} <= ids


def test_check_injury_rule():
    assert "INJURY_IGNORED" in _ids("Minor damage like this is covered by your policy.", signals={"injury": True})


def test_check_clean_acknowledgement_passes():
    assert _ids("Thank you for reporting this. Dekra will contact you to arrange an appointment.") == set()


def test_working_days_skip_weekends():
    cal = WorkCalendar.from_rules(load_rules())
    assert cal.add_working_days(parse_ts("2026-07-10 18:00"), 1) == parse_ts("2026-07-13 18:00")  # Fri -> Mon
    assert cal.add_working_days(parse_ts("2026-07-12 19:40"), 1) == parse_ts("2026-07-14 00:00")  # Sun -> end of Mon
