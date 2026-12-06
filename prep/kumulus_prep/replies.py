"""Suggested replies that follow the handbook. Anything the handbook doesn't settle becomes a
[[LENA: ...]] placeholder, so a human has to fill it in before the message can go out."""

from __future__ import annotations

import re

from .util import fmt_eur

SIGN_OFF = "Kind regards\nLena Huber\nMotor Claims, Kumulus Versicherung"
FOUR_SIDES = "all four sides of the car and close-ups of the damaged areas"
R5_COVERED = ("Please don't drive the car until the glass has been repaired. Please book the repair with our "
              "glass partner Klarsicht Autoglas; they repair the car at your address.")
R5_NOT_COVERED = ("For your safety, please don't drive the car until the glass has been repaired. If you like, our "
                  "glass partner Klarsicht Autoglas can repair it at your address.")
R5_WATER = " If you can, cover the opening with plastic sheeting to keep more water out."

CHANNEL_WORDS = {"voice": "by phone", "app": "in the app", "email": "by e-mail", "whatsapp": "on WhatsApp",
                 "phone": "by phone"}

# Answers for customer questions. "auto" = grounded in the handbook or Lena's own sent messages.
INTENT_ANSWERS = {
    "assessment_visit": ("auto", None),  # covered by the Dekra paragraph
    "where_to_send_photos": ("auto", None),  # covered by the photo paragraph
    "coverage_question": ("auto", "I can confirm what is paid once Dekra has assessed the damage and I have "
                                  "checked your policy."),
    "can_drive": ("lena", "The handbook only forbids driving with broken glass or water inside; confirm the car "
                          "is safe to drive."),
    "flat_amount": ("lena", "Answer the question about a flat payout; the handbook has no rule on this."),
    "own_repair": ("lena", "Suggested: 'Please don't have the dents repaired before Dekra has seen the car.'"),
    "registration_document": ("lena", "Say whether the registration document is needed."),
    "cost_estimate": ("lena", "Suggested: 'You don't need a cost estimate yet; Dekra assesses the damage first.'"),
    "mobility": ("lena", "Rental car: mobility cover only pays while the car can't be driven, for up to 14 days."),
    "premium": ("lena", "Answer the question about the premium; the handbook has no rule on this."),
    "parked_under_tree": ("lena", "Answer whether parking under a tree matters."),
    "drive_in_assessment": ("lena", "Say whether Kumulus offers drive-in assessment points."),
    "workshop_booked_out": ("lena", "Suggested: 'You don't need to book a workshop yet; after Dekra's assessment "
                                    "you can choose one of our partner workshops.'"),
    "leasing": ("lena", "Leasing company: do NOT say they needn't inform it; check the leasing terms."),
    "holiday": ("lena", "The customer leaves on holiday with this car; decide whether to prioritise the assessment."),
    "callback": ("lena", "The customer asked for a call. Call, or say when you will."),
}


def open_questions(sig: dict, pol: dict | None, cov: dict, rules: dict) -> list[dict]:
    """Customer questions that no handbook-grounded paragraph answers, so Lena has to."""
    auto = set(rules["intent_handling"]["auto_answerable"])
    out = []
    for intent in sig["intents"]:
        iid = intent["id"]
        if iid in auto:
            continue
        if iid == "can_drive" and sig["must_not_drive"]:
            continue  # answered by the R5 paragraph
        if iid == "mobility" and sig["must_not_drive"] and pol and pol.get("mobility_cover") == "yes" \
                and cov.get("covers_event"):
            continue  # answered by the mobility paragraph
        out.append(intent)
    return out


def _placeholder(intent: dict, not_covered: bool = False) -> str:
    hint = INTENT_ANSWERS.get(intent["id"], ("lena", "Answer this question."))[1]
    if not_covered and intent["id"] == "mobility":
        hint = "The own damage isn't covered, so there is no rental car either; say so kindly."
    return f"Customer asked: \"{intent['evidence']}\" {hint}"


def greeting(policy: dict | None, claim: dict) -> str:
    if policy and policy.get("holder_name"):
        return f"Hello {policy.get('holder_title') or ''} {policy['holder_name'].split()[-1]},".replace("  ", " ")
    if claim.get("reported_name"):
        return f"Hello {claim['reported_name']},"
    return "Hello,"


def _join_channels(channels: list[str]) -> str:
    words = list(dict.fromkeys(CHANNEL_WORDS.get(c, c) for c in channels))
    return words[0] if len(words) == 1 else ", ".join(words[:-1]) + " and " + words[-1]


