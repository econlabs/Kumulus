"""The SQLite store (SPEC P16): every cell unchanged, integrity, xlsx = CSV = database, append never overwrites, late data."""

from __future__ import annotations

import csv
import tempfile
from pathlib import Path

from support import INPUT, _CACHE, _assert_same_output, _fresh_db  # noqa: E402  (support puts prep/ on the path)
from kumulus_prep.build import run  # noqa: E402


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
        assert one("SELECT COUNT(*) FROM tool_case_facts") == 249 * 8            # I29: eight sections per case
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


def test_snapshot_comes_from_the_file_name_of_new_data():
    """P19: a file named '2026-07-14 1100 ...' moves the clock to 11:00; --snapshot wins; no time, no change."""
    import shutil
    from kumulus_prep.build.snapshot import choose_snapshot, time_in_name
    assert time_in_name("2026-07-14 1100 new claims.xlsx") == "2026-07-14 11:00"
    assert time_in_name("new claims.xlsx") is None
    assert choose_snapshot(None, ["a/2026-07-14 0930 x.xlsx", "2026-07-14 1100 y.xlsx"], "2026-07-14 07:45")[0] == \
        "2026-07-14 11:00"
    assert choose_snapshot("2026-07-14 12:30", ["2026-07-14 1100 y.xlsx"], "2026-07-14 07:45")[0] == "2026-07-14 12:30"
    assert choose_snapshot(None, ["y.xlsx"], "2026-07-14 07:45") == ("2026-07-14 07:45", "config.yaml (case.snapshot)")
    with tempfile.TemporaryDirectory() as tmp:
        extra = Path(tmp) / "2026-07-14 1100 nothing new.xlsx"
        shutil.copy(INPUT, extra)               # the same rows again: nothing is added, only the clock moves
        d = run(INPUT, out_dir=None, append=[extra])
    assert d["meta"]["snapshot_at"] == "2026-07-14T11:00" and "file name" in d["meta"]["snapshot_from"]
