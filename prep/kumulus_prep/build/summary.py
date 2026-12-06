"""The counts in ``summary`` of kumulus_data.json: what the screens and the report show as numbers.

    queue                        270 claims -> 249 work items: duplicates, links, plates, orphan messages
    lanes                        work items, claims and storm items per lane
    storm_coverage               storm items per cover (Teilkasko, Vollkasko, Haftpflicht)
    pending_drafts               the AI drafts waiting to be sent: verdicts and flags
    suggested_customer_replies   our replies: how many pass every check, need Lena, carry a block flag
    question_clusters            the same question from many customers (answer once)
"""

from __future__ import annotations

from collections import Counter

from ..replies import INTENT_ANSWERS
from ..util import iso


def _is_storm_claim(c: dict, storm: dict) -> bool:
    """True for a claim of the storm event (same event type and date)."""
    return c["event_type"] == storm["event_type"] and iso(c["event_date"]) == storm["event_date"]


def queue_summary(ds, rules: dict, matches: dict, orphan_links: list[dict], groups: list, items: list[dict]) -> dict:
    """The queue clean-up the tool did before 08:00 (claims to work items)."""
    storm = rules["storm"]
    storm_items = [it for it in items if it["storm"]]
    return {
        "claims": len(ds.claims),
        "storm_claims": sum(1 for c in ds.claims.values() if _is_storm_claim(c, storm)),
        "pre_storm_claims": sum(1 for c in ds.claims.values() if not _is_storm_claim(c, storm)),
        "work_items": len(items),
        "storm_damage_events": len(storm_items),
        "duplicate_groups": sum(1 for g in groups if g.duplicates),
        "duplicate_claims_merged": sum(len(g.duplicates) for g in groups),
        "policies_linked_by_tool": sum(1 for m in matches.values() if m.method == "matched"),
        "policy_link_confidence": dict(Counter(m.confidence for m in matches.values() if m.method == "matched")),
        "policies_unresolved": sum(1 for m in matches.values() if m.method == "unresolved"),
        "plate_corrections": sum(1 for m in matches.values() if m.plate_discrepancy),
        "orphan_messages": len(orphan_links),
        "orphan_messages_linked": sum(1 for link in orphan_links if link["claim_id"]),
    }


def lane_summary(rules: dict, items: list[dict]) -> dict:
    """Per lane, in the work plan's order: label, work items, claims and storm items; review per sub-step."""
    storm_items = [it for it in items if it["storm"]]
    out = {lane: {"label": rules["lanes"]["labels"][lane],
                  "work_items": sum(1 for it in items if it["lane"] == lane),
                  "claims": sum(len(it["claim_ids"]) for it in items if it["lane"] == lane),
                  "storm_work_items": sum(1 for it in storm_items if it["lane"] == lane)}
           for lane in rules["lanes"]["order"]}
    # Steps 5a-5e (P3).
    subs = rules["lanes"]["review_sub_lanes"]
    out["review"]["sub_lanes"] = {s: {"label": subs["labels"][s],
                                      "work_items": sum(1 for it in items if it.get("sub_lane") == s)}
                                  for s in subs["order"]}
    return out


def drafts_summary(items: list[dict]) -> dict:
    """The pending AI drafts: verdicts, how often each flag fires, storm drafts that confirm cover (R1)."""
    pending = [d for it in items for d in it["ai_drafts"]]
    return {
        "total": len(pending),
        "verdicts": dict(Counter(d["verdict"] for d in pending)),
        "flag_counts": dict(Counter(f["id"] for d in pending for f in d["flags"]).most_common()),
        "storm_drafts_confirming_cover": sum(
            1 for it in items if it["storm"] for d in it["ai_drafts"]
            if any(f["id"].startswith("COVER") for f in d["flags"])),
    }


def replies_summary(items: list[dict]) -> dict:
    """Our suggested customer replies: how many pass every check, need Lena, carry a block flag (should be 0).

    A gate flag (LINK_UNCONFIRMED) is not a problem of the text; those replies are counted separately.
    """
    customer_msgs = [m for it in items for m in it["suggested_messages"] if m["to"] == "customer"]
    return {
        "total": len(customer_msgs),
        "auto_send_eligible": sum(1 for m in customer_msgs if m["check"]["auto_send_eligible"]),
        "need_lena": sum(1 for m in customer_msgs if m["needs_lena"]),
        # A resend of Lena's own text is hers; its flags are not ours to fix.
        "with_block_flags": sum(1 for m in customer_msgs if m.get("origin") != "resend_of_lena_message"
                                and any(f["severity"] == "block" and not f.get("gate") for f in m["check"]["flags"])),
        "gated_until_link_confirmed": sum(1 for m in customer_msgs
                                          if any(f["id"] == "LINK_UNCONFIRMED" for f in m["check"]["flags"])),
        "resends_of_lena_text": sum(1 for m in customer_msgs if m.get("origin") == "resend_of_lena_message"),
    }


def question_clusters(items: list[dict], rules: dict) -> list[dict]:
    """Same question, many customers: Lena answers once, the answer goes into every reply. Largest first."""
    labels = {i["id"]: i["label"] for i in rules["intents"]}
    clusters: dict[str, list] = {}
    for it in items:
        for intent in it.get("open_questions", []):
            clusters.setdefault(intent["id"], []).append({"work_item_id": it["id"], "evidence": intent["evidence"]})
    out = [{"intent": k, "label": labels.get(k, k), "count": len(v), "hint": INTENT_ANSWERS.get(k, ("", ""))[1],
            "work_items": v} for k, v in clusters.items()]
    return sorted(out, key=lambda c: -c["count"])
