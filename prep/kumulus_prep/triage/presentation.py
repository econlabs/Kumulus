"""Fields that help a person read a work item quickly: headline, tags, coverage line, customer, timeline.

None of these decide anything; they summarise what the other steps found, in the words shown on screen. The
sources come from the case facts (facts/): the records of the case, never the export directly.
"""

from __future__ import annotations

import re
from datetime import datetime, timedelta

from ..facts import claim_messages
from ..util import iso, parse_ts


def damage_text(summary: str) -> str:
    """Shorten the intake's damage summary: 'Areas: roof, bonnet | Glass broken: no | Drivable: yes'
    becomes 'roof, bonnet; glass ok; drivable'. Free-text summaries keep their words."""
    if not summary:
        return ""
    if summary.startswith("Areas:"):
        parts = dict(p.split(": ", 1) for p in summary.split(" | ") if ": " in p)
        glass = {"yes": "glass broken", "no": "glass ok", "partial": "mirror/light broken"}.get(
            parts.get("Glass broken", ""), "")
        drive = {"yes": "drivable", "no": "not drivable", "unknown": "drivable?"}.get(parts.get("Drivable", ""), "")
        return "; ".join(x for x in (parts.get("Areas"), glass, drive) if x)
    text = summary.strip()
    for value, label in (("yes", "drivable"), ("no", "not drivable"), ("unknown", "drivable?")):
        text = re.sub(rf"\.?\s*Drivable: {value}\.?", f"; {label}", text)
    return text


def headline(master: dict, sig: dict) -> str:
    """'Hail: roof, bonnet; glass ok; drivable' (event type and the shortened damage summary)."""
    return f"{master['event_type']}: {damage_text(sig['damage_summary'])}".strip(": ")


def reply_channel(facts: dict, pending: list[dict]) -> str:
    """The channel to answer on: the customer's latest written channel, else the AI draft's, else the intake's.

    A voice claim is answered by SMS (the caller's phone), a phone claim in the app.
    """
    inbound = [m for m in claim_messages(facts) if m["from_customer"] and m["channel"] in ("app", "email", "whatsapp")]
    if inbound:
        return max(inbound, key=lambda m: m["sent_at"])["channel"]
    if pending:
        return pending[0]["reply_channel"]
    channel = facts["records"]["claims"][facts["case"]["master"]]["channel"]
    return {"voice": "sms", "phone": "app"}.get(channel, channel)


def customer_contact(facts: dict, pol: dict | None, channel: str) -> dict:
    """Who the customer is and how to reach them on the reply channel.

    The policy's holder data wins over what was reported; the SMS number is the caller's phone of a voice claim.

    Args:
        pol: the policy to take the holder from, or None (the reply for a policy link Lena rejected).
    """
    records, members = facts["records"], facts["case"]["members"]
    claims = [records["claims"][c] for c in members]
    call = next((records["calls"][c] for c in members if c in records["calls"]), None)
    whatsapp = next((m["sender_address"] for m in claim_messages(facts)
                     if m["channel"] == "whatsapp" and m["direction"] == "inbound"), None)
    phone = (pol or {}).get("holder_phone") or next((c["reported_phone"] for c in claims if c.get("reported_phone")), None)
    email = (pol or {}).get("holder_email") or next((c["reported_email"] for c in claims if c.get("reported_email")), None)
    contact = {"email": email, "sms": (call or {}).get("caller_phone") or phone, "whatsapp": whatsapp or phone,
               "app": "Kumulus app"}.get(channel, email or phone)
    return {"name": (pol or {}).get("holder_name") or next((c["reported_name"] for c in claims if c.get("reported_name")), None),
            "title": (pol or {}).get("holder_title"), "phone": phone, "email": email, "contact": contact,
            "reported_names": sorted({c["reported_name"] for c in claims if c.get("reported_name")})}


