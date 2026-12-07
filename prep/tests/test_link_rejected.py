"""The reply for a rejected policy link (SPEC I18): every case with a link to confirm has one, and it reveals nothing
from the policy the tool found."""

from __future__ import annotations

from support import data  # noqa: E402  (support puts prep/ on the path)


def test_every_gated_case_has_a_policy_request_reply():
    """11 cases with a link to confirm (D-11), each with a checked reply that asks for the policy number."""
    gated = [it for it in data()["work_items"] if it["unconfirmed_links"]]
    assert len(gated) == 11
    assert all(it["link_rejected_reply"] and it["link_rejected_reply"]["check"]["verdict"] != "block" for it in gated)
    assert all("policy number" in it["link_rejected_reply"]["text"] for it in gated)
    assert not any(it["link_rejected_reply"] for it in data()["work_items"] if not it["unconfirmed_links"])


def test_the_reply_reveals_nothing_from_the_linked_policy():
    """Neither the plate nor the vehicle of the linked policy, and no recipient that only the policy knows."""
    for it in data()["work_items"]:
        reply = it["link_rejected_reply"]
        if not reply:
            continue
        pol = it["policy"] or {}
        for field in ("plate", "vehicle", "holder_email"):
            if pol.get(field):
                assert pol[field] not in reply["text"], (it["id"], field)
        reported = {data()["claims"][c].get(k) for c in it["claim_ids"] for k in ("reported_email", "reported_phone")}
        if reply["recipient"] in (pol.get("holder_email"), pol.get("holder_phone")):
            assert reply["recipient"] in reported or reply["channel"] in ("app", "whatsapp", "sms"), it["id"]
