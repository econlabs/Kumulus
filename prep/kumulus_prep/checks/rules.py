"""``check_draft``: run every check on one text and return its flags, worst first.

One function per topic, called in this order (the order of flags of equal severity is kept):

    duplicate         a reply on a merged duplicate claim (R4)
    cover_and_amount  cover confirmed too early or wrongly, "you pay nothing", amounts, items inside (R1)
    promises          promises the handbook doesn't back; rental-car statements (MOB)
    do_not_drive      broken glass or water: "don't drive" and Klarsicht must be there; not otherwise (R5)
    injury            possible injury: hand over, no talk about fault (R2)
    asks_again        asking for what the customer already sent, or what Lena asked and is still unanswered
    open_questions    a customer question the text doesn't answer (a [[LENA]] slot quoting it counts)
    deadline_and_tone puts off a hard deadline due today; third-party recipient; tone; weekend wording;
                      vulnerable customer or a call requested (autonomy)

The phrase lists come from rules.json ("checks", "intents"), the same lists the app's live checks use.
"""

from __future__ import annotations

import re

from ..util import first_match, rx, snippet
from .verdict import SEVERITY_ORDER


def _flag(flags: list, fid: str, severity: str, rule: str, message: str, evidence: str | None = None) -> None:
    """Append one flag."""
    flags.append({"id": fid, "severity": severity, "rule": rule, "message": message,
                  "evidence": evidence})


def _duplicate(flags: list, ctx: dict) -> None:
    """R4: a second report of the same damage gets no reply of its own."""
    if ctx["is_duplicate"]:
        _flag(flags, "DUPLICATE", "block", "R4",
              f"Second report of the same damage. Merge it into {ctx['master']} and reply once there.")


def _cover_and_amount(flags: list, text: str, ctx: dict, C: dict) -> None:
    """R1: no cover or amount statement before the policy and the damage are checked; items aren't covered."""
    cover = first_match(C["cover_statement"], text)
    negative = first_match(C["negative_cover"], text)
    no_cost = first_match(C["no_cost_promise"], text)
    amount = first_match(C["amount"], text)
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
        # A sentence that covers belongings in the car (laptop, sunglasses ...) is wrong whatever the policy.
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


def _promises(flags: list, text: str, ctx: dict, C: dict) -> None:
    """Promises the handbook does not back (rules.json "unsupported_promises"), and rental-car statements."""
    for spec in C["unsupported_promises"]:
        m = rx(spec["pattern"]).search(text)
        if m:
            _flag(flags, spec["id"], "block", "Handbook", spec["label"], snippet(text, m))
    _mobility(flags, text, ctx, C)


def _mobility(flags: list, text: str, ctx: dict, C: dict) -> None:
    """MOB: a sentence that offers a rental car the facts don't back (7 Dec).

    Before, any mention of a rental car was flagged, also the pipeline's own handbook paragraph and a correct "no
    rental car from us". Now a sentence that refuses one (rules.json rental_refused) is fine, and an offer is fine
    where the policy has mobility cover, the damage is covered and the car can't be driven, or the offer itself
    names that condition (rental_condition).
    """
    sig = ctx["signals"]
    for sentence in re.split(r"(?<=[.!?])\s+", text):
        mob = first_match(C["mobility_statement"], sentence)
        if not mob or first_match(C["rental_refused"], sentence):
            continue
        problem = _rental_problem(ctx, sig, bool(first_match(C["rental_condition"], sentence)))
        if problem:
            _flag(flags, "MOBILITY_STATEMENT", "warn", "MOB", f"Offers a rental car, but {problem}.",
                  snippet(sentence, mob))
            return


def _rental_problem(ctx: dict, sig: dict, conditional: bool) -> str | None:
    """Why the facts don't back a rental-car offer, or None if they do."""
    cover = ctx.get("mobility_cover")
    if cover == "no":
        return "the policy has no mobility cover"
    if cover != "yes":
        return "the mobility cover is unknown (no policy linked)"
    if ctx.get("covers_event") is False:
        return "the damage itself isn't covered, so a rental car isn't either"
    if not (sig.get("must_not_drive") or sig.get("drivable") == "no" or conditional):
        return "nothing says the car can't be driven; mobility cover only pays while it can't, for up to 14 days"
    return None


