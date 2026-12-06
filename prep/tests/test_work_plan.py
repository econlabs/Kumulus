"""The work plan of SPEC section 3: schema and data version (P1), lane order and ranks (P2), the review
sub-steps (P3) and the policy-link gate (P10, D-11)."""

from __future__ import annotations

import copy
import json
import tempfile
from collections import Counter
from pathlib import Path

from support import INPUT, data  # noqa: E402  (support puts prep/ on the path)
from kumulus_prep.build import run  # noqa: E402
from kumulus_prep.util import load_config  # noqa: E402


def test_schema_and_data_version():
    """P1: schema 1; the data version is 12 hex characters and stable between runs."""
    meta = data()["meta"]
    assert meta["schema_version"] == 1
    assert len(meta["data_version"]) == 12 and int(meta["data_version"], 16) >= 0
    assert run(INPUT, out_dir=None)["meta"]["data_version"] == meta["data_version"]


def test_data_version_changes_with_config_and_readings():
    """P1: a changed number in config.yaml, or another readings file, gives a new data version."""
    base = data()["meta"]["data_version"]
    cfg = copy.deepcopy(load_config())
    cfg["decisions"]["remind_customer_after_days"] = 14
    assert run(INPUT, out_dir=None, config=cfg)["meta"]["data_version"] != base
    with tempfile.TemporaryDirectory() as tmp:
        extra = Path(tmp) / "extra.readings.json"
        extra.write_text(json.dumps({"readings": []}), encoding="utf-8")
        assert run(INPUT, out_dir=None, readings=[extra])["meta"]["data_version"] != base


def test_lanes_follow_the_work_plan_order():
    """P2: today first (ranks 1-3), then the 41 do-not-drive items (ranks 4-44), then overdue, batch, review ..."""
    items = data()["work_items"]
    lanes = list(dict.fromkeys(it["lane"] for it in items))
    assert lanes == ["today", "safety", "overdue", "batch", "review", "follow_up", "no_action"]
    assert [it["rank"] for it in items if it["lane"] == "today"] == [1, 2, 3]
    safety = [it["rank"] for it in items if it["lane"] == "safety"]
    assert (min(safety), max(safety), len(safety)) == (4, 44, 41)
    assert [it["rank"] for it in items] == list(range(1, len(items) + 1))


def test_review_sub_steps():
    """P3 (D5, D-10): confirm link 3, questions and decisions 49, not covered 20, calls 18, lawyers 4; in that order."""
    d = data()
    counts = {k: v["work_items"] for k, v in d["summary"]["lanes"]["review"]["sub_lanes"].items()}
    assert counts == {"confirm_link": 3, "questions": 49, "not_covered": 20, "call": 18, "lawyer": 4}
    review = [it for it in d["work_items"] if it["lane"] == "review"]
    assert all(it["sub_lane"] for it in review) and not any(it["sub_lane"] for it in d["work_items"]
                                                             if it["lane"] != "review")
    order = list(dict.fromkeys(it["sub_lane"] for it in review))
    assert order == ["confirm_link", "questions", "not_covered", "call", "lawyer"]
    # Precedence: every lawyer letter is in 5e, every not-covered item outside 5e is in 5c.
    assert all(it["sub_lane"] == "lawyer" for it in review if any(x["kind"] == "lawyer_response" for x in it["deadlines"]))


def test_unconfirmed_links_never_go_out_unseen():
    """P10 (D-11): 11 items have a link found by one identifier only; none is in the batch, 3 are in 5a,
    each has the action "confirm link", and each customer message carries the gate flag."""
    d = data()
    gated = [it for it in d["work_items"] if it["unconfirmed_links"]]
    assert len(gated) == 11
    assert Counter(it.get("sub_lane") or it["lane"] for it in gated) == Counter(
        {"questions": 4, "safety": 3, "confirm_link": 3, "not_covered": 1})
    assert d["summary"]["lanes"]["batch"]["work_items"] == 58
    for it in gated:
        assert any(a["type"] == "confirm_link" for a in it["actions"])
        for m in it["suggested_messages"]:
            if m["to"] == "customer":
                assert m["check"]["flags"][0]["id"] == "LINK_UNCONFIRMED" and not m["check"]["auto_send_eligible"]
    assert d["summary"]["suggested_customer_replies"]["with_block_flags"] == 0
    assert d["summary"]["suggested_customer_replies"]["gated_until_link_confirmed"] == 11


def test_every_deadline_says_where_it_comes_from():
    """P11: 218 deadlines, each with a source (type, field or record, quote) and a one-line why; R7 is computed,
    the injury and rental deadlines are mixed, the others come from a text."""
    d = data()
    deadlines = [x for it in d["work_items"] for x in it["deadlines"]]
    assert len(deadlines) == 218
    kinds = {"reply_sla": "computed", "personenschaden_handover": "mixed", "rental_limit": "mixed",
             "repair_approval": "text", "lawyer_response": "text", "payout_promise": "text", "text_deadline": "text"}
    for x in deadlines:
        assert x["source"]["type"] == kinds[x["kind"]] and x["source"]["from"] and x["why"], x
        assert (x["source"]["quote"] is None) == (x["source"]["type"] == "computed"), x
    # Every claim has its next deadline with the same fields; merged duplicates show their work item's.
    claims = d["claims"].values()
    assert sum(1 for c in claims if c["next_due"] and c["next_due"]["via_work_item"]) == 21
    assert all(c["next_due"]["why"] for c in claims if c["next_due"])


def test_deadlines_csv_has_one_row_per_deadline():
    """P11: output/deadlines.csv lists every deadline with its source, readable in any spreadsheet."""
    import csv
    with tempfile.TemporaryDirectory() as tmp:
        run(INPUT, out_dir=tmp)
        with open(Path(tmp) / "deadlines.csv", encoding="utf-8") as fh:
            rows = list(csv.DictReader(fh))
    assert len(rows) == 218 and all(r["why"] and r["source_type"] for r in rows)
