# Memo: Lena's morning after the hail

**Kumulus Claims Cockpit** · prototype: https://econlabs.github.io/Kumulus/

## 1. What the tool does for Lena this morning, and why

270 claims become a plan and a handbook-checked reply each; Lena decides what is sent.

| The tool … | … because the data shows |
|---|---|
| **Plans the morning**, most urgent first | 3 hard deadlines today (repair slot 12:00, injury handover 17:12, rental end 23:59); 46 cars must not be driven (R5) |
| **Writes its own checked replies** | all 213 pending AI drafts break a rule: 210 confirm cover before the policy is checked (R1), 28 cars have no hail cover, 72 ignore the deductible |
| **Cleans the queue** first | 270 claims are 249 damage events (21 reported twice); 69 had no policy; 11 customers replied weeks ago to the noreply address |
| **Bundles what is alike** | 58 standard replies go out with one approval; 13 question types repeat (26 call requests, 13 × "Can I still drive it?") |

## 2. What we left out, and why

- **Real sending, system integration:** a prototype on made-up data; every send is simulated.
- **Live AI in the app:** traceability, cost, privacy; AI output ships as checked files.
- **Routing the 9,140 claims across handlers, logins, roles:** the brief is Lena's morning.
- **The PDFs (assessments, invoices):** not in the export; amounts come from the messages.

## 3. What the AI may send without a human, and what never

**May**, when every check passes and nothing needs deciding: acknowledgements, status updates, document requests,
closings. Today Lena approves them in one click (the batch of 58); after an audited trial they may go alone, Dekra request included.

**Never:**

- statements on cover, amounts, deductible or payout (R1), including "not covered"
- repair approvals (R3), rental extensions, anything with a possible injury or fault (R2)
- messages to workshops, lawyers or other third parties; duplicate claims (R4)
- answers the handbook doesn't settle; customers who want a call or need extra care
- do-not-drive messages (R5): urgent, so they come first, but a person sends them

**Why this line:** it is Lena's own. Before the storm she sent 35 of 91 drafts unchanged, all of these kinds; our checks
flag all 56 she changed or deleted.

## 4. The one number

**Share of storm cases whose first reply follows the handbook and goes out within one working day (R7).**
07:45: 0 of 189, with 129 due by midnight. Target in production: 95 %.

- It joins speed and correctness, and measures what the customer experiences.
- It can't be gamed: a fast but wrong reply can't be sent, a correct but late one doesn't count.

**Considered and rejected:**

- *AI drafts sent unchanged:* rewards waving drafts through; today the right figure is 0 of 213.
- *Time to first reply:* doesn't measure correctness.
- *Cases closed:* not the goal of this morning.
