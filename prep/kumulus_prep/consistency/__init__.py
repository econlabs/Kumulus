"""Plausibility checks between sources (SPEC P14): does the data contradict itself?

Data from a voice agent, forms, customers, the claims team and the export can disagree. Every run compares
sources that describe the same fact, for every work item, and records each comparison:

    {check, name, sources, field, a, b, result, why}     result: ok | info | conflict

``info`` marks a difference that has an explanation (a plate misheard by one character, a district named
differently). A ``conflict`` adds the reason "Sources contradict: ..." to the item and keeps it out of the
batch; the customer's own latest words win over a form, and Lena decides.

Submodules:
    entry.py     the list of checks (number, name, sources compared) and the entry record
    identity.py  who and what: claim vs policy (1), voice agent vs claim (2), duplicate pairs (5), car and
                 plate in texts vs policy (10)
    content.py   what was said: intake form vs the customer's words (3), lawyer's claimant vs the driver (8),
                 belief vs cover (9), estimate vs assessor (11), rental end vs ready date (12)
    process.py   how it went: event vs storm (4), status vs what arrived (6), promises vs status (7),
                 timestamps (13), attachments vs messages (15), "photos attached" vs files (16)
    run.py       ``check_item`` (all checks for one work item) and ``summarize`` (counts over all items)

Check 14, every outgoing text against the facts, is the text check of the drafts and replies (checks/);
the summary counts it alongside.
"""

from .entry import CHECKS
from .run import check_item, summarize

__all__ = ["CHECKS", "check_item", "summarize"]
