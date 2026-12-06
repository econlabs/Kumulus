"""Entity resolution: which policy a claim belongs to, which claim a stray message belongs to, and which
claims report the same damage twice.

    claim -> policy      the export links 201 claims; for the others the tool scores every policy by the
                         identifiers the customer gave (plate, phone, e-mail, name, a stated policy number,
                         a plate the voice agent misheard by one character) and links the best one if it is
                         clearly ahead (confidence high or medium; medium needs Lena's confirmation, D-11)
    message -> claim     messages without a claim (replies to noreply@) are linked by a claim number in the
                         subject, or by the sender's address belonging to the policy holder
    claim -> work item   claims with the same policy and event date are one damage event (R4); the older
                         claim is kept, the others are merged into it

Submodules:
    models.py       PolicyMatch and ClaimGroup
    identifiers.py  what can identify the customer or car behind a claim; the policy index
    policies.py     scoring and linking claims to policies
    orphans.py      linking messages without a claim
    duplicates.py   grouping claims of the same damage event (R4)
    joins.py        every join with score, confidence and status, and the voice-call cross-check (P12, P13)
"""

from .duplicates import group_claims
from .identifiers import CLAIM_ID_RX, POLICY_NO_RX, PolicyIndex, claim_identifiers
from .joins import build_joins
from .models import ClaimGroup, PolicyMatch
from .orphans import link_orphan_messages
from .policies import resolve_policies, score_candidates

__all__ = ["build_joins", "group_claims", "CLAIM_ID_RX", "POLICY_NO_RX", "PolicyIndex", "claim_identifiers", "ClaimGroup",
           "PolicyMatch", "link_orphan_messages", "resolve_policies", "score_candidates"]
