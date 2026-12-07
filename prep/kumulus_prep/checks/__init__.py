"""Rule checks for texts that would go to a customer: the pending AI drafts and our own suggested replies.

Every text is checked against the Claims Handbook in the context of its claim (policy, cover, deductible,
what the customer said, the deadlines). A check that finds something adds a flag:

    {id, severity, rule, message, evidence}     severity: block | warn | info

``block`` means the text must not be sent as it is (e.g. confirming cover before anyone checked, R1);
``warn`` means a person must look (e.g. names an amount). The verdict of a text is the worst severity, and
only a clean text of an allowed category in an allowed lane may be sent by the AI alone (autonomy policy).

The app runs the same checks while Lena edits (TypeScript port, parity-tested against this code).

Submodules:
    context.py   what a check needs to know about the claim (cover, deductible, signals, deadlines)
    rules.py     the checks themselves, one function per handbook topic
    verdict.py   the category of a text and its verdict (block / review / ok, may the AI send it alone)
"""

from .context import coverage_context, draft_context
from .rules import check_draft
from .verdict import RESEND_R1_FLAG_IDS, SEVERITY_ORDER, classify, strip_resend_r1_flags, verdict

__all__ = ["coverage_context", "draft_context", "check_draft", "RESEND_R1_FLAG_IDS", "SEVERITY_ORDER",
           "classify", "strip_resend_r1_flags", "verdict"]