def _photo_paragraph(photos: int, channel: str, complete_min: int) -> str:
    verb, where = {
        "sms": ("upload", "with the link in our text message"),
        "app": ("upload", "in the Kumulus app"),
        "email": ("send", "as a reply to this e-mail or upload them in the Kumulus app"),
        "whatsapp": ("send", "here on WhatsApp"),
    }.get(channel, ("upload", "in the Kumulus app"))
    if photos == 0:
        return f"Please {verb} photos of the damage {where}: {FOUR_SIDES}."
    if photos < complete_min:
        return (f"Thank you for the photos. If you can, please also {verb} pictures of all four sides of the car "
                f"{where}.")
    return "Thank you for the photos, that is all we need for now."


def _message(to, channel, recipient, text, placeholders, basis, subject=None, internal=False,
             before_sending=None):
    before_sending = before_sending or []
    return {"to": to, "channel": channel, "recipient": recipient, "subject": subject, "text": text,
            "placeholders": placeholders, "before_sending": before_sending,
            "needs_lena": bool(placeholders or before_sending), "basis": basis, "internal": internal}


def _compose(greet: str, paragraphs: list[str]) -> str:
    return greet + "\n\n" + "\n\n".join(p for p in paragraphs if p) + "\n\n" + SIGN_OFF


def storm_reply(item: dict, rules: dict) -> dict:
    sig, pol, cov = item["signals"], item["policy_row"], item["coverage_check"]
    master = item["master_claim_id"]
    vehicle = f"your {pol['vehicle']} ({pol['plate']})" if pol else "your car"
    placeholders, basis = [], ["R1 (no cover or amounts before assessment)", "R6 (Dekra)", "R7 (reply within a day)"]

    intro = f"Thank you for reporting the hail damage to {vehicle}. Your claim number is {master}."
    if len(item["claim_ids"]) > 1:
        intro += (f" You reported the damage {_join_channels(item['member_channels'])}; I have combined the "
                  f"reports under this number, so all updates will come here.")
        basis.append("R4 (duplicates merged, one reply)")
    if sig["frustration"] or sig["reported_before"]:
        intro += " I'm sorry for the wait: we received far more claims than usual after Monday's storm."
    paragraphs = [intro]

    if sig["must_not_drive"]:
        paragraphs.append(R5_COVERED + (R5_WATER if sig["water_inside"] else ""))
        basis.append("R5 (broken glass or water: do not drive, offer Klarsicht)")
        if pol and pol.get("mobility_cover") == "yes" and cov.get("covers_event"):
            paragraphs.append("Your policy includes mobility cover: while the car can't be driven, you can rent a "
                              "car for up to 14 days. Please book it with our partner Isar Mobil and quote your "
                              "claim number.")
            basis.append("Mobility cover (up to 14 days)")

    if sig["vulnerable"]:
        placeholders.append(f"Customer said: \"{sig['vulnerable']}\" Agree on photos by phone instead of "
                            f"asking for an upload.")
    else:
        paragraphs.append(_photo_paragraph(sig["docs"]["photos"], item["reply_channel"],
                                           rules["thresholds"]["photos_complete_min"]))
    paragraphs.append("An assessor from Dekra will look at the damage and will contact you to arrange an appointment.")

    for intent in sig["intents"]:
        mode, text = INTENT_ANSWERS.get(intent["id"], ("lena", None))
        if mode == "auto" and text:
            paragraphs.append(text)
    placeholders += [_placeholder(i) for i in open_questions(sig, pol, cov, rules)]
    for ph in placeholders:
        paragraphs.append(f"[[LENA: {ph}]]")

    paragraphs.append("Once the assessor's report is in, I will contact you about the next steps.")
    return _message("customer", item["reply_channel"], item["customer"]["contact"],
                    _compose(greeting(pol, item["master_claim"]), paragraphs), placeholders, basis)


