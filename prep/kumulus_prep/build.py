"""Pipeline: load -> link -> group -> triage -> check -> export (JSON for the prototype + a Markdown report)."""

from __future__ import annotations

import json
import tempfile
from collections import Counter
from datetime import date, datetime
from pathlib import Path

from . import __version__, handbook, read, store
from .history import evaluate_history
from .linking import group_claims, link_orphan_messages, resolve_policies
from .signals import reading_comparison
from .loader import load_dataset
from .triage import build_work_items
from .util import WorkCalendar, iso, load_rules, parse_ts


def _json_default(value):
    if isinstance(value, (datetime, date)):
        return iso(value)
    if isinstance(value, set):
        return sorted(value)
    raise TypeError(f"Not JSON serialisable: {type(value)}")


def _plain(row: dict | None) -> dict | None:
    return {k: (iso(v) if isinstance(v, (datetime, date)) else v) for k, v in row.items()} if row else None


def reading_files(append: list[str | Path] | None = None, extra: list[str | Path] | None = None) -> list[Path]:
    """The committed readings, then a '<name>.readings.json' next to every appended file, then any given."""
    files = [read.READINGS_FILE]
    for a in append or []:
        a = Path(a)
        files.append(a.with_name(a.stem + ".readings.json") if a.is_file() else a / "readings.json")
    return files + [Path(x) for x in extra or []]


def run(input_path: str | Path, rules_path: str | Path | None = None, snapshot: str | None = None,
        out_dir: str | Path | None = "output", append: list[str | Path] | None = None,
        readings: list[str | Path] | None = None, config: str | Path | dict | None = None) -> dict:
    rules = load_rules(rules_path, config)
    now = parse_ts(snapshot or rules["snapshot"]["at"])
    cal = WorkCalendar.from_rules(rules)

    # Every run goes through the SQLite store (P16): the export is imported unchanged into raw_* tables,
    # the pipeline reads from there, and its results are written next to them into tool_* tables.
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
    for extra in append or []:          # extra rows from the onsite session: added, never overwriting
        store.append_export(extra, db_path)

    ds = load_dataset(db_path)
    # AI reading of the inbound texts (P17): read from files, checked here, never fetched from a model
    ds.reading_units = read.text_units(db_path)
    ds.readings, reading_issues, readers = read.load_readings(
        reading_files(append, readings), ds.reading_units, rules)
    ds.reading_comparison = reading_comparison(ds.reading_units, ds.readings, rules)
    matches = resolve_policies(ds, rules)
    orphan_links = link_orphan_messages(ds, matches)
    groups = group_claims(ds, matches)
    ds.reading_mode = "rules_only"      # once without the reading, to show what the reading changed
    lanes_rules_only = {it["id"]: it["lane"] for it in build_work_items(ds, matches, groups, orphan_links, rules,
                                                                        cal, now)}
    ds.reading_mode = "combined"
    items = build_work_items(ds, matches, groups, orphan_links, rules, cal, now)
    history = evaluate_history(ds, matches, rules)

    data = assemble(ds, rules, now, matches, orphan_links, groups, items, history)
    data["summary"]["reading"] = reading_summary(ds, rules, readers, reading_issues, items, lanes_rules_only)
    invalid = {(i["source"], i["id"]): i for i in reading_issues}
    for it in data["work_items"]:          # what the AI read, next to each text in the timeline
        for entry in it["timeline"]:
            key = (entry["kind"], entry["id"])
            if key in ds.reading_units:
                r = ds.readings.get(key)
                entry["reading"] = ({"status": "read", "params": r["params"], "file": r["file"]} if r else
                                    {"status": "invalid", "problem": invalid[key]["problem"]} if key in invalid else
                                    {"status": "unread"})
    store.write_results(db_path, data, reading={"units": ds.reading_units, "valid": ds.readings,
                                                "issues": reading_issues, "comparison": ds.reading_comparison})
    data["meta"]["database"] = db_path.name if not tmp else None
    data["meta"]["imports"] = store.imports(db_path)
    data["meta"]["after_snapshot"] = store.rows_after(db_path, now.strftime("%Y-%m-%d %H:%M"))
    if tmp:
        tmp.cleanup()
    if out_dir:
        out = Path(out_dir)
        out.mkdir(parents=True, exist_ok=True)
        (out / "kumulus_data.json").write_text(
            json.dumps(data, ensure_ascii=False, separators=(",", ":"), default=_json_default), encoding="utf-8")
        (out / "report.md").write_text(render_report(data), encoding="utf-8")
    return data


