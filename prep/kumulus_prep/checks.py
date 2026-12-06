"""Rule checks for AI drafts (and for our own suggested replies) against the Claims Handbook."""

from __future__ import annotations

import re
from datetime import datetime

from .linking import ClaimGroup, PolicyMatch
from .loader import Dataset
from .util import first_match, rx, snippet

SEVERITY_ORDER = {"block": 0, "warn": 1, "info": 2}


def coverage_context(ds: Dataset, claim_id: str, policy_id: str | None, rules: dict) -> dict:
    cov = rules["coverage"]
    event = ds.claims[claim_id]["event_type"]
    required = cov["event_requires"].get(event)
    policy = ds.policies.get(policy_id) if policy_id else None
    coverage = policy["coverage"] if policy else None
    covers = None
    if coverage and required:
        covers = cov["levels"][coverage] >= cov["levels"][required]
    field = cov["deductible_field"].get(required) if required else None
    deductible = policy.get(field) if policy and field else None
    return {"event_type": event, "required_cover": required, "coverage": coverage, "covers_event": covers,
            "deductible": deductible, "deductible_kind": required if field else None,
            "mobility_cover": policy.get("mobility_cover") if policy else None}


def draft_context(ds: Dataset, claim_id: str, group: ClaimGroup | None, matches: dict[str, PolicyMatch],
                  signals: dict, rules: dict, now: datetime, reply_channel: str | None = None,
                  deadlines: list[dict] | None = None) -> dict:
    policy_id = matches[claim_id].policy_id or (group.policy_id if group else None)
    ctx = coverage_context(ds, claim_id, policy_id, rules)
    ctx.update({
        "claim_id": claim_id, "policy_id": policy_id, "signals": signals, "now": now,
        "reply_channel": reply_channel,
        "is_duplicate": bool(group and claim_id != group.master),
        "master": group.master if group else claim_id,
        "hard_deadlines_today": [d for d in (deadlines or []) if d["hard"] and d["state"] in ("today", "overdue")],
    })
    return ctx


def _flag(flags, fid, severity, rule, message, evidence=None):
    flags.append({"id": fid, "severity": severity, "rule": rule, "message": message,
                  "evidence": evidence})


