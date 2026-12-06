"""What the app gets from the pipeline besides the work items: keyed slots (P4), the check patterns and
question types (P6), the glossary (P7), config notes, and the confirmed net amounts (P9)."""

from __future__ import annotations

import re
from collections import Counter

from support import data  # noqa: E402  (support puts prep/ on the path)


def test_question_slots_are_keyed_and_match_the_clusters():
    """P4: every open question becomes a slot keyed by its type in the template; the count per key equals the
    cluster size. (A Claude text may answer a question directly; its template is kept as template_text.)"""
    d = data()
    keys = Counter(m_.group(1) for it in d["work_items"] for m in it["suggested_messages"]
                   for m_ in re.finditer(r"\[\[LENA#([a-z_]+):", m.get("template_text") or m["text"]))
    assert dict(keys) == {c["intent"]: c["count"] for c in d["summary"]["question_clusters"]}
    # What answer once fills today: the keyed slots in the current texts, per cluster.
    for c in d["summary"]["question_clusters"]:
        assert c["open_slots"] == sum(1 for it in d["work_items"] for m in it["suggested_messages"]
                                      for s in m["slots"] if s["key"] == c["intent"])
    for it in d["work_items"]:
        for m in it["suggested_messages"]:
            # The slots list mirrors the text: one entry per [[LENA ...]] part, in order.
            assert len(m["slots"]) == m["text"].count("[[LENA")


def test_rules_for_the_app_are_exported():
    """P6, P7: the live checks, the glossary and How it works read the same rules as the pipeline."""
    rules = data()["rules"]
    for key in ("checks", "intents", "glossary", "reading", "matching", "thresholds", "config"):
        assert key in rules, key
    assert rules["config"]["notes"]["remind_customer_after_days"].startswith("the customer hasn't answered")


def test_every_german_term_on_screen_has_a_glossary_entry():
    """P7: German words in what the screens show (tags, titles, reasons, coverage, actions) are in the glossary."""
    d = data()
    terms = {t["term"] for t in d["rules"]["glossary"]["terms"]}
    shown = []
    for it in d["work_items"]:
        shown += it["tags"] + it["reasons"] + [it["coverage_line"], it["headline"]]
        shown += [a["text"] for a in it["actions"]] + [x["title"] for x in it["deadlines"]]
        shown += [e["title"] for e in it["rule_checks"]]
    german = re.compile(r"\b[A-ZÄÖÜ][a-zäöüß]*(?:pflicht|kasko|schaden|freigabe|schreiben|bescheinigung|beteiligung|"
                        r"versicherung|skizze|inspektion|rat|anschlag)\b")
    found = {m.group(0) for text in shown if text for m in german.finditer(text)}
    assert found and found <= terms, found - terms


def test_repair_approval_says_both_amounts_are_net():
    """P9: the net amounts are confirmed; no assumption is left on the deadline."""
    (d,) = [x for x in data()["deadlines"] if x["kind"] == "repair_approval"]
    assert "both net (confirmed)" in d["detail"] and "assumption" not in d
