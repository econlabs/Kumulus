"""``build_work_items``: run the triage steps for every claim group and return the ranked work items.

Per group, in this order (each step lives in its own module of this package):

    1. signals and deadlines          what the customer told us; every deadline (signals.py, deadlines.py)
    2. AI reading                     AI-only deadlines and amounts, unread texts (reading.py)
    3. facts                          cover, statuses, orphan replies, follow-up ages (facts.py)
    4. AI drafts                      check every pending draft (drafts.py)
    5. lane and reasons               the work-plan step (lanes.py), the reading's overrides and conflicting
                                      sources (reading.py, consistency/), the policy-link gate and the review
                                      sub-step (sub_lanes.py)
    6. messages                       suggested messages, checked, with their approval mode (messages.py)
    7. actions and presentation       steps for Lena, tags, headline, timeline (actions.py, presentation.py)

With ``--workspace`` (P18), Lena's own work counts too: deadlines she met (step 1), links she confirmed and
cases she closed (step 5), and a hold, which moves the finished item to follow-up until its date.

Finally all items are sorted into the work plan's order (ordering.py).
"""

from __future__ import annotations

from collections import defaultdict
from datetime import datetime

from ..checks import coverage_context
from ..consistency import check_item
from ..consistency.run import counts as consistency_counts
from ..deadlines import detect_deadlines
from ..linking import ClaimGroup, PolicyMatch
from ..loader import Dataset
from ..signals import extract_signals
from ..replies import policy_request_reply
from ..util import WorkCalendar, district_of, iso
from .actions import actions_for
from .drafts import check_pending_drafts
from .facts import collect_facts
from .lanes import decide_lane
from .messages import auto_send_eligible, check_messages, suggested_messages
from .ordering import rank_items
from .presentation import (attention, coverage_line, customer_contact, headline, next_deadlines, reply_channel,
                           tags_for, timeline)
from .reading import add_reading_findings, apply_conflicts_to_lane, apply_reading_to_lane
from .sub_lanes import assign_sub_lane, link_gate_flag, unconfirmed_links
from ..workspace import apply_closed, confirmed_links, deadlines_met, hold_overlay, last_inbound_at


def build_work_items(ds: Dataset, matches: dict[str, PolicyMatch], groups: list[ClaimGroup],
                     orphan_links: list[dict], rules: dict, cal: WorkCalendar, now: datetime) -> list[dict]:
    """Build one work item per claim group and return them sorted, with ``rank`` set.

    Args:
        ds: the loaded export (claims, policies, messages, drafts, calls) and the AI readings.
        matches: the policy link of every claim (linking.match_policies).
        groups: claims grouped by damage event, duplicates merged (linking.group_claims).
        orphan_links: messages without a claim in the export and the claim the tool linked them to.
        rules: rules.json merged with config.yaml.
        cal: working days for the deadlines.
        now: the snapshot ("as of" time).
    """
    # Orphan replies per claim, so each group finds the customer replies that went to noreply@.
    orphans_by_claim = defaultdict(list)
    for link in orphan_links:
        if link["claim_id"]:
            orphans_by_claim[link["claim_id"]].append(ds.messages[link["message_id"]])
    # Car brands of all policies, for the check "car mentioned in a text against the policy" (P14, check 10).
    brands = sorted({p["vehicle"].split()[0] for p in ds.policies.values() if p.get("vehicle")})
    items = [_work_item(ds, matches, g, orphans_by_claim, rules, cal, now, brands) for g in groups]
    rank_items(items, rules["lanes"]["order"], rules["lanes"]["review_sub_lanes"]["order"])
    return items


