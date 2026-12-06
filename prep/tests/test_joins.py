"""Transparent joins (SPEC P12, P13): every record ends in exactly one state, every link shows its points,
and nothing stays silently open."""

from __future__ import annotations

from collections import Counter

from support import data  # noqa: E402  (support puts prep/ on the path)


def test_every_policy_link_shows_its_points():
    """P12: 201 export links (all confirmed by identifiers) and 69 tool links, each with points that add up."""
    d = data()
    links = d["joins"]["policy_links"]
    assert len(links) == 270
    assert Counter(r["method"] for r in links) == {"export": 201, "matched": 69}
    for r in links:
        assert sum(p["points"] for p in r["points"]) == r["score"], r["from"]
        assert r["points"], r["from"]
    s = d["summary"]["joins"]["policy_links"]
    assert s["export_confirmed_by_identifiers"] == 201 and s["needs confirmation"] == 11 and s["open"] == 0


def test_misheard_plates_show_both_spellings():
    """P12: a plate the voice agent misheard scores as 'one character differs', with both spellings."""
    fuzzy = [p for r in data()["joins"]["policy_links"] for p in r["points"] if p["note"]]
    assert len(fuzzy) == 6 and all(p["on_claim"] != p["on_policy"] for p in fuzzy)


def test_message_links_record_both_methods():
    """P12: 11 messages without a claim: 8 found by two agreeing methods, 3 by the sender address only."""
    s = data()["summary"]["joins"]["message_links"]
    assert (s["two_methods_agree"], s["one_method"], s["open"]) == (8, 3, 0)


def test_every_record_ends_in_exactly_one_state():
    """P12 invariants: each claim in one work item; each message on one claim; each policy one damage event."""
    d = data()
    members = Counter(c for it in d["work_items"] for c in it["claim_ids"])
    assert set(members) == set(d["claims"]) and set(members.values()) == {1}
    assert len(d["joins"]["merges"]) == 21 and all(m["same_event_type"] for m in d["joins"]["merges"])
    on_items = Counter(e["id"] for it in d["work_items"] for e in it["timeline"] if e["kind"] == "message")
    assert len(on_items) == 583 and set(on_items.values()) == {1}
    policies = Counter(it["policy"]["policy_id"] for it in d["work_items"] if it["policy"])
    assert len(policies) == 249 and set(policies.values()) == {1}
    assert d["summary"]["joins"]["open"] == 0


def test_voice_calls_agree_with_their_claims():
    """P13: 40 calls joined via claim_id; name, plate, phone, damage 40 of 40, policy number 9 of 9; the 3
    locations that differ only name the district differently; with the alias the Location tab has Riem 41."""
    d = data()
    f = d["summary"]["joins"]["call_links"]["fields"]
    assert all(f[x]["equal"] == 40 for x in ("name", "plate", "phone", "damage"))
    assert (f["policy_no"]["equal"], f["policy_no"]["differs"]) == (9, 0)
    assert (f["location"]["equal"], f["location"]["district named differently"]) == (37, 3)
    assert Counter(it["district"] for it in d["work_items"])["Riem"] == 41
