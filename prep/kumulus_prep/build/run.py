"""``run``: the pipeline's steps in order, and where the results go.

    1. store      import the export into SQLite unchanged (raw layer), append extra rows (never overwrite)
    2. load       read the raw tables into a Dataset; load and check the AI readings
    3. link       claims -> policies (with points), orphan messages -> claims, duplicates -> groups (R4);
                  with --workspace, Lena's link decisions and sent messages count first (P18)
    4. triage     work items, once with the rules only (to show what the reading changes) and once combined;
                  then Claude's texts replace templates where they are current and pass the checks (P5)
    5. history    Lena's pre-storm handling of AI drafts, compared with the checks
    6. assemble   kumulus_data.json; readings next to every text of the timelines; every join (P12)
    7. write      tool_* tables in kumulus.db; schema and data version (P1); kumulus_data.json, report.md and
                  the CSV files (deadlines.csv, joins.csv)
"""

from __future__ import annotations

import json
import tempfile
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from .. import read, store
from ..answers import ANSWERS_FILE, attach_answers, merge_answers
from ..history import evaluate_history
from ..linking import build_joins, group_claims, link_orphan_messages, resolve_policies
from ..loader import load_dataset
from ..signals import reading_comparison
from ..triage import build_work_items
from ..util import WorkCalendar, load_rules, parse_ts
from ..workspace import (add_sent_messages, apply_link_decisions, check_named_deadlines, read_workspace, resolve,
                         split_claims, workspace_summary)
from .assemble import assemble, json_default
from .csv_exports import write_deadlines_csv, write_joins_csv
from .readings import attach_readings_to_timeline, reading_files, reading_summary
from .report import render_report
from .snapshot import choose_snapshot
from .versions import SCHEMA_VERSION, data_version


def _open_store(input_path: str | Path, out_dir: str | Path | None, append: list | None):
    """Return (database path, temporary directory or None) after importing the export and appending extras.

    An existing .db is used as it is; otherwise the export is imported into ``<out_dir>/kumulus.db`` (or a
    temporary file when no output folder is wanted, as in some tests).
    """
    tmp = None
    if store.is_database(input_path):
        db_path = Path(input_path)
    elif out_dir:
        db_path = Path(out_dir) / "kumulus.db"
        store.import_export(input_path, db_path)
    else:
        tmp = tempfile.TemporaryDirectory()
        db_path = Path(tmp.name) / "kumulus.db"
        store.import_export(input_path, db_path)
    # Extra rows from the onsite session: added, never overwriting.
    for extra in append or []:
        store.append_export(extra, db_path)
    return db_path, tmp


@dataclass
class Prepared:
    """Everything the run knows before it assembles the document: rules, clock, data, links, work items."""
    rules: dict
    now: datetime
    snapshot_from: str
    db_path: Path
    tmp: tempfile.TemporaryDirectory | None
    ds: object
    reading_issues: list
    readers: list
    readings_files: list
    matches: dict
    orphan_links: list
    groups: list
    items: list
    lanes_rules_only: dict
    workspace: dict | None = None     # what was read back from workspace.db (P18)


def prepare(input_path: str | Path, rules_path: str | Path | None = None, snapshot: str | None = None,
            out_dir: str | Path | None = "output", append: list[str | Path] | None = None,
            readings: list[str | Path] | None = None, config: str | Path | dict | None = None,
            workspace: str | Path | None = None) -> Prepared:
    """Steps 1-4: store, load, link and triage. Used by ``run`` and by the Claude-answers tool, which needs the
    work items with their template texts. See ``run`` for the arguments."""
    rules = load_rules(rules_path, config)
    # P19: --snapshot, else the latest time in the names of appended files, else config.yaml.
    snapshot, snapshot_from = choose_snapshot(snapshot, append, rules["snapshot"]["at"])
    now = parse_ts(snapshot)
    cal = WorkCalendar.from_rules(rules)

    # 1-2. Every run goes through the SQLite store (P16); the pipeline reads only the raw tables.
    db_path, tmp = _open_store(input_path, out_dir, append)
    ds = load_dataset(db_path)
    # The AI reading of the inbound texts (P17): read from files, checked here, never fetched from a model.
    files = reading_files(append, readings)
    ds.reading_units = read.text_units(db_path)
    ds.readings, reading_issues, readers = read.load_readings(files, ds.reading_units, rules)
    ds.reading_comparison = reading_comparison(ds.reading_units, ds.readings, rules)

    # 3. Links and groups. With --workspace, Lena's work counts first where it changes them (P18): her link
    #    decisions, her replies to customers, the claims she split from a merged case.
    ws = resolve(read_workspace(workspace), ds.claims, now) if workspace else None
    check_named_deadlines(ws, rules)
    matches = resolve_policies(ds, rules)
    rejected = apply_link_decisions(matches, ws)
    orphan_links = link_orphan_messages(ds, matches)
    added = add_sent_messages(ds, ws)
    ds.workspace = ws
    split = split_claims(ws)
    groups = group_claims(ds, matches, split)

    # 4. Triage: once without the reading, to show what the reading changed; then for real.
    ds.reading_mode = "rules_only"
    lanes_rules_only = {it["id"]: it["lane"] for it in build_work_items(ds, matches, groups, orphan_links, rules,
                                                                        cal, now)}
    ds.reading_mode = "combined"
    items = build_work_items(ds, matches, groups, orphan_links, rules, cal, now)
    counted = {"replies_counted": added, "links_rejected": rejected, "claims_split": len(split)}
    return Prepared(rules, now, snapshot_from, db_path, tmp, ds, reading_issues, readers, files, matches,
                    orphan_links, groups, items, lanes_rules_only, workspace_summary(ws, items, counted))