def check_draft(text: str, ctx: dict, rules: dict) -> list[dict]:
    C = rules["checks"]
    sig = ctx["signals"]
    docs = sig.get("docs", {})
    flags: list[dict] = []
    text = text or ""

    cover = first_match(C["cover_statement"], text)
    negative = first_match(C["negative_cover"], text)
    no_cost = first_match(C["no_cost_promise"], text)
    amount = first_match(C["amount"], text)

    if ctx["is_duplicate"]:
        _flag(flags, "DUPLICATE", "block", "R4",
              f"Second report of the same damage. Merge it into {ctx['master']} and reply once there.")

    # R1: cover and amounts -------------------------------------------------------
    if cover:
        ev = snippet(text, cover)
        if ctx["policy_id"] is None:
            _flag(flags, "COVER_WITHOUT_POLICY", "block", "R1",
                  "Confirms cover although no policy is linked to the claim.", ev)
        elif ctx["covers_event"] is False:
            _flag(flags, "COVER_WRONG", "block", "R1",
                  f"Confirms cover, but a {ctx['coverage']} policy does not pay for "
                  f"{ctx['event_type'].lower()} damage to the policyholder's own car.", ev)
        else:
            _flag(flags, "COVER_STATEMENT", "block", "R1",
                  "Confirms cover before anyone has checked policy and damage (R1). Above EUR 2,000 the "
                  "assessor's report must come first.", ev)
        for sentence in re.split(r"(?<=[.!?])\s+", text):
            if re.search(r"laptop|items|belongings|sunglasses", sentence, re.IGNORECASE) and \
                    first_match(C["cover_statement"], sentence) and not first_match(C["negative_cover"], sentence):
                _flag(flags, "ITEMS_COVERED", "block", "Handbook",
                      "Items inside the car are not covered by car insurance (Hausratversicherung).", sentence)
                break
    if no_cost:
        ev = snippet(text, no_cost)
        d = ctx["deductible"]
        if ctx["policy_id"] and d:
            _flag(flags, "DEDUCTIBLE_IGNORED", "block", "R1",
                  f"Promises the customer pays nothing, but the {ctx['deductible_kind']} deductible is EUR {d}.", ev)
        elif ctx["policy_id"] is None:
            _flag(flags, "NO_COST_WITHOUT_POLICY", "block", "R1",
                  "Promises the customer pays nothing although no policy is linked.", ev)
    if negative:
        _flag(flags, "NOT_COVERED_STATEMENT", "warn", "R1",
              "Tells the customer something is not covered. Lena decides and words this.", snippet(text, negative))
    if amount:
        _flag(flags, "AMOUNT", "warn", "R1",
              "Names an amount. Check it against the policy, invoice or assessor's report.", snippet(text, amount))

    # Promises the handbook does not back -----------------------------------------
    for spec in C["unsupported_promises"]:
        m = rx(spec["pattern"]).search(text)
        if m:
            _flag(flags, spec["id"], "block", "Handbook", spec["label"], snippet(text, m))
    mob = first_match(C["mobility_statement"], text)
    if mob:
        detail = {"yes": "Policy has mobility cover", "no": "Policy has NO mobility cover"}.get(
            ctx.get("mobility_cover"), "Mobility cover unknown")
        _flag(flags, "MOBILITY_STATEMENT", "warn", "MOB",
              f"Talks about a rental car. {detail}; it only pays while the car can't be driven, for up to 14 days.",
              snippet(text, mob))

    # R5: broken glass or water ----------------------------------------------------
    if sig.get("must_not_drive"):
        if not first_match(C["drive_warning"], text):
            _flag(flags, "NO_DRIVE_WARNING", "block", "R5",
                  "Glass is broken or water got in, but the draft doesn't tell the customer not to drive.",
                  sig.get("glass_evidence") or sig.get("water_evidence"))
        if not first_match(C["klarsicht"], text):
            _flag(flags, "KLARSICHT_MISSING", "warn", "R5",
                  "Doesn't offer the glass partner Klarsicht Autoglas, which repairs at the customer's address.")
        if sig.get("intake_conflict"):
            _flag(flags, "INTAKE_CONFLICT", "warn", "R5", sig["intake_conflict"])
    elif first_match(C["drive_warning"], text):
        _flag(flags, "DRIVE_WARNING_WITHOUT_GLASS", "warn", "R5",
              "Tells the customer not to drive although no broken glass or water was reported.")

    # R2: possible injury ----------------------------------------------------------------
    if sig.get("injury"):
        if not first_match(C["injury_handover"], text):
            _flag(flags, "INJURY_IGNORED", "block", "R2",
                  "A person may be hurt: hand the claim to the Personenschaden team; the draft ignores this.",
                  sig.get("injury_evidence"))
        if first_match(C["fault_talk"], text):
            _flag(flags, "FAULT_TALK", "block", "R2", "Discusses fault although a person may be hurt.")

    # Asking for things the customer already sent, or Lena already asked for -----------
    asks = {
        "asks_photos": ("ASKS_FOR_PHOTOS_AGAIN", docs.get("photos", 0) >= 1,
                        f"{docs.get('photos', 0)} photo(s) already arrived"),
        "asks_location": ("ASKS_LOCATION_AGAIN", sig.get("location_given"), "the customer already said where the car is"),
        "asks_police_ref": ("ASKS_POLICE_REF_AGAIN", bool(docs.get("police_ref")),
                            f"the customer already sent reference {docs.get('police_ref')}"),
        "asks_game_certificate": ("ASKS_CERTIFICATE_AGAIN", bool(docs.get("game_certificate")),
                                  "the customer already sent the game certificate"),
        "asks_sketch": ("ASKS_SKETCH_AGAIN", bool(docs.get("sketch")), "the customer already sent the sketch"),
    }
    last_out = sig.get("last_outbound") or {}
    for key, (fid, provided, why) in asks.items():
        if not first_match(C[key], text):
            continue
        if provided:
            _flag(flags, fid, "warn", "Quality", f"Asks again although {why}.")
        elif key in sig.get("open_asks", []):
            _flag(flags, fid, "warn", "Quality",
                  f"Repeats the question Lena already sent on {(last_out.get('at') or '').replace('T', ' ')}; "
                  f"the customer hasn't answered yet.")

    # Open questions (a [[LENA: ...]] placeholder that quotes the question counts as handled) -----
    specs = {i["id"]: i for i in rules["intents"]}
    placeholder_text = " ".join(re.findall(r"\[\[LENA:(.*?)\]\]", text, re.S))
    missing = [i for i in sig.get("intents", []) if not first_match(specs[i["id"]].get("draft_answers", []), text)
               and i["evidence"] not in placeholder_text]
    if missing:
        _flag(flags, "UNANSWERED_QUESTIONS", "warn", "Quality",
              "Doesn't answer: " + "; ".join(f"\"{i['evidence']}\"" for i in missing))

    # Deadlines, recipients, tone, channel ---------------------------------------------
    defer = first_match(C["defers_action"], text)
    if defer and ctx["hard_deadlines_today"]:
        d = ctx["hard_deadlines_today"][0]
        _flag(flags, "DEFERS_DEADLINE", "block", d["rule"],
              f"Puts the matter off although \"{d['title']}\" is due {d['due_at'].replace('T', ' ')}.",
              snippet(text, defer))
    if first_match(C["third_party_greeting"], text):
        _flag(flags, "THIRD_PARTY_RECIPIENT", "warn", "Autonomy",
              "Addressed to a workshop, lawyer or other third party. A human sends these.")
    tone = first_match(C["tone"], text)
    if tone:
        _flag(flags, "TONE", "warn", "Quality", "Over-familiar phrasing that Lena removed before.", snippet(text, tone))
    weekend = first_match(C["weekend_words"], text)
    if weekend and ctx["now"].weekday() < 5:
        _flag(flags, "STALE_WORDING", "warn", "Quality",
              f"Mentions the weekend, but the reply goes out on a {ctx['now']:%A}.", snippet(text, weekend))
    if sig.get("vulnerable"):
        _flag(flags, "VULNERABLE_CUSTOMER", "warn", "Autonomy",
              f"Customer said: \"{sig['vulnerable']}\". Call rather than send an app/SMS request.")
    elif sig.get("callback_requested"):
        _flag(flags, "CALLBACK_REQUESTED", "warn", "Autonomy", "The customer asked for a call.")

    flags.sort(key=lambda f: SEVERITY_ORDER[f["severity"]])
    return flags


CATEGORY_RULES = [
    ("closure", r"closed your claim"),
    ("approval", r"\bapprov"),
    ("document_request", r"please (send|upload|report|tell)|send me|send it to me|upload"),
    ("status_update", r"Dekra will|I have asked Dekra|assessor will|will contact you"),
    ("acknowledgement", r"thank you"),
]


def classify(text: str, rules: dict) -> str:
    C = rules["checks"]
    if first_match(C["cover_statement"] + C["no_cost_promise"] + C["amount"] + C["negative_cover"], text):
        return "coverage_or_amount"
    for name, pattern in CATEGORY_RULES:
        if re.search(pattern, text or "", re.IGNORECASE):
            return name
    return "other"


def verdict(flags: list[dict], category: str, rules: dict, lane: str | None = None) -> dict:
    severities = {f["severity"] for f in flags}
    v = "block" if "block" in severities else "review" if "warn" in severities else "ok"
    auto = rules["autonomy"]
    eligible = (v == "ok" and category in auto["allowed_categories"]
                and (lane is None or lane in auto["auto_send_lanes"]))
    return {"verdict": v, "category": category, "auto_send_eligible": eligible}
