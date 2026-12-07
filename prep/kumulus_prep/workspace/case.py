"""Lena's work on one case, applied while its work item is built: deadlines she met, a case she closed, a hold.

A case finds its rows by the claims it holds (each row's ``home``, see ``resolve.py``). Three effects:

    deadlines met   a handover or a message that names a deadline meets it, if rules.json "workspace" says that
                    kind of action, to that party, can meet that kind of deadline; anything else is reported
    closed          the case needs nothing more: "Nothing to do today", until a new message arrives
    on hold         the case leaves its step until the date: it waits in follow-up, and ``on_hold`` says where
                    it goes back to. Its messages stay prepared for that step. A hold never hides a deadline:
                    with a hard deadline today, an overdue one, or one within the due-now window (D-12, D-14)
                    the case stays in its step.

A new inbound message after Lena closed the case or put it on hold opens it again (I18).
"""

from __future__ import annotations

from datetime import datetime, timedelta

from ..util import parse_ts
from .reader import Workspace


def rows_for_case(rows: list[dict], members: list[str]) -> list[dict]:
    """The rows written on one of the case's claims (the kept claim may have changed since, I18)."""
    return [r for r in rows if r["home"] in members]


def last_inbound_at(messages: list[dict], now: datetime) -> datetime | None:
    """The time of the latest inbound message of the case by ``now`` (customer or third party, not system).

    Args:
        messages: the case's message records (facts.claim_messages).
    """
    times = [m["sent_at"] for m in messages
             if m["direction"] == "inbound" and m["channel"] != "system" and m["sent_at"] <= now]
    return max(times, default=None)


def _can_meet(met_by: dict, kind: str, how: str, party: str) -> bool:
    """True if rules.json lets this kind of action (handover or message), to this party, meet this deadline."""
    allowed = met_by.get(kind, {}).get(how)
    return allowed is not None and allowed in ("any", party)


def _named(ws: Workspace) -> list[tuple[str, dict, str]]:
    """Every handover and message as (how, row, party)."""
    return [("handover", r, r["to_team"]) for r in ws.handovers] + \
           [("message", r, r["to_party"]) for r in ws.messages]


def check_named_deadlines(ws: Workspace | None, rules: dict) -> None:
    """Once per run: a row naming a deadline its kind of action can't meet is reported and counts only as what
    it is (a reply still answers the customer). Clears ``answers_deadline`` on such rows (in place)."""
    met_by = rules["workspace"]["deadline_met_by"]
    for how, row, party in _named(ws) if ws else []:
        kind = row.get("answers_deadline")
        if kind and not _can_meet(met_by, kind, how, party):
            ws.not_applied.append(f"{how} {row['id']} to {party} names the deadline '{kind}', which a {how} "
                                  f"to {party} can't meet (rules.json workspace.deadline_met_by)")
            row["answers_deadline"] = None


def deadlines_met(ws: Workspace | None, members: list[str],
                  deadlines: list[dict]) -> tuple[list[dict], list[dict]]:
    """Split the case's deadlines into (still open, met by Lena). A met deadline carries ``met_by``.

    Only rows that passed ``check_named_deadlines`` name a deadline, so every name here may meet it.
    """
    if not ws:
        return deadlines, []
    answered = {row["answers_deadline"]: {"id": row["id"], "at": row["at"], "how": f"{how} to {party}"}
                for how, row, party in _named(ws)
                if row.get("answers_deadline") and row["home"] in members}
    open_ = [d for d in deadlines if d["kind"] not in answered]
    met = [{**d, "met_by": answered[d["kind"]]} for d in deadlines if d["kind"] in answered]
    return open_, met


def _latest_state(ws: Workspace | None, members: list[str]) -> dict | None:
    """The newest state Lena set on the case (several rows if new data merged two of her cases)."""
    rows = rows_for_case(ws.states, members) if ws else []
    return max(rows, key=lambda r: r["at"]) if rows else None


def _reopened(st: dict, last_inbound: datetime | None, reasons: list[str]) -> bool:
    """True (with a reason) if a message came in after Lena closed the case or put it on hold."""
    if last_inbound and last_inbound > parse_ts(st["at"]):
        what = "closed the case" if st["state"] == "closed" else "put the case on hold"
        reasons.append(f"New message on {last_inbound:%d.%m. %H:%M} after Lena {what} "
                       f"({st['at'].replace('T', ' ')}): open again (I18).")
        return True
    return False


def apply_closed(ws: Workspace | None, members: list[str], lane: str, sub_lane: str | None, reasons: list[str],
                 last_inbound: datetime | None) -> tuple[str, str | None, dict | None]:
    """A case Lena closed needs nothing more, unless a message came in since.

    Returns (lane, sub_lane, closed): ``closed`` is ``{"at", "reason"}`` when the close applies, else None.
    """
    st = _latest_state(ws, members)
    if not st or st["state"] != "closed" or _reopened(st, last_inbound, reasons):
        return lane, sub_lane, None
    reasons.append(f"Closed by Lena on {st['at'].replace('T', ' ')}" + (f": {st['reason']}" if st["reason"] else "."))
    return "no_action", None, {"at": st["at"], "reason": st["reason"]}


def hold_overlay(ws: Workspace | None, members: list[str], lane: str, sub_lane: str | None, reasons: list[str],
                 deadlines: list[dict], last_inbound: datetime | None, now: datetime, rules: dict) -> dict | None:
    """The hold that applies to the case at ``now``, or None.

    Returns ``{"until", "reason", "since", "lane_after", "sub_lane_after"}``: the caller moves the case to
    follow-up, and the app puts it back into ``lane_after`` when its clock reaches ``until``.
    """
    st = _latest_state(ws, members)
    if not st or st["state"] != "on_hold" or _reopened(st, last_inbound, reasons):
        return None
    until = parse_ts(st["hold_until"])
    if until <= now:
        reasons.append(f"Was on hold until {st['hold_until'].replace('T', ' ')}: back in its step.")
        return None
    window = now + timedelta(minutes=rules["thresholds"]["due_now_window_minutes"])
    due = [d for d in deadlines if parse_ts(d["due_at"]) <= window]
    if lane in ("today", "overdue") or due:
        reasons.append(f"On hold until {st['hold_until'].replace('T', ' ')}, but a deadline is due: the hold "
                       f"doesn't hide it (I18, D-12, D-14).")
        return None
    reasons.append(f"On hold until {st['hold_until'].replace('T', ' ')}: {st['reason']}")
    return {"until": st["hold_until"], "reason": st["reason"], "since": st["at"],
            "lane_after": lane, "sub_lane_after": sub_lane}
