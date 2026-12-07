"""``build_work_items``: the two stages of the triage for every claim group, and the ranked work items.

Stage A, structure (facts/): for every group the export is read once into its case facts: the case, the policy,
what the customer told us, what Lena, workshops and lawyers wrote, rentals, amounts, the AI reading. Nothing is
decided there.

Stage B, judge (``judge_case``): every decision reads the case facts only, in this order (each step lives in its
own module of this package):

    1. deadlines                      every deadline, from the facts (deadlines/), plus what only the AI reading
                                      found (reading.py)
    2. situation                      cover, statuses, orphan replies, follow-up ages (situation.py)
    3. AI drafts                      check every pending draft (drafts.py)
    4. lane and reasons               the work-plan step (lanes.py), the reading's overrides and conflicting
                                      sources (reading.py, consistency/), the policy-link gate and the review
                                      sub-step (sub_lanes.py)
    5. messages                       suggested messages, checked, with their approval mode (messages.py)
    6. actions and presentation       steps for Lena, tags, headline, timeline (actions.py, presentation.py)

With ``--workspace`` (P18), Lena's own work counts too: deadlines she met (step 1), links she confirmed and
cases she closed (step 4), and a hold, which moves the finished item to follow-up until its date.

Each item keeps its case facts (``case_facts``) for the steps after the triage (Claude's texts, the handbook
ledger, the export). Finally all items are sorted into the work plan's order (ordering.py).
"""

from __future__ import annotations

from datetime import datetime

from ..checks import coverage_context
from ..consistency import check_item
from ..consistency.run import counts as consistency_counts
from ..deadlines import detect_deadlines
from ..facts import build_all_case_facts, claim_messages
from ..linking import ClaimGroup, PolicyMatch
from ..loader import Dataset
from ..replies import policy_request_reply
from ..util import WorkCalendar, iso
from .actions import actions_for
from .drafts import check_pending_drafts
from .lanes import decide_lane
from .messages import auto_send_eligible, check_messages, suggested_messages
from .ordering import rank_items
from .presentation import (attention, coverage_line, customer_contact, headline, next_deadlines, reply_channel,
                           tags_for, timeline)
from .reading import add_reading_findings, apply_conflicts_to_lane, apply_reading_to_lane
from .situation import assess_situation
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
    # Stage A: the case facts of every group (facts/). The only step of the triage that reads the export.
    cases = build_all_case_facts(ds, groups, matches, orphan_links, rules, now)
    # Stage B: every decision on the case facts alone.
    items = [judge_case(facts, rules, cal, now) for facts in cases]
    rank_items(items, rules["lanes"]["order"], rules["lanes"]["review_sub_lanes"]["order"])
    return items