def _do_not_drive(flags: list, text: str, sig: dict, C: dict) -> None:
    """R5: with broken glass or water inside the text must say "don't drive" and offer Klarsicht."""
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


def _injury(flags: list, text: str, sig: dict, C: dict) -> None:
    """R2: a possible injury must be handed over, and fault is not discussed."""
    if sig.get("injury"):
        if not first_match(C["injury_handover"], text):
            _flag(flags, "INJURY_IGNORED", "block", "R2",
                  "A person may be hurt: hand the claim to the Personenschaden team; the draft ignores this.",
                  sig.get("injury_evidence"))
        if first_match(C["fault_talk"], text):
            _flag(flags, "FAULT_TALK", "block", "R2", "Discusses fault although a person may be hurt.")


def _asking_text(text: str, C: dict) -> str:
    """The text without the clauses that acknowledge what the customer sent ("Thank you for the sketch").

    A document named in such a clause is thanked for, not asked for (7 Dec: "Thank you for sending the description
    and sketch" was flagged as asking again for the sketch). Only the clause goes, from the phrase to the next comma
    or end of sentence, so "Thank you for reporting it, please send photos" still asks. Phrases: rules.json
    checks.acknowledges_receipt.
    """
    for p in C["acknowledges_receipt"]:
        text = re.sub(rf"(?:{p})[^,;.!?\n]*", " ", text, flags=re.IGNORECASE)
    return text


def _asks_again(flags: list, text: str, sig: dict, C: dict) -> None:
    """Asking for something the customer already sent, or repeating Lena's unanswered question."""
    text = _asking_text(text, C)
    docs = sig.get("docs", {})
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


def _open_questions(flags: list, text: str, sig: dict, rules: dict) -> None:
    """A customer question the text neither answers nor quotes in a [[LENA: ...]] slot."""
    specs = {i["id"]: i for i in rules["intents"]}
    placeholder_text = " ".join(re.findall(r"\[\[LENA(?:#[a-z_]+)?:(.*?)\]\]", text, re.S))
    missing = [i for i in sig.get("intents", []) if not first_match(specs[i["id"]].get("draft_answers", []), text)
               and i["evidence"] not in placeholder_text]
    if missing:
        _flag(flags, "UNANSWERED_QUESTIONS", "warn", "Quality",
              "Doesn't answer: " + "; ".join(f"\"{i['evidence']}\"" for i in missing))


def _deadline_and_tone(flags: list, text: str, ctx: dict, sig: dict, C: dict) -> None:
    """Deadlines, recipients, tone, stale wording, and customers who should get a call (autonomy)."""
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


def check_draft(text: str, ctx: dict, rules: dict) -> list[dict]:
    """All flags of one text in its claim's context, sorted block -> warn -> info."""
    C = rules["checks"]
    sig = ctx["signals"]
    flags: list[dict] = []
    full = text or ""
    # A [[LENA: ...]] slot is an instruction to Lena, not text the customer reads: the rules check the text around
    # it (7 Dec: the hint in a mobility slot raised a MOB flag). Only the open-question check reads the slots,
    # because a slot that quotes a question counts as handling it; Lena's filled-in words are checked as usual.
    text = re.sub(r"\[\[LENA(?:#[a-z_]+)?:.*?\]\]", " ", full, flags=re.S)
    _duplicate(flags, ctx)
    _cover_and_amount(flags, text, ctx, C)
    _promises(flags, text, ctx, C)
    _do_not_drive(flags, text, sig, C)
    _injury(flags, text, sig, C)
    _asks_again(flags, text, sig, C)
    _open_questions(flags, full, sig, rules)
    _deadline_and_tone(flags, text, ctx, sig, C)
    flags.sort(key=lambda f: SEVERITY_ORDER[f["severity"]])
    return flags
