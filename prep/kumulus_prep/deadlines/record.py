"""The deadline record: kind, rule, due time, hard or soft, state and countdown as of now, and where it comes from.

Every deadline says where its due time comes from (SPEC P11), so anyone can check it:

    source = {type, from, quote}   type: "computed" (from timestamps and a handbook rule only), "text" (a date
                                   someone wrote) or "mixed" (a text triggers it, a rule sets the time);
                                   from: the field or record, e.g. "claims.opened_at", "messages.MSG-10721",
                                   "claims.notes"; quote: the words it rests on (None for computed ones)
    why                            one line: rule, starting time and period, e.g.
                                   "R7: claim opened 13.07. 18:37, no reply yet, + 1 working day"
"""

from __future__ import annotations

from datetime import datetime, time

from ..util import humanize_delta, iso

# The record a source points to, by the reading units' source names.
_TABLE = {"message": "messages", "call": "voice_calls", "intake": "claims", "captured": "voice_calls"}


def source(kind: str, origin: str, quote: str | None = None, found_by: str | None = None) -> dict:
    """A deadline's source: ``kind`` computed | text | mixed; ``origin`` the field or record; the quote."""
    out = {"type": kind, "from": origin, "quote": quote}
    if found_by:
        out["found_by"] = found_by
    return out


def record_ref(ref: str) -> str:
    """'message:MSG-10721' -> 'messages.MSG-10721'; 'call:CALL-01' -> 'voice_calls.CALL-01'; 'intake:KS..' ->
    'claims.intake_summary'."""
    kind, _, rid = ref.partition(":")
    if kind == "intake":
        return "claims.intake_summary"
    return f"{_TABLE.get(kind, kind)}.{rid}"


def make_deadline(kind: str, rule: str, due: datetime, hard: bool, title: str, detail: str, claim_id: str,
                  now: datetime, *, src: dict, why: str, **extra) -> dict:
    """One deadline; ``src`` and ``why`` say where it comes from; ``extra`` adds kind-specific fields
    (message_id, data ...).

    State: ``overdue`` before now, ``today`` until 23:59 of the snapshot day, else ``upcoming``.
    """
    end_of_today = datetime.combine(now.date(), time(23, 59))
    state = "overdue" if due < now else "today" if due <= end_of_today else "upcoming"
    return {"kind": kind, "rule": rule, "due_at": iso(due), "hard": hard, "state": state,
            "countdown": humanize_delta(due, now), "title": title, "detail": detail,
            "claim_id": claim_id, "source": src, "why": why, **extra}
