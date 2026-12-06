"""Load the claims export (xlsx or a folder of per-tab CSVs) into typed rows with indexes."""

from __future__ import annotations

import csv
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path

from .util import clean, parse_date, parse_ts, to_int

TABS = ["claims", "policies", "messages", "attachments", "ai_drafts", "voice_calls", "voice_transcripts"]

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


def _rows_from_sheet(ws) -> list[dict]:
    rows = ws.iter_rows(values_only=True)
    header = [clean(h) for h in next(rows)]
    out = []
    for values in rows:
        record = {h: clean(v) for h, v in zip(header, values) if h}
        if any(v is not None for v in record.values()):
            out.append(record)
    return out


def read_xlsx(path: Path) -> dict[str, list[dict]]:
    import openpyxl  # imported lazily so CSV input works without it

    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    missing = [t for t in TABS if t not in wb.sheetnames]
    if missing:
        raise ValueError(f"{path.name} is missing tabs: {missing}")
    return {tab: _rows_from_sheet(wb[tab]) for tab in TABS}


def read_csv_dir(path: Path) -> dict[str, list[dict]]:
    data = {}
    for tab in TABS:
        candidates = list(path.glob(f"*{tab}*.csv"))
        if not candidates:
            raise ValueError(f"No CSV for tab '{tab}' in {path}")
        with open(candidates[0], encoding="utf-8-sig", newline="") as fh:
            data[tab] = [{k: clean(v) for k, v in row.items()} for row in csv.DictReader(fh)
                         if any(clean(v) for v in row.values())]
    return data


@dataclass
class Dataset:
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
    # AI reading of the inbound texts (P17): valid readings keyed (source, id), the texts, rules vs reading
    readings: dict = field(default_factory=dict)
    reading_units: dict = field(default_factory=dict)
    reading_comparison: dict = field(default_factory=dict)
    reading_mode: str = "combined"      # "rules_only" only to show what the reading changed

    def reindex_messages(self) -> None:
        """Rebuild the claim -> messages index from claim_ref (export link or our own link)."""
        index = defaultdict(list)
        for m in self.messages.values():
            if m.get("claim_ref"):
                index[m["claim_ref"]].append(m)
        self.msgs_by_claim = {k: sorted(v, key=lambda m: (m["sent_at"], m["message_id"]))
                              for k, v in index.items()}

    def msgs_for(self, claim_id: str) -> list[dict]:
        return self.msgs_by_claim.get(claim_id, [])


def _type_rows(tab: str, rows: list[dict]) -> list[dict]:
    for row in rows:
        for f in TIMESTAMP_FIELDS.get(tab, []):
            row[f] = parse_ts(row.get(f))
        for f in DATE_FIELDS.get(tab, []):
            row[f] = parse_date(row.get(f))
        for f in INT_FIELDS.get(tab, []):
            row[f] = to_int(row.get(f))
    return rows


def load_dataset(path: str | Path) -> Dataset:
    from . import store  # lazy: store imports TABS from this module

    path = Path(path)
    if store.is_database(path):
        raw = {tab: [{k: clean(v) for k, v in row.items()} for row in rows
                     if any(clean(v) is not None for v in row.values())]
               for tab, rows in store.read_raw(path).items()}
        source = store.source_files(path)
    else:
        raw = read_csv_dir(path) if path.is_dir() else read_xlsx(path)
        source = path.name
    typed = {tab: _type_rows(tab, rows) for tab, rows in raw.items()}

    messages = {m["message_id"]: m for m in typed["messages"]}
    claim_ids = {c["claim_id"] for c in typed["claims"]}
    for m in messages.values():
        # resolved claim; empty for orphans, which linking fills. A claim_id that names no claim in the
        # data (possible in rows added onsite) is treated like a missing one, so the message isn't lost.
        known = m.get("claim_id") in claim_ids
        m["claim_ref"] = m.get("claim_id") if known else None
        m["link_method"] = "export" if known else None

    ds = Dataset(
        source=source,
        claims={c["claim_id"]: c for c in typed["claims"]},
        policies={p["policy_id"]: p for p in typed["policies"]},
        messages=messages,
        attachments=typed["attachments"],
        drafts={d["draft_id"]: d for d in typed["ai_drafts"]},
        calls={c["call_id"]: c for c in typed["voice_calls"]},
        transcripts={},
    )

    turns = defaultdict(list)
    for t in typed["voice_transcripts"]:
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
    return ds
