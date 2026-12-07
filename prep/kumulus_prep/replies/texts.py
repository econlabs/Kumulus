"""Fixed wording of the suggested replies, so the same sentence is the same everywhere.

The R5 paragraph exists twice: for covered claims ("please book the repair with Klarsicht") and for
claims that aren't covered (safety still applies, Klarsicht is only an offer). ``INTENT_ANSWERS`` says for
each question type whether a handbook-grounded paragraph answers it ("auto") or Lena must ("lena"), and
the hint shown in her [[LENA]] slot.
"""

SIGN_OFF = "Kind regards\nLena Huber\nMotor Claims, Kumulus Versicherung"
FOUR_SIDES = "all four sides of the car and close-ups of the damaged areas"

# R5: broken glass or water inside -> do not drive, offer Klarsicht Autoglas.
R5_COVERED = ("Please don't drive the car until the glass has been repaired. Please book the repair with our "
              "glass partner Klarsicht Autoglas; they repair the car at your address.")
R5_NOT_COVERED = ("For your safety, please don't drive the car until the glass has been repaired. If you like, our "
                  "glass partner Klarsicht Autoglas can repair it at your address.")
R5_WATER = " If you can, cover the opening with plastic sheeting to keep more water out."

# How a channel is named in "You reported the damage by phone and in the app".
CHANNEL_WORDS = {"voice": "by phone", "app": "in the app", "email": "by e-mail", "whatsapp": "on WhatsApp",
                 "phone": "by phone"}

# Answers for customer questions. "auto" = grounded in the handbook or Lena's own sent messages.
INTENT_ANSWERS = {
    "assessment_visit": ("auto", None),  # covered by the Dekra paragraph
    "where_to_send_photos": ("auto", None),  # covered by the photo paragraph
    "coverage_question": ("auto", "I can confirm what is paid once Dekra has assessed the damage and I have "
                                  "checked your policy."),
    "can_drive": ("lena", "The handbook only forbids driving with broken glass or water inside; confirm the car "
                          "is safe to drive."),
    "flat_amount": ("lena", "Answer the question about a flat payout; the handbook has no rule on this."),
    "own_repair": ("lena", "Suggested: 'Please don't have the dents repaired before Dekra has seen the car.'"),
    "registration_document": ("lena", "Say whether the registration document is needed."),
    "cost_estimate": ("lena", "Suggested: 'You don't need a cost estimate yet; Dekra assesses the damage first.'"),
    "mobility": ("lena", "Rental car: mobility cover only pays while the car can't be driven, for up to 14 days."),
    "premium": ("lena", "Answer the question about the premium; the handbook has no rule on this."),
    "parked_under_tree": ("lena", "Answer whether parking under a tree matters."),
    "drive_in_assessment": ("lena", "Say whether Kumulus offers drive-in assessment points."),
    "workshop_booked_out": ("lena", "Suggested: 'You don't need to book a workshop yet; after Dekra's assessment "
                                    "you can choose one of our partner workshops.'"),
    "leasing": ("lena", "Leasing company: do NOT say they needn't inform it; check the leasing terms."),
    "holiday": ("lena", "The customer leaves on holiday with this car; decide whether to prioritise the assessment."),
    "callback": ("lena", "The customer asked for a call. Call, or say when you will."),
}

# How a follow-up reply names what the customer sent (replies/older.py), by the document ids of rules.json
# "signals.sent_items". The first one any waiting message names wins, so the order matters.
SENT_ITEM_WORDS = {
    "sketch": "the description and sketch",
    "game_certificate": "the game certificate",
    "police_report": "the police report",
    "police_ref": "the police reference number",
}

# The mobility question depends on the policy, so its hint does too (7 Dec: one generic hint for every case, even
# where the policy has no mobility cover). The handbook settles each case; Lena still words the "no" herself (R1).
MOBILITY_HINTS = {
    # Unchanged wording: the Claude texts written for these replies were made from it and stay valid (stale guard).
    "not_covered": "The own damage isn't covered, so there is no rental car either; say so kindly.",
    "no_cover": "This policy has no mobility cover, so Kumulus doesn't pay for a rental car. Suggested: 'Your policy "
                "doesn't include mobility cover, so unfortunately we can't pay for a rental car.'",
    "drivable": "Mobility cover only pays while the car can't be driven, for up to 14 days. Suggested: 'Your policy "
                "includes a rental car for up to 14 days while your car can't be driven. As long as it can still be "
                "driven safely, that doesn't apply yet; if that changes, please let me know.'",
}
