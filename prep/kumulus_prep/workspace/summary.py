"""``meta.workspace``: what the run read back from workspace.db, for the JSON, the report and the console."""

from __future__ import annotations

from .reader import Workspace


def workspace_summary(ws: Workspace | None, items: list[dict], counted: dict) -> dict | None:
    """Which file, made on which data, what counted, and everything that didn't (with the reason).

    Args:
        ws: the workspace after it was applied, or None (no --workspace).
        items: the run's work items (for the deadlines met, the holds and the closed cases).
        counted: counts from the steps before grouping (messages added, links rejected, claims split).
    """
    if not ws:
        return None
    return {
        "file": ws.file, "data_version": ws.data_version, "actions": ws.actions, **counted,
        "deadlines_met": sum(len(it["deadlines_met"]) for it in items),
        "on_hold": sum(1 for it in items if it.get("on_hold")),
        "closed": sum(1 for it in items if it.get("closed")),
        "later": ws.later, "not_found": ws.not_found, "not_applied": ws.not_applied,
    }
