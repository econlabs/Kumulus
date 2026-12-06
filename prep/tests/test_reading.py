"""The AI reading of the inbound texts (SPEC P17, I15): validation, combination with the rules, the API path, AI-only deadlines."""

from __future__ import annotations

import csv
import json
import tempfile
from pathlib import Path

from support import INPUT, data, _fresh_db  # noqa: E402  (support puts prep/ on the path)
from kumulus_prep.build import run  # noqa: E402
from kumulus_prep.util import load_rules  # noqa: E402


PROBE = [
    ("My windshield got cracked by a hailstone.", {"glass"}),
    ("There's a big crack in the front glass.", {"glass"}),
    ("The rear window shattered.", {"glass"}),
    ("Die Frontscheibe hat einen Sprung.", {"glass"}),
    ("The windscreen is not cracked, only dents on the bonnet.", set()),
    ("My wife cut her hand on the glass.", {"injury"}),
    ("Luckily nobody was hurt.", set()),
    ("No one was injured, thank goodness.", set()),
    ("Is it safe to use the car until the assessor comes?", {"question:can_drive"}),
    ("Should I leave the car parked?", {"question:can_drive"}),
    ("This is the third time I am writing and nobody answers.", {"frustration"}),
]


def test_rules_alone_miss_new_phrasings():
    """Why the reading exists: phrase rules only know the phrasings they were written for."""
    from kumulus_prep.signals import SENTENCE_SPLIT
    from kumulus_prep.util import first_match, matches_any
    rules = load_rules(None)
    S = rules["signals"]

    def found(text):
        sents = SENTENCE_SPLIT.split(text)
        hit = lambda pats, neg=None: any(  # noqa: E731
            not (neg and matches_any(neg, x)) and first_match(pats, x) for x in sents)
        out = set()
        if hit(S["glass_broken"]):
            out.add("glass")
        if hit(S["injury"], S["injury_negations"]):
            out.add("injury")
        if hit(S["frustration"]):
            out.add("frustration")
        out |= {f"question:{i['id']}" for i in rules["intents"] if i["patterns"] and hit(i["patterns"])}
        return out

    wrong = [text for text, expected in PROBE if found(text) != expected]
    assert len(PROBE) == 11 and len(wrong) == 8, wrong


def test_every_text_has_a_valid_reading():
    rd = data()["summary"]["reading"]
    assert (rd["texts"], rd["valid"], rd["issues"], rd["texts_unread"]) == (445, 445, [], [])
    assert rd["agreement"] == {"texts_compared": 445, "findings": 482, "both": 432, "rules_only": 28, "ai_only": 22}
    assert rd["comparison"]["deadline"] == rd["comparison"]["amount"] == {"both": 5, "rules_only": 0, "ai_only": 0}
    assert rd["lane_changes"] == []          # on the case data the rules already catch what matters
    assert rd["question_types_only_ai_can_set"] == ["next_steps", "other", "status"]


def test_reading_validation_rejects_what_it_cannot_check():
    from kumulus_prep import read
    rules = load_rules(None)
    with tempfile.TemporaryDirectory() as tmp:
        units = read.text_units(_fresh_db(tmp))
    key = ("message", "MSG-10381")                    # "... Windscreen is smashed!!"
    ok = {"source": "message", "id": "MSG-10381", "params": {"glass": {"value": "broken", "quote": "Windscreen is smashed!!"}}}
    assert read.check_reading(ok, units[key], rules) == []
    bad = [
        {"glass": {"value": "broken", "quote": "The windscreen is smashed"}},   # not verbatim
        {"glass": {"value": "shattered", "quote": "Windscreen is smashed!!"}},  # value not allowed
        {"mood": {"value": "yes", "quote": "Windscreen is smashed!!"}},         # unknown parameter
        {"questions": [{"type": "weather", "quote": "Windscreen is smashed!!"}]},
    ]
    bad += [
        {"deadlines": [{"value": "Tuesday noon", "quote": "Windscreen is smashed!!"}]},          # not a date
        {"deadlines": [{"value": "2026-07-14T25:00", "quote": "Windscreen is smashed!!"}]},      # no such time
        {"amounts": [{"value": "3,860", "quote": "Windscreen is smashed!!"}]},                    # not a number
    ]
    for params in bad:
        assert read.check_reading({**ok, "params": params}, units[key], rules), params
    assert read.check_reading({**ok, "text_sha256": "0" * 64}, units[key], rules)  # text changed since reading
    assert read.check_reading(ok, None, rules) == ["no such text in the data"]


