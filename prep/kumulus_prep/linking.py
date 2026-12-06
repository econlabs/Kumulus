"""Entity resolution: claim -> policy, orphan message -> claim, and duplicate claims for the same damage event."""

from __future__ import annotations

import re
from collections import defaultdict
from dataclasses import dataclass, field

from .loader import Dataset
from .util import fold, norm_email, norm_name, norm_phone, norm_plate, osa_distance, plates_in

CLAIM_ID_RX = re.compile(r"KS-\d{2}-\d{6}")
POLICY_NO_RX = re.compile(r"KV-\d{7}")


@dataclass
class PolicyMatch:
    claim_id: str
    policy_id: str | None
    method: str                 # export | matched | unresolved
    confidence: str             # high | medium | low
    score: int = 0
    evidence: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    runner_up: tuple[str, int] | None = None
    plate_discrepancy: dict | None = None

    def to_json(self) -> dict:
        return {
            "policy_id": self.policy_id, "method": self.method, "confidence": self.confidence,
            "score": self.score, "evidence": self.evidence, "notes": self.notes,
            "runner_up": list(self.runner_up) if self.runner_up else None,
            "plate_discrepancy": self.plate_discrepancy,
        }


@dataclass
class ClaimGroup:
    group_id: str
    master: str
    members: list[str]
    policy_id: str | None
    reason: str | None = None

    @property
    def duplicates(self) -> list[str]:
        return [c for c in self.members if c != self.master]


# ---------------------------------------------------------------------------
# Identifiers
# ---------------------------------------------------------------------------


def claim_identifiers(ds: Dataset, claim_id: str) -> dict[str, set]:
    """Everything that can identify the customer or car behind a claim."""
    c = ds.claims[claim_id]
    ids = {"plate": set(), "phone": set(), "email": set(), "name": set(), "policy_no": set()}

    def add(kind, value):
        if value:
            ids[kind].add(value)

    add("plate", norm_plate(c.get("reported_plate")))
    add("phone", norm_phone(c.get("reported_phone")))
    add("email", norm_email(c.get("reported_email")))
    add("name", norm_name(c.get("reported_name")))

    for m in ds.msgs_for(claim_id):
        if m["direction"] != "inbound":
            continue
        sender = m.get("sender_address") or ""
        add("email", norm_email(sender))
        if sender.startswith("+"):
            add("phone", norm_phone(sender))
        text = " ".join(filter(None, [m.get("subject"), m.get("body")]))
        for p in plates_in(text):
            add("plate", p)
        for pno in POLICY_NO_RX.findall(text):
            add("policy_no", pno)

    call = ds.call_by_claim.get(claim_id)
    if call:
        add("phone", norm_phone(call.get("caller_phone")))
        add("name", norm_name(call.get("captured_name")))
        add("plate", norm_plate(call.get("captured_plate")))
        add("policy_no", call.get("captured_policy_id"))
    return ids


class PolicyIndex:
    def __init__(self, ds: Dataset):
        self.by = {k: defaultdict(set) for k in ("plate", "phone", "email", "name")}
        self.plates = {}
        for pid, p in ds.policies.items():
            plate = norm_plate(p.get("plate"))
            self.plates[pid] = plate
            self.by["plate"][plate].add(pid)
            self.by["phone"][norm_phone(p.get("holder_phone"))].add(pid)
            self.by["email"][norm_email(p.get("holder_email"))].add(pid)
            self.by["name"][norm_name(p.get("holder_name"))].add(pid)
        self.policy_ids = set(ds.policies)


