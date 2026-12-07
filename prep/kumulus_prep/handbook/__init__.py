"""Handbook ledger (SPEC P15): every rule of the Claims Handbook, evaluated for every work item.

Runs after everything about a damage event has been collected (joins, signals, deadlines, cover, checked
drafts and suggestions) and records one entry per rule. Stage B: it reads the work item and its case facts
(``item["facts"]``: the amounts, what Lena's messages state), never a text.

    {rule, title, applies, status, why, evidence, source, drafts_breaking}


status is the most urgent of:
    violation       a pending AI draft breaks the rule (block flag); it must not be sent as it is
    action          the rule asks Lena (or the tool) to do something for this item
    ok              the rule applies and is satisfied
    not_applicable  the rule does not apply to this item (the reason says why)

Submodules:
    ledger.py    the rule list (11 entries), the statuses, and the Ledger that records entries
    covers.py    what each cover pays, the deductible, items inside the car, mobility cover
    r1_to_r4.py  R1 cover and amounts, R2 injury, R3 repair approval, R4 duplicates
    r5_to_r7.py  R5 do not drive, R6 Dekra above €2,000, R7 reply within one working day
    evaluate.py  ``evaluate`` (one item, all rules in order) and ``summarize`` (counts over all items)
"""

from .evaluate import evaluate, summarize
from .ledger import LEDGER, STATUSES

__all__ = ["evaluate", "summarize", "LEDGER", "STATUSES"]
