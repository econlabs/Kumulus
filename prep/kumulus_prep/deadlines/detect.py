"""``detect_deadlines``: run every rule and text detector for one claim group and sort by due time.

The detectors run in a fixed order (repair approval, injury handover, rental, lawyer, payout, reply), so
two deadlines with the same due time always come out in the same order.
"""

from __future__ import annotations

from datetime import datetime

from ..linking import ClaimGroup, PolicyMatch
from ..loader import Dataset
from ..signals import customer_emails, customer_texts, is_customer_message
from ..util import WorkCalendar
from .from_rules import injury_handover, rental_limits, reply_deadline
from .from_texts import lawyer_letters, payout_promises, repair_approval


def detect_deadlines(ds: Dataset, group: ClaimGroup, matches: dict[str, PolicyMatch], signals: dict,
                     rules: dict, cal: WorkCalendar, now: datetime) -> list[dict]:
    """Every deadline of one claim group as of ``now``, sorted by due time."""
    P, T = rules["deadline_patterns"], rules["thresholds"]
    msgs = sorted((m for cid in group.members for m in ds.msgs_for(cid)), key=lambda m: m["sent_at"])
    emails = customer_emails(ds, group.members, matches)
    outbound = [m for m in msgs if m["direction"] == "outbound"]
    statuses = {ds.claims[c]["status"] for c in group.members}
    customer_text = " ".join(t.text for t in customer_texts(ds, group.members, matches))

    out = []
    out += repair_approval(msgs, outbound, P, T, now)
    out += injury_handover(signals, group.master, T, now)
    out += rental_limits(ds, group.members, msgs, lambda m: is_customer_message(m, emails), P, T, now)
    out += lawyer_letters(msgs, customer_text, P, T, now)
    out += payout_promises(outbound, statuses, group.master, P, T, cal, now)
    out += reply_deadline(ds, group.members, outbound, signals, group.master, T, cal, now)
    # Stable sort: equal due times keep the detector order above.
    out.sort(key=lambda d: d["due_at"])
    return out
