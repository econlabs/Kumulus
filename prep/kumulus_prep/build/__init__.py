"""The pipeline run: export -> SQLite -> link -> group -> triage -> check -> JSON, database and report.

``run`` is what ``python -m kumulus_prep`` calls. It imports the export into the SQLite store (raw layer,
unchanged), loads the AI readings, links claims to policies and orphan messages to claims, merges
duplicates, builds the work items (once with the rules only, to show what the reading changes, and once
combined), evaluates Lena's pre-storm handling, assembles ``kumulus_data.json``, writes the tool tables
and renders ``report.md``.

Submodules:
    run.py       ``run``: the steps in order, and where the results are written
    readings.py  which readings files a run loads, and the reading summary
    assemble.py  the JSON document: meta, rules, summary, deadlines, work items, claims, policies
    summary.py   the counts in ``summary`` (queue, lanes, drafts, replies, question clusters)
    report.py    the Markdown report for humans (``output/report.md``)
    versions.py  schema version and data version of the JSON (P1)
    csv_exports.py  deadlines.csv (P11) and joins.csv (P12) next to the JSON
    snapshot.py  which moment the run works as of: --snapshot, the appended files' names (P19), config.yaml
"""

from .run import run

__all__ = ["run"]
