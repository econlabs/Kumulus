"""End-to-end and unit tests. Run: python -m pytest -q   (or: python tests/test_pipeline.py)

The data file defaults to <repo>/data/Kumulus - Claims Export 14 July 2026.xlsx; set KUMULUS_INPUT to override.
"""

from __future__ import annotations

import csv
import json
import os
import re
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent  # prep/
REPO = ROOT.parent  # repository root (holds data/)
sys.path.insert(0, str(ROOT))

from kumulus_prep.build import run  # noqa: E402
from kumulus_prep.checks import check_draft  # noqa: E402
from kumulus_prep.util import WorkCalendar, load_rules, parse_ts  # noqa: E402

INPUT = Path(os.environ.get("KUMULUS_INPUT", REPO / "data" / "Kumulus - Claims Export 14 July 2026.xlsx"))
_CACHE: dict = {}


def data(snapshot: str | None = None) -> dict:
    if snapshot not in _CACHE:
        _CACHE[snapshot] = run(INPUT, snapshot=snapshot, out_dir=None)
    return json.loads(json.dumps(_CACHE[snapshot], default=str))


def items_by_id() -> dict:
    return {it["id"]: it for it in data()["work_items"]}


# ---------------------------------------------------------------------------
# Queue clean-up
# ---------------------------------------------------------------------------


def test_queue_counts():
    q = data()["summary"]["queue"]
    assert q["claims"] == 270 and q["storm_claims"] == 210 and q["pre_storm_claims"] == 60
    assert q["duplicate_claims_merged"] == 21 and q["duplicate_groups"] == 21
    assert q["work_items"] == 249 and q["storm_damage_events"] == 189
    assert q["policies_linked_by_tool"] == 69 and q["policies_unresolved"] == 0
    assert q["orphan_messages"] == 11 and q["orphan_messages_linked"] == 11


def test_every_policy_used_exactly_once_per_damage_event():
    d = data()
    used = [it["policy"]["policy_id"] for it in d["work_items"]]
    assert len(used) == len(set(used)) == len(d["policies"])


def test_duplicate_master_is_the_oldest_claim():
    d = data()
    for it in d["work_items"]:
        opened = [d["claims"][c]["opened_at"] for c in it["claim_ids"]]
        assert d["claims"][it["master_claim_id"]]["opened_at"] == min(opened)


def test_voice_plate_errors_are_corrected():
    fixes = {c: row["policy_match"]["plate_discrepancy"] for c, row in data()["claims"].items()
             if row["policy_match"]["plate_discrepancy"]}
    assert fixes == {
        "KS-26-113103": {"reported": "M-JG 8991", "policy": "M-JK 8991"},
        "KS-26-113408": {"reported": "M-KI 3554", "policy": "M-IK 3554"},
        "KS-26-113563": {"reported": "M-EL 4215E", "policy": "M-IL 4215E"},
        "KS-26-114640": {"reported": "M-KS 9684", "policy": "M-KX 9684"},
        "KS-26-115402": {"reported": "M-S 3932", "policy": "M-X 3932"},
        "KS-26-115793": {"reported": "M-BB 3871", "policy": "M-BB 3817"},
    }


def test_orphan_replies_land_on_waiting_claims():
    d = data()
    for link in d["orphan_messages"]:
        assert link["claim_id"] and link["via_noreply"]
        assert d["claims"][link["claim_id"]]["status"] == "waiting_on_customer"


# ---------------------------------------------------------------------------
# Deadlines and lanes
# ---------------------------------------------------------------------------


def test_three_hard_deadlines_today():
    today = [(x["claim_id"], x["kind"], x["due_at"]) for x in data()["deadlines"] if x["hard"] and x["state"] == "today"]
    assert today == [
        ("KS-26-104234", "repair_approval", "2026-07-14T12:00"),
        ("KS-26-104111", "personenschaden_handover", "2026-07-14T17:12"),
        ("KS-26-104413", "rental_limit", "2026-07-14T23:59"),
    ]
    approval = next(x for x in data()["deadlines"] if x["kind"] == "repair_approval")
    assert approval["data"]["within_tolerance"] is True


