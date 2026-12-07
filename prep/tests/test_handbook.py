"""The handbook ledger (SPEC P15): every rule for every work item."""

from __future__ import annotations

from support import data  # noqa: E402  (support puts prep/ on the path)


def test_handbook_ledger_has_every_rule_for_every_item():
    from kumulus_prep.handbook import LEDGER, STATUSES
    d = data()
    order = [r for r, _, _ in LEDGER]
    for it in d["work_items"]:
        assert [e["rule"] for e in it["rule_checks"]] == order, it["id"]
        for e in it["rule_checks"]:
            assert e["status"] in STATUSES and e["why"]
            if e["status"] == "violation":
                assert e["drafts_breaking"], (it["id"], e["rule"])
    for rule, v in d["summary"]["handbook_checks"].items():
        assert sum(v[s] for s in STATUSES) == 249, rule


def test_handbook_ledger_counts():
    d = data()
    status = lambda it, r: next(e for e in it["rule_checks"] if e["rule"] == r)["status"]
    items = d["work_items"]
    assert sum(1 for it in items if status(it, "COVER") in ("action", "violation")) == 29   # not covered
    assert sum(1 for it in items if status(it, "R2") != "not_applicable") == 1             # one possible injury
    assert sum(1 for it in items if status(it, "R3") == "action") == 1                     # one repair approval
    assert sum(1 for it in items if status(it, "R4") != "not_applicable") == 21            # duplicates
    assert sum(1 for it in items if status(it, "R5") in ("action", "violation")) == 46     # must not be driven
    assert all(status(it, "R6") == "action" for it in items if it["storm"])               # hail: amount unclear
    assert sum(1 for it in items if status(it, "R6") == "not_applicable") == 2             # thefts
    assert sum(1 for it in items if status(it, "R7") == "action") == 208                   # replies owed


def test_handbook_r6_uses_the_case_facts_amounts():
    d = data()
    r6 = {it["id"]: next(e for e in it["rule_checks"] if e["rule"] == "R6") for it in d["work_items"]}
    lawyer = [it["id"] for it in d["work_items"] if any(x["kind"] == "lawyer_response" for x in it["deadlines"])]
    assert len(lawyer) == 4 and all(r6[i]["status"] == "action" and "above €2,000" in r6[i]["why"] for i in lawyer)
    assert r6["KS-26-104234"]["status"] == "ok" and "Assessor's report" in r6["KS-26-104234"]["why"]


def test_case_status_is_the_rule_without_the_ai_drafts():
    """I31: a pending AI draft that breaks a rule makes it a violation; the case's own result stays apart."""
    items = data()["work_items"]
    entries = [e for it in items for e in it["rule_checks"]]
    assert all(e["case_status"] in ("action", "ok", "not_applicable") for e in entries)
    assert all(e["case_status"] == e["status"] for e in entries if not e["drafts_breaking"])
    thaler = {e["rule"]: e for e in next(it for it in items if it["id"] == "KS-26-104111")["rule_checks"]}
    assert (thaler["R2"]["status"], thaler["R2"]["case_status"]) == ("violation", "action")
    assert "DR-70640" in thaler["R2"]["why"] and "DR-70640" not in thaler["R2"]["case_why"]
