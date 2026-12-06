"""Load the raw tables of kumulus.db into typed rows with the indexes the pipeline needs.

The export reaches the pipeline only through the SQLite store (SPEC P16): ``store`` imports the Excel file
or CSV folder unchanged into raw_* tables, and this module reads them back. Here, and only here, values get
their Python types: timestamps become datetimes, dates become dates, counts become ints. The raw tables
keep the sheet's text.

The ``Dataset`` holds every tab keyed by id, plus indexes (messages per claim, attachments per message,
drafts per claim, the call of a claim, the transcript of a call) and, after the run loaded them, the AI
readings of the inbound texts.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING

from .util import clean, parse_date, parse_ts, to_int

if TYPE_CHECKING:  # only for the type hint; the workspace package imports nothing from here at runtime
    from .workspace import Workspace

# The seven tabs of the export the pipeline needs.
TABS = ["claims", "policies", "messages", "attachments", "ai_drafts", "voice_calls", "voice_transcripts"]

# Columns that get a type when loaded (everything else stays text).
TIMESTAMP_FIELDS = {
    "claims": ["opened_at", "last_activity_at"],
    "messages": ["sent_at", "read_by_customer_at"],
    "attachments": ["uploaded_at"],
    "ai_drafts": ["created_at", "sent_at"],
    "voice_calls": ["started_at"],
}
DATE_FIELDS = {"claims": ["event_date"], "policies": ["policy_start"]}
INT_FIELDS = {
    "policies": ["deductible_teilkasko_eur", "deductible_vollkasko_eur", "vehicle_year"],
    "messages": ["attachment_count"],
    "attachments": ["size_kb"],
    "voice_calls": ["duration_seconds"],
    "voice_transcripts": ["t_seconds"],
}


@dataclass
class Dataset:
    """The export as typed rows, keyed by id, with indexes; the input of every pipeline step."""
    source: str
    claims: dict[str, dict]
    policies: dict[str, dict]
    messages: dict[str, dict]
    attachments: list[dict]
    drafts: dict[str, dict]
    calls: dict[str, dict]
    transcripts: dict[str, list[dict]]
    atts_by_msg: dict[str, list[dict]] = field(default_factory=dict)
    drafts_by_claim: dict[str, list[dict]] = field(default_factory=dict)
    call_by_claim: dict[str, dict] = field(default_factory=dict)
    msgs_by_claim: dict[str, list[dict]] = field(default_factory=dict)
    # AI reading of the inbound texts (P17): valid readings keyed (source, id), the texts, rules vs reading.
    readings: dict = field(default_factory=dict)
    reading_units: dict = field(default_factory=dict)
    reading_comparison: dict = field(default_factory=dict)
    reading_mode: str = "combined"      # "rules_only" only to show what the reading changed
    # Lena's work read back from workspace.db (P18), or None.
    workspace: "Workspace | None" = None

    def reindex_messages(self) -> None:
        """Rebuild the claim -> messages index from ``claim_ref`` (export link or our own link)."""
        index = defaultdict(list)
        for m in self.messages.values():
            if m.get("claim_ref"):
                index[m["claim_ref"]].append(m)
        self.msgs_by_claim = {k: sorted(v, key=lambda m: (m["sent_at"], m["message_id"]))
                              for k, v in index.items()}

    def msgs_for(self, claim_id: str) -> list[dict]:
        """The messages of a claim in time order (empty list if none)."""
        return self.msgs_by_claim.get(claim_id, [])


def _type_rows(tab: str, rows: list[dict]) -> list[dict]:
    """Give the timestamp, date and integer columns of a tab their Python types (in place)."""
    for row in rows:
        for f in TIMESTAMP_FIELDS.get(tab, []):
            row[f] = parse_ts(row.get(f))
        for f in DATE_FIELDS.get(tab, []):
            row[f] = parse_date(row.get(f))
        for f in INT_FIELDS.get(tab, []):
            row[f] = to_int(row.get(f))
    return rows


def _link_messages_to_claims(messages: dict[str, dict], claim_ids: set[str]) -> None:
    """Set ``claim_ref`` and ``link_method`` from the export's claim_id where that claim exists.

    A message without a claim, or one that names a claim not in the data (possible in rows added onsite),
    gets no claim_ref; the orphan linking (linking/orphans.py) links it, so the message isn't lost.
    """
    for m in messages.values():
        known = m.get("claim_id") in claim_ids
        m["claim_ref"] = m.get("claim_id") if known else None
        m["link_method"] = "export" if known else None


def _build_indexes(ds: Dataset, transcript_rows: list[dict]) -> None:
    """Transcripts per call (spoken order), attachments per message, drafts per claim, call per claim, messages."""
    turns = defaultdict(list)
    for t in transcript_rows:
        turns[t["call_id"]].append(t)
    ds.transcripts = {k: sorted(v, key=lambda t: t["t_seconds"] or 0) for k, v in turns.items()}

    atts = defaultdict(list)
    for a in ds.attachments:
        atts[a["message_id"]].append(a)
    ds.atts_by_msg = dict(atts)

    drafts = defaultdict(list)
    for d in ds.drafts.values():
        drafts[d["claim_id"]].append(d)
    ds.drafts_by_claim = {k: sorted(v, key=lambda d: d["created_at"]) for k, v in drafts.items()}

    ds.call_by_claim = {c["claim_id"]: c for c in ds.calls.values()}
    ds.reindex_messages()


def load_dataset(db_path: str | Path) -> Dataset:
    """Read the raw tables of a kumulus.db into a typed, indexed Dataset."""
    # Imported here: the store imports TABS from this module.
    from . import store

    db_path = Path(db_path)
    # Empty strings become None, and rows without any value are dropped (as in the sheet).
    raw = {tab: [{k: clean(v) for k, v in row.items()} for row in rows
                 if any(clean(v) is not None for v in row.values())]
           for tab, rows in store.read_raw(db_path).items()}
    typed = {tab: _type_rows(tab, rows) for tab, rows in raw.items()}

    messages = {m["message_id"]: m for m in typed["messages"]}
    _link_messages_to_claims(messages, {c["claim_id"] for c in typed["claims"]})
    ds = Dataset(
        source=store.source_files(db_path),
        claims={c["claim_id"]: c for c in typed["claims"]},
        policies={p["policy_id"]: p for p in typed["policies"]},
        messages=messages,
        attachments=typed["attachments"],
        drafts={d["draft_id"]: d for d in typed["ai_drafts"]},
        calls={c["call_id"]: c for c in typed["voice_calls"]},
        transcripts={},
    )
    _build_indexes(ds, typed["voice_transcripts"])
    return ds
