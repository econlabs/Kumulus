"""The Markdown report (``output/report.md``): the run's numbers for humans, the memo and the CI summary.

Sections in order: imports into the database (with a warning about data later than the snapshot), Lena's
work read back from the app (only with --workspace), the queue clean-up and joins, lanes, the AI reading, the plausibility checks, the handbook check per work item, deadlines, the pending AI
drafts, our suggested replies, Lena's pre-storm handling as ground truth, the top of Lena's list, and the
questions to answer once.
"""

from __future__ import annotations


def _pct(x) -> str:
    """0.734 -> '73%'; None -> 'n/a'."""
    return f"{x * 100:.0f}%" if x is not None else "n/a"


def _imports(meta: dict) -> list[str]:
    """Which files were imported (full or append), rows, conflicts and issues; warn about late data."""
    lines = [
        "## Imports into the database",
        "",
        "| # | Mode | File | New rows | Same rows skipped | Conflicts | Issues |",
        "|---:|---|---|---:|---:|---:|---:|",
        *[f"| {i['id']} | {i['mode']} | {i['file']} | {sum(c['inserted'] for c in i['rows'].values())} | "
          f"{sum(c['identical'] for c in i['rows'].values())} | {sum(c['conflicts'] for c in i['rows'].values())} | "
          f"{len(i['issues'])} |" for i in meta.get("imports", [])],
        *[f"- Import {i['id']}, {x['tab']}" + (f" row {x['row']}" if x["row"] else "") + f": {x['kind']}, {x['detail']}"
          for i in meta.get("imports", []) for x in i["issues"]],
    ]
    if meta.get("after_snapshot"):
        lines += [""] + [f"**Warning: data later than the snapshot {meta['snapshot_at'].replace('T', ' ')} is not used.** "
                         "Re-run with a later `--snapshot` to include it."]
        lines += [f"- {a['tab']}.{a['column']}: {a['rows']} row(s), latest {a['latest']}" for a in meta["after_snapshot"]]
    return lines


def _workspace(w: dict | None) -> list[str]:
    """Lena's work read back from the app (P18): what counted, and rows whose claims are no longer in the data."""
    if not w:
        return []
    lines = ["", "## Lena's work read back from the app", "",
             f"Workspace `{w['file']}`: {w['actions']} actions, made on data version {w['data_version']}.", "",
             "| Counted in this run | Number |", "|---|---:|",
             f"| Replies to customers, counted as outbound (R7 met) | {w['replies_counted']} |",
             f"| Deadlines met by a handover or a message | {w['deadlines_met']} |",
             f"| On hold (in follow-up until the date) | {w['on_hold']} |",
             f"| Closed by Lena | {w['closed']} |",
             f"| Policy links rejected (ask the customer) | {w['links_rejected']} |",
             f"| Claims split from a merged case | {w['claims_split']} |"]
    if w["later"] or w["not_found"] or w["not_applied"]:
        lines += ["", "Not counted:"]
    lines += [f"- Made after the snapshot, not counted yet: {x}" for x in w["later"]]
    lines += [f"- Not found in this data: {x}" for x in w["not_found"]]
    lines += [f"- Not applied: {x}" for x in w["not_applied"]]
    return lines


def _queue_and_lanes(s: dict) -> list[str]:
    """What the tool cleaned up before 08:00, and the lane table."""
    q = s["queue"]
    lines = [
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
    ]
    j = s.get("joins")
    if j:
        pl, ml, cl = j["policy_links"], j["message_links"], j["call_links"]
        lines += [
            f"- Joins: {pl['confirmed']} policy links confirmed, {pl['needs confirmation']} need confirmation, "
            f"{pl['open']} open; messages: {ml['two_methods_agree']} with two agreeing methods, "
            f"{ml['one_method']} by one method; {j['merges']['confirmed']} merges; {cl['confirmed']} of "
            f"{sum(cl[x] for x in ('confirmed', 'needs confirmation', 'open'))} calls agree with their claim. "
            f"**Open joins: {j['open']}.**",
        ]
    lines += [
        "",
        "## Lanes",
        "",
        "| Lane | Meaning | Work items | Claims | Storm items |",
        "|---|---|---:|---:|---:|",
    ]
    for lane, v in s["lanes"].items():
        lines.append(f"| {lane} | {v['label']} | {v['work_items']} | {v['claims']} | {v['storm_work_items']} |")
        # The review sub-steps 5a-5e, indented under review.
        for sub, sv in v.get("sub_lanes", {}).items():
            lines.append(f"| &nbsp;&nbsp;{sub} | {sv['label']} | {sv['work_items']} | | |")
    return lines