def reading_summary(ds, rules, readers, issues, items, lanes_rules_only) -> dict:
    rows = [r for rs in ds.reading_comparison.values() for r in rs]
    by_param = {}
    for r in rows:
        c = by_param.setdefault(r["param"], {"both": 0, "rules_only": 0, "ai_only": 0})
        c["both" if r["rules"] and r["ai"] else "rules_only" if r["rules"] else "ai_only"] += 1
    ai_only_types = {q["type"] for rd in ds.readings.values() for q in rd["params"].get("questions", [])
                     if not next(i for i in rules["intents"] if i["id"] == q["type"])["patterns"]}
    lane_changes = [{"work_item": it["id"], "rules_only": lanes_rules_only[it["id"]], "combined": it["lane"],
                     "added_by_ai": it["signals"].get("reading", {}).get("added_by_ai", [])}
                    for it in items if lanes_rules_only.get(it["id"]) != it["lane"]]
    unread = sorted({u for it in items for u in it["signals"].get("reading", {}).get("unread", [])})
    return {
        "version": rules["reading"]["version"], "readers": readers,
        "texts": len(ds.reading_units), "valid": len(ds.readings), "issues": issues,
        "texts_unread": unread,
        "comparison": dict(sorted(by_param.items())),
        "agreement": {"texts_compared": len(ds.reading_comparison),
                      "findings": len(rows), "both": sum(1 for r in rows if r["rules"] and r["ai"]),
                      "rules_only": sum(1 for r in rows if r["rules"] and not r["ai"]),
                      "ai_only": sum(1 for r in rows if r["ai"] and not r["rules"])},
        "question_types_only_ai_can_set": sorted(ai_only_types),
        "lane_changes": lane_changes,
        "work_items_with_ai_findings": sum(1 for it in items if it["signals"].get("reading", {}).get("added_by_ai")),
    }