def test_lawyer_letters_flag_the_claimant_mismatch():
    letters = [x for x in data()["deadlines"] if x["kind"] == "lawyer_response"]
    assert len(letters) == 4
    assert all(x["data"]["claimant_mismatch"] for x in letters)
    assert sorted(x["due_at"][:10] for x in letters) == ["2026-07-17", "2026-07-23", "2026-07-23", "2026-07-24"]


def test_today_lane_is_first_and_ordered_by_time():
    first = data()["work_items"][:3]
    assert [it["lane"] for it in first] == ["today"] * 3
    assert [it["id"] for it in first] == ["KS-26-104234", "KS-26-104111", "KS-26-104413"]


def test_not_covered_storm_cars_go_to_review():
    """Never in the batch; review, or safety first when the car must not be driven (review point 1)."""
    lanes = []
    for it in data()["work_items"]:
        if it["storm"] and it["coverage_check"]["covers_event"] is False:
            expected = "safety" if it["signals"]["must_not_drive"] else "review"
            assert it["lane"] == expected, it["id"]
            assert "cannot pay for the hail damage" in it["suggested_messages"][0]["text"]
            lanes.append(it["lane"])
    assert (lanes.count("review"), lanes.count("safety")) == (20, 8)


# ---------------------------------------------------------------------------
# Final review of 6 Dec (SPEC I13-I19)
# ---------------------------------------------------------------------------


def test_do_not_drive_comes_first():
    """Every storm car that must not be driven is in step 2 (safety), the simple ones first."""
    items = data()["work_items"]
    safety = [w for w in items if w["lane"] == "safety"]
    assert all(w["lane"] in ("safety", "today") for w in items if w["storm"] and w["signals"]["must_not_drive"])
    more = [any(r.startswith("Also open:") for r in w["reasons"]) for w in sorted(safety, key=lambda w: w["rank"])]
    assert (len(safety), sum(more)) == (41, 20)
    assert more == sorted(more)                       # the 21 with nothing else open come first
    for w in safety:
        text = next(m["text"] for m in w["suggested_messages"] if m["to"] == "customer")
        assert "don't drive" in text or "not drive" in text, w["id"]


def test_overdue_is_never_hidden_by_a_later_hard_deadline():
    items = data()["work_items"]
    assert sum(1 for w in items if (w["next_due"] or {}).get("state") == "overdue") == 21
    for w in items:
        if w["deadlines"]:
            assert w["next_due"]["due_at"] == min(d["due_at"] for d in w["deadlines"])
    today = [w for w in items if w["lane"] == "today"]
    assert [w["next_hard_due"]["due_at"][11:] for w in today] == ["12:00", "17:12", "23:59"]


def test_partial_glass_never_goes_out_in_the_batch():
    items = data()["work_items"]
    partial = [w for w in items if w["storm"] and w["signals"]["glass_partial"] and not w["signals"]["must_not_drive"]]
    assert len(partial) == 16 and all(w["lane"] != "batch" for w in partial)
    assert sum(1 for w in items if w["lane"] == "batch") == 61


def test_older_claims_that_stalled_are_followed_up():
    by_id = {w["id"]: w for w in data()["work_items"]}
    expect = {
        "KS-26-109391": "Invoice received", "KS-26-109472": "Invoice received", "KS-26-109406": "Invoice received",
        "KS-26-108097": "No news from Dekra",
        "KS-26-106402": "hasn't answered", "KS-26-106289": "hasn't answered", "KS-26-106643": "hasn't answered",
        "KS-26-106250": "hasn't answered",
    }
    for wid, text in expect.items():
        assert by_id[wid]["lane"] == "follow_up" and text in by_id[wid]["reasons"][0], (wid, by_id[wid]["reasons"])
    assert by_id["KS-26-108340"]["lane"] == "no_action"   # Dekra contact only 4 days ago


def test_config_decides_the_follow_up_threshold():
    from kumulus_prep.util import load_config
    cfg = load_config()
    cfg["decisions"]["remind_customer_after_days"] = 14
    items = {w["id"]: w for w in run(INPUT, out_dir=None, config=cfg)["work_items"]}
    reminded = [wid for wid in ("KS-26-106402", "KS-26-106289", "KS-26-106643", "KS-26-106250")
                if items[wid]["lane"] == "follow_up"]
    assert reminded == ["KS-26-106402", "KS-26-106289"]     # 21 and 17 days; 10 and 7 days wait


