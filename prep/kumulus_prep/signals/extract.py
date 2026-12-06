"""``extract_signals``: the signals of one claim group, found by the phrase rules in rules.json.

The result is one flat dict (``sig``) that the deadlines, the draft checks, the lanes, the replies and the
handbook ledger all read. Its parts:

    damage and safety  damage summary, broken glass, mirror or light, water inside, drivable, injury,
                       must not drive (R5), a contradiction between the intake form and a later message
    documents          photos, assessor's report, estimate, invoice, police report and reference, sketch ...
    people and tone    vulnerable, wants a call, chased us, needs the car, dates the customer named
    questions          open questions by type (``intents``), only from what is still unanswered
    conversation       first and last customer message, Lena's last message, what is unanswered since when,
                       what Lena asked that the customer hasn't answered, "thank you only", "no reply needed"

Afterwards the AI reading is combined with these signals (combine.py), unless the run uses the rules only.
"""

from __future__ import annotations

import re
from datetime import datetime

from ..linking import PolicyMatch
from ..loader import Dataset
from ..util import WEEKDAYS, first_match, iso, matches_any, next_weekday
from .combine import apply_readings
from .texts import SENTENCE_SPLIT, TextItem, customer_emails, customer_texts, is_customer_message, search, search_all

# Words that make a sentence describe the damage (for a summary when there is no intake form).
DAMAGE_WORDS = re.compile(r"dent|windscreen|window|mirror|roof|bonnet|glass|light|panel|scratch|bumper|"
                          r"wheel|door|cooling|keyed|stolen|broken|smashed|crack", re.IGNORECASE)

# Documents recognised by a token in the attachment's file name -> the time it was uploaded.
DOC_FILES = {
    "assessor_report": "gutachten",
    "cost_estimate": "kva",
    "invoice": "rechnung",
    "police_report": "anzeige",
    "sketch": "unfallskizze",
    "game_certificate": "wildunfallbescheinigung",
    "lawyer_letter": "anspruchsschreiben",
}


def damage_summary(ds: Dataset, claim_ids: list[str], items: list[TextItem]) -> str:
    """What was damaged: the intake form's summary, else what the voice agent captured, else the first two
    damage sentences of the first customer message (without the "In the hailstorm ..." scene-setting)."""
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


def _drivable(S: dict, items: list[TextItem]) -> str | None:
    """'no', 'unknown' or 'yes' (the most cautious statement wins), or None if nobody said."""
    if search(S["not_drivable"], items)[0]:
        return "no"
    if search(S["drivable_unknown"], items)[0]:
        return "unknown"
    if any("Drivable: yes" in i.text for i in items) or any("drove it home" in i.text for i in items):
        return "yes"
    return None


def _documents(ds: Dataset, S: dict, msgs: list[dict], items: list[TextItem]) -> tuple[int, dict, str | None]:
    """Photos (count), documents by kind (upload time, or "stated" if the customer only mentions it), police ref."""
    atts = [a for m in msgs for a in ds.atts_by_msg.get(m["message_id"], [])]
    # A sketch of the accident is an image file but not a photo of the car.
    photos = sum(1 for a in atts if (a.get("file_type") or "").startswith("image/")
                 and not (a.get("file_name") or "").lower().startswith("unfallskizze"))
    docs = {k: None for k in DOC_FILES}
    for a in atts:
        name = (a.get("file_name") or "").lower()
        for key, token in DOC_FILES.items():
            if token in name and docs[key] is None:
                docs[key] = iso(a.get("uploaded_at"))
    # The latest police reference number a customer wrote wins.
    police_ref = None
    for item in items:
        m = first_match(S["police_ref"], item.text)
        if m:
            police_ref = m.group(1)
    return photos, docs, police_ref