def assemble(ds, rules, now, matches, orphan_links, groups, items, history) -> dict:
    storm = rules["storm"]
    lanes = rules["lanes"]["order"]
    by_claim_group = {c: g.group_id for g in groups for c in g.members}
    masters = {g.group_id: g.master for g in groups}

    work_items = []
    for it in items:
        it = dict(it)
        master = it.pop("master_claim")
        pol = it.pop("policy_row")
        it["policy"] = _plain(pol)
        it["master_claim_status"] = master["status"]
        it["rule_checks"] = handbook.evaluate(it, rules)
        work_items.append(it)

    pending = [d for it in items for d in it["ai_drafts"]]
    flag_counts = Counter(f["id"] for d in pending for f in d["flags"])
    verdicts = Counter(d["verdict"] for d in pending)
    customer_msgs = [m for it in items for m in it["suggested_messages"] if m["to"] == "customer"]
    storm_items = [it for it in items if it["storm"]]

    deadlines = sorted(
        ({**d, "work_item_id": it["id"], "lane": it["lane"], "customer": it["customer"]["name"]}
         for it in items for d in it["deadlines"]
         if d["hard"] or (d["kind"] in ("reply_sla", "payout_promise") and d["state"] == "overdue")),
        key=lambda d: d["due_at"])

    summary = {
        "queue": {
            "claims": len(ds.claims),
            "storm_claims": sum(1 for c in ds.claims.values() if c["event_type"] == storm["event_type"]
                                and iso(c["event_date"]) == storm["event_date"]),
            "pre_storm_claims": sum(1 for c in ds.claims.values() if not (c["event_type"] == storm["event_type"]
                                    and iso(c["event_date"]) == storm["event_date"])),
            "work_items": len(items),
            "storm_damage_events": len(storm_items),
            "duplicate_groups": sum(1 for g in groups if g.duplicates),
            "duplicate_claims_merged": sum(len(g.duplicates) for g in groups),
            "policies_linked_by_tool": sum(1 for m in matches.values() if m.method == "matched"),
            "policy_link_confidence": dict(Counter(m.confidence for m in matches.values() if m.method == "matched")),
            "policies_unresolved": sum(1 for m in matches.values() if m.method == "unresolved"),
            "plate_corrections": sum(1 for m in matches.values() if m.plate_discrepancy),
            "orphan_messages": len(orphan_links),
            "orphan_messages_linked": sum(1 for l in orphan_links if l["claim_id"]),
        },
        "lanes": {lane: {"label": rules["lanes"]["labels"][lane],
                         "work_items": sum(1 for it in items if it["lane"] == lane),
                         "claims": sum(len(it["claim_ids"]) for it in items if it["lane"] == lane),
                         "storm_work_items": sum(1 for it in storm_items if it["lane"] == lane)}
                  for lane in lanes},
        "storm_coverage": dict(Counter(it["coverage_check"]["coverage"] for it in storm_items)),
        "pending_drafts": {
            "total": len(pending),
            "verdicts": dict(verdicts),
            "flag_counts": dict(flag_counts.most_common()),
            "storm_drafts_confirming_cover": sum(
                1 for it in storm_items for d in it["ai_drafts"]
                if any(f["id"].startswith("COVER") for f in d["flags"])),
        },
        "suggested_customer_replies": {
            "total": len(customer_msgs),
            "auto_send_eligible": sum(1 for m in customer_msgs if m["check"]["auto_send_eligible"]),
            "need_lena": sum(1 for m in customer_msgs if m["needs_lena"]),
            "with_block_flags": sum(1 for m in customer_msgs if m.get("origin") != "resend_of_lena_message"
                                    and any(f["severity"] == "block" for f in m["check"]["flags"])),
            "resends_of_lena_text": sum(1 for m in customer_msgs if m.get("origin") == "resend_of_lena_message"),
        },
        "question_clusters": question_clusters(items, rules),
        "handbook_checks": handbook.summarize(work_items),
        "lena_baseline": {k: history[k] for k in ("handled_drafts", "status_counts", "unchanged_rate",
                                                   "checker_vs_lena", "recall_on_lena_changes",
                                                   "clean_rate_on_unchanged", "flags_removed_by_lena_edits",
                                                   "flags_on_discarded_drafts", "categories_sent_unchanged")},
    }

    claims = {}
    for cid, c in ds.claims.items():
        row = _plain(c)
        gid = by_claim_group[cid]
        row.update({"work_item_id": gid, "duplicate_of": masters[gid] if masters[gid] != cid else None,
                    "policy_match": matches[cid].to_json()})
        claims[cid] = row

    return {
        "meta": {
            "generator": f"kumulus_prep {__version__}", "generated_at": iso(datetime.now()),
            "source": ds.source, "rules_version": rules["version"], "config": rules["config"],
            "snapshot_at": iso(now),
            "workday_start": rules["snapshot"]["workday_start"], "handler": rules["snapshot"]["handler"],
            "timezone": rules["snapshot"]["timezone"], "storm": storm,
            "language_note": "Customer messages are English translations of German originals.",
        },
        "rules": {k: rules[k] for k in ("handbook", "thresholds", "autonomy", "lanes", "coverage")},
        "summary": summary,
        "deadlines": deadlines,
        "work_items": work_items,
        "claims": claims,
        "policies": {pid: _plain(p) for pid, p in ds.policies.items()},
        "orphan_messages": [{**l, "sent_at": iso(l["sent_at"])} for l in orphan_links],
        "lena_history": {k: v for k, v in history.items() if k != "mismatches"},
    }


def question_clusters(items: list[dict], rules: dict) -> list[dict]:
    """Same question, many customers: Lena answers once, the answer goes into every reply."""
    from .replies import INTENT_ANSWERS

    labels = {i["id"]: i["label"] for i in rules["intents"]}
    clusters: dict[str, list] = {}
    for it in items:
        for intent in it.get("open_questions", []):
            clusters.setdefault(intent["id"], []).append({"work_item_id": it["id"], "evidence": intent["evidence"]})
    out = [{"intent": k, "label": labels.get(k, k), "count": len(v), "hint": INTENT_ANSWERS.get(k, ("", ""))[1],
            "work_items": v} for k, v in clusters.items()]
    return sorted(out, key=lambda c: -c["count"])