def _reading(rd: dict | None) -> list[str]:
    """The AI reading: texts read, agreement with the rules per finding, lane changes, unread and invalid texts."""
    if not rd:
        return []
    ag = rd["agreement"]
    readers = ", ".join(f"{r.get('kind')} {r.get('model')}, {r['readings']} readings in {r['file']}" for r in rd["readers"])
    lines = ["", "## AI reading of the inbound texts", "",
             f"{rd['valid']} of {rd['texts']} texts have a valid reading ({readers}); "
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
    return lines


def _consistency(s: dict) -> list[str]:
    """The plausibility checks between sources (P14): ok, info and conflict per check."""
    rows = s.get("consistency")
    if not rows:
        return []
    lines = ["", "## Plausibility checks between sources", "",
             "| # | Check | Sources | OK | Info | Conflict |", "|---:|---|---|---:|---:|---:|"]
    for c in rows:
        extra = f" ({c['flagged_texts']} texts flagged)" if c["check"] == 14 else ""
        lines.append(f"| {c['check']} | {c['name']}{extra} | {c['sources']} | {c['ok']} | {c['info']} | {c['conflict']} |")
    return lines


def _handbook_and_deadlines(data: dict) -> list[str]:
    """The handbook ledger totals per rule, and every deadline in the top-level list."""
    s = data["summary"]
    lines = ["", "## Handbook check per work item", "",
             "Every rule evaluated for every work item (violation = a pending AI draft breaks it).", "",
             "| Rule | Applies | Violation | Action | OK | Not applicable |", "|---|---:|---:|---:|---:|---:|"]
    for v in s["handbook_checks"].values():
        lines.append(f"| {v['title']} | {v['applies']} | {v['violation']} | {v['action']} | {v['ok']} | "
                     f"{v['not_applicable']} |")
    lines += ["", "## Deadlines", "", "| Due | State | Claim | Customer | What | Rule |", "|---|---|---|---|---|---|"]
    for d in data["deadlines"]:
        lines.append(f"| {d['due_at'].replace('T', ' ')} | {d['state']} | {d['claim_id']} | {d['customer']} | "
                     f"{d['title']} | {d['rule']} |")
    return lines


def _batch_lines(b: dict) -> list[str]:
    """The batch criteria (SPEC 12.1): how many of the batch replies meet each one; 'all' criteria must hold for all."""
    lines = ["", f"## The batch: {b['count']} replies", "",
             f"- By reply channel: {b['by_channel']}.", "", "| Criterion | Holds for |", "|---|---:|"]
    lines += [f"| {c['label']}{' (count only)' if c['kind'] == 'info' else ''} | {c['holds']} of {b['count']}"
              f"{' **CHECK**' if c['kind'] == 'all' and c['holds'] != b['count'] else ''} |" for c in b["criteria"]]
    return lines


def _drafts_replies_baseline(s: dict) -> list[str]:
    """The pending AI drafts and their flags, our suggested replies, and Lena's pre-storm handling."""
    pd, lb, sr = s["pending_drafts"], s["lena_baseline"], s["suggested_customer_replies"]
    cv = lb["checker_vs_lena"]
    lines = ["", f"## The {pd['total']} pending AI drafts", "",
             f"- Verdicts: {pd['verdicts']} (block = must not be sent as is; review = a human must look).",
             f"- Storm drafts that confirm cover: {pd['storm_drafts_confirming_cover']}.",
             "", "| Flag | Drafts |", "|---|---:|"]
    lines += [f"| {f} | {n} |" for f, n in pd["flag_counts"].items()]
    lines += ["", "## Suggested replies", "",
              f"- {sr['total']} suggested customer messages; {sr['auto_send_eligible']} pass every check and are "
              f"eligible for batch approval; {sr['need_lena']} contain [[LENA]] parts or a step to do first; "
              f"{sr['with_block_flags']} carry a blocking flag (should be 0).",
              *_batch_lines(s["batch"]),
              "", "## Lena's pre-storm handling as ground truth", "",
              f"- {lb['handled_drafts']} handled drafts: {lb['status_counts']}; sent unchanged: "
              f"{_pct(lb['unchanged_rate'])}.",
              f"- The checks flag {cv['flagged_and_changed']} of the "
              f"{cv['flagged_and_changed'] + cv['not_flagged_but_changed']} "
              f"drafts Lena edited or discarded (recall {_pct(lb['recall_on_lena_changes'])}) and leave "
              f"{cv['not_flagged_and_unchanged']} of the "
              f"{cv['not_flagged_and_unchanged'] + cv['flagged_but_sent_unchanged']} "
              f"drafts she sent unchanged clean ({_pct(lb['clean_rate_on_unchanged'])}).",
              f"- What her edits removed: {lb['flags_removed_by_lena_edits']}.",
              f"- Why she discarded drafts: {lb['flags_on_discarded_drafts']}.",
              f"- What she sent unchanged: {lb['categories_sent_unchanged']}."]
    return lines


def _top_and_questions(data: dict) -> list[str]:
    """The first 25 items of Lena's list, and the question clusters to answer once."""
    lines = ["", "## Top of Lena's list", ""]
    for it in data["work_items"][:25]:
        tags = f" ({', '.join(it['tags'][:4])})" if it["tags"] else ""
        lines.append(f"{it['rank']}. **[{it['lane']}] {it['id']}** {it['customer']['name'] or ''}{tags}: "
                     f"{it['reasons'][0] if it['reasons'] else ''}")
    lines += ["", "## Questions to answer once (same question, many customers)", "",
              "| Question | Customers | Hint |", "|---|---:|---|"]
    lines += [f"| {c['label']} | {c['count']} | {c['hint'] or ''} |" for c in data["summary"]["question_clusters"]]
    return lines


def render_report(data: dict) -> str:
    """The whole report as Markdown text."""
    s, meta = data["summary"], data["meta"]
    lines = [
        "# Kumulus claims: morning triage report",
        "",
        f"Snapshot {meta['snapshot_at'].replace('T', ' ')} ({meta['timezone']}), handler {meta['handler']}. "
        f"Source: {meta['source']}. Rules {meta['rules_version']}.",
        "",
    ]
    lines += _imports(meta)
    lines += _workspace(meta.get("workspace"))
    lines += [""] + _queue_and_lanes(s)
    lines += _reading(s.get("reading"))
    lines += _consistency(s)
    lines += _handbook_and_deadlines(data)
    lines += _drafts_replies_baseline(s)
    lines += _top_and_questions(data)
    lines.append("")
    return "\n".join(lines)
