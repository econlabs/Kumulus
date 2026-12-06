"""Plausibility checks about how a claim went: the storm, the status, promises, timestamps and files
(checks 4, 6, 7, 13, 15, 16)."""

from __future__ import annotations

import re

from ..util import iso, parse_ts
from .entry import entry

# A customer text that says photos come with it.
_PHOTOS_SAID = re.compile(r"\b(photos?|pictures?|pics?)\b[^.?!]*\b(attached|enclosed|here)\b|\battached\b[^.?!]*"
                          r"\b(photos?|pictures?)\b", re.IGNORECASE)


def event_vs_storm(ds, g, rules: dict) -> list[dict]:
    """4: a storm claim is a hail claim dated on the storm day and reported after the storm began; another
    claim on that day stays a non-storm claim (info)."""
    storm = rules["storm"]
    start = parse_ts(storm["started_at"])
    out = []
    for cid in g.members:
        c = ds.claims[cid]
        if iso(c["event_date"]) != storm["event_date"]:
            continue
        if c["event_type"] == storm["event_type"]:
            res = "ok" if c["opened_at"] >= start else "conflict"
            out.append(entry(4, "time", iso(c["opened_at"]), storm["started_at"], res,
                             "reported after the storm began" if res == "ok" else
                             "a hail claim reported before the storm began"))
        else:
            out.append(entry(4, "event", c["event_type"], storm["event_type"], "info",
                             f"{c['event_type'].lower()} on the storm day at {c['opened_at']:%H:%M}, before the storm: "
                             f"not a storm claim"))
    return out


def status_vs_arrived(ds, g, sig: dict, orphans: list[dict]) -> list[dict]:
    """6: a claim that says "waiting on customer" although the customer has answered."""
    out = []
    for cid in g.members:
        if ds.claims[cid]["status"] != "waiting_on_customer":
            continue
        answered = bool(orphans) or bool(sig.get("unanswered_count"))
        out.append(entry(6, "status", "waiting_on_customer",
                         f"customer answered {sig.get('unanswered_since') or iso(orphans[0]['sent_at'])}"
                         if answered else "no answer yet", "conflict" if answered else "ok",
                         "the status says waiting on the customer, but the customer has answered" if answered
                         else "the customer hasn't answered yet"))
    return out


def promises_vs_status(deadlines: list[dict]) -> list[dict]:
    """7: a payout Lena promised that is overdue while the claim still says payout_pending."""
    return [entry(7, "payout", d["source"]["quote"], "payout_pending", "conflict",
                  f"promised by {d['due_at'][:10]}, still payout_pending")
            for d in deadlines if d["kind"] == "payout_promise" and d["state"] == "overdue"]


def timestamps(ds, g) -> list[dict]:
    """13: a message is read after it was sent; a draft is sent after it was written."""
    out = []
    for cid in g.members:
        for m in ds.msgs_for(cid):
            if m.get("read_by_customer_at"):
                ok = m["read_by_customer_at"] >= m["sent_at"]
                out.append(entry(13, "read", iso(m["sent_at"]), iso(m["read_by_customer_at"]), "ok" if ok else "conflict",
                                 f"{m['message_id']} read after it was sent" if ok else f"{m['message_id']} read before it was sent"))
        for d in ds.drafts_by_claim.get(cid, []):
            if d.get("sent_at"):
                ok = d["sent_at"] >= d["created_at"]
                out.append(entry(13, "sent", iso(d["created_at"]), iso(d["sent_at"]), "ok" if ok else "conflict",
                                 f"{d['draft_id']} sent after it was written" if ok else
                                 f"{d['draft_id']} sent before it was written"))
    return out


def attachments_vs_messages(ds, g) -> list[dict]:
    """15: each message's attachment count matches its files, and every file belongs to the message's claim.
    A file without a claim sits on a reply to noreply@ and follows its message once that is linked (info)."""
    out = []
    for cid in g.members:
        for m in ds.msgs_for(cid):
            files = ds.atts_by_msg.get(m["message_id"], [])
            count = m.get("attachment_count") or 0
            out.append(entry(15, "count", count, len(files), "ok" if count == len(files) else "conflict",
                             f"{m['message_id']}: {len(files)} file(s), attachment_count {count}"))
            for a in files:
                if not a.get("claim_id"):
                    out.append(entry(15, "claim", None, m["claim_ref"], "info",
                                     f"{a['attachment_id']} has no claim; it follows its message {m['message_id']}"))
                elif a["claim_id"] != m["claim_ref"]:
                    out.append(entry(15, "claim", a["claim_id"], m["claim_ref"], "conflict",
                                     f"{a['attachment_id']} names another claim than its message"))
    return out


def photos_said_vs_files(ds, g) -> list[dict]:
    """16: a text that says photos are attached, against the files on that message (and on the claim)."""
    out = []
    photos_on_claim = any((a.get("file_type") or "").startswith("image/")
                          for cid in g.members for m in ds.msgs_for(cid) for a in ds.atts_by_msg.get(m["message_id"], []))
    for cid in g.members:
        for m in ds.msgs_for(cid):
            if m["direction"] != "inbound" or not _PHOTOS_SAID.search(m.get("body") or ""):
                continue
            if ds.atts_by_msg.get(m["message_id"]):
                out.append(entry(16, "photos", "text: photos attached", "files on the message", "ok",
                                 f"{m['message_id']} has its photos"))
            elif photos_on_claim:
                out.append(entry(16, "photos", "text: photos attached", "files in another message", "info",
                                 f"{m['message_id']} says photos are attached; they came in another message on the claim"))
            else:
                out.append(entry(16, "photos", "text: photos attached", "no files", "conflict",
                                 f"{m['message_id']} says photos are attached, but none arrived"))
    return out