def test_reopened_thank_you_needs_no_action():
    reopened = [it for it in data()["work_items"] if "reopened" in it["statuses"].values()]
    assert len(reopened) == 4 and all(it["lane"] == "no_action" for it in reopened)


def test_snapshot_override_moves_the_clock():
    late = data("2026-07-14 12:30")
    approval = next(x for x in late["deadlines"] if x["kind"] == "repair_approval")
    assert approval["state"] == "overdue"


# ---------------------------------------------------------------------------
# AI drafts and suggested replies
# ---------------------------------------------------------------------------


def test_every_storm_draft_is_blocked():
    storm = [d for it in data()["work_items"] if it["storm"] for d in it["ai_drafts"]]
    assert len(storm) == 210 and all(d["verdict"] == "block" for d in storm)


def test_checks_agree_with_lena_history():
    lb = data()["summary"]["lena_baseline"]
    assert lb["handled_drafts"] == 91
    assert lb["recall_on_lena_changes"] == 1.0
    assert lb["checker_vs_lena"]["flagged_but_sent_unchanged"] <= 1   # an amount Lena confirmed herself


def test_suggested_replies_never_carry_blocking_flags():
    for it in data()["work_items"]:
        for m in it["suggested_messages"]:
            if m["to"] == "customer" and m.get("origin") != "resend_of_lena_message":
                assert not [f for f in m["check"]["flags"] if f["severity"] == "block"], (it["id"], m["check"])


def test_batch_replies_are_safe_to_send():
    batch = [it for it in data()["work_items"] if it["lane"] == "batch"]
    assert batch
    for it in batch:
        (m,) = [m for m in it["suggested_messages"] if m["to"] == "customer"]
        assert m["approval_mode"] == "batch" and it["auto_send_eligible"]
        assert "€" not in m["text"] and "[[LENA" not in m["text"]
        assert not re.search(r"\bcovered\b|taken care of|won't have to pay", m["text"], re.I)
        assert "Dekra" in m["text"] and it["coverage_check"]["covers_event"] is True
        assert not it["signals"]["must_not_drive"]


def test_glass_items_tell_customer_not_to_drive():
    for it in data()["work_items"]:
        if it["storm"] and it["signals"]["must_not_drive"]:
            text = it["suggested_messages"][0]["text"]
            assert "don't drive the car" in text and "Klarsicht" in text


# ---------------------------------------------------------------------------
# Unit tests for the rule checks
# ---------------------------------------------------------------------------


def _ctx(**overrides):
    sig = {"docs": {"photos": 0}, "intents": [], "must_not_drive": False, "injury": False,
           "open_asks": [], "last_outbound": None}
    sig.update(overrides.pop("signals", {}))
    ctx = {"signals": sig, "is_duplicate": False, "master": "KS", "policy_id": "KV", "coverage": "Teilkasko",
           "covers_event": True, "event_type": "Hail", "deductible": 150, "deductible_kind": "Teilkasko",
           "mobility_cover": "no", "hard_deadlines_today": [], "now": parse_ts("2026-07-14 07:45")}
    ctx.update(overrides)
    return ctx


def _ids(text, **ctx):
    return {f["id"] for f in check_draft(text, _ctx(**ctx), load_rules())}


def test_check_cover_on_liability_only_policy():
    assert "COVER_WRONG" in _ids("Good news: hail damage is covered by your car insurance.",
                                 coverage="Haftpflicht", covers_event=False)


def test_check_deductible_ignored():
    assert "DEDUCTIBLE_IGNORED" in _ids("Hail damage is covered, so you won't have to pay for the repair yourself.")


def test_check_glass_rule():
    ids = _ids("Thank you, an assessor will contact you.", signals={"must_not_drive": True})
    assert {"NO_DRIVE_WARNING", "KLARSICHT_MISSING"} <= ids


def test_check_injury_rule():
    assert "INJURY_IGNORED" in _ids("Minor damage like this is covered by your policy.", signals={"injury": True})


def test_check_clean_acknowledgement_passes():
    assert _ids("Thank you for reporting this. Dekra will contact you to arrange an appointment.") == set()


