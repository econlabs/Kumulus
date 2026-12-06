"""Turn claims into work items: one per real damage event, with a lane, reasons, actions,
checked AI drafts, a suggested reply and a merged timeline."""

from __future__ import annotations

import re
from collections import defaultdict
from datetime import datetime, timedelta

from . import replies
from .checks import check_draft, classify, coverage_context, draft_context, verdict
from .deadlines import ai_deadlines, detect_deadlines
from .linking import ClaimGroup, PolicyMatch
from .loader import Dataset
from .signals import customer_emails, extract_signals, is_customer_message
from .util import WorkCalendar, iso, matches_any, parse_ts


def _damage_text(summary: str) -> str:
    """'Areas: roof, bonnet | Glass broken: no | Drivable: yes' -> 'roof, bonnet; glass ok; drivable'."""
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


def _reply_channel(ds: Dataset, group: ClaimGroup, matches, pending: list[dict]) -> str:
    emails = customer_emails(ds, group.members, matches)
    inbound = [m for cid in group.members for m in ds.msgs_for(cid)
               if is_customer_message(m, emails) and m["channel"] in ("app", "email", "whatsapp")]
    if inbound:
        return max(inbound, key=lambda m: m["sent_at"])["channel"]
    if pending:
        return pending[0]["reply_channel"]
    return {"voice": "sms", "phone": "app"}.get(ds.claims[group.master]["channel"], ds.claims[group.master]["channel"])


def _customer(ds: Dataset, group: ClaimGroup, pol: dict | None, channel: str) -> dict:
    claims = [ds.claims[c] for c in group.members]
    call = next((ds.call_by_claim[c] for c in group.members if c in ds.call_by_claim), None)
    whatsapp = next((m["sender_address"] for c in group.members for m in ds.msgs_for(c)
                     if m["channel"] == "whatsapp" and m["direction"] == "inbound"), None)
    phone = (pol or {}).get("holder_phone") or next((c["reported_phone"] for c in claims if c.get("reported_phone")), None)
    email = (pol or {}).get("holder_email") or next((c["reported_email"] for c in claims if c.get("reported_email")), None)
    contact = {"email": email, "sms": (call or {}).get("caller_phone") or phone, "whatsapp": whatsapp or phone,
               "app": "Kumulus app"}.get(channel, email or phone)
    return {"name": (pol or {}).get("holder_name") or next((c["reported_name"] for c in claims if c.get("reported_name")), None),
            "title": (pol or {}).get("holder_title"), "phone": phone, "email": email, "contact": contact,
            "reported_names": sorted({c["reported_name"] for c in claims if c.get("reported_name")})}


def _timeline(ds: Dataset, group: ClaimGroup, draft_results: dict[str, dict]) -> list[dict]:
    events = []
    for cid in group.members:
        for m in ds.msgs_for(cid):
            events.append({
                "kind": "message", "id": m["message_id"], "claim_id": cid, "at": iso(m["sent_at"]),
                "channel": m["channel"], "direction": m["direction"], "author": m.get("author"),
                "sender": m.get("sender_address"), "recipient": m.get("recipient_address"),
                "subject": m.get("subject"), "body": m.get("body"), "read_at": iso(m.get("read_by_customer_at")),
                "linked_by_tool": m.get("link_method") not in (None, "export"), "link_method": m.get("link_method"),
                "attachments": [{"name": a["file_name"], "type": a["file_type"], "size_kb": a["size_kb"]}
                                for a in ds.atts_by_msg.get(m["message_id"], [])],
            })
        for d in ds.drafts_by_claim.get(cid, []):
            ev = {"kind": "draft", "id": d["draft_id"], "claim_id": cid, "at": iso(d["created_at"]),
                  "status": d["status"], "reply_channel": d["reply_channel"], "text": d["draft_text"],
                  "sent_text": d.get("sent_text"), "sent_at": iso(d.get("sent_at")),
                  "handled_by": d.get("handled_by"), "in_reply_to": d.get("in_reply_to")}
            if d["draft_id"] in draft_results:
                ev["check"] = {k: draft_results[d["draft_id"]][k] for k in ("verdict", "flags")}
            events.append(ev)
        call = ds.call_by_claim.get(cid)
        if call:
            events.append({
                "kind": "call", "id": call["call_id"], "claim_id": cid, "at": iso(call["started_at"]),
                "duration_s": call["duration_seconds"], "caller_phone": call["caller_phone"],
                "captured": {k.replace("captured_", ""): call.get(k) for k in
                             ("captured_name", "captured_plate", "captured_policy_id", "captured_location",
                              "captured_damage")},
                "transcript": [{"t": t["t_seconds"], "speaker": t["speaker"], "text": t["text"]}
                               for t in ds.transcripts.get(call["call_id"], [])],
            })
    order = {"call": 0, "message": 1, "draft": 2}
    return sorted(events, key=lambda e: (e["at"], order[e["kind"]]))


