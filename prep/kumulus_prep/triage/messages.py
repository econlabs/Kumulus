"""The suggested messages of a work item, each checked like an AI draft, with how Lena approves it.

Which messages depend on the lane: step 1 gets the messages its hard deadline needs (internal handovers
first, then the customer), an overdue item gets a reply to what the customer sent (or, for a payout Lena
promised that is late, a reply about the transfer, I32), a storm item gets the storm reply (or the "not
covered" reply), and an unopened app message gets a resend by e-mail.

One rule holds for every lane (R7, 7 Dec): a customer who is owed a reply gets one prepared. Before, the lanes
alone decided, so a case whose lane has no reply of its own (a lawyer letter in step 5e, for example) showed an
overdue R7 deadline and "nothing to send".

Every message to the customer is checked with the same rules as the AI drafts. The approval mode says how
it goes out: ``batch`` (every check passes, approved with the others), ``check_and_send`` (Lena reads it
first) or ``fill_in`` (it has [[LENA: ...]] parts only a person can write).
"""

from __future__ import annotations

from datetime import datetime

from .. import replies
from ..checks import check_draft, classify, draft_context, strip_resend_r1_flags, verdict
from ..util import parse_ts
from .situation import Situation


def suggested_messages(facts: dict, item: dict, f: Situation, lane: str, rules: dict) -> list[dict]:
    """The messages to prepare for this item, unchecked (Stage B: from the case facts and the situation)."""
    msgs = []
    if lane == "today":
        for d in f.hard_now:
            if d["kind"] == "repair_approval":
                msgs += replies.approval_messages(item, d)
            elif d["kind"] == "personenschaden_handover":
                msgs += replies.injury_messages(item, d)
            elif d["kind"] == "rental_limit":
                msgs += replies.rental_messages(item, d)
    elif lane == "overdue" and f.payout and not f.orphans:
        # I32: the transfer Lena promised is late: say what was promised and let Lena fill in what happened.
        msgs.append(replies.late_payout_reply(item, facts["lena"]["payout_promises"]))
    elif lane == "overdue":
        # Reply to everything the customer sent after Lena's last message (or to the orphan replies).
        msgs.append(replies.follow_up_reply(item, _waiting_customer_messages(facts, f), rules))
    elif lane == "safety" and not f.is_storm:
        # Older car that must not be driven (do_not_drive_first): keep the overdue/resend wording when it
        # applies, otherwise a short R5-only message (workshop/Klarsicht still silent, …).
        if f.unread_days is not None:
            resend = replies.resend_reply(item)
            if resend:
                msgs.append(resend)
            else:
                msgs.append(replies.older_safety_reply(item))
        elif f.orphans:
            msgs.append(replies.follow_up_reply(item, f.orphans, rules))
        else:
            waiting = _waiting_customer_messages(facts, f)
            if waiting:
                msgs.append(replies.follow_up_reply(item, waiting, rules))
            else:
                msgs.append(replies.older_safety_reply(item))
    elif f.is_storm and lane in ("review", "safety", "batch"):
        msgs.append(replies.not_covered_reply(item, rules) if f.cov["covers_event"] is False
                    else replies.storm_reply(item, rules))
    elif lane == "follow_up" and f.unread_days is not None:
        m = replies.resend_reply(item)
        if m:
            msgs.append(m)
    # R7 in every lane: an open reply deadline means the customer is owed a reply, so one is prepared, whatever
    # the lane. Closed cases owe nothing more.
    if not item.get("closed") and not any(m["to"] == "customer" for m in msgs) and _reply_owed(item):
        waiting = _waiting_customer_messages(facts, f)
        if waiting:
            msgs.append(replies.follow_up_reply(item, waiting, rules))
    return msgs


def _reply_owed(item: dict) -> bool:
    """True if an R7 reply deadline is still open on the item (deadlines Lena met are already removed, P18)."""
    return any(d["kind"] == "reply_sla" for d in item["deadlines"])


def _waiting_customer_messages(facts: dict, f: Situation) -> list[dict]:
    """Customer messages still waiting for a reply: orphan links, or anything after Lena's last outbound."""
    if f.orphans:
        return f.orphans
    last_at = parse_ts(f.last_out["at"]) if f.last_out else None
    return [m for cid in facts["case"]["members"] for m in facts["records"]["messages"][cid]
            if m["from_customer"] and not (last_at and m["sent_at"] <= last_at)]


def check_messages(facts: dict, msgs: list[dict], sig: dict, deadlines: list[dict], lane: str,
                   rules: dict, now: datetime, gate: dict | None = None) -> None:
    """Check every customer message in place and set its ``check`` and ``approval_mode``.

    Internal messages and messages to third parties carry no customer-facing promise, so they have no check.

    Args:
        gate: a block flag every customer message of this item carries until Lena acts (LINK_UNCONFIRMED,
            D-11). It is not about the text, so the app lifts it when Lena confirms the link.
    """
    for m in msgs:
        if m["internal"] or m["to"] != "customer":
            m["check"] = None
            continue
        ctx = draft_context(facts, facts["case"]["master"], sig, rules, now, m["channel"], deadlines)
        # Our own reply goes out once, on the kept claim, so the duplicate rule doesn't apply to it.
        ctx["is_duplicate"] = False
        flags = check_draft(m["text"], ctx, rules)
        # A resend quotes Lena's earlier message: R1 flags on that wording are not new promises.
        if m.get("origin") == "resend_of_lena_message":
            flags = strip_resend_r1_flags(flags)
        if gate:
            flags = [dict(gate)] + flags
        m["check"] = {"flags": flags, **verdict(flags, classify(m["text"], rules), rules, lane)}
        if m["needs_lena"]:
            m["check"]["auto_send_eligible"] = False
        # How Lena approves it: in the batch, one by one after reading, or after filling in [[LENA]] parts.
        m["approval_mode"] = ("fill_in" if m["needs_lena"] else
                              "batch" if m["check"]["auto_send_eligible"] else "check_and_send")


def auto_send_eligible(msgs: list[dict], lane: str, rules: dict) -> bool:
    """True if the autonomy policy would let the AI send this item's customer messages alone."""
    customer_msgs = [m for m in msgs if m["to"] == "customer"]
    return lane in rules["autonomy"]["auto_send_lanes"] and bool(customer_msgs) and \
        all(m["check"] and m["check"]["auto_send_eligible"] for m in customer_msgs)
