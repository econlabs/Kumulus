"""Lena's work read back into the pipeline (SPEC P18, I3, I18): new data onsite must not undo the morning.

The app records everything Lena does in ``workspace.db`` (tables in ``schema.sql``, the contract between app
and pipeline). ``python -m kumulus_prep --workspace workspace.db`` reads it, read-only, and lets it count:

    replies and logged calls    a reply to the customer counts as an outbound message on its claim (R7 met)
    handovers, other messages   meet the deadline they name, where rules.json "workspace" allows it
    link decisions              a confirmed link lifts the D-11 gate; a rejected one leaves the claim without
                                a policy, so its case asks the customer
    "not the same damage"       the claim Lena split from a merged case becomes a case of its own
    closed                      the case needs nothing more, until a new message arrives
    on hold                     the case waits in follow-up until its date, unless a deadline is due

Nothing is copied into the raw tables; the export rows stay as they are. Rows are attached by claim id, so
they find their case when new data changes which claim is the kept one. Work done after the run's snapshot,
rows whose claims are not in the data and deadline names an action can't meet are reported, never dropped
silently. Undone actions never count.

Modules, in the order a run uses them:
    reader.py    read workspace.db into plain rows (undone ones left out)
    resolve.py   keep the rows made by the snapshot and find the claim each one lives on
    links.py     link decisions and splits, before the claims are grouped into cases
    messages.py  replies to the customer, added to the run's messages
    case.py      per case: deadlines met, closed, on hold
    summary.py   meta.workspace for the JSON and the report
"""

from .case import apply_closed, check_named_deadlines, deadlines_met, hold_overlay, last_inbound_at
from .links import apply_link_decisions, confirmed_links, split_claims
from .messages import add_sent_messages
from .reader import SCHEMA_FILE, SCHEMA_VERSION, Workspace, read_workspace
from .resolve import resolve
from .summary import workspace_summary

__all__ = ["apply_closed", "check_named_deadlines", "deadlines_met", "hold_overlay", "last_inbound_at",
           "apply_link_decisions", "confirmed_links", "split_claims", "add_sent_messages", "SCHEMA_FILE",
           "SCHEMA_VERSION", "Workspace", "read_workspace", "resolve", "workspace_summary"]