def judge_case(facts: dict, rules: dict, cal: WorkCalendar, now: datetime) -> dict:
    """Stage B for one case: the work item (not yet ranked), decided on its case facts alone."""
    case, records, sig = facts["case"], facts["records"], facts["customer"]
    master, pol, links, ws = records["claims"][case["master"]], facts["policy"], records["links"], records["workspace"]

    # 1. Every deadline, then what only the AI reading found. P18: a handover or message of Lena's that names a
    #    deadline meets it.
    deadlines = detect_deadlines(facts, rules, cal, now)
    deadlines = add_reading_findings(facts, deadlines, sig, now)
    deadlines, met = deadlines_met(ws, case["members"], deadlines)

    # 2. Cover, pending AI drafts, reply channel -> the situation of the case.
    cov = coverage_context(master, pol, rules)
    pending = [d for c in case["members"] for d in records["drafts"][c] if d["status"] == "pending"]
    channel = reply_channel(facts, pending)
    f = assess_situation(facts, deadlines, cov, rules, now)

    # 3. Check every pending AI draft.
    draft_results = check_pending_drafts(facts, sig, rules, now, deadlines, pending)

    # 4. The lane and its reasons; the AI reading may then move the item to review; a policy link that
    #    needs confirming keeps a reply out of the batch; review items get their sub-step (4a-4e).
    lane, reasons = decide_lane(f, rules, now)
    lane = apply_reading_to_lane(lane, reasons, sig, deadlines, f.hard_now, rules)
    # P14: sources that contradict each other keep the item out of the batch.
    consistency = check_item(facts, sig, deadlines, cov, rules)
    lane = apply_conflicts_to_lane(lane, reasons, consistency)
    # P18: links Lena confirmed need no confirming; a case she closed needs nothing more.
    unconfirmed = [c for c in unconfirmed_links(facts, rules) if c not in confirmed_links(ws)]
    lane, sub_lane = assign_sub_lane(lane, reasons, f, unconfirmed, links, rules)
    last_inbound = last_inbound_at(claim_messages(facts), now) if ws else None
    lane, sub_lane, closed = apply_closed(ws, case["members"], lane, sub_lane, reasons, last_inbound)

    item = {
        "id": case["group_id"], "master_claim_id": case["master"], "claim_ids": case["members"],
        "duplicate_claim_ids": case["duplicates"], "duplicate_reason": case["duplicate_reason"],
        "split_note": case["split_note"], "storm": case["storm"],
        "event_type": case["event_type"], "event_date": iso(case["event_date"]),
        "opened_at": iso(case["opened_at"]), "member_channels": case["channels"],
        "statuses": case["statuses"], "location": case["location"], "district": case["district"],
        "master_claim": master, "policy_row": pol, "coverage_check": cov,
        "reply_channel": channel, "signals": sig, "deadlines": deadlines, "deadlines_met": met, "closed": closed,
        "lane": lane, "sub_lane": sub_lane, "reasons": reasons, "open_questions": f.questions,
        "consistency": [e for e in consistency if e["result"] != "ok"],
        "consistency_counts": consistency_counts(consistency),
    }
    item["customer"] = customer_contact(facts, pol, channel)

    # 5. Suggested messages, each checked like an AI draft. A case with a link to confirm also gets the reply
    #    for the case that Lena rejects the link: ask for the policy number, to the contact the customer gave (I18).
    msgs = suggested_messages(facts, item, f, lane, rules)
    check_messages(facts, msgs, sig, deadlines, lane, rules, now,
                   gate=link_gate_flag(unconfirmed, links) if unconfirmed else None)
    rejected_reply = None
    if unconfirmed:
        rejected_reply = policy_request_reply(item, customer_contact(facts, None, channel))
        check_messages(facts, [rejected_reply], sig, deadlines, lane, rules, now)
    item["link_rejected_reply"] = rejected_reply

    # 6. Actions and the fields for the screen.
    actions = actions_for(facts, f, lane, msgs, draft_results, item["customer"], unconfirmed)
    next_due, next_hard = next_deadlines(deadlines)
    item.update({
        "lane_label": rules["lanes"]["labels"][lane],
        "sub_lane_label": rules["lanes"]["review_sub_lanes"]["labels"][sub_lane] if sub_lane else None,
        "unconfirmed_links": unconfirmed,
        "headline": headline(master, sig),
        "coverage_line": coverage_line(pol, cov), "tags": tags_for(facts, sig, cov, f.lawyer),
        "actions": actions,
        "ai_drafts": list(draft_results.values()), "suggested_messages": msgs,
        "auto_send_eligible": auto_send_eligible(msgs, lane, rules), "next_due": next_due, "next_hard_due": next_hard,
        "attention": attention(sig, now),
        "policy_matches": {c: links[c].to_json() for c in case["members"]},
        "timeline": timeline(facts, draft_results),
    })

    # P18: on hold, the case leaves its step until the date; its messages stay prepared for that step.
    hold = hold_overlay(ws, case["members"], lane, sub_lane, reasons, deadlines, last_inbound, now, rules)
    item["on_hold"] = hold
    if hold:
        item.update({"lane": "follow_up", "lane_label": rules["lanes"]["labels"]["follow_up"],
                     "sub_lane": None, "sub_lane_label": None})
    # The case facts stay with the item for Claude's texts, the handbook ledger and the export (popped there).
    item["case_facts"] = facts
    return item