def test_reading_catches_what_the_rules_miss_and_unread_never_batches():
    """The probe from the chat: 'windshield' is in no phrase list. Rules alone keep the claim in the batch; with
    the reading it moves to safety; without a reading it may not stay in the batch."""
    item = lambda d: next(w for w in d["work_items"] if w["id"] == "KS-26-110372")  # noqa: E731
    with tempfile.TemporaryDirectory() as tmp:
        extra = Path(tmp) / "extra"
        extra.mkdir()
        with open(extra / "new - messages.csv", "w", newline="", encoding="utf-8") as fh:
            csv.writer(fh).writerows([
                ["message_id", "claim_id", "sent_at", "channel", "direction", "author", "sender_address", "body"],
                ["MSG-99996", "KS-26-110372", "2026-07-14 07:30", "app", "inbound", "Lukas Huber", "Kumulus app",
                 "My windshield got cracked by a hailstone."]])
        unread = run(INPUT, out_dir=None, append=[extra])
        (extra / "readings.json").write_text(json.dumps({"reader": {"kind": "test"}, "readings": [
            {"source": "message", "id": "MSG-99996",
             "params": {"glass": {"value": "broken", "quote": "My windshield got cracked"}}}]}), encoding="utf-8")
        read_ = run(INPUT, out_dir=None, append=[extra])
    assert item(unread)["lane"] == "review" and "Not read by the AI yet" in " ".join(item(unread)["reasons"])
    assert unread["summary"]["reading"]["texts_unread"] == ["message:MSG-99996"]
    w = item(read_)
    assert w["lane"] == "safety" and w["signals"]["must_not_drive"]
    assert w["signals"]["glass_evidence"] == "My windshield got cracked"
    assert "glass_broken" in w["signals"]["reading"]["added_by_ai"]
    (change,) = read_["summary"]["reading"]["lane_changes"]
    assert (change["work_item"], change["rules_only"], change["combined"]) == ("KS-26-110372", "batch", "safety")
    assert "R5" in " ".join(m["text"] for m in w["suggested_messages"] if m["to"] == "customer") or \
        "don't drive" in " ".join(m["text"] for m in w["suggested_messages"] if m["to"] == "customer")


def test_api_reader_writes_the_same_file_format():
    """B1: the API path, with the HTTP call replaced; no network, no key needed."""
    from kumulus_prep import read
    rules = load_rules(None)
    calls = []

    def fake_post(url, headers, body, timeout=180):
        calls.append(url)
        content = body["messages"][-1]["content"]
        texts = json.loads(content)["texts"]
        out = {"readings": [{"source": t["source"], "id": t["id"], "params": {}} for t in texts]}
        if len(calls) == 1:   # first answer quotes something that isn't in the text: retried once
            out["readings"][0]["params"] = {"glass": {"value": "broken", "quote": "not in the text"}}
        text = json.dumps(out)
        if "anthropic" in url:
            return {"content": [{"type": "text", "text": "```json\n" + text + "\n```"}]}
        return {"choices": [{"message": {"content": text}}]}

    from kumulus_prep import llm
    original = llm.http_post
    llm.http_post = fake_post
    try:
        with tempfile.TemporaryDirectory() as tmp:
            db = _fresh_db(tmp)
            for env in ({"LLM_PROVIDER": "anthropic", "ANTHROPIC_API_KEY": "test"},
                        {"LLM_PROVIDER": "openai_compatible", "OPENAI_BASE_URL": "http://litellm.test/v1",
                         "OPENAI_MODEL": "m"}):
                calls.clear()
                out = Path(tmp) / f"{env['LLM_PROVIDER']}.json"
                doc = read.read_with_api(db, out, rules, env, missing_only=False, batch_size=3, limit=5)
                out.write_text(json.dumps(doc), encoding="utf-8")
                valid, issues, readers = read.load_readings([out], read.text_units(db), rules)
                assert len(valid) == 5 and issues == [] and readers[0]["kind"] == "api"
                assert len(calls) == 3                    # 2 batches + 1 retry
                assert all(r["raw_text"] and len(r["text_sha256"]) == 64 for r in doc["readings"])
    finally:
        llm.http_post = original
    prompt = read.prompt(rules)
    assert all(f"`{p}`" in prompt for p in rules["reading"]["params"])
    assert all(f"`{i['id']}`" in prompt for i in rules["intents"])


def test_a_deadline_only_the_ai_reading_finds_is_not_missed():
    """Review point 3: a workshop writes its deadline in a wording no rule knows."""
    item = lambda d: next(w for w in d["work_items"] if w["id"] == "KS-26-110372")  # noqa: E731
    with tempfile.TemporaryDirectory() as tmp:
        extra = Path(tmp) / "extra"
        extra.mkdir()
        with open(extra / "new - messages.csv", "w", newline="", encoding="utf-8") as fh:
            csv.writer(fh).writerows([
                ["message_id", "claim_id", "sent_at", "channel", "direction", "author", "sender_address", "body"],
                ["MSG-99995", "KS-26-110372", "2026-07-14 07:30", "email", "inbound", "Autohaus Beispiel",
                 "service@autohaus.test", "We could take the car tomorrow. Please confirm the repair approval "
                 "before 3 pm today, otherwise the slot goes to someone else."]])
        unread = run(INPUT, out_dir=None, append=[extra])
        (extra / "readings.json").write_text(json.dumps({"reader": {"kind": "test"}, "readings": [
            {"source": "message", "id": "MSG-99995", "params": {
                "deadlines": [{"value": "2026-07-14T15:00", "quote": "before 3 pm today"}]}}]}), encoding="utf-8")
        read_ = run(INPUT, out_dir=None, append=[extra])
    assert item(unread)["lane"] == "review"          # a third party's text without a reading is unread, too
    w = item(read_)
    assert w["lane"] == "today"
    (d,) = [d for d in w["deadlines"] if d["kind"] == "text_deadline"]
    assert (d["due_at"], d["hard"], d["state"]) == ("2026-07-14T15:00", True, "today")
    assert "deadline" in w["signals"]["reading"]["added_by_ai"]
