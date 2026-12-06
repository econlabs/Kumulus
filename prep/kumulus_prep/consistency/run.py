"""``check_item`` runs every plausibility check for one work item; ``summarize`` counts them over all items."""

from __future__ import annotations

from .content import belief_vs_cover, estimate_vs_assessor, intake_vs_words, lawyer_vs_customer, rental_vs_ready
from .entry import CHECKS
from .identity import claim_vs_policy, duplicate_pairs, texts_vs_policy, voice_vs_claim
from .process import (attachments_vs_messages, event_vs_storm, photos_said_vs_files, promises_vs_status,
                      status_vs_arrived, timestamps)

RESULTS = ("ok", "info", "conflict")


def check_item(ds, g, matches, sig: dict, deadlines: list[dict], cov: dict, orphans: list[dict], pol: dict | None,
               rules: dict, brands: list[str]) -> list[dict]:
    """Every comparison for one work item, in check order (ok, info and conflict entries)."""
    out = []
    out += claim_vs_policy(ds, g, matches)
    out += voice_vs_claim(ds, g, matches, rules)
    out += intake_vs_words(ds, g, sig)
    out += event_vs_storm(ds, g, rules)
    out += duplicate_pairs(ds, g)
    out += status_vs_arrived(ds, g, sig, orphans)
    out += promises_vs_status(deadlines)
    out += lawyer_vs_customer(deadlines)
    out += belief_vs_cover(sig, cov)
    out += texts_vs_policy(ds, g, matches, brands, pol)
    out += estimate_vs_assessor(deadlines, rules["thresholds"])
    out += rental_vs_ready(deadlines)
    out += timestamps(ds, g)
    out += attachments_vs_messages(ds, g)
    out += photos_said_vs_files(ds, g)
    return out


def counts(entries: list[dict]) -> dict[str, list[int]]:
    """{check number: [ok, info, conflict]} for one item, compact enough to keep on every work item."""
    out: dict[str, list[int]] = {}
    for e in entries:
        c = out.setdefault(str(e["check"]), [0, 0, 0])
        c[RESULTS.index(e["result"])] += 1
    return out


def summarize(items: list[dict]) -> list[dict]:
    """Per check, over all work items: name, sources, ok, info, conflict, and the items with a non-ok result.

    Check 14 counts the texts checked against the facts (pending AI drafts and our suggested replies).
    """
    out = []
    for number, (name, sources) in CHECKS.items():
        if number == 14:
            texts = [d for it in items for d in it["ai_drafts"]] + \
                    [m for it in items for m in it["suggested_messages"] if m.get("check")]
            flagged = sum(1 for t in texts if (t.get("check") or t)["flags"])
            out.append({"check": 14, "name": name, "sources": sources, "ok": len(texts) - flagged, "info": 0,
                        "conflict": 0, "flagged_texts": flagged, "work_items": []})
            continue
        ok = info = conflict = 0
        affected = []
        for it in items:
            c = it["consistency_counts"].get(str(number), [0, 0, 0])
            ok, info, conflict = ok + c[0], info + c[1], conflict + c[2]
            if c[1] or c[2]:
                affected.append(it["id"])
        out.append({"check": number, "name": name, "sources": sources, "ok": ok, "info": info,
                    "conflict": conflict, "work_items": affected})
    return out
