"""The deadline record: kind, rule, due time, hard or soft, state and countdown as of now, and the texts."""

from __future__ import annotations

from datetime import datetime, time

from ..util import humanize_delta, iso


def make_deadline(kind: str, rule: str, due: datetime, hard: bool, title: str, detail: str, claim_id: str,
                  now: datetime, **extra) -> dict:
    """One deadline; ``extra`` adds kind-specific fields (message_id, data, assumption, source ...).

    State: ``overdue`` before now, ``today`` until 23:59 of the snapshot day, else ``upcoming``.
    """
    end_of_today = datetime.combine(now.date(), time(23, 59))
    state = "overdue" if due < now else "today" if due <= end_of_today else "upcoming"
    return {"kind": kind, "rule": rule, "due_at": iso(due), "hard": hard, "state": state,
            "countdown": humanize_delta(due, now), "title": title, "detail": detail,
            "claim_id": claim_id, **extra}
