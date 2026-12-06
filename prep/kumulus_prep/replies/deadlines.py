"""The messages of step 1: what a hard deadline today needs, internal handovers first, then the customer.

    repair approval (R3)       the approval to the workshop (estimate within 10 % of the assessor's
                               figure, both net) and a note to the customer with the deductible
    injury handover (R2)       the handover to the Personenschaden team within 24 hours, and a reply to the
                               customer that says who takes over (nothing about fault)
    rental day 14 (mobility)   the request for the team lead's written approval, and a reply to the
                               customer that promises nothing before it
"""

from __future__ import annotations

import re

from ..util import fmt_eur
from .compose import compose, greeting, message
from .texts import SIGN_OFF


def injury_messages(item: dict, deadline: dict) -> list[dict]:
    """Personenschaden handover (internal) and the customer reply, for a possible injury (R2)."""
    pol, claim = item["policy_row"], item["master_claim"]
    customer = message(
        "customer", item["reply_channel"], item["customer"]["contact"],
        compose(greeting(pol, claim), [
            "Thank you for your report. As someone may have been injured, our bodily injury team "
            "(Personenschaden) will take over this part of your claim and will contact you.",
            "Please send me the police reference number as soon as you have it."]),
        [], ["R2 (hand over within 24 hours, no talk about fault)"])
    # If the own damage isn't covered, the team should know before anyone talks to the customer.
    own = ""
    cov = item["coverage_check"]
    if cov.get("covers_event") is False:
        own = (f" Note: the customer's own damage is not covered, because a {cov['coverage']} policy does not pay "
               f"for accidents the driver causes. Tell the customer once the handover is done.")
    handover = message(
        "personenschaden_team", "internal", "Personenschaden team", (
            f"Handover {item['master_claim_id']} ({pol['holder_name']}, {pol['vehicle']} {pol['plate']}, "
            f"{pol['coverage']}). {deadline['detail']} Handover due by {deadline['due_at'].replace('T', ' ')} "
            f"(24 hours after the report, R2).{own}"),
        [], ["R2"], subject=f"Personenschaden handover {item['master_claim_id']}", internal=True)
    return [handover, customer]


def approval_messages(item: dict, deadline: dict) -> list[dict]:
    """Repair approval to the workshop and a note to the customer (R3); a slot for Lena if above 10 %."""
    d = deadline["data"]
    pol, claim = item["policy_row"], item["master_claim"]
    cov = item["coverage_check"]
    deductible = cov.get("deductible")
    if not d.get("within_tolerance"):
        return [message("workshop", "email", d.get("workshop_address"),
                        "[[LENA: the estimate is more than 10% above the assessor's figure, so it may not be "
                        "approved (R3). Negotiate or decline.]]", ["Estimate above the 10% limit"], ["R3"])]
    workshop_name = re.sub(r"\s+GmbH$", "", d.get("workshop") or "workshop")
    workshop_text = (
        f"Dear {workshop_name} team,\n\nThank you for your cost estimate for the {pol['vehicle']} {pol['plate']} "
        f"(claim {item['master_claim_id']}) of {fmt_eur(d['estimate_eur'])} net. It is within the assessor's "
        f"figure of {fmt_eur(d['assessor_eur'])}, so I approve the repair (Reparaturfreigabe)."
        + (f" Please go ahead with the slot on {d['slot']}." if d.get("slot") else "")
        + (f"\n\nThe customer's deductible of {fmt_eur(deductible)} will be deducted from our payment to you."
           if deductible else "")
        + f"\n\n{SIGN_OFF}")
    customer_text = compose(greeting(pol, claim), [
        f"I have approved the repair at {d['workshop']}."
        + (f" They have a repair slot on {d['slot']} and will contact you about the details." if d.get("slot") else ""),
        f"Your deductible of {fmt_eur(deductible)} will be deducted from the payment to the workshop."
        if deductible else ""])
    return [
        message("workshop", "email", d.get("workshop_address"), workshop_text, [], ["R3"],
                subject=f"Repair approval {item['master_claim_id']} / {pol['plate']}"),
        message("customer", item["reply_channel"], item["customer"]["contact"], customer_text, [],
                ["R3", "deductible as in Lena's earlier approvals"]),
    ]


def rental_messages(item: dict, deadline: dict) -> list[dict]:
    """Request to the team lead to extend the rental beyond 14 days, and a reply to the customer."""
    d = deadline["data"]
    pol, claim = item["policy_row"], item["master_claim"]
    extra = " until the car is ready" if d.get("ready") else ""
    team_lead = message(
        "team_lead", "internal", "Team lead", (
            f"Request: written approval to extend the rental car for {item['master_claim_id']} "
            f"({pol['holder_name']}, {pol['vehicle']} {pol['plate']}). {deadline['detail']} "
            f"Please approve the rental{extra}."),
        [], ["Mobility cover: longer than 14 days needs written team-lead approval before day 14 ends"],
        subject=f"Rental extension {item['master_claim_id']}", internal=True)
    customer = message(
        "customer", item["reply_channel"], item["customer"]["contact"],
        compose(greeting(pol, claim), [
            "Thank you for letting me know about the delay.",
            "Your mobility cover pays for the rental car for up to 14 days, and that period ends today. I have "
            "asked my team lead to approve a longer rental until your car is ready and will let you know as soon "
            "as I have an answer."]),
        [], ["Mobility cover (14 days)", "no promise before team-lead approval"])
    return [team_lead, customer]
