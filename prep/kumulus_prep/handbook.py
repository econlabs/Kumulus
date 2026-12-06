"""Handbook ledger (SPEC P15).

Runs after everything about a damage event has been collected (joins, signals, deadlines, coverage,
checked drafts and suggestions). Evaluates every rule of the Claims Handbook for every work item and
records one entry per rule:

    {rule, title, applies, status, why, evidence, source, drafts_breaking}

status is the most urgent of:
    violation       a pending AI draft breaks the rule (block flag); it must not be sent as it is
    action          the rule asks Lena (or the tool) to do something for this item
    ok              the rule applies and is satisfied
    not_applicable  the rule does not apply to this item (the reason says why)
"""

from __future__ import annotations

import re

from .util import fmt_eur

STATUSES = ("violation", "action", "ok", "not_applicable")

# rule id -> title, and the draft flags that break it (block flags make the entry a violation)
LEDGER: list[tuple[str, str, tuple[str, ...]]] = [
    ("COVER", "What each cover pays", ("COVER_WRONG",)),
    ("DEDUCTIBLE", "Deductible (Selbstbeteiligung)", ("DEDUCTIBLE_IGNORED", "NO_COST_WITHOUT_POLICY")),
    ("ITEMS", "Items inside the car are not covered (Hausrat)", ("ITEMS_COVERED",)),
    ("MOB", "Mobility cover: rental car up to 14 days", ("RENTAL_UNLIMITED", "MOBILITY_STATEMENT")),
    ("R1", "R1 No cover or amount before the policy is checked", ("COVER_STATEMENT", "COVER_WITHOUT_POLICY", "AMOUNT")),
    ("R2", "R2 Possible injury: Personenschaden within 24 h", ("INJURY_IGNORED", "FAULT_TALK")),
    ("R3", "R3 Reparaturfreigabe within 10 % of the assessor", ()),
    ("R4", "R4 One damage event, one claim, one reply", ("DUPLICATE",)),
    ("R5", "R5 Broken glass or water: must not be driven", ("NO_DRIVE_WARNING", "KLARSICHT_MISSING")),
    ("R6", "R6 Dekra if the damage may exceed €2,000 or is unclear", ()),
    ("R7", "R7 Reply within one working day", ()),
]

AMOUNT_RX = re.compile(r"€\s?([\d,]+(?:\.\d{2})?)")
DEKRA_RX = re.compile(r"Dekra will contact you|I have asked Dekra|asked Dekra to assess", re.I)
PAID_RX = re.compile(r"Everything has been paid|has been paid and I have closed|closed your claim", re.I)


def _dt(value: str | None) -> str:
    """'2026-07-14T12:00' -> '14.07. 12:00'"""
    if not value:
        return "?"
    return f"{value[8:10]}.{value[5:7]}. {value[11:16]}".strip()


def _draft_breaks(item: dict, flag_ids: tuple[str, ...]) -> tuple[list[str], list[str], list[str]]:
    """Pending AI drafts with block flags of this rule, and the warn flags seen."""
    blocked, evidence, warns = [], [], []
    for d in item["ai_drafts"]:
        for f in d["flags"]:
            if f["id"] not in flag_ids:
                continue
            if f["severity"] == "block":
                if d["draft_id"] not in blocked:
                    blocked.append(d["draft_id"])
                    evidence.append(f"{d['draft_id']}: {f['evidence'] or f['message']}")
            elif f["id"] not in warns:
                warns.append(f["id"])
    return blocked, evidence, warns


def _known_amounts(item: dict) -> list[tuple[float, str]]:
    """Amounts the data states for this damage event, with their source."""
    found = []
    for d in item["deadlines"]:
        data = d.get("data") or {}
        for key in ("estimate_eur", "assessor_eur", "amount_eur"):
            if data.get(key):
                found.append((float(data[key]), f"{d['kind']}.{key}"))
        if d["kind"] == "payout_promise":
            m = AMOUNT_RX.search(d["detail"])
            if m:
                found.append((float(m.group(1).replace(",", "")), "payout promise (Lena's message)"))
    for a in item["signals"].get("amounts_read", []):       # AI reading (P17); a known value counts once
        if not any(abs(a["eur"] - f[0]) < 0.5 for f in found):
            found.append((float(a["eur"]), f"AI reading of {a['text']}: \"{a['quote']}\""))
    return found


