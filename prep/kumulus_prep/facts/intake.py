"""The intake form of a claim, as fields: what the customer ticked when reporting ("Areas: roof, bonnet |
Glass broken: no | Drivable: yes"). A free-text intake (a call's summary, a written report) has no form.

Consistency check 3 compares these fields with the customer's own words; it reads the fields, never the text.
"""

from __future__ import annotations

# The form's labels and the field names in the case facts.
FORM_FIELDS = {"Areas": "areas", "Glass broken": "glass_broken", "Drivable": "drivable"}


def intake_form(summary: str | None) -> dict | None:
    """{areas, glass_broken, drivable} of a ticked intake form, or None for a free text or no intake."""
    if not summary or not summary.startswith("Areas:"):
        return None
    parts = dict(p.split(": ", 1) for p in summary.split(" | ") if ": " in p)
    return {field: parts.get(label) for label, field in FORM_FIELDS.items()}
