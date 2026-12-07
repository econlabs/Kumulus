"""Assemble the JSON document the app loads (``kumulus_data.json``, data contract in SPEC 7.2).

    meta            snapshot, workday start, handler, storm, versions, config sections, source files
    rules           handbook texts, thresholds (from config.yaml), autonomy policy, lanes, cover logic, check
                    patterns and question types (P6), matching weights, reading schema, glossary (P7)
    summary         the counts (summary.py), the batch criteria (batch.py), the handbook ledger totals and Lena's baseline
    deadlines       the hard deadlines and the overdue replies and payouts, by due time
    work_items      the ranked work items, each with its case facts (``facts``, SPEC I29) and its handbook ledger
    claims          every claim with its work item, duplicate-of and policy link
    policies        every policy
    orphan_messages how each message without a claim was linked
    lena_history    Lena's pre-storm handling of AI drafts, compared with the checks
"""

from __future__ import annotations

from collections import Counter
from datetime import date, datetime

from .. import __version__, consistency, handbook
from ..facts import facts_for_json
from ..util import iso
from .batch import batch_summary
from .summary import drafts_summary, lane_summary, queue_summary, question_clusters, replies_summary

# The sections of the rules the app needs: handbook texts, numbers and switches, autonomy, lanes, cover logic,
# the check patterns and question types (live checks, P6), matching weights, the reading schema and the glossary (P7).
_EXPORTED_RULES = ("handbook", "thresholds", "autonomy", "lanes", "coverage", "checks", "intents", "intent_handling",
                   "matching", "reading", "glossary", "config", "workspace")

# Lena's baseline: which keys of the history evaluation go into the summary.
_BASELINE_KEYS = ("handled_drafts", "status_counts", "unchanged_rate", "checker_vs_lena", "recall_on_lena_changes",
                  "clean_rate_on_unchanged", "flags_removed_by_lena_edits", "flags_on_discarded_drafts",
                  "categories_sent_unchanged")


def json_default(value):
    """JSON fallback: dates as ISO strings, sets as sorted lists."""
    if isinstance(value, (datetime, date)):
        return iso(value)
    if isinstance(value, set):
        return sorted(value)
    raise TypeError(f"Not JSON serialisable: {type(value)}")


def plain(row: dict | None) -> dict | None:
    """A loader row with its dates as ISO strings (None stays None)."""
    return {k: (iso(v) if isinstance(v, (datetime, date)) else v) for k, v in row.items()} if row else None


def _work_items_for_json(items: list[dict], rules: dict) -> list[dict]:
    """The work items as exported: loader rows replaced by plain dicts, the case facts as JSON (I29), the
    handbook ledger added (P15), judged on those facts."""
    work_items = []
    for it in items:
        it = dict(it)
        master = it.pop("master_claim")
        pol = it.pop("policy_row")
        it["policy"] = plain(pol)
        it["master_claim_status"] = master["status"]
        it["facts"] = facts_for_json(it.pop("case_facts"))
        it["rule_checks"] = handbook.evaluate(it, rules)
        work_items.append(it)
    return work_items


def claim_next_due(claim_id: str, item: dict) -> dict | None:
    """The next deadline of one claim, with its rule, source and why (P11).

    A claim's own earliest deadline; a merged duplicate has none of its own (it gets one reply, on the kept
    claim), so it shows the work item's next deadline, marked ``via_work_item``.
    """
    own = [d for d in item["deadlines"] if d["claim_id"] == claim_id]
    d = min(own, key=lambda x: x["due_at"]) if own else item["next_due"]
    if not d:
        return None
    return {"due_at": d["due_at"], "kind": d["kind"], "rule": d["rule"], "hard": d["hard"], "why": d["why"],
            "source": d["source"], "via_work_item": not own}


def _deadline_list(items: list[dict]) -> list[dict]:
    """The deadlines worth a marker on a timeline: every hard one, plus overdue replies and payouts."""
    return sorted(
        ({**d, "work_item_id": it["id"], "lane": it["lane"], "customer": it["customer"]["name"]}
         for it in items for d in it["deadlines"]
         if d["hard"] or (d["kind"] in ("reply_sla", "payout_promise") and d["state"] == "overdue")),
        key=lambda d: d["due_at"])


def assemble(ds, rules: dict, now: datetime, matches: dict, orphan_links: list[dict], groups: list,
             items: list[dict], history: dict) -> dict:
    """Build the whole document from the run's results (see the module docstring for the keys)."""
    storm = rules["storm"]
    by_claim_group = {c: g.group_id for g in groups for c in g.members}
    masters = {g.group_id: g.master for g in groups}
    work_items = _work_items_for_json(items, rules)

    summary = {
        "queue": queue_summary(ds, rules, matches, orphan_links, groups, items),
        "lanes": lane_summary(rules, items),
        "storm_coverage": dict(Counter(it["coverage_check"]["coverage"] for it in items if it["storm"])),
        "pending_drafts": drafts_summary(items),
        "suggested_customer_replies": replies_summary(items),
        "question_clusters": question_clusters(items, rules),
        "batch": batch_summary(work_items, rules),
        "handbook_checks": handbook.summarize(work_items),
        "consistency": consistency.summarize(items),
        "lena_baseline": {k: history[k] for k in _BASELINE_KEYS},
    }

    # Every claim with its work item, the claim it duplicates (if merged), its policy link and its next deadline.
    items_by_id = {it["id"]: it for it in items}
    claims = {}
    for cid, c in ds.claims.items():
        row = plain(c)
        gid = by_claim_group[cid]
        row.update({"work_item_id": gid, "duplicate_of": masters[gid] if masters[gid] != cid else None,
                    "policy_match": matches[cid].to_json(), "next_due": claim_next_due(cid, items_by_id[gid])})
        claims[cid] = row

    return {
        "meta": {
            "generator": f"kumulus_prep {__version__}", "generated_at": iso(datetime.now()),
            "source": ds.source, "rules_version": rules["version"], "config": rules["config"],
            "snapshot_at": iso(now),
            "workday_start": rules["snapshot"]["workday_start"], "handler": rules["snapshot"]["handler"],
            "timezone": rules["snapshot"]["timezone"], "storm": storm,
            "language_note": "Customer messages are English translations of German originals.",
        },
        # P6, P7: the app's live checks, glossary tooltips and How it works read the same rules as the pipeline.
        "rules": {k: rules[k] for k in _EXPORTED_RULES},
        "summary": summary,
        "deadlines": _deadline_list(items),
        "work_items": work_items,
        "claims": claims,
        "policies": {pid: plain(p) for pid, p in ds.policies.items()},
        "orphan_messages": [{**link, "sent_at": iso(link["sent_at"])} for link in orphan_links],
        "lena_history": {k: v for k, v in history.items() if k != "mismatches"},
    }
