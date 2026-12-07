"""Stage A of the triage: the case file. The only step that reads the export; every decision reads its result.

The pipeline works in two stages (SPEC I29):

    Stage A, structure   ``build_case_facts`` turns the rows of one damage event (claims, policy, messages with
                         their files, calls, AI drafts, the AI reading, Lena's work) into one structured record,
                         the case facts. Everything that is read out of a text happens here: the phrase rules of
                         rules.json and the AI reading, each fact with where it comes from.
    Stage B, judge       deadlines/, checks/, handbook/, consistency/, triage/ and replies/ decide on the case
                         facts alone: no access to the export, no search in a text. "Dekra or not" is
                         ``if max(amounts) > 2000``, with the amounts listed in the case facts.

The case facts of one work item (a plain dict, built once per run and kept with the item):

    case       the damage event: claim ids, master and duplicates, event type and date, storm or not, place,
               statuses, channels, when it was opened, the last activity, the intake forms as fields
    policy     the linked policy row, or None
    customer   what the customer told us, across every channel (signals/: phrase rules + AI reading)
    lena       what Lena's own messages state: Dekra commissioned, paid and closed, payout promises, whether
               her last message says Dekra will get in touch
    workshop   repair approval requests (by when, estimate, slots) and the assessor's figure Lena passed on
    lawyer     claim letters (period, claimant, amount) and the other driver the customer named
    rental     rentals in the claim notes (provider, start) and the date the customer says the car is ready
    amounts    every euro amount the data states, with its kind, source and quote
    reading    what only the AI reading found (deadlines, amounts) and which texts are unread; None in the
               rules-only comparison run
    mentions   car brands and plates named in the customer's texts (check 10)
    records    the sources themselves, structured: claims, policies, links, messages (each with its files and
               what Stage A read in it), orphan replies, calls with transcripts, AI drafts, Lena's work

Submodules:
    records.py   the sources of a case as structured records
    case.py      the case section
    intake.py    the intake form of a claim as fields
    lena.py      statements in Lena's messages
    workshop.py  repair approval requests and the assessor's figure
    lawyer.py    lawyer letters and the other driver the customer named
    rental.py    rentals and the ready date
    reading.py   what only the AI reading found
    mentions.py  brands and plates in the customer's texts
    amounts.py   every amount in one list
    access.py    small helpers Stage B uses to walk the records (messages in time order, outbound ...)
    build.py     ``build_case_facts``: all of the above for one claim group; ``build_all_case_facts`` for all
    export.py    the case facts as JSON (for kumulus_data.json and the table tool_case_facts)
"""

from .access import all_messages, claim_messages, outbound_messages
from .build import build_all_case_facts, build_case_facts
from .export import facts_for_json

__all__ = ["all_messages", "build_all_case_facts", "build_case_facts", "claim_messages", "facts_for_json",
           "outbound_messages"]