def evaluate(item: dict, rules: dict) -> list[dict]:
    T = rules["thresholds"]
    sig, cov, pol = item["signals"], item["coverage_check"], item.get("policy") or {}
    pid = pol.get("policy_id")
    dl = {d["kind"]: d for d in item["deadlines"]}
    entries = []

    def add(rule, applies, status, why, evidence=None, source=None):
        title, flag_ids = next((t, f) for r, t, f in LEDGER if r == rule)
        blocked, ev, warns = _draft_breaks(item, flag_ids)
        if blocked:
            status = "violation"
            why += f" Pending AI draft{'s' if len(blocked) > 1 else ''} {', '.join(blocked)} break{'' if len(blocked) > 1 else 's'} this rule and must not be sent as {'they are' if len(blocked) > 1 else 'it is'}."
            evidence = "; ".join(ev[:2]) if evidence is None else evidence
        elif warns:
            why += f" AI draft warning: {', '.join(warns)}."
        entries.append({"rule": rule, "title": title, "applies": applies or bool(blocked), "status": status,
                        "why": why, "evidence": evidence, "source": source, "drafts_breaking": blocked})

    # --- covers ------------------------------------------------------------------------------
    if not pid:
        add("COVER", True, "action", "No policy is linked, so the cover can't be checked.", source="claims.policy_id")
    elif cov["required_cover"] == "Haftpflicht":
        add("COVER", True, "ok", f"{cov['event_type']}: our customer's Haftpflicht pays the other party's damage; "
            f"policy {pid} is {cov['coverage']}.", source=f"policies.{pid}.coverage")
    elif cov["covers_event"]:
        add("COVER", True, "ok", f"{cov['event_type']} needs {cov['required_cover']}; policy {pid} is "
            f"{cov['coverage']}: covered.", source=f"policies.{pid}.coverage")
    else:
        add("COVER", True, "action", f"{cov['event_type']} needs {cov['required_cover']}; policy {pid} is only "
            f"{cov['coverage']}: the damage to the own car is not covered. Lena tells the customer.",
            source=f"policies.{pid}.coverage")

    # --- deductible ----------------------------------------------------------------------------
    if not cov["covers_event"] or cov["deductible"] is None or cov["required_cover"] == "Haftpflicht":
        why = ("Not covered, so no deductible applies." if not cov["covers_event"]
               else "Liability claim: no deductible on the customer's own car." if cov["required_cover"] == "Haftpflicht"
               else "No deductible on the policy.")
        add("DEDUCTIBLE", False, "not_applicable", why, source=f"policies.{pid}" if pid else None)
    else:
        note = (" Hail falls under Teilkasko, so the Teilkasko deductible applies even on Vollkasko."
                if cov["event_type"] == "Hail" and cov["coverage"] == "Vollkasko" else "")
        why = (f"{cov['deductible_kind']} deductible {fmt_eur(cov['deductible'])} applies; "
               f"no text may promise that the customer pays nothing.{note}" if cov["deductible"] else
               f"The policy has no {cov['deductible_kind']} deductible (€0), so the customer pays none; "
               f"amounts still wait for the policy check and, above €2,000, for Dekra (R1).{note}")
        add("DEDUCTIBLE", True, "ok", why,
            source=f"policies.{pid}.deductible_{cov['deductible_kind'].lower()}_eur")

    # --- items inside the car --------------------------------------------------------------------
    if sig["items_inside"]:
        add("ITEMS", True, "action", "The customer mentions items inside the car: car insurance doesn't cover them; "
            "point to household insurance (Hausratversicherung).", evidence=sig["items_inside"], source="customer text")
    else:
        add("ITEMS", False, "not_applicable", "No items inside the car mentioned.")

    # --- mobility -------------------------------------------------------------------------------
    mob_q = next((q for q in item["open_questions"] if q["id"] == "mobility"), None)
    if "rental_limit" in dl:
        d = dl["rental_limit"]
        data = d.get("data") or {}
        add("MOB", True, "action", f"Rental since {data.get('start')}; day {T['rental_max_days']} is "
            f"{data.get('last_covered_day')}, the car is ready around {data.get('ready')}: request written team-lead "
            f"approval before day {T['rental_max_days']} ends ({_dt(d['due_at'])}).", source="claims.notes")
    elif mob_q:
        pays = ("it pays only while the car can't be driven, for up to 14 days" if cov["mobility_cover"] == "yes"
                else "no rental car is paid")
        add("MOB", True, "action", f"The customer asks about a rental car. Policy mobility cover: "
            f"{cov['mobility_cover']}; {pays}.", evidence=mob_q["evidence"], source="customer text")
    else:
        add("MOB", False, "not_applicable", f"No rental car and no question about one. Policy mobility cover: "
            f"{cov['mobility_cover']}.", source=f"policies.{pid}.mobility_cover" if pid else None)

    # --- R1 -------------------------------------------------------------------------------------
    weak = [cid for cid, m in item["policy_matches"].items() if m["method"] == "matched" and m["confidence"] != "high"]
    amounts = _known_amounts(item)
    big = [a for a in amounts if a[0] > T["assessor_threshold_eur"]]
    if not pid:
        add("R1", True, "action", "No policy linked: no statement about cover or amounts is possible.")
    elif weak:
        add("R1", True, "action", f"The policy was found by the phone number only ({', '.join(weak)}): Lena "
            "confirms the link before any reply (D-11).", source="policy match")
    elif big and not sig["docs"]["assessor_report"]:
        add("R1", True, "action", f"Amount {fmt_eur(big[0][0])} is above {fmt_eur(T['assessor_threshold_eur'])}: "
            "wait for the assessor's report before naming amounts.", source=big[0][1])
    else:
        how = "from the export" if all(m["method"] == "export" for m in item["policy_matches"].values()) \
            else "linked by the tool with high confidence"
        add("R1", True, "ok", f"Policy {pid} checked ({how}); the suggested reply makes no cover or amount "
            "statement.", source=f"policies.{pid}")

    # --- R2 -------------------------------------------------------------------------------------
    if sig["injury"]:
        d = dl.get("personenschaden_handover")
        add("R2", True, "action", f"A person may be hurt: hand the claim to the Personenschaden team by "
            f"{_dt(d['due_at']) if d else '24 h after the report'}; don't discuss fault with the customer.",
            evidence=sig["injury_evidence"], source="customer text")
    else:
        add("R2", False, "not_applicable", "No sign of an injured person in the customer's texts or calls.")

    # --- R3 -------------------------------------------------------------------------------------
    if "repair_approval" in dl:
        d = dl["repair_approval"]
        data = d.get("data") or {}
        within = data.get("within_tolerance")
        pct = (data["estimate_eur"] / data["assessor_eur"] - 1) * 100 if data.get("assessor_eur") else None
        add("R3", True, "action",
            (f"Estimate {fmt_eur(data.get('estimate_eur'))} vs assessor {fmt_eur(data.get('assessor_eur'))} "
             f"({pct:+.1f} %): " if pct is not None else "") +
            (f"within {T['approval_tolerance_pct']} %, so send the Reparaturfreigabe to {data.get('workshop')} by "
             f"{_dt(d['due_at'])}." if within else f"more than {T['approval_tolerance_pct']} % above the assessor: "
             "don't approve."), source="workshop message")
    else:
        add("R3", False, "not_applicable", "No workshop asks for a repair approval.")

    # --- R4 -------------------------------------------------------------------------------------
    if item["duplicate_claim_ids"]:
        add("R4", True, "action", f"Merge {', '.join(item['duplicate_claim_ids'])} into the older claim "
            f"{item['master_claim_id']} and reply once.", evidence=item.get("duplicate_reason"),
            source="same policy and event date")
    else:
        add("R4", False, "not_applicable", "Only one claim for this damage event.")

    # --- R5 -------------------------------------------------------------------------------------
    if sig["must_not_drive"]:
        what = "Water inside" if sig["water_inside"] and not sig["glass_broken"] else "Glass broken"
        add("R5", True, "action", f"{what}: tell the customer not to drive and offer Klarsicht Autoglas, which "
            "repairs at the customer's address.", evidence=sig["glass_evidence"] or sig["water_evidence"],
            source="customer text or intake")
    elif sig["glass_repaired"]:
        add("R5", True, "ok", "The glass has been repaired (invoice received), so R5 no longer applies.",
            source="attachments (Rechnung)")
    elif sig["glass_partial"]:
        add("R5", False, "not_applicable", "Only mirror or light glass is broken; R5 is not applied to that "
            "(rules.json: mirror_glass_counts_as_broken_glass = false).", evidence=sig["glass_partial_evidence"])
    else:
        add("R5", False, "not_applicable", "No broken glass and no water inside reported.")

    # --- R6 -------------------------------------------------------------------------------------
    limit = fmt_eur(T["assessor_threshold_eur"])
    statuses = set(item["statuses"].values())
    outbound = [e for e in item["timeline"] if e["kind"] == "message" and e["direction"] == "outbound"]
    dekra_msg = next((e for e in outbound if DEKRA_RX.search(e["body"] or "")), None)
    paid_msg = next((e for e in outbound if PAID_RX.search(e["body"] or "")), None)
    if cov["event_type"] == "Theft":
        add("R6", False, "not_applicable", "The car was stolen: there is nothing to assess.")
    elif sig["docs"]["assessor_report"]:
        add("R6", True, "ok", f"Assessor's report received ({_dt(sig['docs']['assessor_report'])}).",
            source="attachments (Gutachten)")
    elif "waiting_on_assessor" in statuses:
        add("R6", True, "ok", "Dekra is already commissioned (status waiting_on_assessor).", source="claims.status")
    elif dekra_msg:
        add("R6", True, "ok", f"Dekra is already commissioned (Lena's message of {_dt(dekra_msg['at'])}).",
            evidence=DEKRA_RX.search(dekra_msg["body"]).group(0), source=f"messages.{dekra_msg['id']}")
    elif paid_msg:
        add("R6", True, "ok", f"Paid and closed (Lena's message of {_dt(paid_msg['at'])}).",
            evidence=PAID_RX.search(paid_msg["body"]).group(0), source=f"messages.{paid_msg['id']}")
    elif cov["event_type"] == "Glass":
        add("R6", True, "ok", "Glass damage goes to the glass partner Klarsicht Autoglas (R5), which bills Kumulus "
            "directly; no assessment needed.", source="event type Glass")
    elif amounts:
        amount, src = max(amounts)
        if amount > T["assessor_threshold_eur"]:
            add("R6", True, "action", f"Known amount {fmt_eur(amount)} is above {limit}: have the damage assessed "
                "(Dekra) before anything is confirmed or paid.", source=src)
        else:
            add("R6", True, "ok", f"Known amount {fmt_eur(amount)} is below {limit}: no assessment needed.",
                source=src)
    elif sig["docs"]["invoice"]:
        add("R6", True, "ok", "Repair invoice received: the cost is known.", source="attachments (Rechnung)")
    else:
        add("R6", True, "action", f"No amount is known, so the cost is unclear: send the car to Dekra for "
            f"assessment.{' Hail damage can only be judged by an assessor.' if item['storm'] else ''}",
            source="no amount in the data")

    # --- R7 -------------------------------------------------------------------------------------
    if "reply_sla" in dl:
        d = dl["reply_sla"]
        late = d["state"] == "overdue"
        add("R7", True, "action", f"{d['detail']} Reply due {_dt(d['due_at'])}{' (overdue)' if late else ''}.",
            source="claims.opened_at" if "opened" in d["detail"] else "messages (first unanswered)")
    else:
        if sig["thanks_only"]:
            why = "The customer only said thank you: no reply owed."
        elif sig["no_reply_needed"]:
            why = "The customer's last message is information without a question: no reply owed."
        elif sig["unanswered_since"] is None:
            why = "Kumulus sent the last message; the claim waits on the customer or a third party."
        else:
            why = "No reply owed."
        add("R7", False, "not_applicable", why)

    order = [r for r, _, _ in LEDGER]
    assert [e["rule"] for e in entries] == order, "every handbook rule must be evaluated once"
    return entries


def summarize(items: list[dict]) -> dict:
    """Counts per rule and status over all work items."""
    out = {}
    for rule, title, _ in LEDGER:
        counts = {s: 0 for s in STATUSES}
        applies = 0
        for it in items:
            e = next(x for x in it["rule_checks"] if x["rule"] == rule)
            counts[e["status"]] += 1
            applies += e["applies"]
        out[rule] = {"title": title, "applies": applies, **counts}
    return out
