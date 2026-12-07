"""Replies on claims from before the storm.

    follow_up_reply     the customer sent what we asked for (sketch, certificate, police report ...) and has
                        been waiting since; thank them, apologise, and name the next step from rules.json
    resend_reply        Lena's app message was never opened; resend her own text by e-mail
    older_safety_reply  do-not-drive + Klarsicht for an older claim pulled into safety (do_not_drive_first)
"""

from __future__ import annotations

import re

from .compose import compose, greeting, message
from .texts import R5_COVERED


def _what_was_sent(customer_messages: list[dict]) -> str:
    """Name what the customer sent, from their messages ('the police report', 'your message' ...)."""
    texts = " ".join(m.get("body") or "" for m in customer_messages)
    if re.search(r"sketch", texts, re.I):
        return "the description and sketch"
    if re.search(r"certificate", texts, re.I):
        return "the game certificate"
    if re.search(r"police report", texts, re.I):
        return "the police report"
    if re.search(r"reference", texts, re.I):
        return "the police reference number"
    return "your message"


def follow_up_reply(item: dict, customer_messages: list[dict], rules: dict) -> dict:
    """Reply to a customer who sent what we asked for and has been waiting since (R7)."""
    pol, claim, sig = item["policy_row"], item["master_claim"], item["signals"]
    what = _what_was_sent(customer_messages)
    # The next step per event type (rules.json next_steps_after_document); unknown -> a slot for Lena. When a lawyer
    # has written for the other side, "we will contact the other side" is moot: rules.json next_step_when_lawyer.
    lawyer = any(d["kind"] == "lawyer_response" for d in item["deadlines"])
    step = rules["next_step_when_lawyer"] if lawyer else \
        rules["next_steps_after_document"].get(claim["event_type"], {"text": "[[LENA: next step]]"})
    placeholders = re.findall(r"\[\[LENA: (.*?)\]\]", step["text"])
    before = [step["action"]] if step.get("action") and not placeholders else []
    paragraphs = [f"Thank you for sending {what}, and I'm sorry it took us so long to reply.", step["text"]]
    basis = ["R7 (reply owed since the customer's message)"]
    if sig["must_not_drive"]:
        paragraphs.append(R5_COVERED)
        basis.append("R5 (broken glass: do not drive, offer Klarsicht)")
    return message("customer", item["reply_channel"], item["customer"]["contact"],
                   compose(greeting(pol, claim), paragraphs), placeholders, basis, before_sending=before)


def resend_reply(item: dict) -> dict | None:
    """Resend Lena's last (unopened) app message by e-mail, quoted; None if there is nothing to resend."""
    last = item["signals"].get("last_outbound")
    pol, claim = item["policy_row"], item["master_claim"]
    if not last or not last.get("body"):
        return None
    # Quote her paragraphs without her greeting and sign-off.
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
    msg = message("customer", "email", email, compose(greeting(pol, claim), paragraphs), [], basis,
                  before_sending=["Re-read: this resends your own message from " + when])
    msg["origin"] = "resend_of_lena_message"
    return msg


def older_safety_reply(item: dict) -> dict:
    """Short R5 message for an older claim in safety when there is nothing else to resend or answer."""
    pol, claim = item["policy_row"], item["master_claim"]
    return message("customer", item["reply_channel"], item["customer"]["contact"],
                   compose(greeting(pol, claim), [R5_COVERED]), [],
                   ["R5 (broken glass: do not drive, offer Klarsicht)"])