def test_working_days_skip_weekends():
    cal = WorkCalendar.from_rules(load_rules())
    assert cal.add_working_days(parse_ts("2026-07-10 18:00"), 1) == parse_ts("2026-07-13 18:00")  # Fri -> Mon
    assert cal.add_working_days(parse_ts("2026-07-12 19:40"), 1) == parse_ts("2026-07-14 00:00")  # Sun -> end of Mon


def _assert_same_output(a: dict, b: dict) -> None:
    """Equal except meta; on a difference, name the parts instead of letting pytest diff megabytes."""
    dump = lambda v: json.dumps(v, sort_keys=True, default=str)  # noqa: E731
    differ = [k for k in sorted(set(a) | set(b)) if k != "meta" and dump(a.get(k)) != dump(b.get(k))]
    assert not differ, f"outputs differ in: {differ}"


def test_csv_input_matches_xlsx():
    import openpyxl
    wb = openpyxl.load_workbook(INPUT, read_only=True, data_only=True)
    with tempfile.TemporaryDirectory() as tmp:
        for tab in ("claims", "policies", "messages", "attachments", "ai_drafts", "voice_calls", "voice_transcripts"):
            with open(Path(tmp) / f"export - {tab}.csv", "w", newline="", encoding="utf-8") as fh:
                writer = csv.writer(fh)
                for row in wb[tab].iter_rows(values_only=True):
                    writer.writerow(["" if v is None else v for v in row])
        from_csv = run(tmp, out_dir=None)
    _assert_same_output(from_csv, _CACHE.get(None) or run(INPUT, out_dir=None))



# ---------------------------------------------------------------------------
# SQLite store (SPEC P16)
# ---------------------------------------------------------------------------


def _fresh_db(tmp: str) -> Path:
    from kumulus_prep import store
    db = Path(tmp) / "kumulus.db"
    store.import_export(INPUT, db)
    return db


def test_store_keeps_every_cell_unchanged():
    import sqlite3
    import openpyxl
    from kumulus_prep.store import sql_value
    wb = openpyxl.load_workbook(INPUT, read_only=True, data_only=True)
    with tempfile.TemporaryDirectory() as tmp:
        con = sqlite3.connect(_fresh_db(tmp))
        for tab in ("claims", "policies", "messages", "attachments", "ai_drafts", "voice_calls", "voice_transcripts"):
            rows = wb[tab].iter_rows(values_only=True)
            header = next(rows)
            stored = {r[0]: r for r in con.execute(f'SELECT "_row", * FROM "raw_{tab}"')}
            cols = [d[1] for d in con.execute(f'PRAGMA table_info("raw_{tab}")')]
            n = 0
            for row_no, values in enumerate(rows, start=2):
                record = {h: sql_value(v) for h, v in zip(header, values) if h}
                if all(v is None for v in record.values()):
                    continue
                n += 1
                db_row = dict(zip(cols, stored[row_no][1:]))
                assert all(db_row[h] == v for h, v in record.items()), (tab, row_no)
            assert n == len(stored), tab
        con.close()


def test_store_integrity_and_views():
    import sqlite3
    with tempfile.TemporaryDirectory() as tmp:
        db = _fresh_db(tmp)
        run(db, out_dir=None)
        con = sqlite3.connect(db)
        one = lambda sql: con.execute(sql).fetchone()[0]  # noqa: E731
        assert one("SELECT COUNT(*) FROM import_issues") == 0
        assert con.execute("PRAGMA foreign_key_check").fetchall() == []
        assert one("SELECT COUNT(*) FROM v_open_links") == 11
        assert one("SELECT COUNT(*) FROM v_unlinked_messages") == 0
        assert one("SELECT COUNT(*) FROM v_policies_with_several_events") == 0
        assert one("SELECT COUNT(*) FROM tool_rule_checks") == 249 * 11
        assert one("SELECT COUNT(*) FROM tool_work_item_claims WHERE role = 'merged'") == 21
        con.close()


def test_pipeline_from_database_matches_xlsx():
    with tempfile.TemporaryDirectory() as tmp:
        from_db = run(_fresh_db(tmp), out_dir=None)
    _assert_same_output(from_db, _CACHE.get(None) or run(INPUT, out_dir=None))


