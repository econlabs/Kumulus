"""Claude-written texts (SPEC P5, 15.4): stale guard, checks, provenance, never sent without Lena; and the
optional API path (B1) with a stub."""

from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path

from support import INPUT, data  # noqa: E402  (support puts prep/ on the path)
from kumulus_prep.answers import ANSWERS_FILE  # noqa: E402
from kumulus_prep.build import run  # noqa: E402


def test_all_claude_texts_are_used_and_never_auto_sent():
    """All 60 texts are current and pass the checks; each merged one is marked and needs Lena."""
    d = data()
    s = d["summary"]["claude_answers"]
    assert (s["used"], s["dropped"], s["by_kind"]) == (60, [], {"question:": 13, "item:": 47})
    merged = [m for it in d["work_items"] for m in it["suggested_messages"] if m.get("origin") == "claude"]
    assert len(merged) == 47 and all(m["template_text"] and m["input_hash"] for m in merged)
    assert not any(m["check"] and m["check"]["auto_send_eligible"] for m in merged)
    assert all(c["answer"] and c["answer"]["origin"] == "claude" for c in d["summary"]["question_clusters"])


def test_a_stale_or_blocked_text_is_dropped():
    """A text written from another context, or one a check blocks, is dropped and the template is used."""
    doc = json.loads(Path(ANSWERS_FILE).read_text(encoding="utf-8"))
    stale = next(a for a in doc["answers"] if a["key"].startswith("item:"))
    blocked = next(a for a in doc["answers"] if a["key"].endswith(":customer") and a is not stale)
    stale["input_hash"] = "0" * 64
    blocked["text"] = blocked["text"].replace("Kind regards", "We will pay for everything.\n\nKind regards")
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "answers.json"
        path.write_text(json.dumps(doc), encoding="utf-8")
        d = run(INPUT, out_dir=None, answers=path)
    dropped = {x["key"]: x["reason"] for x in d["summary"]["claude_answers"]["dropped"]}
    assert dropped[stale["key"]].startswith("stale") and "COVER_STATEMENT" in dropped[blocked["key"]]
    item = next(it for it in d["work_items"] if it["id"] == blocked["key"].split(":")[1])
    assert all(m.get("origin") != "claude" for m in item["suggested_messages"] if m["to"] == "customer")


def test_api_generation_writes_the_same_format():
    """B1: --generate with a stubbed API writes an answers file the merge accepts (no network, no key)."""
    from kumulus_prep import llm
    from kumulus_prep.answers.__main__ import main
    notes = {a["key"]: a for a in json.loads(Path(ANSWERS_FILE).read_text(encoding="utf-8"))["answers"]}

    def fake_post(url, headers, body, timeout=180):
        targets = json.loads(body["messages"][-1]["content"])["targets"]
        out = {"answers": [{k: notes[t["key"]][k] for k in ("key", "text", "handbook_gap", "basis")} for t in targets]}
        return {"content": [{"type": "text", "text": json.dumps(out)}]}

    original, llm.http_post = llm.http_post, fake_post
    key = os.environ.get("ANTHROPIC_API_KEY")
    os.environ["ANTHROPIC_API_KEY"] = key or "test"
    try:
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "answers.json"
            assert main(["--generate", "--out", str(out)]) == 0
            doc = json.loads(out.read_text(encoding="utf-8"))
    finally:
        llm.http_post = original
        if key is None:
            del os.environ["ANTHROPIC_API_KEY"]
    assert len(doc["answers"]) == 60 and "via the API" in doc["written_with"]
