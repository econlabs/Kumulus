"""Ledger entries for the cover section of the handbook: what each cover pays, the deductible, items
inside the car (household insurance, not car insurance) and mobility cover (rental car up to 14 days)."""

from __future__ import annotations

from ..util import fmt_eur
from .ledger import Ledger, short_time


def cover(L: Ledger, cov: dict, pid: str | None) -> None:
    """COVER: does the policy's cover pay for this event?"""
    if not pid:
        L.add("COVER", True, "action", "No policy is linked, so the cover can't be checked.", source="claims.policy_id")
    elif cov["required_cover"] == "Haftpflicht":
        L.add("COVER", True, "ok", f"{cov['event_type']}: our customer's Haftpflicht pays the other party's damage; "
              f"policy {pid} is {cov['coverage']}.", source=f"policies.{pid}.coverage")
    elif cov["covers_event"]:
        L.add("COVER", True, "ok", f"{cov['event_type']} needs {cov['required_cover']}; policy {pid} is "
              f"{cov['coverage']}: covered.", source=f"policies.{pid}.coverage")
    else:
        L.add("COVER", True, "action", f"{cov['event_type']} needs {cov['required_cover']}; policy {pid} is only "
              f"{cov['coverage']}: the damage to the own car is not covered. Lena tells the customer.",
              source=f"policies.{pid}.coverage")


def deductible(L: Ledger, cov: dict, pid: str | None) -> None:
    """DEDUCTIBLE: which deductible applies; no text may promise that the customer pays nothing."""
    if not cov["covers_event"] or cov["deductible"] is None or cov["required_cover"] == "Haftpflicht":
        why = ("Not covered, so no deductible applies." if not cov["covers_event"]
               else "Liability claim: no deductible on the customer's own car." if cov["required_cover"] == "Haftpflicht"
               else "No deductible on the policy.")
        L.add("DEDUCTIBLE", False, "not_applicable", why, source=f"policies.{pid}" if pid else None)
        return
    # Hail is a Teilkasko event, so even a Vollkasko policy uses its Teilkasko deductible.
    note = (" Hail falls under Teilkasko, so the Teilkasko deductible applies even on Vollkasko."
            if cov["event_type"] == "Hail" and cov["coverage"] == "Vollkasko" else "")
    why = (f"{cov['deductible_kind']} deductible {fmt_eur(cov['deductible'])} applies; "
           f"no text may promise that the customer pays nothing.{note}" if cov["deductible"] else
           f"The policy has no {cov['deductible_kind']} deductible (€0), so the customer pays none; "
           f"amounts still wait for the policy check and, above €2,000, for Dekra (R1).{note}")
    L.add("DEDUCTIBLE", True, "ok", why,
          source=f"policies.{pid}.deductible_{cov['deductible_kind'].lower()}_eur")


def items_inside(L: Ledger, sig: dict) -> None:
    """ITEMS: belongings in the car are a matter for household insurance (Hausratversicherung)."""
    if sig["items_inside"]:
        L.add("ITEMS", True, "action", "The customer mentions items inside the car: car insurance doesn't cover them; "
              "point to household insurance (Hausratversicherung).", evidence=sig["items_inside"], source="customer text")
    else:
        L.add("ITEMS", False, "not_applicable", "No items inside the car mentioned.")


def mobility(L: Ledger, item: dict, cov: dict, pid: str | None, dl: dict, T: dict) -> None:
    """MOB: a rental car is paid only while the car can't be driven, for up to 14 days; longer needs approval."""
    mob_q = next((q for q in item["open_questions"] if q["id"] == "mobility"), None)
    if "rental_limit" in dl:
        d = dl["rental_limit"]
        data = d.get("data") or {}
        L.add("MOB", True, "action", f"Rental since {data.get('start')}; day {T['rental_max_days']} is "
              f"{data.get('last_covered_day')}, the car is ready around {data.get('ready')}: request written team-lead "
              f"approval before day {T['rental_max_days']} ends ({short_time(d['due_at'])}).", source="claims.notes")
    elif mob_q:
        pays = ("it pays only while the car can't be driven, for up to 14 days" if cov["mobility_cover"] == "yes"
                else "no rental car is paid")
        L.add("MOB", True, "action", f"The customer asks about a rental car. Policy mobility cover: "
              f"{cov['mobility_cover']}; {pays}.", evidence=mob_q["evidence"], source="customer text")
    else:
        L.add("MOB", False, "not_applicable", f"No rental car and no question about one. Policy mobility cover: "
              f"{cov['mobility_cover']}.", source=f"policies.{pid}.mobility_cover" if pid else None)
