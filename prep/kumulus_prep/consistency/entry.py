"""The plausibility checks by number (as in SPEC 16.3), and the record every comparison produces."""

from __future__ import annotations

# number -> (name, the sources compared)
CHECKS = {
    1: ("Claim against policy", "claims ↔ policies"),
    2: ("Voice agent against claim", "voice_calls ↔ claims"),
    3: ("Intake form against the customer's words", "intake summary ↔ messages and transcripts"),
    4: ("Event type and date against the storm", "claims"),
    5: ("Both claims of a duplicate pair agree", "claims ↔ claims"),
    6: ("Claim status against what has arrived", "status ↔ messages"),
    7: ("Promises against status", "Lena's messages ↔ status"),
    8: ("Lawyer's claimant against the driver the customer named", "letter ↔ customer messages"),
    9: ("Customer's belief against the policy", "customer text ↔ coverage"),
    10: ("Car and plate mentioned in texts against the policy", "messages ↔ policies"),
    11: ("Workshop estimate against the assessor", "messages"),
    12: ("Rental end against the date the car is ready", "claim note ↔ workshop or customer message"),
    13: ("Timestamps in order", "messages, drafts"),
    14: ("Every outgoing text against the facts", "AI drafts and suggestions ↔ policy, signals, handbook"),
    15: ("Attachments against messages", "attachments ↔ messages"),
    16: ("\"Photos attached\" in a text against the files", "messages ↔ attachments"),
}


def entry(check: int, field: str, a, b, result: str, why: str) -> dict:
    """One comparison: check number, its name and sources, the field, both values, ok/info/conflict and why."""
    name, sources = CHECKS[check]
    return {"check": check, "name": name, "sources": sources, "field": field, "a": a, "b": b,
            "result": result, "why": why}