def run(input_path: str | Path, rules_path: str | Path | None = None, snapshot: str | None = None,
        out_dir: str | Path | None = "output", append: list[str | Path] | None = None,
        readings: list[str | Path] | None = None, config: str | Path | dict | None = None,
        answers: str | Path | None = ANSWERS_FILE, workspace: str | Path | None = None) -> dict:
    """Run the whole pipeline and return the JSON document (also written to ``out_dir`` if given).

    Args:
        input_path: the export (.xlsx or a folder of CSVs) or an existing kumulus.db.
        rules_path: another rules.json; config: another config.yaml (or a loaded dict).
        snapshot: "now" as 'YYYY-MM-DD HH:MM'; defaults to the latest time in the appended files' names
            (P19), else config.yaml's case.snapshot.
        out_dir: where kumulus.db, kumulus_data.json and report.md go; None keeps the database temporary.
        append: extra export files to add to the database, in order.
        readings: extra readings files, loaded after the committed one.
        answers: the Claude-written texts (P5); None runs with the template texts only.
        workspace: a workspace.db downloaded from the app: Lena's work counts in this run (P18).
    """
    p = prepare(input_path, rules_path, snapshot, out_dir, append, readings, config, workspace)
    rules, now, ds, matches, orphan_links, groups, items = (p.rules, p.now, p.ds, p.matches, p.orphan_links,
                                                            p.groups, p.items)
    db_path, tmp, readers, reading_issues, lanes_rules_only = p.db_path, p.tmp, p.readers, p.reading_issues, \
        p.lanes_rules_only

    # 4b. Claude's texts replace templates where they are current and pass every check (P5, never auto-sent).
    merged = merge_answers(p, answers)

    # 5-6. Lena's baseline, then the document.
    history = evaluate_history(ds, matches, rules)
    data = assemble(ds, rules, now, matches, orphan_links, groups, items, history)
    # P12, P13: every join with its score, confidence and status.
    joins = build_joins(ds, matches, orphan_links, groups, rules)
    data["summary"]["joins"] = joins.pop("summary")
    data["joins"] = joins
    data["summary"]["reading"] = reading_summary(ds, rules, readers, reading_issues, items, lanes_rules_only)
    attach_answers(data, merged)
    attach_readings_to_timeline(data["work_items"], ds, reading_issues)

    # 7. Results into the database, then the files.
    store.write_results(db_path, data, reading={"units": ds.reading_units, "valid": ds.readings,
                                                "issues": reading_issues, "comparison": ds.reading_comparison})
    data["meta"]["database"] = db_path.name if not tmp else None
    data["meta"]["imports"] = store.imports(db_path)
    data["meta"]["after_snapshot"] = store.rows_after(db_path, now.strftime("%Y-%m-%d %H:%M"))
    data["meta"]["snapshot_from"] = p.snapshot_from
    data["meta"]["workspace"] = p.workspace
    # P1: the app checks the schema, and keys Lena's saved work by the data version.
    data["meta"]["schema_version"] = SCHEMA_VERSION
    data["meta"]["data_version"] = data_version(data["meta"]["imports"], rules,
                                                p.readings_files + ([Path(answers)] if answers else []) +
                                                ([Path(workspace)] if workspace else []))
    if tmp:
        tmp.cleanup()
    if out_dir:
        out = Path(out_dir)
        out.mkdir(parents=True, exist_ok=True)
        (out / "kumulus_data.json").write_text(
            json.dumps(data, ensure_ascii=False, separators=(",", ":"), default=json_default), encoding="utf-8")
        (out / "report.md").write_text(render_report(data), encoding="utf-8")
        write_deadlines_csv(data, out)
        write_joins_csv(data, out)
    return data
