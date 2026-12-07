"""Triage: turn claim groups into work items, one per real damage event, ready for Lena's list.

Two stages (SPEC I29). Stage A (facts/) structures every group of claims (duplicates already merged, R4) into
its case facts: what the customer told us, what Lena, workshops and lawyers wrote, amounts, the AI reading.
Stage B, this package, decides on those facts alone: every deadline, the cover, the pending AI drafts and their
checks, the **lane** (which step of the work plan the item belongs to) with the **reasons** a person can read.
It then prepares the suggested messages, the actions, tags and helper fields for the screen, and finally sorts
all items into Lena's order (``rank``).

Submodules, in the order the work happens:
    situation.py    the situation of one case before deciding anything (deadlines by kind, follow-up ages)
    drafts.py       check every pending AI draft against the handbook
    lanes.py        the lane decision and its reasons (storm claims, older claims)
    reading.py      what the AI reading adds: unread texts and AI-only deadlines keep an item out of the batch
    messages.py     the suggested messages, each checked, with how Lena approves it
    actions.py      the concrete steps for Lena (merge, link, reply, call, check a payout ...)
    presentation.py headline, tags, coverage line, customer contact, reply channel, timeline
    ordering.py     sort the items into the work plan's order and number them
    work_items.py   ``build_work_items``: Stage A for every group, then ``judge_case`` (the steps above) per case
"""

from .work_items import build_work_items

__all__ = ["build_work_items"]