def _attention(sig: dict, now: datetime) -> int:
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


AI_FINDINGS = {
    "glass_broken": "broken glass", "glass_partial": "broken mirror or light", "water_inside": "water inside",
    "drivable_no": "car can't be driven", "drivable_unknown": "unsure whether the car can be driven",
    "injury": "a person may be hurt", "police_involved": "police involved", "reported_before": "reported before",
    "callback_requested": "asks for a call", "full_cover_belief": "believes they have full cover",
    "leased": "leased car", "company_car": "company car", "business_use": "used for business",
    "vulnerable": "vulnerable customer", "items_inside": "belongings in the car", "needs_car": "needs the car",
    "frustration": "frustrated", "deadline": "a deadline in the text",
}


def _unread_reason(unread: list[str]) -> str:
    ids = ", ".join(u.split(":", 1)[1] for u in unread)
    return (f"Not read by the AI yet ({ids}). An unread text never goes out in the batch: "
            "Lena reads it first.")


def build_work_items(ds: Dataset, matches: dict[str, PolicyMatch], groups: list[ClaimGroup],
                     orphan_links: list[dict], rules: dict, cal: WorkCalendar, now: datetime) -> list[dict]:
    storm = rules["storm"]
    T = rules["thresholds"]
    lane_order = rules["lanes"]["order"]
    orphans_by_claim = defaultdict(list)
    for link in orphan_links:
        if link["claim_id"]:
            orphans_by_claim[link["claim_id"]].append(ds.messages[link["message_id"]])
    items = []
    for g in groups:
        master = ds.claims[g.master]
        pol = ds.policies.get(g.policy_id) if g.policy_id else None
        sig = extract_signals(ds, g.members, matches, rules, until=now)
        deadlines = detect_deadlines(ds, g, matches, sig, rules, cal, now)
        if ds.reading_mode != "rules_only":
            extra, amounts = ai_deadlines(ds, g, deadlines, now)
            deadlines += extra
            sig["amounts_read"] = [{"eur": v, "quote": q, "text": src} for v, q, src in amounts]
            reading = sig.setdefault("reading", {"texts": 0, "read": 0, "unread": [], "added_by_ai": [],
                                                 "disagreements": []})
            if extra:
                reading["added_by_ai"] = list(dict.fromkeys(reading["added_by_ai"] + ["deadline"]))
            # an unread text of anyone (workshop, lawyer, assessor too) keeps the item out of the batch
            inbound = [("message", m["message_id"]) for cid in g.members for m in ds.msgs_for(cid)
                       if m["direction"] == "inbound" and m["sent_at"] <= now]
            inbound += [("call", c["call_id"]) for cid in g.members for c in [ds.call_by_claim.get(cid)]
                        if c and c["started_at"] <= now]
            unread = [f"{s}:{r}" for s, r in inbound if (s, r) in ds.reading_units and (s, r) not in ds.readings]
            reading["unread"] = list(dict.fromkeys(reading["unread"] + unread))
        cov = coverage_context(ds, g.master, g.policy_id, rules)
        is_storm = master["event_type"] == storm["event_type"] and iso(master["event_date"]) == storm["event_date"]
        pending = [d for cid in g.members for d in ds.drafts_by_claim.get(cid, []) if d["status"] == "pending"]
        channel = _reply_channel(ds, g, matches, pending)
        statuses = {cid: ds.claims[cid]["status"] for cid in g.members}
        orphans = [m for cid in g.members for m in orphans_by_claim.get(cid, [])]

        # ---- check every pending AI draft -------------------------------------------
        draft_results = {}
        for d in pending:
            ctx = draft_context(ds, d["claim_id"], g, matches, sig, rules, now, d["reply_channel"], deadlines)
            flags = check_draft(d["draft_text"], ctx, rules)
            v = verdict(flags, classify(d["draft_text"], rules), rules)
            draft_results[d["draft_id"]] = {"draft_id": d["draft_id"], "claim_id": d["claim_id"],
                                            "reply_channel": d["reply_channel"], "created_at": iso(d["created_at"]),
                                            "text": d["draft_text"], "flags": flags, **v}

        # ---- lane ---------------------------------------------------------------------
        hard_now = [d for d in deadlines if d["hard"] and d["state"] in ("today", "overdue")]
        lawyer = [d for d in deadlines if d["kind"] == "lawyer_response"]
        payout = [d for d in deadlines if d["kind"] == "payout_promise" and d["state"] == "overdue"]
        sla = next((d for d in deadlines if d["kind"] == "reply_sla"), None)
        reasons: list[str] = []
        questions = replies.open_questions(sig, pol, cov, rules) if is_storm else []
        lena_intents = [i for i in questions if i["id"] != "callback"]
        last_out = sig.get("last_outbound") or {}
        unread_days = None
        if last_out and last_out.get("channel") == "app" and not last_out.get("read_at") \
                and "waiting_on_customer" in statuses.values() and not sig["unanswered_count"]:
            unread_days = (now - parse_ts(last_out["at"])).days
        last_activity = max(ds.claims[c]["last_activity_at"] for c in g.members)
        stale_days = (now - last_activity).days
        # review points 5-7 (6 Dec): older claims that would otherwise sit in "nothing to do"
        invoice_at = sig["docs"].get("invoice")
        lena_after_invoice = bool(invoice_at and last_out.get("at") and last_out["at"] > invoice_at)
        invoice_days = ((now - parse_ts(invoice_at)).days
                        if invoice_at and not lena_after_invoice and "closed" not in statuses.values()
                        and any(s in ("payout_pending", "waiting_on_shop", "in_review") for s in statuses.values())
                        else None)
        silent_days = None
        if last_out and not sig["unanswered_count"] and "waiting_on_customer" in statuses.values() \
                and (last_out.get("channel") != "app" or last_out.get("read_at")):
            silent_days = (now - parse_ts(last_out["at"])).days
        dekra_pending = ("in_review" in statuses.values() and
                         matches_any(rules["signals"]["dekra_pending"], last_out.get("body")))

        if hard_now:
            lane = "today"
            reasons += [f"{d['title']} (due {d['due_at'][11:]} {'today' if d['state'] == 'today' else 'OVERDUE'})"
                        for d in hard_now]
        elif orphans:
            lane = "overdue"
            first = min(orphans, key=lambda m: m["sent_at"])
            reasons.append(f"The customer answered on {first['sent_at']:%d.%m.} by replying to the noreply "
                           f"notification. The reply was never linked, so the claim still says "
                           f"'waiting on customer' ({(now - first['sent_at']).days} days).")
        elif is_storm:
            if not g.policy_id:
                reasons.append("No policy could be matched.")
            if cov["covers_event"] is False:
                reasons.append(f"Only {cov['coverage']}: hail damage to the own car is not covered.")
            if sig["injury"]:
                reasons.append(f"A person may be hurt: \"{sig['injury_evidence']}\" (R2).")
            if sig["vulnerable"]:
                reasons.append(f"Vulnerable customer: \"{sig['vulnerable']}\"")
            if sig["callback_requested"]:
                reasons.append("Asked to be called back.")
            if lena_intents:
                reasons.append("Questions the handbook doesn't answer: " +
                               "; ".join(i["label"] for i in lena_intents))
            if sig["glass_partial"] and not sig["must_not_drive"] and T.get("partial_glass_out_of_batch"):
                # review point 4 (6 Dec): in doubt, a person decides; never in the batch
                reasons.append(f"Mirror or light broken (\"{sig['glass_partial_evidence']}\"). The handbook doesn't "
                               f"say whether that counts as broken glass (R5), so this reply isn't sent in the "
                               f"batch: Lena decides whether to tell the customer not to drive "
                               f"(config.yaml: partial_glass_out_of_batch, mirror_glass_counts_as_broken_glass).")
            if sig["must_not_drive"] and T.get("do_not_drive_first"):
                # review point 1 (6 Dec): physical risk first, whatever else is open; the other open points
                # stay in the reasons and are answered in the same reply
                lane = "safety"
                also_open = list(reasons)
                reasons[:] = ["Broken glass" + (" and water inside" if sig["water_inside"] else "") +
                              ": the car must not be driven; offer Klarsicht (R5). Comes first (do_not_drive_first)."]
                if sig["intake_conflict"]:
                    reasons.append(sig["intake_conflict"])
                reasons += [f"Also open: {r}" for r in also_open]
            elif reasons:
                lane = "review"
            elif sig["must_not_drive"]:
                lane = "safety"
                reasons.append("Broken glass" + (" and water inside" if sig["water_inside"] else "") +
                               ": the car must not be driven; offer Klarsicht (R5).")
                if sig["intake_conflict"]:
                    reasons.append(sig["intake_conflict"])
            else:
                lane = "batch"
                reasons.append("Standard hail claim: policy checked, no glass, no open questions.")
                if sig["glass_partial"]:   # only when partial_glass_out_of_batch is switched off
                    reasons.append(f"Mirror or light broken (\"{sig['glass_partial_evidence']}\"); sent in the batch "
                                   f"because config.yaml says partial_glass_out_of_batch: false.")
        else:
            if lawyer:
                lane = "review"
                reasons += [f"{d['title']}: due {d['due_at'][:10]}. {d['detail']}" for d in lawyer]
            elif sig["injury"]:
                lane = "review"
                reasons.append(f"A person may be hurt: \"{sig['injury_evidence']}\" (R2).")
            elif "reopened" in statuses.values() and sig["thanks_only"]:
                lane = "no_action"
                reasons.append("Reopened only because the customer said thank you after the claim was closed.")
            elif sla and sla["state"] == "overdue":
                lane = "overdue"
                reasons.append(f"{sla['detail']} Reply due {sla['due_at'].replace('T', ' ')}.")
            elif payout:
                lane = "follow_up"
                reasons += [d["detail"] for d in payout]
            elif invoice_days is not None and invoice_days >= T["stale_days_invoice_unpaid"]:
                lane = "follow_up"
                reasons.append(f"Invoice received on {sig['docs']['invoice'][:10]} ({invoice_days} days ago), but the "
                               f"claim is still {', '.join(sorted(set(statuses.values())))}. Pay it and close "
                               f"the claim (config.yaml: stale_days_invoice_unpaid).")
            elif unread_days is not None and unread_days >= T["unread_app_message_days"]:
                lane = "follow_up"
                reasons.append(f"Lena's app message from {last_out['at'][:10]} was never opened "
                               f"({unread_days} days). Resend it by e-mail.")
            elif silent_days is not None and silent_days >= T["remind_customer_after_days"]:
                lane = "follow_up"
                reasons.append(f"The customer hasn't answered Lena's message of {last_out['at'][:10]} for "
                               f"{silent_days} days. Send a reminder (config.yaml: remind_customer_after_days).")
            elif stale_days >= T["stale_days_waiting_on_third_party"] and (
                    any(s in ("waiting_on_assessor", "waiting_on_shop") for s in statuses.values()) or dekra_pending):
                lane = "follow_up"
                who = ("Dekra" if "waiting_on_assessor" in statuses.values() or dekra_pending
                       else "the workshop or Klarsicht")
                reasons.append(f"No news from {who} for {stale_days} days." +
                               (" The status says in_review, but Lena's last message says Dekra will get in touch."
                                if dekra_pending else ""))
            else:
                lane = "no_action"
                reasons.append(f"Waiting ({', '.join(sorted(set(statuses.values())))}); nothing new.")
        # An inbound text (customer or third party, I15) without a valid AI reading never goes out unseen: it can't stay in the batch or in
        # "no action". A more urgent lane (today, safety, overdue) stays; the reason says what is unread.
        unread = sig.get("reading", {}).get("unread", [])
        if unread:
            if lane in ("batch", "no_action", "follow_up"):
                lane = "review"
            reasons.append(_unread_reason(unread))
        ai_dl = [d for d in deadlines if d["kind"] == "text_deadline"]
        if ai_dl and lane in ("batch", "no_action", "follow_up"):
            lane = "review"
        reasons += [f"{d['title']} ({d['due_at'].replace('T', ' ')}): {d['detail']}" for d in ai_dl
                    if d not in hard_now]
        added = sig.get("reading", {}).get("added_by_ai", [])
        if added:
            labels = {i["id"]: i["label"] for i in rules["intents"]}
            reasons.append("Found by the AI reading, not by the rules: " + "; ".join(
                f"question \"{labels.get(a.split(':', 1)[1], a)}\"" if a.startswith("question:")
                else AI_FINDINGS.get(a, a) for a in added) + ".")

        item = {
            "id": g.group_id, "master_claim_id": g.master, "claim_ids": g.members,
            "duplicate_claim_ids": g.duplicates, "duplicate_reason": g.reason, "storm": is_storm,
            "event_type": master["event_type"], "event_date": iso(master["event_date"]),
            "opened_at": iso(min(ds.claims[c]["opened_at"] for c in g.members)),
            "member_channels": [ds.claims[c]["channel"] for c in g.members],
            "statuses": statuses, "location": master.get("location"),
            "master_claim": master, "policy_row": pol, "coverage_check": cov,
            "reply_channel": channel, "signals": sig, "deadlines": deadlines,
            "lane": lane, "reasons": reasons, "open_questions": questions,
        }
        item["customer"] = _customer(ds, g, pol, channel)

        # ---- suggested messages ---------------------------------------------------------
        msgs = []
        if lane == "today":
            for d in hard_now:
                if d["kind"] == "repair_approval":
                    msgs += replies.approval_messages(item, d)
                elif d["kind"] == "personenschaden_handover":
                    msgs += replies.injury_messages(item, d)
                elif d["kind"] == "rental_limit":
                    msgs += replies.rental_messages(item, d)
        elif lane == "overdue":
            emails = customer_emails(ds, g.members, matches)
            last_at = parse_ts(last_out["at"]) if last_out else None
            waiting = orphans or [m for cid in g.members for m in ds.msgs_for(cid)
                                  if is_customer_message(m, emails) and (not last_at or m["sent_at"] > last_at)]
            msgs.append(replies.follow_up_reply(item, waiting, rules))
        elif is_storm and lane in ("review", "safety", "batch"):
            msgs.append(replies.not_covered_reply(item, rules) if cov["covers_event"] is False
                        else replies.storm_reply(item, rules))
        elif lane == "follow_up" and unread_days is not None:
            m = replies.resend_reply(item)
            if m:
                msgs.append(m)
        for m in msgs:
            if m["internal"] or m["to"] != "customer":
                m["check"] = None
                continue
            ctx = draft_context(ds, g.master, g, matches, sig, rules, now, m["channel"], deadlines)
            ctx["is_duplicate"] = False
            flags = check_draft(m["text"], ctx, rules)
            m["check"] = {"flags": flags, **verdict(flags, classify(m["text"], rules), rules, lane)}
            if m["needs_lena"]:
                m["check"]["auto_send_eligible"] = False
            # how Lena approves it: in the batch, one by one after reading, or after filling in [[LENA]] parts
            m["approval_mode"] = ("fill_in" if m["needs_lena"] else
                                  "batch" if m["check"]["auto_send_eligible"] else "check_and_send")

        customer_msgs = [m for m in msgs if m["to"] == "customer"]
        auto_ok = lane in rules["autonomy"]["auto_send_lanes"] and bool(customer_msgs) and \
            all(m["check"] and m["check"]["auto_send_eligible"] for m in customer_msgs)

        # ---- actions ----------------------------------------------------------------------
        actions = []
        for d in hard_now:
            actions.append({"type": d["kind"], "rule": d["rule"], "due_at": d["due_at"], "text": d["title"]})
        for dup in g.duplicates:
            actions.append({"type": "merge", "rule": "R4",
                            "text": f"Merge {dup} ({ds.claims[dup]['channel']}) into the older claim {g.master}."})
        for cid in g.members:
            pm = matches[cid]
            if pm.method == "matched":
                actions.append({"type": "link_policy", "rule": None,
                                "text": f"Link policy {pm.policy_id} to {cid} "
                                        f"({pm.confidence} confidence: {', '.join(sorted(set(pm.evidence)))})."})
            if pm.plate_discrepancy:
                actions.append({"type": "fix_plate", "rule": None,
                                "text": f"Correct the plate on {cid}: {pm.plate_discrepancy['reported']} -> "
                                        f"{pm.plate_discrepancy['policy']}."})
        for m in orphans:
            actions.append({"type": "link_message", "rule": "R7",
                            "text": f"Attach {m['message_id']} ({m['sent_at']:%d.%m.}) to {m['claim_ref']}; "
                                    f"the customer replied to noreply@kumulus.de."})
        if lane == "overdue":
            for m in msgs:
                for step in m.get("before_sending", []):
                    actions.append({"type": "before_reply", "rule": None, "text": step + "."})
            actions.append({"type": "reply", "rule": "R7",
                            "text": "Reply to the customer and set the status to what happens next."})
        for dr in draft_results.values():
            if dr["claim_id"] != g.master:
                actions.append({"type": "discard_draft", "rule": "R4",
                                "text": f"Discard AI draft {dr['draft_id']} (duplicate claim {dr['claim_id']})."})
            elif dr["verdict"] != "ok":
                top = ", ".join(f["id"] for f in dr["flags"] if f["severity"] == "block") or \
                      ", ".join(f["id"] for f in dr["flags"])
                actions.append({"type": "replace_draft", "rule": None,
                                "text": f"Don't send AI draft {dr['draft_id']} as it is ({top}); "
                                        f"use the suggested reply."})
        if sig["vulnerable"] or (sig["callback_requested"] and is_storm):
            actions.append({"type": "call", "rule": None, "text": f"Call the customer ({item['customer']['phone']})."})
        if lane == "no_action" and "reopened" in statuses.values() and sig["thanks_only"]:
            actions.append({"type": "close", "rule": None, "text": "Close the claim again; no reply needed."})
        for d in payout:
            actions.append({"type": "check_payout", "rule": None, "text": "Check that the payout was made."})
        for d in lawyer:
            actions.append({"type": "lawyer", "rule": "R1", "due_at": d["due_at"],
                            "text": f"Answer {d['claim_id']}'s lawyer letter by {d['due_at'][:10]}: verify the "
                                    f"claimant, get the assessor's figure, then decide on liability."})
        if lane == "batch":
            actions.append({"type": "send", "rule": None, "text": "Approve the suggested reply in the batch."})

        # ---- presentation helpers --------------------------------------------------------
        tags = []
        if g.duplicates:
            tags.append(f"Reported {len(g.members)}x")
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
        dated_need = any(d["label"].startswith("Needs the car") for d in sig["customer_dates"])
        if sig["needs_car"] and not dated_need:
            tags.append("Needs the car")
        for d in sig["customer_dates"]:
            tags.append(d["label"])
        if any(matches[c].method == "matched" for c in g.members):
            tags.append("Policy linked by tool")
        if any(matches[c].plate_discrepancy for c in g.members):
            tags.append("Plate misheard")
        if orphans:
            tags.append("Unlinked customer reply")
        if lawyer:
            tags.append("Lawyer letter")

        coverage_line = ""
        if pol:
            ded = cov["deductible"]
            coverage_line = f"{pol['coverage']}" + (f", {cov['deductible_kind']} deductible €{ded}"
                                                     if cov["deductible_kind"] and ded is not None else "")
            coverage_line += f", mobility {pol['mobility_cover']}"
        # review point 2 (6 Dec): the earliest open deadline, so an overdue reply is never hidden behind a later
        # hard deadline; the next hard deadline is kept separately (step 1 is ordered by it)
        next_due = min(deadlines, key=lambda d: d["due_at"]) if deadlines else None
        hard = [d for d in deadlines if d["hard"]]
        next_hard = min(hard, key=lambda d: d["due_at"]) if hard else None

        item.update({
            "lane_label": rules["lanes"]["labels"][lane],
            "headline": f"{master['event_type']}: {_damage_text(sig['damage_summary'])}".strip(": "),
            "coverage_line": coverage_line, "tags": tags, "actions": actions,
            "ai_drafts": list(draft_results.values()), "suggested_messages": msgs,
            "auto_send_eligible": auto_ok, "next_due": next_due, "next_hard_due": next_hard,
            "attention": _attention(sig, now),
            "policy_matches": {c: matches[c].to_json() for c in g.members},
            "timeline": _timeline(ds, g, draft_results),
        })
        items.append(item)

    def sort_key(it):
        # today: strictly by the clock. overdue/review: by due day, then attention (vulnerable, injury,
        # chasers...), then due time. Other lanes: attention first.
        due = it["next_due"]["due_at"] if it["next_due"] else "9999"
        lane_idx = lane_order.index(it["lane"])
        if it["lane"] == "today":
            hard_due = it["next_hard_due"]["due_at"] if it["next_hard_due"] else due
            return (lane_idx, hard_due, 0, "", it["opened_at"])
        if it["lane"] == "safety":   # the simple do-not-drive replies first, then those with more open
            also = sum(1 for r in it["reasons"] if r.startswith("Also open:"))
            return (lane_idx, also > 0, -it["attention"], due, it["opened_at"])
        day = due[:10] if it["lane"] in ("overdue", "review") else ""
        return (lane_idx, day, -it["attention"], due, it["opened_at"])

    items.sort(key=sort_key)
    for rank, it in enumerate(items, 1):
        it["rank"] = rank
    return items
