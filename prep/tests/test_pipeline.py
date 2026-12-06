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
    for it in data()["work_items"]:
        if it["storm"] and it["coverage_check"]["covers_event"] is False:
            assert it["lane"] == "review"
            assert "cannot pay for the hail damage" in it["suggested_messages"][0]["text"]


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
    strip = lambda d: json.dumps({k: v for k, v in d.items() if k != "meta"}, sort_keys=True, default=str)  # noqa: E731
    assert strip(from_csv) == strip(_CACHE.get(None) or run(INPUT, out_dir=None))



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
    strip = lambda d: json.dumps({k: v for k, v in d.items() if k != "meta"}, sort_keys=True, default=str)  # noqa: E731
    assert strip(from_db) == strip(_CACHE.get(None) or run(INPUT, out_dir=None))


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