def _work_item(ds: Dataset, matches: dict[str, PolicyMatch], g: ClaimGroup, orphans_by_claim: dict,
               rules: dict, cal: WorkCalendar, now: datetime, brands: list[str]) -> dict:
    """Build the work item of one claim group (not yet ranked)."""
    storm = rules["storm"]
    master = ds.claims[g.master]
    pol = ds.policies.get(g.policy_id) if g.policy_id else None

    # 1-2. What the customer told us, every deadline, and what the AI reading adds.
    sig = extract_signals(ds, g.members, matches, rules, until=now)
    deadlines = detect_deadlines(ds, g, matches, sig, rules, cal, now)
    deadlines = add_reading_findings(ds, g, deadlines, sig, now)
    # P18: a handover or message of Lena's that names a deadline meets it.
    deadlines, met = deadlines_met(ds.workspace, g.members, deadlines)

    # 3. Cover, storm or not, pending AI drafts, reply channel, statuses, orphan replies -> facts.
    cov = coverage_context(ds, g.master, g.policy_id, rules)
    is_storm = master["event_type"] == storm["event_type"] and iso(master["event_date"]) == storm["event_date"]
    pending = [d for cid in g.members for d in ds.drafts_by_claim.get(cid, []) if d["status"] == "pending"]
    channel = reply_channel(ds, g, matches, pending)
    statuses = {cid: ds.claims[cid]["status"] for cid in g.members}
    orphans = [m for cid in g.members for m in orphans_by_claim.get(cid, [])]
    f = collect_facts(ds, g, sig, deadlines, cov, statuses, orphans, is_storm, pol, rules, now)

    # 4. Check every pending AI draft.
    draft_results = check_pending_drafts(ds, g, matches, sig, rules, now, deadlines, pending)

    # 5. The lane and its reasons; the AI reading may then move the item to review; a policy link that
    #    needs confirming keeps a reply out of the batch; review items get their sub-step (5a-5e).
    lane, reasons = decide_lane(f, rules, now)
    lane = apply_reading_to_lane(lane, reasons, sig, deadlines, f.hard_now, rules)
    # P14: sources that contradict each other keep the item out of the batch.
    consistency = check_item(ds, g, matches, sig, deadlines, cov, orphans, pol, rules, brands)
    lane = apply_conflicts_to_lane(lane, reasons, consistency)
    # P18: links Lena confirmed need no confirming; a case she closed needs nothing more.
    unconfirmed = [c for c in unconfirmed_links(g, matches, rules) if c not in confirmed_links(ds.workspace)]
    lane, sub_lane = assign_sub_lane(lane, reasons, f, unconfirmed, matches, rules)
    last_inbound = last_inbound_at(ds, g.members, now) if ds.workspace else None
    lane, sub_lane, closed = apply_closed(ds.workspace, g.members, lane, sub_lane, reasons, last_inbound)

    item = {
        "id": g.group_id, "master_claim_id": g.master, "claim_ids": g.members,
        "duplicate_claim_ids": g.duplicates, "duplicate_reason": g.reason, "split_note": g.split_note,
        "storm": is_storm,
        "event_type": master["event_type"], "event_date": iso(master["event_date"]),
        "opened_at": iso(min(ds.claims[c]["opened_at"] for c in g.members)),
        "member_channels": [ds.claims[c]["channel"] for c in g.members],
        "statuses": statuses, "location": master.get("location"),
        "district": district_of(master.get("location"), rules["districts"]["aliases"]),
        "master_claim": master, "policy_row": pol, "coverage_check": cov,
        "reply_channel": channel, "signals": sig, "deadlines": deadlines, "deadlines_met": met, "closed": closed,
        "lane": lane, "sub_lane": sub_lane, "reasons": reasons, "open_questions": f.questions,
        "consistency": [e for e in consistency if e["result"] != "ok"],
        "consistency_counts": consistency_counts(consistency),
    }
    item["customer"] = customer_contact(ds, g, pol, channel)

    # 6. Suggested messages, each checked like an AI draft. A case with a link to confirm also gets the reply
    #    for the case that Lena rejects the link: ask for the policy number, to the contact the customer gave (I18).
    msgs = suggested_messages(ds, g, matches, item, f, lane, rules)
    check_messages(ds, g, matches, msgs, sig, deadlines, lane, rules, now,
                   gate=link_gate_flag(unconfirmed, matches) if unconfirmed else None)
    rejected_reply = None
    if unconfirmed:
        rejected_reply = policy_request_reply(item, customer_contact(ds, g, None, channel))
        check_messages(ds, g, matches, [rejected_reply], sig, deadlines, lane, rules, now)
    item["link_rejected_reply"] = rejected_reply

    # 7. Actions and the fields for the screen.
    actions = actions_for(ds, g, matches, f, lane, msgs, draft_results, item["customer"], unconfirmed)
    next_due, next_hard = next_deadlines(deadlines)
    item.update({
        "lane_label": rules["lanes"]["labels"][lane],
        "sub_lane_label": rules["lanes"]["review_sub_lanes"]["labels"][sub_lane] if sub_lane else None,
        "unconfirmed_links": unconfirmed,
        "headline": headline(master, sig),
        "coverage_line": coverage_line(pol, cov), "tags": tags_for(g, matches, sig, cov, orphans, f.lawyer),
        "actions": actions,
        "ai_drafts": list(draft_results.values()), "suggested_messages": msgs,
        "auto_send_eligible": auto_send_eligible(msgs, lane, rules), "next_due": next_due, "next_hard_due": next_hard,
        "attention": attention(sig, now),
        "policy_matches": {c: matches[c].to_json() for c in g.members},
        "timeline": timeline(ds, g, draft_results),
    })

    # P18: on hold, the case leaves its step until the date; its messages stay prepared for that step.
    hold = hold_overlay(ds.workspace, g.members, lane, sub_lane, reasons, deadlines, last_inbound, now, rules)
    item["on_hold"] = hold
    if hold:
        item.update({"lane": "follow_up", "lane_label": rules["lanes"]["labels"]["follow_up"],
                     "sub_lane": None, "sub_lane_label": None})
    return item
