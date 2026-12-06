"""Lena's work read back into the pipeline (SPEC P18): what she did in the app counts in the next run.

One workspace.db, built from the same schema the app uses, holds one example of every kind of row. The run at
10:00 on Tuesday must count what was done by then, report what wasn't, and never change the export rows.
"""

from __future__ import annotations

import json
import sqlite3
import tempfile
from datetime import datetime, timedelta
from pathlib import Path

from support import INPUT, data  # noqa: E402  (support puts prep/ on the path)
from kumulus_prep.build import run  # noqa: E402
from kumulus_prep.workspace import SCHEMA_FILE  # noqa: E402


class WorkspaceFile:
    """A workspace.db written the way the app writes it: one action per row, every row tied to its action."""

    def __init__(self, path: Path, items: dict):
        self.items, self.next_id = items, 0
        self.con = sqlite3.connect(path)
        self.con.executescript(SCHEMA_FILE.read_text(encoding="utf-8"))
        self.con.execute("INSERT INTO app_session VALUES ('schema', '1'), ('data_version', 'test')")

    def action(self, kind: str, item: str, at: str, claim: str | None = None, undone: int = 0,
               payload: dict | None = None) -> int:
        """Log one action on a case (its claim ids from the data, as the app stores them)."""
        self.next_id += 1
        claims = self.items[item]["claim_ids"] if item in self.items else [item]
        self.con.execute(
            "INSERT INTO app_actions (id, at_sim, at_real, type, work_item_id, claim_id, claim_ids, undone, "
            "data_version, payload_json) VALUES (?,?,?,?,?,?,?,?,?,?)",
            (self.next_id, at, "2026-12-07T10:00:00+01:00", kind, item, claim or item, json.dumps(claims), undone,
             "test", json.dumps(payload or {})))
        return self.next_id

    def message(self, item: str, at: str, to: str = "customer", answers: str | None = None, undone: int = 0) -> None:
        """A reply (or a message to someone else) Lena sent on the case."""
        aid = self.action("send_reply", item, at, undone=undone)
        self.con.execute("INSERT INTO app_messages (id, action_id, work_item_id, claim_id, channel, to_party, body, "
                         "provenance, answers_deadline, check_json, sent_at_sim, undone) "
                         "VALUES (?,?,?,?,'app',?,'Hello','template',?,'{}',?,?)",
                         (f"APP-MSG-{aid:04d}", aid, item, item, to, answers, at, undone))

    def handover(self, item: str, at: str, team: str, answers: str | None) -> None:
        """A handover to another team, naming the deadline it answers."""
        aid = self.action("send_internal", item, at)
        self.con.execute("INSERT INTO app_internal (id, action_id, work_item_id, to_team, body, answers_deadline, "
                         "sent_at_sim) VALUES (?,?,?,?,'...',?,?)", (f"APP-INT-{aid:04d}", aid, item, team, answers, at))

    def state(self, item: str, at: str, state: str, until: str | None = None, reason: str | None = None) -> None:
        """Close a case or put it on hold."""
        aid = self.action("hold" if state == "on_hold" else "close", item, at)
        self.con.execute("INSERT INTO app_item_state VALUES (?,?,?,?,?,?)", (item, state, until, reason, aid, at))

    def link(self, item: str, claim: str, at: str, decision: str) -> None:
        """Confirm or reject the policy link of a claim."""
        aid = self.action("confirm_link" if decision == "confirmed" else "reject_link", item, at, claim=claim)
        self.con.execute("INSERT INTO app_link_decisions VALUES (?, NULL, ?, ?)", (claim, decision, aid))

    def close(self) -> None:
        """Write the file."""
        self.con.commit()
        self.con.close()