def score_candidates(ids: dict[str, set], index: PolicyIndex, rules: dict) -> dict[str, dict]:
    w = rules["matching"]["weights"]
    max_dist = rules["matching"]["plate_fuzzy_max_distance"]
    cands: dict[str, dict] = defaultdict(lambda: {"score": 0, "evidence": [], "fuzzy": None})

    for pno in ids["policy_no"]:
        if pno in index.policy_ids:
            cands[pno]["score"] += w["stated_policy_no"]
            cands[pno]["evidence"].append(f"policy number {pno} stated by the customer")
    exact_plate_hits = set()
    for kind, label in (("plate", "plate"), ("phone", "phone"), ("email", "e-mail"), ("name", "name")):
        for value in ids[kind]:
            for pid in index.by[kind].get(value, ()):
                cands[pid]["score"] += w[kind]
                cands[pid]["evidence"].append(f"{label} matches the policy")
                if kind == "plate":
                    exact_plate_hits.add(pid)
    # fuzzy plate (voice transcription errors): only for policies without an exact plate hit
    for value in ids["plate"]:
        for pid, plate in index.plates.items():
            if pid in exact_plate_hits or not plate:
                continue
            if len(plate) > 3 and plate[0] == value[0] and osa_distance(plate, value) <= max_dist:
                if cands[pid]["fuzzy"] is None:
                    cands[pid]["score"] += w["plate_fuzzy"]
                    cands[pid]["fuzzy"] = (value, plate)
                    cands[pid]["evidence"].append("plate differs by one character")
    return dict(cands)


def _confidence(score: int, rules: dict) -> str:
    c = rules["matching"]["confidence"]
    return "high" if score >= c["high"] else "medium" if score >= c["medium"] else "low"


def resolve_policies(ds: Dataset, rules: dict) -> dict[str, PolicyMatch]:
    index = PolicyIndex(ds)
    margin = rules["matching"]["ambiguity_margin"]
    out = {}
    for cid, c in ds.claims.items():
        ids = claim_identifiers(ds, cid)
        cands = score_candidates(ids, index, rules)
        ranked = sorted(cands.items(), key=lambda kv: -kv[1]["score"])
        best = ranked[0] if ranked else None
        runner = (ranked[1][0], ranked[1][1]["score"]) if len(ranked) > 1 else None

        if c.get("policy_id") and c["policy_id"] in ds.policies:
            pid = c["policy_id"]
            info = cands.get(pid, {"score": 0, "evidence": [], "fuzzy": None})
            match = PolicyMatch(cid, pid, "export", "high", info["score"], info["evidence"])
            if info["score"] == 0:
                match.notes.append("Linked in the export, but no plate, phone, e-mail or name confirms it.")
            if best and best[0] != pid and best[1]["score"] > info["score"]:
                match.notes.append(f"Identifiers fit {best[0]} better than the linked policy.")
        elif best and best[1]["score"] >= rules["matching"]["confidence"]["medium"] and \
                (runner is None or runner[1] <= best[1]["score"] - margin):
            pid, info = best
            match = PolicyMatch(cid, pid, "matched", _confidence(info["score"], rules), info["score"],
                                info["evidence"], runner_up=runner)
        else:
            match = PolicyMatch(cid, None, "unresolved", "low", best[1]["score"] if best else 0,
                                best[1]["evidence"] if best else [], runner_up=runner)
            match.notes.append("No unique policy found; check manually.")

        if match.policy_id and cands.get(match.policy_id, {}).get("fuzzy"):
            captured, plate = cands[match.policy_id]["fuzzy"]
            pol_plate = ds.policies[match.policy_id]["plate"]
            reported = c.get("reported_plate") or captured
            match.plate_discrepancy = {"reported": reported, "policy": pol_plate}
            src = "voice agent" if c["channel"] == "voice" else "intake"
            match.notes.append(f"Plate on the claim ({reported}) differs from the policy ({pol_plate}) by one "
                               f"character or a swapped pair, likely a {src} transcription error. "
                               f"Correct it on the claim.")
        if match.policy_id and c.get("reported_name"):
            holder = ds.policies[match.policy_id]["holder_name"]
            if fold(holder) != fold(c["reported_name"]):
                match.notes.append(f"Reported name '{c['reported_name']}' differs from the holder '{holder}'.")
        out[cid] = match
    return out


