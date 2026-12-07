"""``detect_deadlines``: every deadline of one case, from its case facts, sorted by due time.

Stage B: the detectors read the case facts only (facts/). They run in a fixed order (repair approval, injury
handover, rental, lawyer, payout, reply), so two deadlines with the same due time always come out in the same order.
"""

from __future__ import annotations

from datetime import datetime

from ..facts import outbound_messages
from ..util import WorkCalendar
from .from_rules import injury_handover, rental_limits, reply_deadline
from .from_statements import lawyer_letters, payout_promises, repair_approval


def detect_deadlines(facts: dict, rules: dict, cal: WorkCalendar, now: datetime) -> list[dict]:
    """Every deadline of one case as of ``now``, sorted by due time."""
    T = rules["thresholds"]
    case, customer = facts["case"], facts["customer"]
    out = []
    out += repair_approval(facts["workshop"], T, now)
    out += injury_handover(customer, case["master"], T, now)
    out += rental_limits(facts["rental"], T, now)
    out += lawyer_letters(facts["lawyer"], T, now)
    out += payout_promises(facts["lena"], case["statuses"], case["master"], T, cal, now)
    out += reply_deadline(outbound_messages(facts), case["opened_at"], customer, case["master"], T, cal, now)
    # Stable sort: equal due times keep the detector order above.
    out.sort(key=lambda d: d["due_at"])
    return out
