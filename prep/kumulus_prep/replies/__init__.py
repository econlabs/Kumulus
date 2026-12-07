"""Suggested replies that follow the handbook, written by the pipeline (not by a language model at runtime).

Anything the handbook doesn't settle becomes a [[LENA: ...]] placeholder, so a human has to fill it in
before the message can go out. Every customer message is later checked with the same rules as the AI
drafts (triage/messages.py).

Submodules:
    texts.py       fixed wording: the sign-off, the R5 safety paragraph, answers per question type
    compose.py     building blocks: greeting, photo paragraph, placeholders, the message record
    storm.py       the storm reply and the "not covered" reply (steps 2, 4 and 5)
    deadlines.py   the messages of step 1: repair approval, injury handover, rental extension
    older.py       replies on older claims: the overdue reply, the late payout and the resend of an unopened app
                   message
    policy_request.py  the reply when Lena rejects a policy link: ask for the policy number (I18)
"""

from .compose import greeting, open_questions
from .deadlines import approval_messages, injury_messages, rental_messages
from .older import follow_up_reply, late_payout_reply, older_safety_reply, resend_reply
from .policy_request import policy_request_reply
from .storm import not_covered_reply, storm_reply
from .texts import INTENT_ANSWERS, SIGN_OFF

__all__ = ["greeting", "open_questions", "approval_messages", "injury_messages", "rental_messages",
           "follow_up_reply", "late_payout_reply", "older_safety_reply", "resend_reply", "not_covered_reply",
           "storm_reply",
           "policy_request_reply", "INTENT_ANSWERS", "SIGN_OFF"]