def _pick(items: dict) -> dict:
    """The cases the test acts on, chosen from the run without a workspace; no case is used twice."""
    taken: set[str] = set()

    def first(cond) -> str:
        """The first case not used yet that meets ``cond``."""
        found = next(i for i, it in items.items() if i not in taken and cond(it))
        taken.add(found)
        return found

    def kinds(it: dict) -> set[str]:
        """The kinds of the case's open deadlines."""
        return {d["kind"] for d in it["deadlines"]}

    single_batch = lambda it: it["lane"] == "batch" and len(it["claim_ids"]) == 1  # noqa: E731
    return {
        "replied": first(single_batch), "undone": first(single_batch), "held": first(single_batch),
        "closed": first(single_batch),
        "reopened": first(lambda it: single_batch(it) and it["signals"]["last_inbound_at"]),
        "gated": first(lambda it: it.get("sub_lane") == "confirm_link"),
        "rejected": first(lambda it: single_batch(it) and
                          it["policy_matches"][it["master_claim_id"]]["method"] == "matched"),
        "merged": first(lambda it: len(it["claim_ids"]) == 2),
        "injury": first(lambda it: "personenschaden_handover" in kinds(it)),
        "lawyer": first(lambda it: "lawyer_response" in kinds(it)),
        # A hold never hides a deadline: this one is overdue since before the storm.
        "held_due": first(lambda it: it["lane"] == "review" and it["next_due"]["due_at"] < "2026-07-14T12:00"),
        "review": first(lambda it: it["lane"] == "review" and it.get("sub_lane") != "confirm_link" and
                        "reply_sla" in kinds(it)),
    }


def _run_with_workspace(snapshot: str, later_snapshot: str) -> tuple[dict, dict, dict, dict]:
    """Build the workspace from the plain run, run the pipeline at two snapshots; return both and the picks."""
    before = {it["id"]: it for it in data()["work_items"]}
    p = _pick(before)
    with tempfile.TemporaryDirectory() as tmp:
        ws = WorkspaceFile(Path(tmp) / "workspace.db", before)
        ws.message(p["replied"], "2026-07-14T09:30")
        ws.message(p["undone"], "2026-07-14T09:31", undone=1)
        ws.state(p["held"], "2026-07-14T09:32", "on_hold", "2026-07-15T08:00", "Customer abroad until Wednesday")
        ws.state(p["held_due"], "2026-07-14T09:33", "on_hold", "2026-07-15T08:00", "Waiting for photos")
        ws.state(p["closed"], "2026-07-14T09:34", "closed", reason="Customer withdrew the claim")
        # Closed a minute before the customer's last message: the message opens the case again.
        wrote = datetime.fromisoformat(before[p["reopened"]]["signals"]["last_inbound_at"])
        ws.state(p["reopened"], (wrote - timedelta(minutes=1)).isoformat(timespec="minutes"), "closed",
                 reason="closed before the customer wrote")
        ws.handover(p["injury"], "2026-07-14T09:00", "personenschaden", "personenschaden_handover")
        ws.handover(p["review"], "2026-07-14T09:05", "team_lead", "reply_sla")
        ws.message(p["lawyer"], "2026-07-14T09:10", to="lawyer", answers="lawyer_response")
        ws.link(p["gated"], before[p["gated"]]["unconfirmed_links"][0], "2026-07-14T09:40", "confirmed")
        ws.link(p["rejected"], before[p["rejected"]]["master_claim_id"], "2026-07-14T09:41", "rejected")
        merged = before[p["merged"]]
        ws.action("split", p["merged"], "2026-07-14T09:42", claim=merged["duplicate_claim_ids"][0],
                  payload={"reason": "different car"})
        ws.message("KS-26-999999", "2026-07-14T09:45")          # a claim that isn't in the data
        ws.message(p["review"], "2026-07-14T11:30")             # after the 10:00 snapshot
        ws.close()
        d = run(INPUT, out_dir=None, workspace=Path(tmp) / "workspace.db", snapshot=snapshot)
        later = run(INPUT, out_dir=None, workspace=Path(tmp) / "workspace.db", snapshot=later_snapshot)
    return before, d, later, p


