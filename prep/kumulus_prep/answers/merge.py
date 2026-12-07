"""Merge Claude's texts into the work items (SPEC 15.4): stale guard, checks, provenance, never auto-sent.

``merge_answers`` replaces a template message with Claude's text when the text's input hash matches the
current context and the text passes every check (no block flag). ``attach_answers`` puts the answer-once
texts on the question clusters and a summary of what was used and dropped into the document.
"""

from __future__ import annotations

import json
from pathlib import Path

from ..checks import check_draft, classify, draft_context, verdict
from ..paths import CLAUDE_DIR
from ..replies.compose import slots_in
from ..triage.sub_lanes import link_gate_flag
from .context import contexts
from .targets import find_targets

ANSWERS_FILE = CLAUDE_DIR / "claude_answers.json"


def load_answers(path: str | Path | None) -> dict:
    """The answers file as a dict ({} when there is none, e.g. a run with templates only)."""
    if not path or not Path(path).exists():
        return {}
    return json.loads(Path(path).read_text(encoding="utf-8"))


def generic_context(rules: dict, now) -> dict:
    """A check context for an answer-once text, which is not about one claim: no cover, amount or deductible
    is known, so any statement about them is flagged as for a claim without a checked policy."""
    return {"signals": {"docs": {"photos": 0}, "intents": [], "must_not_drive": False, "injury": False,
                        "open_asks": [], "last_outbound": None},
            "is_duplicate": False, "master": None, "policy_id": None, "coverage": None, "covers_event": None,
            "event_type": "Hail", "deductible": None, "deductible_kind": None, "mobility_cover": None,
            "hard_deadlines_today": [], "now": now, "claim_id": None, "reply_channel": None}


def check_answer(text: str, item: dict | None, to: str | None, p, rules: dict) -> list[dict]:
    """The flags of a Claude text: in its item's context for a customer message; none for an internal message
    or one to a third party (as for the templates); the generic context for an answer-once text."""
    if item is None:
        return check_draft(text, generic_context(rules, p.now), rules)
    if to != "customer":
        return []
    msg = next(m for m in item["suggested_messages"] if m["to"] == to)
    # The same check context as the template it replaces: from the item's case facts (Stage B).
    ctx = draft_context(item["case_facts"], item["master_claim_id"], item["signals"], rules, p.now, msg["channel"],
                        item["deadlines"])
    ctx["is_duplicate"] = False
    return check_draft(text, ctx, rules)


def _apply(item: dict, to: str, answer: dict, flags: list[dict], p, rules: dict) -> None:
    """Replace the template message with Claude's text, checked, gated if the policy link is unconfirmed."""
    msg = next(m for m in item["suggested_messages"] if m["to"] == to)
    slots = slots_in(answer["text"])
    msg.update({"text": answer["text"], "slots": slots, "placeholders": [s["prompt"] for s in slots],
                "basis": answer.get("basis") or msg["basis"], "origin": "claude",
                "handbook_gap": bool(answer.get("handbook_gap")), "input_hash": answer["input_hash"],
                "template_text": msg["text"]})
    # A text that states an action ("I have asked Dekra") names the step Lena takes before sending it.
    if "before_sending" in answer:
        msg["before_sending"] = answer["before_sending"]
    msg["needs_lena"] = bool(slots or msg["before_sending"])
    if msg["check"] is None:
        return
    if item.get("unconfirmed_links"):
        flags = [link_gate_flag(item["unconfirmed_links"], item["case_facts"]["records"]["links"])] + flags
    msg["check"] = {"flags": flags, **verdict(flags, classify(answer["text"], rules), rules, item["lane"])}
    # A Claude text never goes out without Lena (15.4, rule 4).
    msg["check"]["auto_send_eligible"] = False
    msg["approval_mode"] = "fill_in" if slots else "check_and_send"


def merge_answers(p, path: str | Path | None) -> dict:
    """Merge the answers file into ``p.items`` (in place). Returns what was used and dropped, and the
    answer-once texts by question type."""
    doc = load_answers(path)
    if not doc:
        return {"file": None, "used": [], "dropped": [], "question_answers": {}}
    rules = p.rules
    current = contexts(find_targets(p.items), p.items, rules)
    by_id = {it["id"]: it for it in p.items}
    used, dropped, questions = [], [], {}
    for a in doc.get("answers", []):
        key = a.get("key")
        ctx = current.get(key)
        if ctx is None:
            dropped.append({"key": key, "reason": "no such target in the data"})
            continue
        # 1. Stale guard: written from another context (the data, a rule or the template changed).
        if a.get("input_hash") != ctx["input_hash"]:
            dropped.append({"key": key, "reason": "stale: the context changed since the text was written"})
            continue
        item = by_id.get(ctx.get("work_item"))
        # 2. Checks: any block flag (other than the link gate, which the app lifts) drops the text.
        flags = check_answer(a["text"], item, ctx.get("to"), p, rules)
        blocks = [f["id"] for f in flags if f["severity"] == "block" and not f.get("gate")]
        if blocks:
            dropped.append({"key": key, "reason": "blocked by the checks: " + ", ".join(blocks)})
            continue
        # 3. Provenance; 4. never auto-sent.
        if item is None:
            questions[ctx["intent"]] = {"text": a["text"], "handbook_gap": bool(a.get("handbook_gap")),
                                        "basis": a.get("basis", []), "origin": "claude", "guide": a.get("guide"),
                                        "flags": [f["id"] for f in flags]}
        else:
            _apply(item, ctx["to"], a, flags, p, rules)
        used.append(key)
    return {"file": Path(path).name, "written_with": doc.get("written_with"), "prompt_version":
            doc.get("prompt_version"), "used": used, "dropped": dropped, "question_answers": questions}


def attach_answers(data: dict, merged: dict) -> None:
    """Answer-once texts onto the question clusters; the summary of used and dropped texts."""
    for c in data["summary"]["question_clusters"]:
        c["answer"] = merged["question_answers"].get(c["intent"])
        # What "answer once" fills: the slots with this key in the current texts (a Claude text may already
        # answer the question in its own words, so this can be fewer than the customers who asked).
        holders = [it["id"] for it in data["work_items"] for m in it["suggested_messages"]
                   for s in m["slots"] if s["key"] == c["intent"]]
        c["open_slots"], c["work_items_with_slot"] = len(holders), sorted(set(holders))
    data["summary"]["claude_answers"] = {k: merged.get(k) for k in ("file", "written_with", "prompt_version")} | {
        "used": len(merged["used"]), "dropped": merged["dropped"],
        "by_kind": {k: sum(1 for u in merged["used"] if u.startswith(k)) for k in ("question:", "item:")}}
