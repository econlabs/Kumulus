"""What is known about one work item before the lane is decided, computed once and passed around.

``ItemFacts`` bundles the signals, the deadlines sorted by kind, the statuses of the claims, orphan replies,
cover and the open questions, plus the ages that the follow-up rules compare with config.yaml (I17):

    unread_days   Lena's last app message was never opened by the customer
    silent_days   the customer hasn't answered Lena's (read or e-mailed) question
    invoice_days  an invoice arrived and nobody paid and closed the claim
    stale_days    nothing happened on the claim (waiting on Dekra or a workshop)
    dekra_pending the status says in_review, but Lena's last message says Dekra will get in touch
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from .. import replies
from ..util import matches_any, parse_ts


@dataclass
class ItemFacts:
    """Facts about one work item that the lane decision, the messages and the actions all use."""
    sig: dict                 # signals: what the customer told us (signals.extract_signals)
    deadlines: list[dict]     # every deadline of the item
    hard_now: list[dict]      # hard deadlines due today or already overdue (step 1)
    lawyer: list[dict]        # lawyer letters (Anspruchsschreiben) with their response deadline
    payout: list[dict]        # payouts Lena promised that are overdue
    sla: dict | None          # the reply deadline (R7), if any
    statuses: dict            # claim id -> status, for every claim of the item
    orphans: list[dict]       # customer replies that only the tool could link (sent to noreply@)
    is_storm: bool            # the claim belongs to the hailstorm of 13 July
    has_policy: bool          # a policy is linked (from the export or by the tool)
    cov: dict                 # cover check: does the policy cover the event, deductible, mobility
    questions: list[dict]     # open questions (storm claims only)
    lena_intents: list[dict]  # the questions only Lena can answer (all but "please call me")
    last_out: dict            # Lena's last outbound message, or {}
    unread_days: int | None
    silent_days: int | None
    invoice_days: int | None
    stale_days: int
    dekra_pending: bool


def collect_facts(ds, g, sig: dict, deadlines: list[dict], cov: dict, statuses: dict, orphans: list[dict],
                  is_storm: bool, pol: dict | None, rules: dict, now: datetime) -> ItemFacts:
    """Compute the facts of one claim group as of ``now``."""
    # Deadlines by kind: what is due now, what a lawyer or Lena's own promise set, the reply deadline.
    hard_now = [d for d in deadlines if d["hard"] and d["state"] in ("today", "overdue")]
    lawyer = [d for d in deadlines if d["kind"] == "lawyer_response"]
    payout = [d for d in deadlines if d["kind"] == "payout_promise" and d["state"] == "overdue"]
    sla = next((d for d in deadlines if d["kind"] == "reply_sla"), None)

    # Open questions are answered in the storm reply; older claims get a personal answer instead.
    questions = replies.open_questions(sig, pol, cov, rules) if is_storm else []
    lena_intents = [i for i in questions if i["id"] != "callback"]

    last_out = sig.get("last_outbound") or {}
    # Lena asked something in the app, the customer never opened it, and nothing came back.
    unread_days = None
    if last_out and last_out.get("channel") == "app" and not last_out.get("read_at") \
            and "waiting_on_customer" in statuses.values() and not sig["unanswered_count"]:
        unread_days = (now - parse_ts(last_out["at"])).days
    # Days since anything happened on any claim of the item.
    last_activity = max(ds.claims[c]["last_activity_at"] for c in g.members)
    stale_days = (now - last_activity).days

    # Review points 5-7 (6 Dec, I17): older claims that would otherwise sit in "nothing to do".
    # An invoice that nobody acted on: received, no message from Lena after it, claim not closed.
    invoice_at = sig["docs"].get("invoice")
    lena_after_invoice = bool(invoice_at and last_out.get("at") and last_out["at"] > invoice_at)
    invoice_days = ((now - parse_ts(invoice_at)).days
                    if invoice_at and not lena_after_invoice and "closed" not in statuses.values()
                    and any(s in ("payout_pending", "waiting_on_shop", "in_review") for s in statuses.values())
                    else None)
    # The customer has read Lena's question (or got it by e-mail) and hasn't answered.
    silent_days = None
    if last_out and not sig["unanswered_count"] and "waiting_on_customer" in statuses.values() \
            and (last_out.get("channel") != "app" or last_out.get("read_at")):
        silent_days = (now - parse_ts(last_out["at"])).days
    # in_review, but Lena's last message promised that Dekra will get in touch: really waiting on Dekra.
    dekra_pending = ("in_review" in statuses.values() and
                     matches_any(rules["signals"]["dekra_pending"], last_out.get("body")))

    return ItemFacts(sig=sig, deadlines=deadlines, hard_now=hard_now, lawyer=lawyer, payout=payout, sla=sla,
                     statuses=statuses, orphans=orphans, is_storm=is_storm, has_policy=bool(g.policy_id), cov=cov,
                     questions=questions, lena_intents=lena_intents, last_out=last_out, unread_days=unread_days,
                     silent_days=silent_days, invoice_days=invoice_days, stale_days=stale_days,
                     dekra_pending=dekra_pending)
