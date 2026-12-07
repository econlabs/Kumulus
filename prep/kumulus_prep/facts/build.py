"""Stage A: ``build_all_case_facts`` for every claim group, ``build_case_facts`` for one. Reads the export once and
returns the case facts.

In this order, because later parts read earlier ones: the records (every source, structured), the case and the
policy, the customer (what they told us, phrase rules and AI reading), what Lena, the workshops and the lawyers
wrote, the rentals, what only the AI reading found, the brands and plates the customer named, and last the one
list of amounts.
"""

from __future__ import annotations

from collections import defaultdict
from datetime import datetime

from ..linking import ClaimGroup, PolicyMatch
from ..loader import Dataset
from ..signals import customer_texts, extract_signals
from .access import all_messages, outbound_messages
from .amounts import amount_list
from .case import case_section
from .lawyer import lawyer_section
from .lena import lena_section
from .mentions import text_mentions
from .reading import add_unread_to_customer, reading_section
from .records import case_records
from .rental import rental_section
from .workshop import workshop_section

SCHEMA = "case-facts-v1"


def build_all_case_facts(ds: Dataset, groups: list[ClaimGroup], matches: dict[str, PolicyMatch],
                         orphan_links: list[dict], rules: dict, now: datetime) -> list[dict]:
    """The case facts of every claim group as of ``now``, in the order of ``groups``.

    Args:
        orphan_links: messages without a claim in the export and the claim the tool linked them to; each group
            gets the customer replies that went to noreply@ for one of its claims.
    """
    orphans_by_claim = defaultdict(list)
    for link in orphan_links:
        if link["claim_id"]:
            orphans_by_claim[link["claim_id"]].append(ds.messages[link["message_id"]])
    # Car brands of all policies, for the brands named in the customer's texts (P14, check 10).
    brands = sorted({p["vehicle"].split()[0] for p in ds.policies.values() if p.get("vehicle")})
    return [build_case_facts(ds, g, matches, [m for c in g.members for m in orphans_by_claim.get(c, [])],
                             rules, now, brands) for g in groups]


def build_case_facts(ds: Dataset, g: ClaimGroup, matches: dict[str, PolicyMatch], orphans: list[dict], rules: dict,
                     now: datetime, brands: list[str]) -> dict:
    """The case facts of one claim group as of ``now`` (see the package docstring for the sections).

    Args:
        orphans: the customer replies the tool linked to a claim of the group (they went to noreply@).
        brands: the car brands of every policy in the export (for the brands named in the customer's texts).
    """
    facts = {"schema": SCHEMA, "as_of": now, "case": case_section(ds, g, rules),
             "policy": ds.policies.get(g.policy_id) if g.policy_id else None,
             "records": case_records(ds, g, matches, orphans, rules)}
    messages, outbound = all_messages(facts), outbound_messages(facts)

    # What the customer told us, as of the snapshot (phrase rules, then the AI reading on top).
    customer = extract_signals(ds, g.members, matches, rules, until=now)
    reading = reading_section(ds, g, now)
    add_unread_to_customer(customer, reading)
    facts["customer"] = customer

    # What the others wrote. The customer's own words (all of them) for the other driver they named.
    customer_text = " ".join(t.text for t in customer_texts(ds, g.members, matches))
    facts["lena"] = lena_section(outbound, customer.get("last_outbound"), rules)
    facts["workshop"] = workshop_section(messages, outbound, rules)
    facts["lawyer"] = lawyer_section(messages, customer_text, rules)
    facts["rental"] = rental_section(facts["records"]["claims"], messages, rules, now)
    facts["reading"] = reading
    facts["mentions"] = text_mentions(ds, g.members, matches, brands)
    facts["amounts"] = amount_list(facts["workshop"], facts["lawyer"], facts["lena"], reading)
    return facts
