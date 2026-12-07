"""The case facts (SPEC I29): Stage A structures every damage event once; Stage B decides on those facts only."""

from __future__ import annotations

import re

from support import ROOT, data  # noqa: E402  (support puts prep/ on the path)

# Stage B: the parts that decide. None of them may reach the export (the Dataset) or read a text with the phrase
# rules; checks/ judges the text that goes out, so only its context (checks/context.py) is listed.
STAGE_B = ["deadlines", "handbook", "consistency", "triage", "replies", "workspace/case.py", "checks/context.py"]
FORBIDDEN = re.compile(r"\bds\.|\bmsgs_for\(|\bcustomer_texts\(|\bextract_signals\(|\bmatches_any\(|\bfirst_match\(|"
                       r"\brx\(")


def test_stage_b_reads_only_the_case_facts():
    pkg = ROOT / "kumulus_prep"
    files = [f for part in STAGE_B for f in ((pkg / part).rglob("*.py") if (pkg / part).is_dir() else [pkg / part])]
    found = [f"{f.relative_to(pkg)}:{n}" for f in files for n, line in enumerate(f.read_text().splitlines(), 1)
             if FORBIDDEN.search(line.split("#")[0])]
    assert len(files) > 30 and found == [], found


def test_every_work_item_carries_its_case_facts():
    for it in data()["work_items"]:
        f = it["facts"]
        assert f["schema"] == "case-facts-v1" and f["as_of"] == "2026-07-14T07:45"
        assert f["case"]["group_id"] == it["id"] and f["case"]["members"] == it["claim_ids"]
        assert f["case"]["storm"] == it["storm"] and f["case"]["statuses"] == it["statuses"]
        assert f["elsewhere"] == {"customer": "signals", "policy": "policy", "records": "timeline, policy_matches"}


def test_statements_are_facts_with_their_words():
    items = data()["work_items"]
    letters = [x for it in items for x in it["facts"]["lawyer"]["letters"]]
    assert len(letters) == 4 and all(x["claimant"] and x["period_days"] and x["quote"] for x in letters)
    requests = [x for it in items for x in it["facts"]["workshop"]["approval_requests"]]
    assert len(requests) == 1 and requests[0]["estimate_eur"] and requests[0]["by_time"]
    assert sum(1 for it in items if it["facts"]["lena"]["dekra_commissioned"]) == 21
    for it in items:
        for a in it["facts"]["amounts"]:
            assert a["eur"] > 0 and a["quote"] and a["text"].startswith(("message:", "call:")), it["id"]


def test_r6_decides_on_the_largest_amount():
    d = data()
    limit = d["rules"]["thresholds"]["assessor_threshold_eur"]
    decided = 0
    for it in d["work_items"]:
        r6 = next(e for e in it["rule_checks"] if e["rule"] == "R6")
        if r6["why"].startswith("Known amount"):
            decided += 1
            top = max(a["eur"] for a in it["facts"]["amounts"])
            assert (r6["status"] == "action") == (top > limit), it["id"]
    assert decided == 7
