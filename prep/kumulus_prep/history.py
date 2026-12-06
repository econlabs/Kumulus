"""Lena's pre-storm handling of AI drafts as ground truth: what did she change, and would our checks have caught it?"""

from __future__ import annotations

from collections import Counter

from .checks import check_draft, classify, draft_context, verdict
from .linking import PolicyMatch
from .loader import Dataset
from .signals import extract_signals


def evaluate_history(ds: Dataset, matches: dict[str, PolicyMatch], rules: dict) -> dict:
    handled = sorted((d for d in ds.drafts.values() if d["status"] != "pending"), key=lambda d: d["created_at"])
    rows = []
    for d in handled:
        sig = extract_signals(ds, [d["claim_id"]], matches, rules, until=d["created_at"])
        ctx = draft_context(ds, d["claim_id"], None, matches, sig, rules, now=d["created_at"],
                            reply_channel=d.get("reply_channel"))
        flags = check_draft(d["draft_text"], ctx, rules)
        v = verdict(flags, classify(d["draft_text"], rules), rules)
        removed = []
        if d["status"] == "edited" and d.get("sent_text"):
            after = {f["id"] for f in check_draft(d["sent_text"], ctx, rules)}
            removed = sorted({f["id"] for f in flags} - after)
        rows.append({
            "draft_id": d["draft_id"], "claim_id": d["claim_id"], "event_type": ds.claims[d["claim_id"]]["event_type"],
            "lena_action": d["status"], "lena_changed": d["status"] in ("edited", "discarded"),
            "flagged": v["verdict"] != "ok", "verdict": v["verdict"], "category": v["category"],
            "flags": [f["id"] for f in flags], "flags_removed_by_lena": removed,
        })

    def count(pred):
        return sum(1 for r in rows if pred(r))

    confusion = {
        "flagged_and_changed": count(lambda r: r["flagged"] and r["lena_changed"]),
        "flagged_but_sent_unchanged": count(lambda r: r["flagged"] and not r["lena_changed"]),
        "not_flagged_but_changed": count(lambda r: not r["flagged"] and r["lena_changed"]),
        "not_flagged_and_unchanged": count(lambda r: not r["flagged"] and not r["lena_changed"]),
    }
    changed = count(lambda r: r["lena_changed"])
    unchanged = len(rows) - changed
    status_counts = Counter(r["lena_action"] for r in rows)
    removed_counts = Counter(f for r in rows for f in r["flags_removed_by_lena"])
    discard_reasons = Counter(f for r in rows if r["lena_action"] == "discarded" for f in r["flags"])
    unchanged_categories = Counter(r["category"] for r in rows if r["lena_action"] == "sent_unchanged")

    return {
        "handled_drafts": len(rows),
        "status_counts": dict(status_counts),
        "unchanged_rate": round(status_counts.get("sent_unchanged", 0) / len(rows), 3) if rows else None,
        "checker_vs_lena": confusion,
        "recall_on_lena_changes": round(confusion["flagged_and_changed"] / changed, 3) if changed else None,
        "clean_rate_on_unchanged": round(confusion["not_flagged_and_unchanged"] / unchanged, 3) if unchanged else None,
        "flags_removed_by_lena_edits": dict(removed_counts.most_common()),
        "flags_on_discarded_drafts": dict(discard_reasons.most_common()),
        "categories_sent_unchanged": dict(unchanged_categories.most_common()),
        "mismatches": [r for r in rows if r["flagged"] != r["lena_changed"]],
        "rows": rows,
    }
