"""Building blocks of every suggested message: greeting, photo paragraph, placeholders, the record itself.

A message record is a dict: {to, channel, recipient, subject, text, placeholders, slots, before_sending,
needs_lena, basis, internal}. ``slots`` are the [[LENA]] parts in order, each with its key: the question type
for a customer question ([[LENA#flat_amount: ...]], SPEC P4), None for any other decision. ``basis`` lists the handbook rules the text rests on (shown next to the message);
``needs_lena`` is true when there is a [[LENA]] part to fill in or a step to do before sending.
"""

from __future__ import annotations

import re

from .texts import CHANNEL_WORDS, FOUR_SIDES, INTENT_ANSWERS, MOBILITY_HINTS, SIGN_OFF

# A slot: [[LENA: prompt]] or, for a customer question, [[LENA#<question type>: prompt]] (SPEC P4).
SLOT_RX = re.compile(r"\[\[LENA(?:#([a-z_]+))?:\s*(.*?)\]\]", re.S)


def slot(prompt: str, key: str | None = None) -> str:
    """A slot for Lena in a message text; ``key`` is the question type, so "answer once" can fill every
    slot of that type with the same approved answer (D6)."""
    return f"[[LENA#{key}: {prompt}]]" if key else f"[[LENA: {prompt}]]"


def slots_in(text: str) -> list[dict]:
    """The slots of a text in order: [{key (question type or None), prompt}]."""
    return [{"key": m.group(1), "prompt": m.group(2).strip()} for m in SLOT_RX.finditer(text or "")]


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


def placeholder(intent: dict, not_covered: bool = False, pol: dict | None = None) -> str:
    """The text of Lena's slot for one question: the customer's words plus a hint how to answer.

    The mobility hint follows the case: the damage isn't covered, the policy has no mobility cover, or it has one
    that doesn't pay while the car can still be driven (texts.py MOBILITY_HINTS). Without a policy it stays generic.
    """
    hint = INTENT_ANSWERS.get(intent["id"], ("lena", "Answer this question."))[1]
    if intent["id"] == "mobility":
        if not_covered:
            hint = MOBILITY_HINTS["not_covered"]
        elif pol and pol.get("mobility_cover") != "yes":
            hint = MOBILITY_HINTS["no_cover"]
        elif pol:
            hint = MOBILITY_HINTS["drivable"]
    return f"Customer asked: \"{intent['evidence']}\" {hint}"


def greeting(policy: dict | None, claim: dict) -> str:
    """'Hello Ms Popescu,' from the policy holder; else the reported name; else 'Hello,'."""
    if policy and policy.get("holder_name"):
        return f"Hello {policy.get('holder_title') or ''} {policy['holder_name'].split()[-1]},".replace("  ", " ")
    if claim.get("reported_name"):
        return f"Hello {claim['reported_name']},"
    return "Hello,"


def join_channels(channels: list[str]) -> str:
    """'by phone and in the app' for the channels a damage was reported on (each named once)."""
    words = list(dict.fromkeys(CHANNEL_WORDS.get(c, c) for c in channels))
    return words[0] if len(words) == 1 else ", ".join(words[:-1]) + " and " + words[-1]


def photo_paragraph(photos: int, channel: str, complete_min: int) -> str:
    """Ask for photos the way the reply channel allows, thank for some, or confirm we have enough.

    Args:
        photos: photos the customer already sent; complete_min: from config.yaml (photos_complete_min).
    """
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


def message(to, channel, recipient, text, placeholders, basis, subject=None, internal=False,
            before_sending=None) -> dict:
    """The message record (see the module docstring); ``slots`` lists its [[LENA]] slots with their keys."""
    before_sending = before_sending or []
    return {"to": to, "channel": channel, "recipient": recipient, "subject": subject, "text": text,
            "placeholders": placeholders, "slots": slots_in(text), "before_sending": before_sending,
            "needs_lena": bool(placeholders or before_sending), "basis": basis, "internal": internal}


def compose(greet: str, paragraphs: list[str]) -> str:
    """Greeting, the non-empty paragraphs and the sign-off, separated by blank lines."""
    return greet + "\n\n" + "\n\n".join(p for p in paragraphs if p) + "\n\n" + SIGN_OFF
