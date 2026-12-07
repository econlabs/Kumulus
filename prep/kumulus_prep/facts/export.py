"""The case facts as JSON: what kumulus_data.json carries per work item, and what the table tool_case_facts holds.

The work item in kumulus_data.json already carries three parts of the case facts under their own names, so
they aren't copied twice (``elsewhere`` says where): the customer section is ``signals``, the policy is
``policy``, and the records are ``timeline`` (messages, calls and drafts) plus ``policy_matches``. ``facts``
holds the rest: case, lena, workshop, lawyer, rental, amounts, reading and mentions. The table tool_case_facts
keeps the same, one row per work item and section.
"""

from __future__ import annotations

from datetime import date, datetime

from ..util import iso

# Sections exported as they are, and where the work item carries the others (see above).
SECTIONS = ("case", "lena", "workshop", "lawyer", "rental", "amounts", "reading", "mentions")
ELSEWHERE = {"customer": "signals", "policy": "policy", "records": "timeline, policy_matches"}


def _plain(value):
    """Dates as ISO strings, everything else as it is, recursively."""
    if isinstance(value, (datetime, date)):
        return iso(value)
    if isinstance(value, dict):
        return {k: _plain(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_plain(v) for v in value]
    return value


def facts_for_json(facts: dict) -> dict:
    """The exported part of one case's facts: {schema, as_of, elsewhere, case, lena, ...} with plain values."""
    out = {"schema": facts["schema"], "as_of": iso(facts["as_of"]), "elsewhere": ELSEWHERE}
    out.update({s: _plain(facts[s]) for s in SECTIONS})
    return out
