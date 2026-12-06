"""CSV files next to the JSON, so anyone can check a deadline or a join in a spreadsheet (SPEC P11, P12).

    output/deadlines.csv   one row per deadline: work item, claim, kind, rule, due time, hard, source type,
                           source, quote, why
    output/joins.csv       one row per join: kind, from, to, method, score, confidence, points, runner-up,
                           status
"""

from __future__ import annotations

import csv
from pathlib import Path

DEADLINE_COLUMNS = ["work_item_id", "claim_id", "kind", "rule", "due_at", "hard", "state", "source_type",
                    "source", "quote", "why"]


def write_deadlines_csv(data: dict, out: Path) -> int:
    """Write output/deadlines.csv from the work items' deadlines; returns the number of rows."""
    rows = [{"work_item_id": it["id"], "claim_id": d["claim_id"], "kind": d["kind"], "rule": d["rule"],
             "due_at": d["due_at"], "hard": "yes" if d["hard"] else "no", "state": d["state"],
             "source_type": d["source"]["type"], "source": d["source"]["from"], "quote": d["source"]["quote"] or "",
             "why": d["why"]}
            for it in data["work_items"] for d in it["deadlines"]]
    with open(out / "deadlines.csv", "w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=DEADLINE_COLUMNS)
        writer.writeheader()
        writer.writerows(rows)
    return len(rows)


JOIN_COLUMNS = ["kind", "from", "to", "method", "score", "confidence", "points", "runner_up", "status"]


def write_joins_csv(data: dict, out: Path) -> int:
    """Write output/joins.csv: policy links, message links, merges and call links; returns the number of rows."""
    j = data["joins"]
    rows = []
    for r in j["policy_links"]:
        ru = r["runner_up"]
        rows.append({"kind": r["kind"], "from": r["from"], "to": r["to"] or "", "method": r["method"],
                     "score": r["score"], "confidence": r["confidence"], "points": r["points_text"],
                     "runner_up": f"{ru['policy_id']} ({ru['score']})" if ru else "", "status": r["status"]})
    for r in j["message_links"]:
        agree = {True: "both methods agree", False: "methods disagree", None: "one method"}[r["methods_agree"]]
        rows.append({"kind": r["kind"], "from": r["from"], "to": r["to"] or "", "method": f"{r['method']} ({agree})",
                     "score": "", "confidence": "", "points": "", "runner_up": "", "status": r["status"]})
    for r in j["merges"] + j["call_links"]:
        detail = "; ".join(f"{k} {v}" for k, v in r.get("checks", {}).items())
        rows.append({"kind": r["kind"], "from": r["from"], "to": r["to"] or "",
                     "method": r["method"] + (f" ({detail})" if detail else ""), "score": "", "confidence": "",
                     "points": "", "runner_up": "", "status": r["status"]})
    with open(out / "joins.csv", "w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=JOIN_COLUMNS)
        writer.writeheader()
        writer.writerows(rows)
    return len(rows)