def not_covered_reply(item: dict, rules: dict) -> dict:
    sig, pol, cov = item["signals"], item["policy_row"], item["coverage_check"]
    master = item["master_claim_id"]
    intro = (f"Thank you for reporting the hail damage to your {pol['vehicle']} ({pol['plate']}). "
             f"Your claim number is {master}.")
    if len(item["claim_ids"]) > 1:
        intro += (f" You reported the damage {_join_channels(item['member_channels'])}; I have combined the "
                  f"reports under this number.")
    if sig["frustration"] or sig["reported_before"]:
        intro += " I'm sorry for the wait: we received far more claims than usual after Monday's storm."
    body = ("I have checked your policy. It is a liability policy (Haftpflicht): it pays for damage you cause to "
            "other people and their property, but not for damage to your own car. Unfortunately, this means we "
            "cannot pay for the hail damage to your car.")
    placeholders = ["Bad news: read the policy once more and decide the wording before sending."]
    context = []
    if sig["company_car"]:
        context.append("it's a company car (check the employer's insurance)")
    if sig["leased"]:
        context.append("it's leased (the leasing contract usually requires full cover)")
    if sig["full_cover_belief"]:
        context.append("the customer believes they have full cover")
    if context:
        placeholders.append("Context: " + "; ".join(context) + ".")
    placeholders += [_placeholder(i, not_covered=True) for i in open_questions(sig, pol, cov, rules)]
    paragraphs = [intro, body]
    if any(i["id"] in ("assessment_visit", "where_to_send_photos") for i in sig["intents"]):
        paragraphs.append("As the damage to your car isn't covered, you don't need to send photos and no "
                          "assessor will come to see the car.")
    basis = ["Haftpflicht pays nothing for the own car (handbook)", "R1 (policy checked)"]
    if sig["must_not_drive"]:
        paragraphs.append(R5_NOT_COVERED + (R5_WATER if sig["water_inside"] else ""))
        basis.append("R5 (safety applies whatever the cover)")
    paragraphs += [f"[[LENA: {p}]]" for p in placeholders] + [
        "I'm sorry I can't give you better news. If you have any questions, just reply to this message."]
    return _message("customer", item["reply_channel"], item["customer"]["contact"],
                    _compose(greeting(pol, item["master_claim"]), paragraphs), placeholders, basis)


def injury_messages(item: dict, deadline: dict) -> list[dict]:
    pol, claim = item["policy_row"], item["master_claim"]
    customer = _message(
        "customer", item["reply_channel"], item["customer"]["contact"],
        _compose(greeting(pol, claim), [
            "Thank you for your report. As someone may have been injured, our bodily injury team "
            "(Personenschaden) will take over this part of your claim and will contact you.",
            "Please send me the police reference number as soon as you have it."]),
        [], ["R2 (hand over within 24 hours, no talk about fault)"])
    own = ""
    cov = item["coverage_check"]
    if cov.get("covers_event") is False:
        own = (f" Note: the customer's own damage is not covered, because a {cov['coverage']} policy does not pay "
               f"for accidents the driver causes. Tell the customer once the handover is done.")
    handover = _message(
        "personenschaden_team", "internal", "Personenschaden team", (
            f"Handover {item['master_claim_id']} ({pol['holder_name']}, {pol['vehicle']} {pol['plate']}, "
            f"{pol['coverage']}). {deadline['detail']} Handover due by {deadline['due_at'].replace('T', ' ')} "
            f"(24 hours after the report, R2).{own}"),
        [], ["R2"], subject=f"Personenschaden handover {item['master_claim_id']}", internal=True)
    return [handover, customer]


def approval_messages(item: dict, deadline: dict) -> list[dict]:
    d = deadline["data"]
    pol, claim = item["policy_row"], item["master_claim"]
    cov = item["coverage_check"]
    deductible = cov.get("deductible")
    if not d.get("within_tolerance"):
        return [_message("workshop", "email", d.get("workshop_address"),
                         "[[LENA: the estimate is more than 10% above the assessor's figure, so it may not be "
                         "approved (R3). Negotiate or decline.]]", ["Estimate above the 10% limit"], ["R3"])]
    workshop_name = re.sub(r"\s+GmbH$", "", d.get("workshop") or "workshop")
    workshop_text = (
        f"Dear {workshop_name} team,\n\nThank you for your cost estimate for the {pol['vehicle']} {pol['plate']} "
        f"(claim {item['master_claim_id']}) of {fmt_eur(d['estimate_eur'])} net. It is within the assessor's "
        f"figure of {fmt_eur(d['assessor_eur'])}, so I approve the repair (Reparaturfreigabe)."
        + (f" Please go ahead with the slot on {d['slot']}." if d.get("slot") else "")
        + (f"\n\nThe customer's deductible of {fmt_eur(deductible)} will be deducted from our payment to you."
           if deductible else "")
        + f"\n\n{SIGN_OFF}")
    customer_text = _compose(greeting(pol, claim), [
        f"I have approved the repair at {d['workshop']}."
        + (f" They have a repair slot on {d['slot']} and will contact you about the details." if d.get("slot") else ""),
        f"Your deductible of {fmt_eur(deductible)} will be deducted from the payment to the workshop."
        if deductible else ""])
    return [
        _message("workshop", "email", d.get("workshop_address"), workshop_text, [], ["R3"],
                 subject=f"Repair approval {item['master_claim_id']} / {pol['plate']}"),
        _message("customer", item["reply_channel"], item["customer"]["contact"], customer_text, [],
                 ["R3", "deductible as in Lena's earlier approvals"]),
    ]