# ---------------------------------------------------------------------------
# Orphan messages (no claim_id in the export, or one that names no claim in the data)
# ---------------------------------------------------------------------------


def link_orphan_messages(ds: Dataset, matches: dict[str, PolicyMatch]) -> list[dict]:
    claims_by_policy = defaultdict(list)
    for cid, m in matches.items():
        if m.policy_id:
            claims_by_policy[m.policy_id].append(cid)
    pol_by_email = defaultdict(set)
    pol_by_phone = defaultdict(set)
    for pid, p in ds.policies.items():
        pol_by_email[norm_email(p.get("holder_email"))].add(pid)
        pol_by_phone[norm_phone(p.get("holder_phone"))].add(pid)

    links = []
    for msg in sorted(ds.messages.values(), key=lambda m: m["sent_at"]):
        if msg.get("claim_ref"):
            continue
        text = " ".join(filter(None, [msg.get("subject"), msg.get("body")]))
        sender = msg.get("sender_address") or ""
        claim_id, method, notes = None, None, []
        if msg.get("claim_id"):
            notes.append(f"The export names claim {msg['claim_id']}, which isn't in the data.")

        named = [c for c in CLAIM_ID_RX.findall(text) if c in ds.claims]
        if named:
            claim_id, method = named[0], "claim number in the subject"
        else:
            pids = pol_by_email.get(norm_email(sender), set()) | pol_by_phone.get(norm_phone(sender), set())
            candidates = [c for pid in pids for c in claims_by_policy.get(pid, [])]
            candidates = [c for c in candidates if ds.claims[c]["opened_at"] <= msg["sent_at"]]
            if len(candidates) == 1:
                claim_id, method = candidates[0], "sender address matches the policyholder"
            elif len(candidates) > 1:
                claim_id = max(candidates, key=lambda c: ds.claims[c]["opened_at"])
                method = "sender address matches the policyholder (latest of several claims)"
                notes.append(f"Several claims for this sender: {', '.join(candidates)}.")

        if claim_id:
            pid = matches[claim_id].policy_id
            holder_email = norm_email(ds.policies[pid]["holder_email"]) if pid else None
            if holder_email and norm_email(sender) and holder_email != norm_email(sender):
                notes.append("Sender address is not the policyholder's address.")
            msg["claim_ref"] = claim_id
            msg["link_method"] = method
        links.append({
            "message_id": msg["message_id"], "claim_id": claim_id, "method": method,
            "sent_at": msg["sent_at"], "sender": sender, "recipient": msg.get("recipient_address"),
            "via_noreply": (msg.get("recipient_address") or "").startswith("noreply@"),
            "notes": notes,
        })
    ds.reindex_messages()
    return links


# ---------------------------------------------------------------------------
# Duplicates (R4)
# ---------------------------------------------------------------------------


def group_claims(ds: Dataset, matches: dict[str, PolicyMatch]) -> list[ClaimGroup]:
    """One group per real damage event: same policy and same event date. Master = oldest claim (R4)."""
    buckets = defaultdict(list)
    for cid, c in ds.claims.items():
        pid = matches[cid].policy_id
        key = (pid, c.get("event_date")) if pid else ("unresolved", cid)
        buckets[key].append(cid)

    groups = []
    for key, members in buckets.items():
        members.sort(key=lambda cid: (ds.claims[cid]["opened_at"], cid))
        master = members[0]
        reason = None
        if len(members) > 1:
            channels = [ds.claims[m]["channel"] for m in members]
            reason = (f"Same policy and event date, reported {len(members)} times via "
                      f"{', '.join(channels)}. Merge into the oldest claim {master} (R4).")
        groups.append(ClaimGroup(group_id=master, master=master, members=members,
                                 policy_id=matches[master].policy_id, reason=reason))
    groups.sort(key=lambda g: ds.claims[g.master]["opened_at"])
    return groups