def _customer_dates(items: list[TextItem], until: datetime | None) -> list[dict]:
    """Dates the customer named ("I need the car on Wednesday", "we leave on holiday on Saturday")."""
    dates = []
    for item in items:
        for sentence in SENTENCE_SPLIT.split(item.text):
            wd = re.search(r"\b(" + "|".join(WEEKDAYS) + r")\b", sentence, re.IGNORECASE)
            if wd and re.search(r"holiday|need the car|leave for", sentence, re.IGNORECASE):
                # "the hailstorm on Monday" names the event day, not a need.
                if re.search(r"hailstorm on|storm on", sentence, re.IGNORECASE):
                    continue
                d = next_weekday(item.at, wd.group(1), include_same_day=False)
                if until is not None and d < until.date():
                    continue
                label = "Leaves on holiday with this car" if "holiday" in sentence.lower() else "Needs the car"
                dates.append({"date": iso(d), "label": f"{label} ({d.strftime('%a %d.%m.')})",
                              "evidence": sentence.strip()})
    # The same date and label from two messages counts once (the later evidence is kept).
    return list({d["date"] + d["label"]: d for d in dates}.values())


def _open_intents(rules: dict, open_items: list[TextItem]) -> list[dict]:
    """Open questions by type, from the texts that are still unanswered (first hit per type)."""
    intents = []
    for spec in rules["intents"]:
        hit_item, hit_sentence = search(spec["patterns"], open_items)
        if hit_item:
            intents.append({"id": spec["id"], "label": spec["label"], "evidence": hit_sentence,
                            "at": iso(hit_item.at)})
    return intents


def _open_asks(rules: dict, last_out: dict | None, unanswered: list[dict]) -> list[str]:
    """What Lena asked in her last message (photos, location, police ref ...) that the customer hasn't answered."""
    open_asks = []
    if last_out and not unanswered:
        for key in ("asks_photos", "asks_location", "asks_police_ref", "asks_game_certificate", "asks_sketch"):
            if matches_any(rules["checks"][key], last_out.get("body")):
                open_asks.append(key)
    return open_asks


