"""Claude-written texts (SPEC P5, section 15): better wording where a template can only leave slots.

Claude wrote, in the development session (B2, no API call), the texts where a template is weakest:

    question:<type>        one answer per question type for "answer once" (13); a handbook gap is marked
    item:<id>:<recipient>  the messages of step 1 (customer and internal, 6), the replies to customers who
                           have waited too long (13), and the "not covered" replies (28)

They are committed in prep/claude/claude_answers.json. Each answer carries the SHA-256 of the context it was
written from (the customer's texts, the policy, the facts, the template). On every run:

    1. stale guard   the context hash must still match; otherwise the text is dropped and the template used
    2. checks        the same handbook checks as every other text; any block flag drops the text
    3. provenance    a merged text is marked origin "claude" (and handbook_gap where the handbook is silent)
    4. never alone   a Claude text is never batch-eligible: Lena approves each one

Submodules:
    targets.py   which texts Claude writes
    context.py   the context of each target and its hash (what Claude saw)
    merge.py     the merge with stale guard and checks; the answers for the question clusters
    generate.py  optional (B1): the same texts written by a model through the API
    __main__.py  command line: export the contexts, build the file from Claude's notes, check, generate
"""

from .merge import ANSWERS_FILE, attach_answers, merge_answers

__all__ = ["ANSWERS_FILE", "attach_answers", "merge_answers"]