# ---------------------------------------------------------------------------
# Markdown report
# ---------------------------------------------------------------------------


def _pct(x):
    return f"{x * 100:.0f}%" if x is not None else "n/a"


def render_report(data: dict) -> str:
    s, meta = data["summary"], data["meta"]
    q, pd, lb = s["queue"], s["pending_drafts"], s["lena_baseline"]
    lines = [
        "# Kumulus claims: morning triage report",
        "",
        f"Snapshot {meta['snapshot_at'].replace('T', ' ')} ({meta['timezone']}), handler {meta['handler']}. "
        f"Source: {meta['source']}. Rules {meta['rules_version']}.",
        "",
        "## Imports into the database",
        "",
        "| # | Mode | File | New rows | Same rows skipped | Conflicts | Issues |",
        "|---:|---|---|---:|---:|---:|---:|",
        *[f"| {i['id']} | {i['mode']} | {i['file']} | {sum(c['inserted'] for c in i['rows'].values())} | "
          f"{sum(c['identical'] for c in i['rows'].values())} | {sum(c['conflicts'] for c in i['rows'].values())} | "
          f"{len(i['issues'])} |" for i in meta.get("imports", [])],
        *[f"- Import {i['id']}, {x['tab']}" + (f" row {x['row']}" if x["row"] else "") + f": {x['kind']}, {x['detail']}"
          for i in meta.get("imports", []) for x in i["issues"]],
        *([""] + [f"**Warning: data later than the snapshot {meta['snapshot_at'].replace('T', ' ')} is not used.** "
                  "Re-run with a later `--snapshot` to include it."] +
          [f"- {a['tab']}.{a['column']}: {a['rows']} row(s), latest {a['latest']}"
           for a in meta.get("after_snapshot", [])] if meta.get("after_snapshot") else []),
        "",
        "## Queue clean-up (done by the tool before 08:00)",
        "",
        f"- {q['claims']} claims ({q['storm_claims']} from the storm, {q['pre_storm_claims']} older) become "
        f"**{q['work_items']} work items**.",
        f"- {q['duplicate_claims_merged']} duplicate claims found in {q['duplicate_groups']} groups (R4): "
        f"{q['storm_damage_events']} real storm damage events.",
        f"- {q['policies_linked_by_tool']} claims without a policy linked by plate, phone, e-mail, name "
        f"(confidence {q['policy_link_confidence']}); {q['policies_unresolved']} unresolved.",
        f"- {q['plate_corrections']} plates misheard by the voice agent, corrected from the policy.",
        f"- {q['orphan_messages_linked']} of {q['orphan_messages']} customer messages without a claim linked "
        f"(replies to the noreply notification).",
        "",
        "## Lanes",
        "",
        "| Lane | Meaning | Work items | Claims | Storm items |",
        "|---|---|---:|---:|---:|",
    ]
    for lane, v in s["lanes"].items():
        lines.append(f"| {lane} | {v['label']} | {v['work_items']} | {v['claims']} | {v['storm_work_items']} |")

    rd = s.get("reading")
    if rd:
        ag = rd["agreement"]
        lines += ["", "## AI reading of the inbound texts", "",
                  f"{rd['valid']} of {rd['texts']} texts have a valid reading "
                  f"({', '.join(f"{r.get('kind')} {r.get('model')}, {r['readings']} readings in {r['file']}" for r in rd['readers'])}); "
                  f"{len(rd['issues'])} invalid, {len(rd['texts_unread'])} texts unread. "
                  f"Rules and reading found {ag['findings']} things in {ag['texts_compared']} texts: "
                  f"{ag['both']} both, {ag['rules_only']} only the rules, {ag['ai_only']} only the reading. "
                  f"Question types only the reading sets: {', '.join(rd['question_types_only_ai_can_set'])}. "
                  f"{rd['work_items_with_ai_findings']} work items have a finding only the reading made; "
                  f"{len(rd['lane_changes'])} change lane compared with rules only.", "",
                  "| Finding | Both | Rules only | Reading only |", "|---|---:|---:|---:|"]
        lines += [f"| {k} | {v['both']} | {v['rules_only']} | {v['ai_only']} |" for k, v in rd["comparison"].items()]
        lines += [f"- Lane change {c['work_item']}: {c['rules_only']} -> {c['combined']} ({', '.join(c['added_by_ai'])})"
                  for c in rd["lane_changes"]]
        lines += [f"- Unread: {u}" for u in rd["texts_unread"]]
        lines += [f"- Invalid reading {i['source']} {i['id']} ({i['file']}): {i['problem']}" for i in rd["issues"]]

    lines += ["", "## Handbook check per work item", "",
              "Every rule evaluated for every work item (violation = a pending AI draft breaks it).", "",
              "| Rule | Applies | Violation | Action | OK | Not applicable |", "|---|---:|---:|---:|---:|---:|"]
    for rule, v in s["handbook_checks"].items():
        lines.append(f"| {v['title']} | {v['applies']} | {v['violation']} | {v['action']} | {v['ok']} | "
                     f"{v['not_applicable']} |")
    lines += ["", "## Deadlines", "", "| Due | State | Claim | Customer | What | Rule |", "|---|---|---|---|---|---|"]
    for d in data["deadlines"]:
        lines.append(f"| {d['due_at'].replace('T', ' ')} | {d['state']} | {d['claim_id']} | {d['customer']} | "
                     f"{d['title']} | {d['rule']} |")

    lines += ["", f"## The {pd['total']} pending AI drafts", "",
              f"- Verdicts: {pd['verdicts']} (block = must not be sent as is; review = a human must look).",
              f"- Storm drafts that confirm cover: {pd['storm_drafts_confirming_cover']}.",
              "", "| Flag | Drafts |", "|---|---:|"]
    for f, n in pd["flag_counts"].items():
        lines.append(f"| {f} | {n} |")

    sr = s["suggested_customer_replies"]
    lines += ["", "## Suggested replies", "",
              f"- {sr['total']} suggested customer messages; {sr['auto_send_eligible']} pass every check and are "
              f"eligible for batch approval; {sr['need_lena']} contain [[LENA]] parts or a step to do first; "
              f"{sr['with_block_flags']} carry a blocking flag (should be 0).",
              "", "## Lena's pre-storm handling as ground truth", "",
              f"- {lb['handled_drafts']} handled drafts: {lb['status_counts']}; sent unchanged: "
              f"{_pct(lb['unchanged_rate'])}.",
              f"- The checks flag {lb['checker_vs_lena']['flagged_and_changed']} of the "
              f"{lb['checker_vs_lena']['flagged_and_changed'] + lb['checker_vs_lena']['not_flagged_but_changed']} "
              f"drafts Lena edited or discarded (recall {_pct(lb['recall_on_lena_changes'])}) and leave "
              f"{lb['checker_vs_lena']['not_flagged_and_unchanged']} of the "
              f"{lb['checker_vs_lena']['not_flagged_and_unchanged'] + lb['checker_vs_lena']['flagged_but_sent_unchanged']} "
              f"drafts she sent unchanged clean ({_pct(lb['clean_rate_on_unchanged'])}).",
              f"- What her edits removed: {lb['flags_removed_by_lena_edits']}.",
              f"- Why she discarded drafts: {lb['flags_on_discarded_drafts']}.",
              f"- What she sent unchanged: {lb['categories_sent_unchanged']}.",
              "", "## Top of Lena's list", ""]
    for it in data["work_items"][:25]:
        tags = f" ({', '.join(it['tags'][:4])})" if it["tags"] else ""
        lines.append(f"{it['rank']}. **[{it['lane']}] {it['id']}** {it['customer']['name'] or ''}{tags}: "
                     f"{it['reasons'][0] if it['reasons'] else ''}")

    lines += ["", "## Questions to answer once (same question, many customers)", "",
              "| Question | Customers | Hint |", "|---|---:|---|"]
    for c in s["question_clusters"]:
        lines.append(f"| {c['label']} | {c['count']} | {c['hint'] or ''} |")
    lines.append("")
    return "\n".join(lines)