def extract_signals(ds: Dataset, claim_ids: list[str], matches: dict[str, PolicyMatch], rules: dict,
                    until: datetime | None = None) -> dict:
    """The signals of a claim group as of ``until`` (None = everything in the data). See the module docstring."""
    S = rules["signals"]
    items = customer_texts(ds, claim_ids, matches, until=until)

    # The conversation: which customer messages came after Lena's last message (= still unanswered).
    msgs = [m for cid in claim_ids for m in ds.msgs_for(cid) if until is None or m["sent_at"] <= until]
    msgs.sort(key=lambda m: m["sent_at"])
    emails = customer_emails(ds, claim_ids, matches)
    inbound_customer = [m for m in msgs if is_customer_message(m, emails)]
    outbound = [m for m in msgs if m["direction"] == "outbound"]
    last_out = outbound[-1] if outbound else None
    unanswered = [m for m in inbound_customer if not last_out or m["sent_at"] > last_out["sent_at"]]
    since = last_out["sent_at"] if last_out else None
    open_items = customer_texts(ds, claim_ids, matches, until=until, since=since) if since else items

    # Damage and safety. A later message saying "the windscreen cracked" contradicts an intake form's "no".
    glass_item, glass_sentence = search(S["glass_broken"], items)
    partial_item, partial_sentence = search(S["glass_partial"], items)
    water_item, water_sentence = search(S["water_inside"], items)
    intake_no_glass = any("Glass broken: no" in (ds.claims[c].get("intake_summary") or "") for c in claim_ids)
    intake_conflict = None
    if intake_no_glass and glass_item and glass_item.source != "intake":
        intake_conflict = f"Intake form says 'Glass broken: no', but the customer wrote: \"{glass_sentence}\""
    injury_item, injury_sentence = search(S["injury"], items, negations=S["injury_negations"])

    # Documents: what was uploaded, and what the customer only says they have.
    photos, docs, police_ref = _documents(ds, S, msgs, items)
    game_cert = docs["game_certificate"] or (search(S["game_certificate"], items)[0] and "stated")
    sketch = docs["sketch"] or (search(S["sketch"], items)[0] and "stated")

    # People and tone.
    vuln_item, vuln_sentence = search(S["vulnerable"], items)
    callback_hits = search_all(S["callback"], items)
    frustration_hits = search_all(S["frustration"], items)
    needs_car = list(dict.fromkeys(s for _, s in search_all(S["needs_car"], items)))

    # Messages that need no answer: only "thank you", or information without a question or attachment
    # (e.g. "Booked with Klarsicht for Friday.").
    thanks_only = bool(unanswered) and all(
        matches_any(S["thanks_only"], m["body"] or "") for m in unanswered)
    no_reply_needed = bool(unanswered) and all(
        matches_any(S["no_reply_needed"], m["body"] or "") and "?" not in (m["body"] or "")
        and not ds.atts_by_msg.get(m["message_id"]) for m in unanswered)

    sig = {
        "damage_summary": damage_summary(ds, claim_ids, items),
        "glass_broken": bool(glass_item),
        "glass_evidence": glass_sentence,
        "glass_partial": bool(partial_item) and not glass_item,
        "glass_partial_evidence": partial_sentence if not glass_item else None,
        "water_inside": bool(water_item),
        "water_evidence": water_sentence,
        "intake_conflict": intake_conflict,
        "drivable": _drivable(S, items),
        # R5 applies until the glass has been repaired (a repair invoice ends it).
        "must_not_drive": bool(glass_item or water_item or (
            partial_item and rules["thresholds"].get("mirror_glass_counts_as_broken_glass"))) and not docs["invoice"],
        "glass_repaired": bool(glass_item) and bool(docs["invoice"]),
        "injury": bool(injury_item),
        "injury_evidence": injury_sentence,
        "injury_message": " ".join(injury_item.text.split()) if injury_item else None,
        "injury_reported_at": iso(injury_item.at) if injury_item else None,
        # Where the injury was reported, as "<source>:<ref>" (message, call, intake), for the deadline's source.
        "injury_source": f"{injury_item.source}:{injury_item.ref}" if injury_item else None,
        "police_involved": bool(search(S["police_involved"], items)[0]),
        "docs": {"photos": photos, "police_ref": police_ref, **{k: v for k, v in docs.items()},
                 "game_certificate": game_cert, "sketch": sketch},
        "location_given": bool(search(S["location_given"], items)[0]),
        "vulnerable": vuln_sentence,
        "callback_requested": bool(callback_hits),
        "frustration": len(frustration_hits),
        "frustration_evidence": [s for _, s in frustration_hits][:3],
        "reported_before": bool(search(S["reported_before"], items)[0]),
        "needs_car": needs_car,
        "customer_dates": _customer_dates(items, until),
        "intents": _open_intents(rules, open_items),
        "full_cover_belief": bool(search(S["full_cover_belief"], items)[0]),
        "leased": bool(search(S["leased"], items)[0]),
        "company_car": bool(search(S["company_car"], items)[0]),
        "business_use": bool(search(S["business_use"], items)[0]),
        "items_inside": search(S["items_inside"], items)[1],
        "first_inbound_at": iso(inbound_customer[0]["sent_at"]) if inbound_customer else None,
        "last_inbound_at": iso(inbound_customer[-1]["sent_at"]) if inbound_customer else None,
        "last_outbound": ({"at": iso(last_out["sent_at"]), "channel": last_out["channel"],
                           "body": last_out.get("body"), "read_at": iso(last_out.get("read_by_customer_at"))}
                          if last_out else None),
        "unanswered_since": iso(unanswered[0]["sent_at"]) if unanswered else None,
        "unanswered_first_id": unanswered[0]["message_id"] if unanswered else None,
        "unanswered_count": len(unanswered),
        "open_asks": _open_asks(rules, last_out, unanswered),
        "thanks_only": thanks_only,
        "no_reply_needed": no_reply_needed,
        "channels": sorted({i.channel for i in items}),
    }
    # The AI reading raises attention where the rules missed something (unless this is the rules-only run).
    if ds.reading_mode != "rules_only":
        apply_readings(sig, ds, items, open_items, unanswered, rules, docs, intake_no_glass,
                       {"frustration": frustration_hits, "callback": callback_hits})
    return sig