def timeline(facts: dict, draft_results: dict[str, dict]) -> list[dict]:
    """Every message, AI draft and call of all claims of the item, in time order (calls before messages
    before drafts at the same minute). Drafts carry their check; calls their transcript."""
    records = facts["records"]
    events = []
    for cid in facts["case"]["members"]:
        for m in records["messages"][cid]:
            events.append({
                "kind": "message", "id": m["message_id"], "claim_id": cid, "at": iso(m["sent_at"]),
                "channel": m["channel"], "direction": m["direction"], "author": m.get("author"),
                "sender": m.get("sender_address"), "recipient": m.get("recipient_address"),
                "subject": m.get("subject"), "body": m.get("body"), "read_at": iso(m.get("read_by_customer_at")),
                "linked_by_tool": m.get("link_method") not in (None, "export"), "link_method": m.get("link_method"),
                "attachments": [{"name": a["file_name"], "type": a["file_type"], "size_kb": a["size_kb"]}
                                for a in m["files"]],
            })
        for d in records["drafts"][cid]:
            ev = {"kind": "draft", "id": d["draft_id"], "claim_id": cid, "at": iso(d["created_at"]),
                  "status": d["status"], "reply_channel": d["reply_channel"], "text": d["draft_text"],
                  "sent_text": d.get("sent_text"), "sent_at": iso(d.get("sent_at")),
                  "handled_by": d.get("handled_by"), "in_reply_to": d.get("in_reply_to")}
            if d["draft_id"] in draft_results:
                ev["check"] = {k: draft_results[d["draft_id"]][k] for k in ("verdict", "flags")}
            events.append(ev)
        call = records["calls"].get(cid)
        if call:
            events.append({
                "kind": "call", "id": call["call_id"], "claim_id": cid, "at": iso(call["started_at"]),
                "duration_s": call["duration_seconds"], "caller_phone": call["caller_phone"],
                "captured": {k.replace("captured_", ""): call.get(k) for k in
                             ("captured_name", "captured_plate", "captured_policy_id", "captured_location",
                              "captured_damage")},
                "transcript": [{"t": t["t_seconds"], "speaker": t["speaker"], "text": t["text"]}
                               for t in call["transcript"]],
            })
    order = {"call": 0, "message": 1, "draft": 2}
    return sorted(events, key=lambda e: (e["at"], order[e["kind"]]))


def tags_for(facts: dict, sig: dict, cov: dict, lawyer: list[dict]) -> list[str]:
    """Short labels for the list: 'Reported 2x', 'Not covered (Haftpflicht)', 'Glass broken', 'Wants a call' ..."""
    case, records = facts["case"], facts["records"]
    links = records["links"]
    tags = []
    if case["duplicates"]:
        tags.append(f"Reported {len(case['members'])}x")
    if cov["covers_event"] is False:
        tags.append(f"Not covered ({cov['coverage']})")
    if sig["must_not_drive"] and sig["glass_broken"]:
        tags.append("Glass broken")
    elif sig["glass_repaired"]:
        tags.append("Glass repaired")
    if sig["water_inside"]:
        tags.append("Water inside")
    if sig["glass_partial"]:
        tags.append("Mirror/light")
    if sig["injury"]:
        tags.append("Possible injury")
    if sig["vulnerable"]:
        tags.append("Vulnerable")
    if sig["callback_requested"]:
        tags.append("Wants a call")
    if sig["frustration"]:
        tags.append(f"Chased {sig['frustration']}x")
    # "Needs the car" only once: a dated need ("Needs the car on Wed") already says it.
    dated_need = any(d["label"].startswith("Needs the car") for d in sig["customer_dates"])
    if sig["needs_car"] and not dated_need:
        tags.append("Needs the car")
    for d in sig["customer_dates"]:
        tags.append(d["label"])
    if any(links[c].method == "matched" for c in case["members"]):
        tags.append("Policy linked by tool")
    if any(links[c].plate_discrepancy for c in case["members"]):
        tags.append("Plate misheard")
    if records["orphans"]:
        tags.append("Unlinked customer reply")
    if lawyer:
        tags.append("Lawyer letter")
    return tags


def coverage_line(pol: dict | None, cov: dict) -> str:
    """'Teilkasko, Teilkasko deductible €150, mobility rental up to 14 days' (empty without a policy)."""
    if not pol:
        return ""
    ded = cov["deductible"]
    line = f"{pol['coverage']}" + (f", {cov['deductible_kind']} deductible €{ded}"
                                   if cov["deductible_kind"] and ded is not None else "")
    return line + f", mobility {pol['mobility_cover']}"


def attention(sig: dict, now: datetime) -> int:
    """Attention score: who should be read first within a step (injury 5, vulnerable 3, chasers up to 3,
    needs the car, wants a call, must not drive 1 each, a customer date within 4 days 2)."""
    score = 0
    score += 5 if sig["injury"] else 0
    score += 3 if sig["vulnerable"] else 0
    score += min(sig["frustration"], 3)
    score += 1 if sig["needs_car"] else 0
    score += 1 if sig["callback_requested"] else 0
    score += 1 if sig["must_not_drive"] else 0
    for d in sig["customer_dates"]:
        if parse_ts(d["date"]) <= now + timedelta(days=4):
            score += 2
    return score


def next_deadlines(deadlines: list[dict]) -> tuple[dict | None, dict | None]:
    """(earliest open deadline, earliest hard deadline).

    Review point 2 (6 Dec, I14): ``next_due`` is the earliest open deadline, so an overdue reply is never hidden
    behind a later hard deadline; the next hard deadline is kept separately (step 1 is ordered by it).
    """
    next_due = min(deadlines, key=lambda d: d["due_at"]) if deadlines else None
    hard = [d for d in deadlines if d["hard"]]
    next_hard = min(hard, key=lambda d: d["due_at"]) if hard else None
    return next_due, next_hard
