"""The rule list of the handbook ledger and the ``Ledger`` that records one entry per rule.

``LEDGER`` names every rule with its title and the draft flags that break it. When a pending AI draft
carries one of those flags with severity "block", the entry becomes a violation, whatever the rule's own
evaluation said: that draft must not be sent as it is. The rule's own evaluation for the case stays in
``case_status`` and ``case_why`` (Max, 7 Dec: a red "violated" above a reply that is ready was the AI draft's,
not the case's), so the case view shows the case and names the AI draft separately.
"""

from __future__ import annotations

STATUSES = ("violation", "action", "ok", "not_applicable")

# rule id -> title, and the draft flags that break it (block flags make the entry a violation)
LEDGER: list[tuple[str, str, tuple[str, ...]]] = [
    ("COVER", "What each cover pays", ("COVER_WRONG",)),
    ("DEDUCTIBLE", "Deductible (Selbstbeteiligung)", ("DEDUCTIBLE_IGNORED", "NO_COST_WITHOUT_POLICY")),
    ("ITEMS", "Items inside the car are not covered (Hausrat)", ("ITEMS_COVERED",)),
    ("MOB", "Mobility cover: rental car up to 14 days", ("RENTAL_UNLIMITED", "MOBILITY_STATEMENT")),
    ("R1", "R1 No cover or amount before the policy is checked", ("COVER_STATEMENT", "COVER_WITHOUT_POLICY", "AMOUNT")),
    ("R2", "R2 Possible injury: Personenschaden within 24 h", ("INJURY_IGNORED", "FAULT_TALK")),
    ("R3", "R3 Reparaturfreigabe within 10 % of the assessor", ()),
    ("R4", "R4 One damage event, one claim, one reply", ("DUPLICATE",)),
    ("R5", "R5 Broken glass or water: must not be driven", ("NO_DRIVE_WARNING", "KLARSICHT_MISSING")),
    ("R6", "R6 Dekra if the damage may exceed €2,000 or is unclear", ()),
    ("R7", "R7 Reply within one working day", ()),
]


def short_time(value: str | None) -> str:
    """'2026-07-14T12:00' -> '14.07. 12:00' ('?' if unknown)."""
    if not value:
        return "?"
    return f"{value[8:10]}.{value[5:7]}. {value[11:16]}".strip()


def draft_breaks(item: dict, flag_ids: tuple[str, ...]) -> tuple[list[str], list[str], list[str]]:
    """Pending AI drafts with block flags of this rule (ids and evidence), and the warn flags seen."""
    blocked, evidence, warns = [], [], []
    for d in item["ai_drafts"]:
        for f in d["flags"]:
            if f["id"] not in flag_ids:
                continue
            if f["severity"] == "block":
                if d["draft_id"] not in blocked:
                    blocked.append(d["draft_id"])
                    evidence.append(f"{d['draft_id']}: {f['evidence'] or f['message']}")
            elif f["id"] not in warns:
                warns.append(f["id"])
    return blocked, evidence, warns


class Ledger:
    """Collects the entries of one work item, one per rule, in the order of ``LEDGER``."""

    def __init__(self, item: dict):
        self.item = item
        self.entries: list[dict] = []

    def add(self, rule: str, applies: bool, status: str, why: str, evidence: str | None = None,
            source: str | None = None) -> None:
        """Record the evaluation of one rule; a pending draft that breaks it turns the entry into a violation."""
        title, flag_ids = next((t, f) for r, t, f in LEDGER if r == rule)
        case_status, case_why = status, why
        blocked, ev, warns = draft_breaks(self.item, flag_ids)
        if blocked:
            status = "violation"
            why += f" Pending AI draft{'s' if len(blocked) > 1 else ''} {', '.join(blocked)} break{'' if len(blocked) > 1 else 's'} this rule and must not be sent as {'they are' if len(blocked) > 1 else 'it is'}."
            evidence = "; ".join(ev[:2]) if evidence is None else evidence
        elif warns:
            why += f" AI draft warning: {', '.join(warns)}."
        self.entries.append({"rule": rule, "title": title, "applies": applies or bool(blocked), "status": status,
                             "why": why, "evidence": evidence, "source": source, "drafts_breaking": blocked,
                             "case_status": case_status, "case_why": case_why})
