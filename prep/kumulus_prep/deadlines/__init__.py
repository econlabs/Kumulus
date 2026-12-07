"""Deadlines: every date by which something must happen on a work item, with the rule behind it.

Each deadline is a plain dict, so a new detector for a changed situation is easy to add:

    {kind, rule, due_at, hard, state, countdown, title, detail, claim_id, ...}

``hard`` deadlines have consequences when missed (a workshop slot is lost, the 24-hour injury rule is
broken, a rental becomes unapproved cost); ``state`` is overdue, today or upcoming as of the snapshot.

Stage B: every detector reads the case facts (facts/), never the export or a text.

Where they come from:
    from_statements.py  a date someone wrote, as the case facts record it: the workshop's approval slot (R3), a
                        lawyer's period, Lena's own payout promise
    from_rules.py       a date a handbook rule computes: the injury handover (R2, 24 h), rental day 14 (MOB),
                        the reply within one working day (R7)
    from_reading.py     a date only the AI reading found in a text (I15): a hard "check it" deadline
    record.py           the deadline record itself (state and countdown as of now)
    detect.py           ``detect_deadlines``: all detectors for one case, by due time
"""

from .detect import detect_deadlines
from .from_reading import TEXT_KINDS, ai_deadlines
from .record import make_deadline

__all__ = ["detect_deadlines", "TEXT_KINDS", "ai_deadlines", "make_deadline"]
