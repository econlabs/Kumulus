"""Queue clean-up: duplicates, policy links, misheard plates, orphan replies."""

from __future__ import annotations

from support import data  # noqa: E402  (support puts prep/ on the path)


def test_queue_counts():
    q = data()["summary"]["queue"]
    assert q["claims"] == 270 and q["storm_claims"] == 210 and q["pre_storm_claims"] == 60
    assert q["duplicate_claims_merged"] == 21 and q["duplicate_groups"] == 21
    assert q["work_items"] == 249 and q["storm_damage_events"] == 189
    assert q["policies_linked_by_tool"] == 69 and q["policies_unresolved"] == 0
    assert q["orphan_messages"] == 11 and q["orphan_messages_linked"] == 11


def test_every_policy_used_exactly_once_per_damage_event():
    d = data()
    used = [it["policy"]["policy_id"] for it in d["work_items"]]
    assert len(used) == len(set(used)) == len(d["policies"])


def test_duplicate_master_is_the_oldest_claim():
    d = data()
    for it in d["work_items"]:
        opened = [d["claims"][c]["opened_at"] for c in it["claim_ids"]]
        assert d["claims"][it["master_claim_id"]]["opened_at"] == min(opened)


def test_voice_plate_errors_are_corrected():
    fixes = {c: row["policy_match"]["plate_discrepancy"] for c, row in data()["claims"].items()
             if row["policy_match"]["plate_discrepancy"]}
    assert fixes == {
        "KS-26-113103": {"reported": "M-JG 8991", "policy": "M-JK 8991"},
        "KS-26-113408": {"reported": "M-KI 3554", "policy": "M-IK 3554"},
        "KS-26-113563": {"reported": "M-EL 4215E", "policy": "M-IL 4215E"},
        "KS-26-114640": {"reported": "M-KS 9684", "policy": "M-KX 9684"},
        "KS-26-115402": {"reported": "M-S 3932", "policy": "M-X 3932"},
        "KS-26-115793": {"reported": "M-BB 3871", "policy": "M-BB 3817"},
    }


def test_orphan_replies_land_on_waiting_claims():
    d = data()
    for link in d["orphan_messages"]:
        assert link["claim_id"] and link["via_noreply"]
        assert d["claims"][link["claim_id"]]["status"] == "waiting_on_customer"