def rental_messages(item: dict, deadline: dict) -> list[dict]:
    d = deadline["data"]
    pol, claim = item["policy_row"], item["master_claim"]
    extra = " until the car is ready" if d.get("ready") else ""
    team_lead = _message(
        "team_lead", "internal", "Team lead", (
            f"Request: written approval to extend the rental car for {item['master_claim_id']} "
            f"({pol['holder_name']}, {pol['vehicle']} {pol['plate']}). {deadline['detail']} "
            f"Please approve the rental{extra}."),
        [], ["Mobility cover: longer than 14 days needs written team-lead approval before day 14 ends"],
        subject=f"Rental extension {item['master_claim_id']}", internal=True)
    customer = _message(
        "customer", item["reply_channel"], item["customer"]["contact"],
        _compose(greeting(pol, claim), [
            "Thank you for letting me know about the delay.",
            "Your mobility cover pays for the rental car for up to 14 days, and that period ends today. I have "
            "asked my team lead to approve a longer rental until your car is ready and will let you know as soon "
            "as I have an answer."]),
        [], ["Mobility cover (14 days)", "no promise before team-lead approval"])
    return [team_lead, customer]


def follow_up_reply(item: dict, customer_messages: list[dict], rules: dict) -> dict:
    """Reply to a customer who sent what we asked for and has been waiting since."""
    pol, claim, sig = item["policy_row"], item["master_claim"], item["signals"]
    texts = " ".join(m.get("body") or "" for m in customer_messages)
    if re.search(r"sketch", texts, re.I):
        what = "the description and sketch"
    elif re.search(r"certificate", texts, re.I):
        what = "the game certificate"
    elif re.search(r"police report", texts, re.I):
        what = "the police report"
    elif re.search(r"reference", texts, re.I):
        what = "the police reference number"
    else:
        what = "your message"
    step = rules["next_steps_after_document"].get(claim["event_type"], {"text": "[[LENA: next step]]"})
    placeholders = re.findall(r"\[\[LENA: (.*?)\]\]", step["text"])
    before = [step["action"]] if step.get("action") and not placeholders else []
    paragraphs = [f"Thank you for sending {what}, and I'm sorry it took us so long to reply.", step["text"]]
    basis = ["R7 (reply owed since the customer's message)"]
    if sig["must_not_drive"]:
        paragraphs.append(R5_COVERED)
        basis.append("R5 (broken glass: do not drive, offer Klarsicht)")
    return _message("customer", item["reply_channel"], item["customer"]["contact"],
                    _compose(greeting(pol, claim), paragraphs), placeholders, basis, before_sending=before)


def resend_reply(item: dict) -> dict | None:
    last = item["signals"].get("last_outbound")
    pol, claim = item["policy_row"], item["master_claim"]
    if not last or not last.get("body"):
        return None
    core = last["body"].split("\n\n")
    core = [p for p in core[1:] if not p.startswith("Kind regards")] or core
    when = f"{last['at'][8:10]}.{last['at'][5:7]}."
    paragraphs = [f"In case you missed it, here is my message from {when} in the Kumulus app:"] + \
                 [f"> {p}" for p in core]
    basis = ["The app message was never opened; resend Lena's own text by e-mail"]
    if item["signals"]["must_not_drive"]:
        paragraphs.append(R5_COVERED)
        basis.append("R5 (broken glass: do not drive, offer Klarsicht)")
    email = pol.get("holder_email") if pol else None
    msg = _message("customer", "email", email, _compose(greeting(pol, claim), paragraphs), [], basis,
                   before_sending=["Re-read: this resends your own message from " + when])
    msg["origin"] = "resend_of_lena_message"
    return msg
