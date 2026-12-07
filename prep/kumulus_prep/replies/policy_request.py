"""The reply for a case whose policy link Lena rejected (SPEC I18): ask the customer for the policy number.

The tool found the policy by one identifier only (D-11). If Lena says that link is wrong, the case has no policy:
the reply names neither car nor plate and goes to the contact the customer gave when reporting, not to the
policy's (both would come from someone else's policy). It asks for the policy number, keeps the safety paragraph
when glass is broken or water got in (R5, the offer wording, since cover is unknown), and says nothing about
cover or amounts (R1).
"""

from __future__ import annotations

from .compose import compose, greeting, message
from .texts import R5_NOT_COVERED, R5_WATER

POLICY_NUMBER_REQUEST = ("To find your policy, please send me your policy number. You will find it on your policy "
                         "documents.")


def policy_request_reply(item: dict, contact: dict) -> dict:
    """The reply asking for the policy number (see the module docstring).

    Args:
        item: the work item (signals, master claim, reply channel).
        contact: the customer's contact from the claims alone, without the policy (triage.presentation).
    """
    sig = item["signals"]
    basis = ["I18 (policy link rejected: ask the customer)", "R1 (no cover or amounts before the policy is checked)"]
    paragraphs = [f"Thank you for reporting the damage. Your claim number is {item['master_claim_id']}."]
    if sig["must_not_drive"]:
        paragraphs.append(R5_NOT_COVERED + (R5_WATER if sig["water_inside"] else ""))
        basis.append("R5 (broken glass or water: do not drive, offer Klarsicht)")
    paragraphs.append(POLICY_NUMBER_REQUEST)
    paragraphs.append("Once I have it, I will check your policy and contact you about the next steps.")
    return message("customer", item["reply_channel"], contact["contact"],
                   compose(greeting(None, item["master_claim"]), paragraphs), [], basis)
