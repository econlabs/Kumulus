"""The two replies to a hailstorm claim: the storm reply and the "not covered" reply.

The storm reply never confirms cover or amounts before the assessment (R1), announces Dekra (R6), says
"don't drive" with the Klarsicht offer when glass is broken or water got in (R5), offers the rental car
when mobility cover applies, asks for photos the way the channel allows, and leaves a [[LENA]] slot for
every question the handbook doesn't answer. Duplicates get one reply that names both reports (R4).

The "not covered" reply (Haftpflicht only) explains kindly that the own car is not covered; safety (R5)
still applies. It is never sent without Lena reading it.
"""

from __future__ import annotations

from .compose import compose, greeting, join_channels, message, open_questions, photo_paragraph, placeholder, slot
from .texts import INTENT_ANSWERS, R5_COVERED, R5_NOT_COVERED, R5_WATER

_SORRY = " I'm sorry for the wait: we received far more claims than usual after Monday's storm."


def storm_reply(item: dict, rules: dict) -> dict:
    """The standard reply to a storm claim (see the module docstring)."""
    sig, pol, cov = item["signals"], item["policy_row"], item["coverage_check"]
    master = item["master_claim_id"]
    vehicle = f"your {pol['vehicle']} ({pol['plate']})" if pol else "your car"
    placeholders, basis = [], ["R1 (no cover or amounts before assessment)", "R6 (Dekra)", "R7 (reply within a day)"]

    # Thanks, claim number, one reply for duplicate reports, an apology to people who chased us.
    intro = f"Thank you for reporting the hail damage to {vehicle}. Your claim number is {master}."
    if len(item["claim_ids"]) > 1:
        intro += (f" You reported the damage {join_channels(item['member_channels'])}; I have combined the "
                  f"reports under this number, so all updates will come here.")
        basis.append("R4 (duplicates merged, one reply)")
    if sig["frustration"] or sig["reported_before"]:
        intro += _SORRY
    paragraphs = [intro]

    # Safety first: don't drive, Klarsicht, and the rental car if the policy has mobility cover.
    if sig["must_not_drive"]:
        paragraphs.append(R5_COVERED + (R5_WATER if sig["water_inside"] else ""))
        basis.append("R5 (broken glass or water: do not drive, offer Klarsicht)")
        if pol and pol.get("mobility_cover") == "yes" and cov.get("covers_event"):
            paragraphs.append("Your policy includes mobility cover: while the car can't be driven, you can rent a "
                              "car for up to 14 days. Please book it with our partner Isar Mobil and quote your "
                              "claim number.")
            basis.append("Mobility cover (up to 14 days)")

    # Photos (by phone for a vulnerable customer) and the assessor.
    if sig["vulnerable"]:
        placeholders.append(f"Customer said: \"{sig['vulnerable']}\" Agree on photos by phone instead of "
                            f"asking for an upload.")
    else:
        paragraphs.append(photo_paragraph(sig["docs"]["photos"], item["reply_channel"],
                                          rules["thresholds"]["photos_complete_min"]))
    paragraphs.append("An assessor from Dekra will look at the damage and will contact you to arrange an appointment.")

    # Questions: handbook-grounded answers as text, everything else as a slot for Lena, keyed by question type.
    for intent in sig["intents"]:
        mode, text = INTENT_ANSWERS.get(intent["id"], ("lena", None))
        if mode == "auto" and text:
            paragraphs.append(text)
    keys = [None] * len(placeholders)
    for i in open_questions(sig, pol, cov, rules):
        placeholders.append(placeholder(i, pol=pol))
        keys.append(i["id"])
    for ph, key in zip(placeholders, keys):
        paragraphs.append(slot(ph, key))

    paragraphs.append("Once the assessor's report is in, I will contact you about the next steps.")
    return message("customer", item["reply_channel"], item["customer"]["contact"],
                   compose(greeting(pol, item["master_claim"]), paragraphs), placeholders, basis)


def not_covered_reply(item: dict, rules: dict) -> dict:
    """The reply to a storm claim on a liability-only policy (see the module docstring)."""
    sig, pol, cov = item["signals"], item["policy_row"], item["coverage_check"]
    master = item["master_claim_id"]
    intro = (f"Thank you for reporting the hail damage to your {pol['vehicle']} ({pol['plate']}). "
             f"Your claim number is {master}.")
    if len(item["claim_ids"]) > 1:
        intro += (f" You reported the damage {join_channels(item['member_channels'])}; I have combined the "
                  f"reports under this number.")
    if sig["frustration"] or sig["reported_before"]:
        intro += _SORRY
    body = ("I have checked your policy. It is a liability policy (Haftpflicht): it pays for damage you cause to "
            "other people and their property, but not for damage to your own car. Unfortunately, this means we "
            "cannot pay for the hail damage to your car.")
    # Bad news always passes a person, with what makes it harder (company car, leasing, believed full cover).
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
    keys = [None] * len(placeholders)
    for i in open_questions(sig, pol, cov, rules):
        placeholders.append(placeholder(i, not_covered=True))
        keys.append(i["id"])
    paragraphs = [intro, body]
    if any(i["id"] in ("assessment_visit", "where_to_send_photos") for i in sig["intents"]):
        paragraphs.append("As the damage to your car isn't covered, you don't need to send photos and no "
                          "assessor will come to see the car.")
    basis = ["Haftpflicht pays nothing for the own car (handbook)", "R1 (policy checked)"]
    if sig["must_not_drive"]:
        paragraphs.append(R5_NOT_COVERED + (R5_WATER if sig["water_inside"] else ""))
        basis.append("R5 (safety applies whatever the cover)")
    paragraphs += [slot(p, key) for p, key in zip(placeholders, keys)] + [
        "I'm sorry I can't give you better news. If you have any questions, just reply to this message."]
    return message("customer", item["reply_channel"], item["customer"]["contact"],
                   compose(greeting(pol, item["master_claim"]), paragraphs), placeholders, basis)
