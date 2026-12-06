"""Shared helpers for the tests: where prep/ and the data are, one cached pipeline run, small fixtures.

Every test file imports from here first; this puts prep/ on sys.path so ``kumulus_prep`` can be imported.
The data file defaults to <repo>/data/Kumulus - Claims Export 14 July 2026.xlsx; set KUMULUS_INPUT to override.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent  # prep/
REPO = ROOT.parent  # repository root (holds data/)
sys.path.insert(0, str(ROOT))

from kumulus_prep.build import run  # noqa: E402
from kumulus_prep.checks import check_draft  # noqa: E402
from kumulus_prep.util import load_rules, parse_ts  # noqa: E402

INPUT = Path(os.environ.get("KUMULUS_INPUT", REPO / "data" / "Kumulus - Claims Export 14 July 2026.xlsx"))
# One pipeline run per snapshot for the whole test session (a run takes about three seconds).
_CACHE: dict = {}


def data(snapshot: str | None = None) -> dict:
    """The pipeline output for a snapshot (cached), as a fresh JSON copy so a test can't change it for others."""
    if snapshot not in _CACHE:
        _CACHE[snapshot] = run(INPUT, snapshot=snapshot, out_dir=None)
    return json.loads(json.dumps(_CACHE[snapshot], default=str))


def items_by_id() -> dict:
    """The work items of the default run, keyed by id."""
    return {it["id"]: it for it in data()["work_items"]}


def _ctx(**overrides):
    """A minimal check context (a covered Teilkasko hail claim, €150 deductible) with overrides."""
    sig = {"docs": {"photos": 0}, "intents": [], "must_not_drive": False, "injury": False,
           "open_asks": [], "last_outbound": None}
    sig.update(overrides.pop("signals", {}))
    ctx = {"signals": sig, "is_duplicate": False, "master": "KS", "policy_id": "KV", "coverage": "Teilkasko",
           "covers_event": True, "event_type": "Hail", "deductible": 150, "deductible_kind": "Teilkasko",
           "mobility_cover": "no", "hard_deadlines_today": [], "now": parse_ts("2026-07-14 07:45")}
    ctx.update(overrides)
    return ctx


def _ids(text, **ctx):
    """The ids of the flags ``check_draft`` raises on a text in that context."""
    return {f["id"] for f in check_draft(text, _ctx(**ctx), load_rules())}


def _assert_same_output(a: dict, b: dict) -> None:
    """Equal except meta; on a difference, name the parts instead of letting pytest diff megabytes."""
    dump = lambda v: json.dumps(v, sort_keys=True, default=str)  # noqa: E731
    differ = [k for k in sorted(set(a) | set(b)) if k != "meta" and dump(a.get(k)) != dump(b.get(k))]
    assert not differ, f"outputs differ in: {differ}"


def _fresh_db(tmp: str) -> Path:
    """Import the export into a new database in ``tmp`` and return its path."""
    from kumulus_prep import store
    db = Path(tmp) / "kumulus.db"
    store.import_export(INPUT, db)
    return db
