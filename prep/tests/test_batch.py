"""The batch criteria (SPEC 12.1): every 'all' criterion holds for every reply in the batch, none of them is
vacuous, and the counts the screen shows (replies per channel, merged reports) add up."""

from __future__ import annotations

import copy

from support import data  # noqa: E402  (support puts prep/ on the path)
from kumulus_prep.build.batch import TESTS  # noqa: E402


def test_every_batch_criterion_holds_for_every_batch_item():
    doc = data()
    batch = doc["summary"]["batch"]
    items = [it for it in doc["work_items"] if it["lane"] == "batch"]
    assert batch["count"] == len(items) > 0
    for c in batch["criteria"]:
        assert c["id"] in TESTS, f"no test for the criterion {c['id']}"
        if c["kind"] == "all":
            failing = [it["id"] for it in items if not TESTS[c["id"]](it, doc["rules"]["thresholds"])]
            assert not failing, f"{c['label']}: not true for {failing}"
            assert c["holds"] == batch["count"]


def test_batch_counts_add_up():
    doc = data()
    batch = doc["summary"]["batch"]
    items = [it for it in doc["work_items"] if it["lane"] == "batch"]
    assert sum(batch["by_channel"].values()) == batch["count"]
    merged = next(c for c in batch["criteria"] if c["id"] == "merged")
    assert merged["holds"] == sum(1 for it in items if it["duplicate_claim_ids"]) > 0
    assert batch["auto_send_allowed"] is ("batch" in doc["rules"]["autonomy"]["auto_send_lanes"])


def _break(it: dict, criterion: str) -> dict:
    """A copy of a batch item changed so that exactly this criterion no longer holds."""
    it = copy.deepcopy(it)
    reply = next(m for m in it["suggested_messages"] if m["to"] == "customer")
    first = next(iter(it["policy_matches"].values()))
    if criterion == "policy_linked":
        first.update(method="matched", confidence="medium")
    elif criterion == "covered":
        it["coverage_check"]["covers_event"] = False
    elif criterion == "no_glass_or_water":
        it["signals"]["water_inside"] = True
    elif criterion == "no_mirror_or_light":
        it["signals"]["glass_partial"] = True
    elif criterion == "no_person_needed":
        it["signals"]["callback_requested"] = True
    elif criterion == "no_open_question":
        reply["slots"] = [{"key": "flat_amount", "prompt": "Customer asked ..."}]
    elif criterion == "passes_every_check":
        reply["check"]["flags"] = [{"id": "AMOUNT", "severity": "warn"}]
    elif criterion == "every_text_read":
        it["signals"]["reading"] = {**(it["signals"].get("reading") or {}), "unread": ["message:MSG-1"]}
    elif criterion == "no_contradiction":
        it["consistency"] = [{"result": "conflict", "why": "two plates"}]
    return it


def test_each_criterion_rejects_an_item_that_breaks_it():
    """No criterion is vacuous: changing a batch item so that it breaks one makes exactly that test fail."""
    doc = data()
    thresholds = doc["rules"]["thresholds"]
    item = next(it for it in doc["work_items"] if it["lane"] == "batch")
    for criterion, test in TESTS.items():
        if criterion == "merged":
            continue
        assert test(item, thresholds), criterion
        assert not test(_break(item, criterion), thresholds), f"{criterion} accepts an item that breaks it"
