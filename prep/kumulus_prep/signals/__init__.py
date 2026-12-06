"""Signals: what the customer told us, across all channels, as plain facts for the triage.

From every customer text (the intake form, messages in the app, e-mail and WhatsApp, the caller's turns of
a voice call, what the voice agent captured) the phrase rules in rules.json ("signals", "intents") find
damage and safety facts (broken glass, water inside, drivable, injury), documents, questions, people and
tone (vulnerable, wants a call, frustrated, needs the car), dates the customer named, and what is still
unanswered. Then the AI reading (SPEC P17) is combined with them: rules OR reading for everything that
raises attention, rules AND reading for what lowers it.

Everything can be computed "as of" a point in time, so the same code evaluates a historic draft (what did
the AI know when it wrote it?) and the current queue.

Submodules:
    texts.py       the customer's texts of a claim group, and sentence-level phrase search
    extract.py     ``extract_signals``: the signals of one claim group from the rules
    combine.py     combine the rule signals with the AI reading (OR to raise, AND to lower attention)
    comparison.py  per text and parameter: found by the rules, by the reading, or both (for How it works)
"""

from .comparison import COMPARE, reading_comparison
from .extract import DOC_FILES, extract_signals
from .texts import (PHONE_NOTE_PREFIX, SENTENCE_SPLIT, TextItem, customer_emails, customer_texts,
                    is_customer_message, search, search_all)

__all__ = ["COMPARE", "reading_comparison", "DOC_FILES", "extract_signals", "PHONE_NOTE_PREFIX", "SENTENCE_SPLIT",
           "TextItem", "customer_emails", "customer_texts", "is_customer_message", "search", "search_all"]
