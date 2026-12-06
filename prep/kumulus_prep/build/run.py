"""``run``: the pipeline's steps in order, and where the results go.

    1. store      import the export into SQLite unchanged (raw layer), append extra rows (never overwrite)
    2. load       read the raw tables into a Dataset; load and check the AI readings
    3. link       claims -> policies (with points), orphan messages -> claims, duplicates -> groups (R4)
    4. triage     work items, once with the rules only (to show what the reading changes) and once combined
    5. history    Lena's pre-storm handling of AI drafts, compared with the checks
    6. assemble   kumulus_data.json; readings next to every text of the timelines; every join (P12)
    7. write      tool_* tables in kumulus.db; schema and data version (P1); kumulus_data.json, report.md and
                  the CSV files (deadlines.csv, joins.csv)
"""

from __future__ import annotations

import json
import tempfile
from pathlib import Path

from .. import read, store
from ..history import evaluate_history
from ..linking import build_joins, group_claims, link_orphan_messages, resolve_policies
from ..loader import load_dataset
from ..signals import reading_comparison
from ..triage import build_work_items
from ..util import WorkCalendar, load_rules, parse_ts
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


def run(input_path: str | Path, rules_path: str | Path | None = None, snapshot: str | None = None,
        out_dir: str | Path | None = "output", append: list[str | Path] | None = None,
        readings: list[str | Path] | None = None, config: str | Path | dict | None = None) -> dict:
    """Run the whole pipeline and return the JSON document (also written to ``out_dir`` if given).

    Args:
        input_path: the export (.xlsx or a folder of CSVs) or an existing kumulus.db.
        rules_path: another rules.json; config: another config.yaml (or a loaded dict).
        snapshot: "now" as 'YYYY-MM-DD HH:MM'; defaults to the latest time in the appended files' names
            (P19), else config.yaml's case.snapshot.
        out_dir: where kumulus.db, kumulus_data.json and report.md go; None keeps the database temporary.
        append: extra export files to add to the database, in order.
        readings: extra readings files, loaded after the committed one.
    """
    rules = load_rules(rules_path, config)
    # P19: --snapshot, else the latest time in the names of appended files, else config.yaml.
    snapshot, snapshot_from = choose_snapshot(snapshot, append, rules["snapshot"]["at"])
    now = parse_ts(snapshot)
    cal = WorkCalendar.from_rules(rules)

    # 1-2. Every run goes through the SQLite store (P16); the pipeline reads only the raw tables.
    db_path, tmp = _open_store(input_path, out_dir, append)
    ds = load_dataset(db_path)
    # The AI reading of the inbound texts (P17): read from files, checked here, never fetched from a model.
    ds.reading_units = read.text_units(db_path)
    ds.readings, reading_issues, readers = read.load_readings(
        reading_files(append, readings), ds.reading_units, rules)
    ds.reading_comparison = reading_comparison(ds.reading_units, ds.readings, rules)

    # 3. Links and groups.
    matches = resolve_policies(ds, rules)
    orphan_links = link_orphan_messages(ds, matches)
    groups = group_claims(ds, matches)

    # 4. Triage: once without the reading, to show what the reading changed; then for real.
    ds.reading_mode = "rules_only"
    lanes_rules_only = {it["id"]: it["lane"] for it in build_work_items(ds, matches, groups, orphan_links, rules,
                                                                        cal, now)}
    ds.reading_mode = "combined"
    items = build_work_items(ds, matches, groups, orphan_links, rules, cal, now)

    # 5-6. Lena's baseline, then the document.
    history = evaluate_history(ds, matches, rules)
    data = assemble(ds, rules, now, matches, orphan_links, groups, items, history)
    # P12, P13: every join with its score, confidence and status.
    joins = build_joins(ds, matches, orphan_links, groups, rules)
    data["summary"]["joins"] = joins.pop("summary")
    data["joins"] = joins
    data["summary"]["reading"] = reading_summary(ds, rules, readers, reading_issues, items, lanes_rules_only)
    attach_readings_to_timeline(data["work_items"], ds, reading_issues)

    # 7. Results into the database, then the files.
    store.write_results(db_path, data, reading={"units": ds.reading_units, "valid": ds.readings,
                                                "issues": reading_issues, "comparison": ds.reading_comparison})
    data["meta"]["database"] = db_path.name if not tmp else None
    data["meta"]["imports"] = store.imports(db_path)
    data["meta"]["after_snapshot"] = store.rows_after(db_path, now.strftime("%Y-%m-%d %H:%M"))
    data["meta"]["snapshot_from"] = snapshot_from
    # P1: the app checks the schema, and keys Lena's saved work by the data version.
    data["meta"]["schema_version"] = SCHEMA_VERSION
    data["meta"]["data_version"] = data_version(data["meta"]["imports"], rules, reading_files(append, readings))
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
