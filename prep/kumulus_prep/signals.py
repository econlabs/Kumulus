"""What the customer told us, across all channels: damage, safety, documents, questions, constraints.

Everything can be computed "as of" a point in time, so the same code evaluates a historic draft
(what did the AI know when it wrote it?) and the current queue.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime

from .linking import PolicyMatch
from .loader import Dataset
from .util import WEEKDAYS, first_match, iso, matches_any, next_weekday, norm_email

PHONE_NOTE_PREFIX = re.compile(r"^Phone note:\s*Customer called\.\s*", re.IGNORECASE)
SENTENCE_SPLIT = re.compile(r"(?<=[.!?])\s+|\n+")
DAMAGE_WORDS = re.compile(r"dent|windscreen|window|mirror|roof|bonnet|glass|light|panel|scratch|bumper|"
                          r"wheel|door|cooling|keyed|stolen|broken|smashed|crack", re.IGNORECASE)

DOC_FILES = {
    "assessor_report": "gutachten",
    "cost_estimate": "kva",
    "invoice": "rechnung",
    "police_report": "anzeige",
    "sketch": "unfallskizze",
    "game_certificate": "wildunfallbescheinigung",
    "lawyer_letter": "anspruchsschreiben",
}


@dataclass
class TextItem:
    at: datetime
    source: str          # intake | message | call | captured
    ref: str
    channel: str
    text: str


def customer_emails(ds: Dataset, claim_ids: list[str], matches: dict[str, PolicyMatch]) -> set[str]:
    emails = set()
    for cid in claim_ids:
        c = ds.claims[cid]
        if c.get("reported_email"):
            emails.add(norm_email(c["reported_email"]))
        pid = matches[cid].policy_id
        if pid:
            emails.add(norm_email(ds.policies[pid]["holder_email"]))
    return emails


def is_customer_message(m: dict, emails: set[str]) -> bool:
    if m["direction"] != "inbound" or m["channel"] == "system":
        return False
    if m["channel"] == "email":
        return norm_email(m.get("sender_address")) in emails
    return True


def customer_texts(ds: Dataset, claim_ids: list[str], matches, until: datetime | None = None,
                   since: datetime | None = None) -> list[TextItem]:
    emails = customer_emails(ds, claim_ids, matches)
    items: list[TextItem] = []
    for cid in claim_ids:
        c = ds.claims[cid]
        if c.get("intake_summary") and (until is None or c["opened_at"] <= until) and since is None:
            items.append(TextItem(c["opened_at"], "intake", cid, c["channel"], c["intake_summary"]))
        for m in ds.msgs_for(cid):
            if not is_customer_message(m, emails) or not m.get("body"):
                continue
            if until is not None and m["sent_at"] > until:
                continue
            if since is not None and m["sent_at"] <= since:
                continue
            body = PHONE_NOTE_PREFIX.sub("", m["body"])
            items.append(TextItem(m["sent_at"], "message", m["message_id"], m["channel"], body))
        call = ds.call_by_claim.get(cid)
        if call and (until is None or call["started_at"] <= until) and since is None:
            for t in ds.transcripts.get(call["call_id"], []):
                if t["speaker"] == "Caller":
                    items.append(TextItem(call["started_at"], "call", call["call_id"], "voice", t["text"]))
            if call.get("captured_damage"):
                items.append(TextItem(call["started_at"], "captured", call["call_id"], "voice",
                                      call["captured_damage"]))
    items.sort(key=lambda i: i.at)
    return items


def _search(patterns, items: list[TextItem], negations=None):
    """First (item, match) where a pattern matches and the sentence is not negated."""
    for item in items:
        for sentence in SENTENCE_SPLIT.split(item.text):
            if negations and matches_any(negations, sentence):
                continue
            m = first_match(patterns, sentence)
            if m:
                return item, sentence.strip()
    return None, None


def _all(patterns, items: list[TextItem]):
    hits = []
    for item in items:
        for sentence in SENTENCE_SPLIT.split(item.text):
            if first_match(patterns, sentence):
                hits.append((item, sentence.strip()))
    return hits


def _damage_summary(ds: Dataset, claim_ids: list[str], items: list[TextItem]) -> str:
    for cid in claim_ids:
        intake = ds.claims[cid].get("intake_summary")
        if intake:
            return intake
    for item in items:
        if item.source == "captured":
            return item.text
    for item in items:
        if item.source != "message":
            continue
        parts = [s.strip() for s in SENTENCE_SPLIT.split(item.text)
                 if DAMAGE_WORDS.search(s) and not s.lower().startswith(("in the hailstorm", "in this evening",
                                                                            "in last night", "about an hour",
                                                                            "at around"))]
        if parts:
            return " ".join(parts[:2])
    return ""


def extract_signals(ds: Dataset, claim_ids: list[str], matches: dict[str, PolicyMatch], rules: dict,
                    until: datetime | None = None) -> dict:
    S = rules["signals"]
    items = customer_texts(ds, claim_ids, matches, until=until)

    # --- message bookkeeping -------------------------------------------------
    msgs = [m for cid in claim_ids for m in ds.msgs_for(cid) if until is None or m["sent_at"] <= until]
    msgs.sort(key=lambda m: m["sent_at"])
    emails = customer_emails(ds, claim_ids, matches)
    inbound_customer = [m for m in msgs if is_customer_message(m, emails)]
    outbound = [m for m in msgs if m["direction"] == "outbound"]
    last_out = outbound[-1] if outbound else None
    unanswered = [m for m in inbound_customer if not last_out or m["sent_at"] > last_out["sent_at"]]
    since = last_out["sent_at"] if last_out else None
    open_items = customer_texts(ds, claim_ids, matches, until=until, since=since) if since else items

    # --- damage & safety ------------------------------------------------------
    glass_item, glass_sentence = _search(S["glass_broken"], items)
    partial_item, partial_sentence = _search(S["glass_partial"], items)
    water_item, water_sentence = _search(S["water_inside"], items)
    intake_no_glass = any("Glass broken: no" in (ds.claims[c].get("intake_summary") or "") for c in claim_ids)
    intake_conflict = None
    if intake_no_glass and glass_item and glass_item.source != "intake":
        intake_conflict = f"Intake form says 'Glass broken: no', but the customer wrote: \"{glass_sentence}\""

    drivable = None
    if _search(S["not_drivable"], items)[0]:
        drivable = "no"
    elif _search(S["drivable_unknown"], items)[0]:
        drivable = "unknown"
    elif any("Drivable: yes" in i.text for i in items) or any("drove it home" in i.text for i in items):
        drivable = "yes"

    injury_item, injury_sentence = _search(S["injury"], items, negations=S["injury_negations"])

    # --- documents --------------------------------------------------------------
    atts = [a for m in msgs for a in ds.atts_by_msg.get(m["message_id"], [])]
    photos = sum(1 for a in atts if (a.get("file_type") or "").startswith("image/")
                 and not (a.get("file_name") or "").lower().startswith("unfallskizze"))
    docs = {k: None for k in DOC_FILES}
    for a in atts:
        name = (a.get("file_name") or "").lower()
        for key, token in DOC_FILES.items():
            if token in name and docs[key] is None:
                docs[key] = iso(a.get("uploaded_at"))
    police_ref = None
    for item in items:
        m = first_match(S["police_ref"], item.text)
        if m:
            police_ref = m.group(1)
    game_cert = docs["game_certificate"] or (_search(S["game_certificate"], items)[0] and "stated")
    sketch = docs["sketch"] or (_search(S["sketch"], items)[0] and "stated")

    # --- people & tone ----------------------------------------------------------
    vuln_item, vuln_sentence = _search(S["vulnerable"], items)
    callback_hits = _all(S["callback"], items)
    frustration_hits = _all(S["frustration"], items)
    needs_car = list(dict.fromkeys(s for _, s in _all(S["needs_car"], items)))

    # --- dates the customer mentioned -------------------------------------------
    dates = []
    for item in items:
        for sentence in SENTENCE_SPLIT.split(item.text):
            wd = re.search(r"\b(" + "|".join(WEEKDAYS) + r")\b", sentence, re.IGNORECASE)
            if wd and re.search(r"holiday|need the car|leave for", sentence, re.IGNORECASE):
                if re.search(r"hailstorm on|storm on", sentence, re.IGNORECASE):
                    continue
                d = next_weekday(item.at, wd.group(1), include_same_day=False)
                if until is not None and d < until.date():
                    continue
                label = "Leaves on holiday with this car" if "holiday" in sentence.lower() else "Needs the car"
                dates.append({"date": iso(d), "label": f"{label} ({d.strftime('%a %d.%m.')})",
                              "evidence": sentence.strip()})
    dates = list({d["date"] + d["label"]: d for d in dates}.values())

    # --- open questions (only what is still unanswered) -------------------------
    intents = []
    for spec in rules["intents"]:
        hit_item, hit_sentence = _search(spec["patterns"], open_items)
        if hit_item:
            intents.append({"id": spec["id"], "label": spec["label"], "evidence": hit_sentence,
                            "at": iso(hit_item.at)})

    thanks_only = bool(unanswered) and all(
        matches_any(S["thanks_only"], m["body"] or "") for m in unanswered)
    # e.g. "Booked with Klarsicht for Friday." -> informational, no reply owed
    no_reply_needed = bool(unanswered) and all(
        matches_any(S["no_reply_needed"], m["body"] or "") and "?" not in (m["body"] or "")
        and not ds.atts_by_msg.get(m["message_id"]) for m in unanswered)

    # questions Lena already asked in her last message that the customer has not answered yet
    open_asks = []
    if last_out and not unanswered:
        for key in ("asks_photos", "asks_location", "asks_police_ref", "asks_game_certificate", "asks_sketch"):
            if matches_any(rules["checks"][key], last_out.get("body")):
                open_asks.append(key)

    sig = {
        "damage_summary": _damage_summary(ds, claim_ids, items),
        "glass_broken": bool(glass_item),
        "glass_evidence": glass_sentence,
        "glass_partial": bool(partial_item) and not glass_item,
        "glass_partial_evidence": partial_sentence if not glass_item else None,
        "water_inside": bool(water_item),
        "water_evidence": water_sentence,
        "intake_conflict": intake_conflict,
        "drivable": drivable,
        # R5 applies until the glass has been repaired (a repair invoice ends it)
        "must_not_drive": bool(glass_item or water_item or (
            partial_item and rules["thresholds"].get("mirror_glass_counts_as_broken_glass"))) and not docs["invoice"],
        "glass_repaired": bool(glass_item) and bool(docs["invoice"]),
        "injury": bool(injury_item),
        "injury_evidence": injury_sentence,
        "injury_message": " ".join(injury_item.text.split()) if injury_item else None,
        "injury_reported_at": iso(injury_item.at) if injury_item else None,
        "police_involved": bool(_search(S["police_involved"], items)[0]),
        "docs": {"photos": photos, "police_ref": police_ref, **{k: v for k, v in docs.items()},
                 "game_certificate": game_cert, "sketch": sketch},
        "location_given": bool(_search(S["location_given"], items)[0]),
        "vulnerable": vuln_sentence,
        "callback_requested": bool(callback_hits),
        "frustration": len(frustration_hits),
        "frustration_evidence": [s for _, s in frustration_hits][:3],
        "reported_before": bool(_search(S["reported_before"], items)[0]),
        "needs_car": needs_car,
        "customer_dates": dates,
        "intents": intents,
        "full_cover_belief": bool(_search(S["full_cover_belief"], items)[0]),
        "leased": bool(_search(S["leased"], items)[0]),
        "company_car": bool(_search(S["company_car"], items)[0]),
        "business_use": bool(_search(S["business_use"], items)[0]),
        "items_inside": _search(S["items_inside"], items)[1],
        "first_inbound_at": iso(inbound_customer[0]["sent_at"]) if inbound_customer else None,
        "last_inbound_at": iso(inbound_customer[-1]["sent_at"]) if inbound_customer else None,
        "last_outbound": ({"at": iso(last_out["sent_at"]), "channel": last_out["channel"],
                           "body": last_out.get("body"), "read_at": iso(last_out.get("read_by_customer_at"))}
                          if last_out else None),
        "unanswered_since": iso(unanswered[0]["sent_at"]) if unanswered else None,
        "unanswered_count": len(unanswered),
        "open_asks": open_asks,
        "thanks_only": thanks_only,
        "no_reply_needed": no_reply_needed,
        "channels": sorted({i.channel for i in items}),
    }
    if ds.reading_mode != "rules_only":
        _apply_readings(sig, ds, items, open_items, unanswered, rules, docs, intake_no_glass,
                        {"frustration": frustration_hits, "callback": callback_hits})
    return sig


# ---------------------------------------------------------------------------------------------
# AI reading (P17): combined with the rules
# ---------------------------------------------------------------------------------------------

def _norm(text: str | None) -> str:
    return " ".join((text or "").lower().split())


def _apply_readings(sig: dict, ds: Dataset, items: list[TextItem], open_items: list[TextItem], unanswered: list,
                    rules: dict, docs: dict, intake_no_glass: bool, rule_hits: dict) -> None:
    """Rules OR reading for everything that raises attention; rules AND reading for what lowers it.

    A text without a valid reading is listed as unread; triage keeps such items out of the batch."""
    first_at: dict = {}
    for i in items + open_items:
        if i.source in ("message", "call"):
            first_at.setdefault((i.source, i.ref), i.at)
    keys = list(first_at)
    readings = {k: ds.readings[k] for k in keys if k in ds.readings}
    unread = [k for k in keys if k not in readings]
    added: list[str] = []

    def hits(param: str, values: set) -> list[tuple]:
        return [(k, r["params"][param]["quote"]) for k, r in sorted(readings.items(), key=lambda kv: first_at[kv[0]])
                if param in r["params"] and r["params"][param]["value"] in values]

    g = hits("glass", {"broken"})
    if g and not sig["glass_broken"]:
        sig.update(glass_broken=True, glass_evidence=g[0][1], glass_partial=False, glass_partial_evidence=None)
        added.append("glass_broken")
        if intake_no_glass:
            sig["intake_conflict"] = f"Intake form says 'Glass broken: no', but the customer wrote: \"{g[0][1]}\""
    p = hits("glass", {"partial"})
    if p and not sig["glass_broken"] and not sig["glass_partial"]:
        sig.update(glass_partial=True, glass_partial_evidence=p[0][1])
        added.append("glass_partial")
    w = hits("water_inside", {"yes"})
    if w and not sig["water_inside"]:
        sig.update(water_inside=True, water_evidence=w[0][1])
        added.append("water_inside")
    rank = {"no": 0, "unknown": 1, "yes": 2, None: 3}
    for value in ("no", "unknown", "yes"):
        if hits("drivable", {value}):
            if rank[value] < rank[sig["drivable"]]:
                sig["drivable"] = value
                if value != "yes":
                    added.append(f"drivable_{value}")
            break
    inj = hits("injury", {"yes"})
    if inj and not sig["injury"]:
        k, quote = inj[0]
        sig.update(injury=True, injury_evidence=quote,
                   injury_message=" ".join(ds.reading_units[k]["raw_text"].split()),
                   injury_reported_at=iso(first_at[k]))
        added.append("injury")
    for param in ("police_involved", "reported_before", "callback_requested", "full_cover_belief", "leased",
                  "company_car", "business_use"):
        if hits(param, {"yes"}) and not sig[param]:
            sig[param] = True
            added.append(param)
    for param in ("vulnerable", "items_inside"):
        h = hits(param, {"yes"})
        if h and not sig[param]:
            sig[param] = h[0][1]
            added.append(param)
    for _, quote in hits("needs_car", {"yes"}):
        if not any(_norm(quote) in _norm(s) or _norm(s) in _norm(quote) for s in sig["needs_car"]):
            sig["needs_car"].append(quote)
            added.append("needs_car")
    rule_units = {(i.source, i.ref) for i, _ in rule_hits["frustration"]}
    for k, quote in hits("frustration", {"yes"}):
        if k not in rule_units:
            sig["frustration"] += 1
            sig["frustration_evidence"] = (sig["frustration_evidence"] + [quote])[:3]
            added.append("frustration")

    # open questions: only from texts that are still unanswered
    labels = {i["id"]: i["label"] for i in rules["intents"]}
    have = {i["id"] for i in sig["intents"]}
    open_keys = sorted({(i.source, i.ref) for i in open_items if i.source in ("message", "call")},
                       key=lambda k: first_at[k])
    for k in open_keys:
        for q in readings.get(k, {}).get("params", {}).get("questions", []):
            if q["type"] not in have:
                sig["intents"].append({"id": q["type"], "label": labels[q["type"]], "evidence": q["quote"],
                                       "at": iso(first_at[k]), "source": "ai"})
                have.add(q["type"])
                added.append(f"question:{q['type']}")

    # lowering attention needs both: a message counts as "no reply needed" only if the reading says so too
    for m in unanswered:
        r = readings.get(("message", m["message_id"]))
        if not (r and r["params"].get("reply_needed", {}).get("value") == "no"):
            sig["no_reply_needed"] = False
            sig["thanks_only"] = False

    T = rules["thresholds"]
    sig["must_not_drive"] = bool(sig["glass_broken"] or sig["water_inside"] or (
        sig["glass_partial"] and T.get("mirror_glass_counts_as_broken_glass"))) and not docs["invoice"]
    sig["glass_repaired"] = bool(sig["glass_broken"]) and bool(docs["invoice"])
    sig["reading"] = {
        "texts": len(keys), "read": len(readings),
        "unread": [f"{src}:{rid}" for src, rid in unread],
        "added_by_ai": list(dict.fromkeys(added)),
        "disagreements": [d for k in keys for d in ds.reading_comparison.get(k, []) if d["rules"] != d["ai"]],
    }


# reading parameter/value -> the rule list that says the same thing
COMPARE = [
    ("glass_broken", "glass", {"broken"}, "glass_broken"),
    ("glass_partial", "glass", {"partial"}, "glass_partial"),
    ("water_inside", "water_inside", {"yes"}, "water_inside"),
    ("not_drivable", "drivable", {"no"}, "not_drivable"),
    ("drivable_unknown", "drivable", {"unknown"}, "drivable_unknown"),
    ("injury", "injury", {"yes"}, "injury"),
    ("police_involved", "police_involved", {"yes"}, "police_involved"),
    ("frustration", "frustration", {"yes"}, "frustration"),
    ("reported_before", "reported_before", {"yes"}, "reported_before"),
    ("needs_car", "needs_car", {"yes"}, "needs_car"),
    ("vulnerable", "vulnerable", {"yes"}, "vulnerable"),
    ("callback_requested", "callback_requested", {"yes"}, "callback"),
    ("full_cover_belief", "full_cover_belief", {"yes"}, "full_cover_belief"),
    ("leased", "leased", {"yes"}, "leased"),
    ("company_car", "company_car", {"yes"}, "company_car"),
    ("business_use", "business_use", {"yes"}, "business_use"),
    ("items_inside", "items_inside", {"yes"}, "items_inside"),
]


def _unit_items(unit: dict) -> list[TextItem]:
    if unit["source"] == "call":
        lines = [ln.split(": ", 1)[1] for ln in unit["raw_text"].split("\n") if ln.startswith("Caller: ")]
    else:
        lines = [PHONE_NOTE_PREFIX.sub("", unit["raw_text"])]
    return [TextItem(None, unit["source"], unit["id"], unit["channel"], t) for t in lines]


def reading_comparison(units: dict, readings: dict, rules: dict) -> dict:
    """Per text: what the rules find and what the reading says, parameter by parameter (only texts with a
    valid reading). Questions are compared for the types that have rule patterns."""
    S = rules["signals"]
    out = {}
    for key, unit in units.items():
        r = readings.get(key)
        if not r:
            continue
        its = _unit_items(unit)
        params = r["params"]
        rows = []
        broken_hit = _search(S["glass_broken"], its)[1]
        for name, param, values, rule in COMPARE:
            if rule == "glass_partial":
                ev = None if broken_hit else _search(S["glass_partial"], its)[1]
            elif rule == "injury":
                ev = _search(S["injury"], its, negations=S["injury_negations"])[1]
            elif rule == "police_involved":
                ev = _search(S["police_involved"] + S["police_ref"], its)[1]
            else:
                ev = _search(S[rule], its)[1]
            ai = param in params and params[param]["value"] in values
            if ev or ai:
                rows.append({"text": f"{key[0]}:{key[1]}", "claim_id": unit["claim_id"], "param": name,
                             "rules": bool(ev), "ai": ai, "rules_evidence": ev,
                             "ai_quote": params[param]["quote"] if ai else None})
        P = rules["deadline_patterns"]
        for name, pats in (("deadline", [P["approval_by"], P["lawyer_deadline"]]), ("amount", rules["checks"]["amount"])):
            ev = _search(pats, its)[1]
            entries = params.get(name + "s", [])
            if ev or entries:
                rows.append({"text": f"{key[0]}:{key[1]}", "claim_id": unit["claim_id"], "param": name,
                             "rules": bool(ev), "ai": bool(entries), "rules_evidence": ev,
                             "ai_quote": "; ".join(e["quote"] for e in entries) or None})
        ai_types = {q["type"]: q["quote"] for q in params.get("questions", [])}
        for spec in rules["intents"]:
            if not spec["patterns"]:
                continue
            ev = _search(spec["patterns"], its)[1]
            ai = spec["id"] in ai_types
            if ev or ai:
                rows.append({"text": f"{key[0]}:{key[1]}", "claim_id": unit["claim_id"],
                             "param": f"question:{spec['id']}", "rules": bool(ev), "ai": ai,
                             "rules_evidence": ev, "ai_quote": ai_types.get(spec["id"])})
        out[key] = rows
    return out