def test_store_append_never_overwrites():
    import sqlite3
    from kumulus_prep import store
    with tempfile.TemporaryDirectory() as tmp:
        db = _fresh_db(tmp)
        same = store.append_export(INPUT, db)            # the same export again: nothing new
        assert all(c["inserted"] == 0 and c["conflicts"] == 0 for c in same["rows"].values())
        extra = Path(tmp) / "extra"
        extra.mkdir()
        with open(extra / "new - messages.csv", "w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh)
            for row in _EXTRA_MESSAGES:
                w.writerow(row)
        res = store.append_export(extra, db)
        assert res["rows"]["messages"] == {"inserted": 2, "identical": 0, "conflicts": 1}
        con = sqlite3.connect(db)
        body = con.execute("SELECT body FROM raw_messages WHERE message_id = 'MSG-10712'").fetchone()[0]
        assert body.startswith("I scraped along a concrete pillar")   # original kept
        assert con.execute("SELECT COUNT(*) FROM import_issues WHERE kind = 'conflict'").fetchone()[0] == 1
        # the new row says where it came from: import 3 (full, same again, extra), row 3 of the extra file
        assert con.execute("SELECT _import, _row FROM raw_messages WHERE message_id = 'MSG-99999'").fetchone() == (3, 3)
        con.close()


_EXTRA_MESSAGES = [
    ["message_id", "claim_id", "sent_at", "channel", "direction", "author", "sender_address", "subject", "body"],
    ["MSG-10712", "KS-26-104234", "2026-07-02 14:05", "email", "inbound", "", "", "", "changed text"],
    ["MSG-99999", "KS-26-110372", "2026-07-14 07:30", "app", "inbound", "Lukas Huber", "Kumulus app", "",
     "Is there any news on my car?"],
    ["MSG-99998", "KS-26-999999", "2026-07-14 07:31", "app", "inbound", "Nobody", "Kumulus app", "", "Hello?"],
]


def test_pipeline_with_appended_rows():
    with tempfile.TemporaryDirectory() as tmp:
        extra = Path(tmp) / "extra"
        extra.mkdir()
        with open(extra / "new - messages.csv", "w", newline="", encoding="utf-8") as fh:
            csv.writer(fh).writerows(_EXTRA_MESSAGES)
        data = run(INPUT, out_dir=None, append=[extra])
    base = _CACHE.get(None) or run(INPUT, out_dir=None)
    imports = data["meta"]["imports"]
    assert [i["mode"] for i in imports] == ["full", "append"]
    assert imports[1]["rows"]["messages"] == {"inserted": 2, "identical": 0, "conflicts": 1}
    kinds = sorted(i["kind"] for i in imports[1]["issues"])
    assert kinds == ["conflict", "dangling_reference"]      # MSG-10712 changed; KS-26-999999 doesn't exist
    item = lambda d: next(w for w in d["work_items"] if w["id"] == "KS-26-110372")  # noqa: E731
    assert len(item(data)["timeline"]) == len(item(base)["timeline"]) + 1
    # the message for a claim that isn't in the data is not lost: it goes to the orphan linking
    lost = next(o for o in data["orphan_messages"] if o["message_id"] == "MSG-99998")
    assert lost["claim_id"] is None and "KS-26-999999" in lost["notes"][0]



def test_late_data_is_reported_and_used_with_a_later_snapshot():
    """Rows from the onsite session are later than 07:45. They are never silently dropped: as of 07:45
    they are reported as not yet visible; with the clock moved on, the same rules use them."""
    import sqlite3
    with tempfile.TemporaryDirectory() as tmp:
        extra = Path(tmp) / "extra"
        extra.mkdir()
        with open(extra / "late - messages.csv", "w", newline="", encoding="utf-8") as fh:
            csv.writer(fh).writerows([
                ["message_id", "claim_id", "sent_at", "channel", "direction", "author", "sender_address", "body"],
                ["MSG-99997", "KS-26-110372", "2026-07-14 10:15", "app", "inbound", "Lukas Huber", "Kumulus app",
                 "Can I still drive the car? The windscreen has a crack now."]])
        with open(extra / "late - hotline notes.csv", "w", newline="", encoding="utf-8") as fh:
            csv.writer(fh).writerows([["note_id", "claim_id", "text"], ["N-1", "KS-26-110372", "Called at 10:20"]])
        item = lambda d: next(w for w in d["work_items"] if w["id"] == "KS-26-110372")  # noqa: E731

        early = run(INPUT, out_dir=None, append=[extra])
        assert early["meta"]["after_snapshot"] == [
            {"tab": "messages", "column": "sent_at", "rows": 1, "latest": "2026-07-14 10:15"}]
        assert item(early)["lane"] == "batch"
        notes = [i for i in early["meta"]["imports"][1]["issues"] if i["kind"] == "unknown_tab"]
        assert len(notes) == 1 and "raw_hotline_notes" in notes[0]["detail"]

        out = Path(tmp) / "out"
        late = run(INPUT, out_dir=out, append=[extra], snapshot="2026-07-14 11:00")
        assert late["meta"]["after_snapshot"] == []
        assert item(late)["lane"] == "safety" and item(late)["signals"]["glass_broken"]
        con = sqlite3.connect(out / "kumulus.db")
        assert con.execute("SELECT text FROM raw_hotline_notes").fetchall() == [("Called at 10:20",)]
        con.close()



# ---------------------------------------------------------------------------
# AI reading of the inbound texts (SPEC P17)
# ---------------------------------------------------------------------------



# Sentences that are not in the export, with what a careful reader finds (the probe of 6 Dec, SPEC P17).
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

    original = read.api.http_post
    read.api.http_post = fake_post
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
        read.api.http_post = original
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

if __name__ == "__main__":
    failures = 0
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            try:
                fn()
                print(f"ok   {name}")
            except AssertionError as exc:
                failures += 1
                print(f"FAIL {name}: {exc}")
    sys.exit(1 if failures else 0)


# ---------------------------------------------------------------------------
# Handbook ledger (SPEC P15)
# ---------------------------------------------------------------------------


def test_handbook_ledger_has_every_rule_for_every_item():
    from kumulus_prep.handbook import LEDGER, STATUSES
    d = data()
    order = [r for r, _, _ in LEDGER]
    for it in d["work_items"]:
        assert [e["rule"] for e in it["rule_checks"]] == order, it["id"]
        for e in it["rule_checks"]:
            assert e["status"] in STATUSES and e["why"]
            if e["status"] == "violation":
                assert e["drafts_breaking"], (it["id"], e["rule"])
    for rule, v in d["summary"]["handbook_checks"].items():
        assert sum(v[s] for s in STATUSES) == 249, rule


def test_handbook_ledger_counts():
    d = data()
    status = lambda it, r: next(e for e in it["rule_checks"] if e["rule"] == r)["status"]
    items = d["work_items"]
    assert sum(1 for it in items if status(it, "COVER") in ("action", "violation")) == 29   # not covered
    assert sum(1 for it in items if status(it, "R2") != "not_applicable") == 1             # one possible injury
    assert sum(1 for it in items if status(it, "R3") == "action") == 1                     # one repair approval
    assert sum(1 for it in items if status(it, "R4") != "not_applicable") == 21            # duplicates
    assert sum(1 for it in items if status(it, "R5") in ("action", "violation")) == 46     # must not be driven
    assert all(status(it, "R6") == "action" for it in items if it["storm"])               # hail: amount unclear
    assert sum(1 for it in items if status(it, "R6") == "not_applicable") == 2             # thefts
    assert sum(1 for it in items if status(it, "R7") == "action") == 208                   # replies owed


def test_handbook_r6_uses_known_amounts():
    d = data()
    r6 = {it["id"]: next(e for e in it["rule_checks"] if e["rule"] == "R6") for it in d["work_items"]}
    lawyer = [it["id"] for it in d["work_items"] if any(x["kind"] == "lawyer_response" for x in it["deadlines"])]
    assert len(lawyer) == 4 and all(r6[i]["status"] == "action" and "above €2,000" in r6[i]["why"] for i in lawyer)
    assert r6["KS-26-104234"]["status"] == "ok" and "Assessor's report" in r6["KS-26-104234"]["why"]
