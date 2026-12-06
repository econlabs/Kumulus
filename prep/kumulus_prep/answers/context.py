"""The context of a target: everything Claude saw when writing the text, and its hash (the stale guard).

For an item text: the customer and the policy, the facts the tool found (glass, injury, company car ...),
the open questions, the deadlines, the whole conversation (messages and call transcripts), the handbook
rules the template rests on, and the template text itself. For a question: its label, the hint, every
customer quote of that type and the handbook. If any of it changes (new data, a changed rule or template),
the hash changes and the old text is no longer used.
"""

from __future__ import annotations

import hashlib
import json

from ..replies import INTENT_ANSWERS
from .targets import Target

# The facts from the signals that matter for how a reply is worded.
_FACTS = ("must_not_drive", "glass_broken", "water_inside", "injury", "vulnerable", "callback_requested",
          "company_car", "leased", "full_cover_belief", "business_use", "items_inside", "needs_car", "frustration",
          "reported_before", "customer_dates")


def context_hash(ctx: dict) -> str:
    """SHA-256 of the context as canonical JSON (keys sorted)."""
    return hashlib.sha256(json.dumps(ctx, sort_keys=True, ensure_ascii=False, default=str).encode()).hexdigest()


def _policy(pol: dict | None) -> dict | None:
    """The policy fields a reply may use."""
    if not pol:
        return None
    keys = ("policy_id", "holder_title", "holder_name", "vehicle", "plate", "coverage", "deductible_teilkasko_eur",
            "deductible_vollkasko_eur", "mobility_cover")
    return {k: pol.get(k) for k in keys}


def _conversation(item: dict) -> list[dict]:
    """The conversation of the item in time order: messages (both directions) and call transcripts."""
    out = []
    for e in item["timeline"]:
        if e["kind"] == "message" and e.get("body"):
            out.append({"at": e["at"], "kind": "message", "id": e["id"], "direction": e["direction"],
                        "channel": e["channel"], "author": e.get("author"), "text": e["body"]})
        elif e["kind"] == "call":
            out.append({"at": e["at"], "kind": "call", "id": e["id"],
                        "text": "\n".join(f"{t['speaker']}: {t['text']}" for t in e["transcript"])})
    return out


def item_context(t: Target, item: dict) -> dict:
    """The context of an item text (see the module docstring)."""
    msg = next(m for m in item["suggested_messages"] if m["to"] == t.to)
    sig = item["signals"]
    return {
        "key": t.key, "kind": t.kind, "to": t.to, "channel": msg["channel"], "recipient": msg["recipient"],
        "subject": msg["subject"], "work_item": item["id"], "claim_ids": item["claim_ids"],
        "event_type": item["event_type"], "storm": item["storm"], "lane": item["lane"], "reasons": item["reasons"],
        "customer": {k: item["customer"].get(k) for k in ("title", "name")},
        "policy": _policy(item.get("policy_row")), "coverage_check": item["coverage_check"],
        "facts": {k: sig.get(k) for k in _FACTS},
        "photos_received": sig["docs"]["photos"],
        "open_questions": [{"id": q["id"], "label": q["label"], "evidence": q["evidence"]}
                           for q in item["open_questions"]],
        "deadlines": [{"kind": d["kind"], "due_at": d["due_at"], "hard": d["hard"], "detail": d["detail"]}
                      for d in item["deadlines"]],
        "conversation": _conversation(item),
        "basis": msg["basis"], "template": msg["text"],
    }


def question_context(t: Target, items: list[dict], rules: dict) -> dict:
    """The context of an answer-once text: the question type, the hint, every quote of it, the handbook."""
    label = next(i["label"] for i in rules["intents"] if i["id"] == t.intent)
    quotes = sorted({q["evidence"] for it in items for q in it.get("open_questions", []) if q["id"] == t.intent})
    mode, hint = INTENT_ANSWERS.get(t.intent, ("lena", None))
    return {"key": t.key, "kind": "question", "intent": t.intent, "label": label, "hint": hint,
            "handbook_answers_it": mode == "auto", "quotes": quotes, "handbook": rules["handbook"]}


def contexts(targets: list[Target], items: list[dict], rules: dict) -> dict[str, dict]:
    """{key: context with its ``input_hash``} for all targets."""
    by_id = {it["id"]: it for it in items}
    out = {}
    for t in targets:
        ctx = question_context(t, items, rules) if t.kind == "question" else item_context(t, by_id[t.item_id])
        out[t.key] = {**ctx, "input_hash": context_hash(ctx)}
    return out
