"""The two records entity resolution produces: a claim's policy link, and a group of claims (one damage event)."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class PolicyMatch:
    """How a claim found its policy, and how sure the tool is."""
    claim_id: str
    policy_id: str | None
    method: str                 # export | matched | unresolved
    confidence: str             # high | medium | low
    score: int = 0
    evidence: list[str] = field(default_factory=list)   # which identifiers matched
    notes: list[str] = field(default_factory=list)      # anything a person should know about the link
    runner_up: tuple[str, int] | None = None            # the second-best policy and its score
    plate_discrepancy: dict | None = None               # {"reported", "policy"} when the plate was misheard
    points: list[dict] = field(default_factory=list)    # breakdown per identifier (P12)
    rule: str = ""                                      # the confidence rule in words

    def to_json(self) -> dict:
        """The link as it appears in the JSON (``policy_match`` of a claim)."""
        return {
            "policy_id": self.policy_id, "method": self.method, "confidence": self.confidence,
            "score": self.score, "evidence": self.evidence, "notes": self.notes,
            "runner_up": {"policy_id": self.runner_up[0], "score": self.runner_up[1]} if self.runner_up else None,
            "plate_discrepancy": self.plate_discrepancy, "points": self.points, "rule": self.rule,
        }


@dataclass
class ClaimGroup:
    """The claims of one damage event; ``master`` is the oldest claim, the others are its duplicates."""
    group_id: str
    master: str
    members: list[str]
    policy_id: str | None
    reason: str | None = None   # why the claims were merged (None for a single claim)
    split_note: str | None = None   # P18: Lena split this claim from a merged case ("not the same damage")

    @property
    def duplicates(self) -> list[str]:
        """The merged claims (all members but the master)."""
        return [c for c in self.members if c != self.master]
