"""The customer's texts of a claim group, and the sentence-level search the phrase rules run on them.

A ``TextItem`` is one piece of text with its time and source: the intake summary, a message body, one
caller turn of a call, or the damage the voice agent captured. Messages from the claims team, from the
system, and e-mails from third parties (workshop, lawyer) are not customer texts.

Phrase rules are matched sentence by sentence, so a negation in one sentence ("nobody was hurt") only
cancels a hit in that same sentence.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime

from ..linking import PolicyMatch
from ..loader import Dataset
from ..util import first_match, matches_any, norm_email

# Lena's phone notes start with this; the rest is what the customer said.
PHONE_NOTE_PREFIX = re.compile(r"^Phone note:\s*Customer called\.\s*", re.IGNORECASE)
# Split after . ! ? followed by whitespace, or at line breaks.
SENTENCE_SPLIT = re.compile(r"(?<=[.!?])\s+|\n+")


@dataclass
class TextItem:
    """One piece of customer text."""
    at: datetime
    source: str          # intake | message | call | captured
    ref: str             # claim id (intake), message id, or call id
    channel: str
    text: str


def customer_emails(ds: Dataset, claim_ids: list[str], matches: dict[str, PolicyMatch]) -> set[str]:
    """The customer's e-mail addresses: reported on the claims and the holder's address on the linked policy."""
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
    """True for an inbound message from the customer (app, WhatsApp, SMS, or e-mail from a customer address).

    An e-mail from another address is a third party (workshop, lawyer, assessor), not the customer.
    """
    if m["direction"] != "inbound" or m["channel"] == "system":
        return False
    if m["channel"] == "email":
        return norm_email(m.get("sender_address")) in emails
    return True


def customer_texts(ds: Dataset, claim_ids: list[str], matches, until: datetime | None = None,
                   since: datetime | None = None) -> list[TextItem]:
    """All customer texts of the claims, in time order.

    Args:
        until: leave out what came later (evaluating a historic draft, or the snapshot).
        since: only messages after this time (what is still unanswered); then the intake and the call,
            which come first by nature, are left out.
    """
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
            # Only the caller's turns: the voice agent's questions are not the customer's words.
            for t in ds.transcripts.get(call["call_id"], []):
                if t["speaker"] == "Caller":
                    items.append(TextItem(call["started_at"], "call", call["call_id"], "voice", t["text"]))
            if call.get("captured_damage"):
                items.append(TextItem(call["started_at"], "captured", call["call_id"], "voice",
                                      call["captured_damage"]))
    items.sort(key=lambda i: i.at)
    return items


def search(patterns, items: list[TextItem], negations=None) -> tuple[TextItem | None, str | None]:
    """The first (item, sentence) where a pattern matches and the sentence is not negated; else (None, None)."""
    for item in items:
        for sentence in SENTENCE_SPLIT.split(item.text):
            if negations and matches_any(negations, sentence):
                continue
            m = first_match(patterns, sentence)
            if m:
                return item, sentence.strip()
    return None, None


def search_all(patterns, items: list[TextItem]) -> list[tuple[TextItem, str]]:
    """Every (item, sentence) where a pattern matches (e.g. each time a customer chased us)."""
    hits = []
    for item in items:
        for sentence in SENTENCE_SPLIT.split(item.text):
            if first_match(patterns, sentence):
                hits.append((item, sentence.strip()))
    return hits