def test_lenas_work_counts_in_the_next_run():
    """Every kind of row has its effect; whatever can't count is reported with the reason."""
    before, d, later, p = _run_with_workspace("2026-07-14 10:00", "2026-07-15 09:00")
    after = {it["id"]: it for it in d["work_items"]}

    # A reply to the customer meets R7 and the case leaves the batch; an undone reply never counts.
    assert after[p["replied"]]["lane"] == "no_action"
    assert not any(x["kind"] == "reply_sla" for x in after[p["replied"]]["deadlines"])
    assert after[p["undone"]]["lane"] == "batch"

    # On hold: out of the batch until the date, with the step it goes back to; back in the batch after it.
    held = after[p["held"]]
    assert held["lane"] == "follow_up" and held["on_hold"]["lane_after"] == "batch"
    assert {it["id"]: it for it in later["work_items"]}[p["held"]]["lane"] == "batch"
    # A hold never hides a deadline that is due within the window or overdue (I18, D-14).
    assert after[p["held_due"]]["lane"] == "review" and not after[p["held_due"]]["on_hold"]

    # Closed: nothing more to do, unless a message came in after the close (I18).
    assert after[p["closed"]]["lane"] == "no_action" and after[p["closed"]]["closed"]
    assert after[p["reopened"]]["lane"] == "batch" and not after[p["reopened"]]["closed"]

    # Handovers and messages to others meet the deadline they name, if rules.json allows it.
    assert [x["kind"] for x in after[p["injury"]]["deadlines_met"]] == ["personenschaden_handover"]
    assert [x["kind"] for x in after[p["lawyer"]]["deadlines_met"]] == ["lawyer_response"]
    assert any(x["kind"] == "reply_sla" for x in after[p["review"]]["deadlines"])   # a handover can't meet R7

    # Links: a confirmed one lifts the gate; a rejected one leaves the claim without a policy.
    assert after[p["gated"]]["lane"] == "batch" and not after[p["gated"]]["unconfirmed_links"]
    assert after[p["rejected"]]["lane"] == "review"
    assert "No policy could be matched." in after[p["rejected"]]["reasons"]

    # The claim split from a merged case is a case of its own.
    dup = before[p["merged"]]["duplicate_claim_ids"][0]
    assert after[dup]["split_note"].startswith(f"Split by Lena from {p['merged']}")
    assert dup not in after[p["merged"]]["claim_ids"]
    assert len(d["work_items"]) == len(before) + 1

    # What didn't count is reported, never dropped silently.
    w = d["meta"]["workspace"]
    assert (w["replies_counted"], w["deadlines_met"], w["on_hold"], w["closed"]) == (1, 2, 1, 1)
    assert (w["links_rejected"], w["claims_split"]) == (1, 1)
    assert len(w["later"]) == 1 and len(w["not_found"]) == 1 and len(w["not_applied"]) == 1
    assert d["meta"]["data_version"] != data()["meta"]["data_version"]


def test_the_export_rows_stay_unchanged():
    """The raw tables of a run with a workspace are identical to those of a run without one (I3)."""
    with tempfile.TemporaryDirectory() as tmp:
        ws = WorkspaceFile(Path(tmp) / "workspace.db", {it["id"]: it for it in data()["work_items"]})
        ws.message(data()["work_items"][0]["id"], "2026-07-14T07:00")
        ws.close()
        plain, with_ws = Path(tmp) / "plain", Path(tmp) / "with_ws"
        run(INPUT, out_dir=plain)
        run(INPUT, out_dir=with_ws, workspace=Path(tmp) / "workspace.db", snapshot="2026-07-14 10:00")
        tables = [r[0] for r in sqlite3.connect(plain / "kumulus.db").execute(
            "SELECT name FROM sqlite_master WHERE type = 'table' AND name LIKE 'raw_%'")]
        for t in tables:
            rows = [sqlite3.connect(p / "kumulus.db").execute(f"SELECT * FROM {t} ORDER BY 1, 2").fetchall()
                    for p in (plain, with_ws)]
            assert rows[0] == rows[1], t
