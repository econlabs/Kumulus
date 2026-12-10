# Kumulus Claims Cockpit

<h2 align="center">➡️ <a href="https://econlabs.github.io/Kumulus/">Open the app</a> ⬅️</h2>

## What is this?

This is a case study. Kumulus is a made-up car insurance company, and everything in this repository is invented:
the customers, the cars and the 270 damage claims.

The story: on a Monday evening a hailstorm hits Munich. On Tuesday morning one claims handler, Lena, opens her queue
and finds 270 claims. Every customer is waiting for an answer. Some cars have a broken windscreen and must not be
driven. A few deadlines run out that same day. Overnight an AI wrote a draft reply to every storm claim, and not one
of them can be sent: each tells the customer the damage is covered before anyone has checked the policy, and 28 of
those cars aren't insured for hail at all.

This project is a working tool for that morning. It reads every claim and message, turns the queue into a plan for
the day with the most urgent cases first, prepares a reply for every customer and checks each reply against the
insurer's rulebook. Lena makes every decision: the tool does the reading, sorting and checking, and nothing goes out
until she sends it.

Why build it like this? Letting the AI answer on its own is fast, but one wrong promise to pay costs the insurer
money and the customer's trust. Doing everything by hand is safe, but 270 claims are more than one person can answer
in a morning. The tool sits in between: the computer does the routine work, and a person decides.

**Try it:** https://econlabs.github.io/Kumulus/ – it runs in your browser on the invented data, and nothing is
really sent.

## The situation

On Monday 13 July 2026 a hailstorm hit Munich between 18:20 and 19:00. On Tuesday at 07:45 Lena Huber, motor claims
handler at Kumulus Versicherung, opens her queue: 270 claims, 210 of them from the storm and 60 she was already
working on. Overnight an AI drafted a reply to every storm claim. None of the 213 pending drafts can go out as
written: all 210 storm drafts confirm cover before anyone has checked the policy, and 28 of the storm cars are
insured for liability only (Haftpflicht), which doesn't pay for hail.

## What the cockpit does

- **Cleans the queue.** 270 claims become 249 work items, one per damage event. 21 duplicate reports are merged (R4).
  69 claims without a policy number are linked to their policy by plate, phone, e-mail, name or a stated number;
  11 of these links rest on one identifier only, so Lena confirms them before any reply goes out. 11 messages that
  customers sent to the noreply address are linked to their claims.
- **Reads every message.** Phrase rules and an AI reading of all 445 inbound texts (messages and call transcripts)
  find broken glass, water inside, injuries, documents already sent, questions, call requests, dates that matter to
  the customer and signs of frustration. A text without a valid reading never goes out unseen.
- **Finds every deadline.** 218 deadlines, each with its source and a one-line reason: today the repair slot at
  12:00 (Reparaturfreigabe, R3), the Personenschaden handover at 17:12 (R2) and the end of a rental at 23:59; then
  lawyer letters, promised payouts and a reply within one working day for every unanswered customer message (R7).
- **Plans the morning** in seven steps: first what goes wrong if it waits, then what serves the most customers
  per minute. Inside each step the earliest deadline comes first.
- **Prepares every reply** from the handbook. Parts only Lena can decide are marked, with the customer's question
  next to them, and the reply is checked live while she edits. 60 texts were written by Claude in advance; they pass
  the same checks as every other text and go out only when Lena sends them.
- **Keeps the order of the work.** A case lists its required steps: confirm the policy link, hand over to the
  Personenschaden team, the workshop or the team lead, answer the lawyer, commission Dekra, call the customer. The
  reply to the customer comes last. Each step opens once the steps before it are done, and a case counts as done only
  when all of them are.
- **Takes one approval where one is enough.** 58 standard hail replies go out together: for each, its Dekra request
  first, then the reply. A question that many customers ask ("Can I still drive it?", "Do you pay a flat amount?")
  is answered once and fills every reply that needs it.
- **Runs on a clock.** A simulated clock moves through the day: countdowns, overdue cases and what is due now follow
  it, and Lena's work counts at the time she did it.

## The morning at a glance

| Step | | Work items |
|---|---|---:|
| 1 | Due now: the hard deadlines of the day | 3 |
| 2 | Do-not-drive messages: broken glass or water inside (R5) | 46 |
| 3 | Customers waiting too long (R7), and payouts that are late | 15 |
| 4 | Ready for batch approval | 58 |
| 5a–5e | Confirm the policy link (3), open questions and decisions (49), not covered (20), calls (18), lawyer letters (4) | 94 |
| 6 | Follow-up | 15 |
| 7 | Nothing to do today | 18 |

158 work items need Lena, 58 go out with one approval, 33 need nothing today.

## How it works

```
data/   the claims export (.xlsx), as received
  │       imported unchanged into SQLite (raw_* tables)
  ▼
prep/   Python pipeline
  │       Stage A  case facts: everything the data states about each damage event, with its source
  │       Stage B  deadlines, work plan, checks, handbook rules, suggested replies: decided on the case facts alone
  ▼       → kumulus_data.json and kumulus.db (tool_* tables)
web/    static React app
          renders, sorts and filters; runs the clock and the live check of Lena's text
          Lena's work → workspace.db in the browser → "Download my work" → read back by the pipeline
```

- **The pipeline decides, the app shows.** Links, duplicates, steps, deadlines, checks and suggested texts come from
  the pipeline. The app adds only what depends on the clock and on Lena's work: what is due, what is done, and the
  check of the text she is writing.
- **Two stages.** Stage A is the only part that reads text: it turns every damage event into structured case facts,
  each with the message and the words it comes from. Stage B makes every decision from those facts, so each decision
  can be traced to its evidence.
- **Rules and numbers outside the code.** `prep/rules.json` holds the handbook rules, phrase lists, checks and the
  glossary of German terms; `prep/config.yaml` holds every number and switch (the snapshot, the calendar, the
  handbook's thresholds and the decisions where the handbook is silent), each with its source. A changed rule is an
  edit there, not in the code.
- **AI where it helps, checked like everything else.** No language model runs in the build or in the app. The AI
  reading of the inbound texts and the Claude-written replies are committed files. The pipeline checks every entry
  on every run (allowed values, quotes that appear in the text, an unchanged text or context) and leaves out what
  fails. Nothing goes to a customer without Lena.
- **Nothing is overwritten.** The export stays as it is in the `raw_*` tables and derived data goes into `tool_*`
  tables. New rows are added, never overwritten. The app opens the data read-only and writes only Lena's workspace.

## The app

- **Overview:** the one number (storm customers with a rule-compliant first reply in time), what is done today,
  what is overdue, the deadlines per hour, the storm's cover split, the place where many storm cars stood,
  and the pending AI drafts.
- **Claims:** one list in the order of the work plan, with filters and search. The open case shows its status, the
  required actions in order, the reply with its live check, and the evidence: why it's here, the handbook rules,
  the history, the policy and how it was linked. Batch approval and "answer once" open from their steps.
- **Activity:** everything Lena did, with undo, and a handover for whoever takes over.
- **How it works:** the work plan and its rules, the findings in the data, the joins, the AI reading and the raw
  tables.

The screens are in English. German insurance terms (Teilkasko, Reparaturfreigabe, Personenschaden …) stay German and
explain themselves on hover, in the handbook's words.

## Run it

Python 3.13 and Node 22.

```bash
# the pipeline
cd prep
pip install -r requirements.txt
python -m kumulus_prep --input "../data/Kumulus - Claims Export 14 July 2026.xlsx" --out output
python -m pytest -q

# the app
cd web
npm install
npm run data          # runs the pipeline and copies kumulus_data.json and kumulus.db to public/data/
npm run dev           # http://localhost:5173
npm run typecheck && npm run lint && npm test
npm run build && npm run e2e    # end-to-end tests at 1440 × 900 (Playwright; CHROME_PATH=… for an installed Chrome)
```

For a build under a sub-path (as on GitHub Pages), set the same `BASE_PATH` for `npm run build` and `npm run e2e`.

Every push to `main` builds the data and the app and publishes them on GitHub Pages
(`.github/workflows/deploy.yml`). `.github/workflows/checks.yml` runs every test on demand.

## Lena's work and new data

Lena's work goes into `workspace.db` in the browser's private storage. "My work" downloads it (any SQLite viewer
opens it), loads a saved one or starts the morning again. The pipeline reads it back with `--workspace`, so a
deadline she met stays met after new data arrives:

```bash
cd prep
python -m kumulus_prep --input "../data/Kumulus - Claims Export 14 July 2026.xlsx" \
    --append "../data/extra/2026-07-14 1100 new rows.xlsx" --workspace ~/Downloads/workspace.db --out output
```

New rows during the day go into [`data/extra/`](data/extra/README.md): they are added, never overwritten, and a
time in the file name moves the snapshot to that time.

## Changing the rules

A changed situation is usually one line in `prep/config.yaml`, for example:

- remind silent customers after 5 days instead of 7: `decisions.remind_customer_after_days`;
- the team lead allows rentals of 21 days: `handbook.rental_max_days`;
- let a broken mirror or light go out in the batch: `decisions.partial_glass_out_of_batch: false`;
- re-run the morning at 12:30: `case.snapshot`, or `--snapshot "2026-07-14 12:30"`.

[`prep/README.md`](prep/README.md) describes every step of the pipeline, its output and all the switches.

## Assumptions

1. The assessor's €3,910 and the workshop's €3,860 are both net, so the estimate is 1.3 % below the assessor's
   figure and may be approved (R3).
2. Day 1 of a rental is the pick-up day (1 July), so day 14 is today.
3. "Within one working day" means 24 hours, skipping weekends; a message received at the weekend counts from Monday
   00:00.
4. Hail damage needs a Dekra assessment (R6), so cover and amounts wait for the assessor's report (R1). Suggested
   replies never confirm cover before that.
5. A repair invoice ends the "do not drive" rule for a glass claim.
6. The customers' texts are English translations, so the suggested replies are in English too.
7. `payout_pending` means "not paid yet"; a promised payout that is late is a customer waiting too long.
8. The reply within one working day (R7) applies to every unanswered customer message, not only to new claims.
9. A broken mirror or light is not "broken glass" under R5 until Lena decides; until then its reply stays out of
   the batch.

## Limits

- It is a prototype for one handler: no login, no real sending, and her work lives in one browser until she
  downloads it.
- The phrase rules are tuned on this export. New phrasings need the AI reading, which is why a text without a
  valid reading never goes out in the batch.
- The contents of PDFs (assessor's reports, estimates, invoices) are not in the export; amounts come from the
  messages.
- A plate the voice agent misheard is matched with one wrong or swapped character; two errors need a person.
- The layout is made for a laptop or a desktop screen, not for a phone.

## Repository

| Folder | Content |
|---|---|
| [`data/`](data/README.md) | The case files as received: the claims export, the same data as a raw upload, the claims handbook |
| [`prep/`](prep/README.md) | The pipeline `kumulus_prep`, its rules (`rules.json`) and numbers (`config.yaml`), the AI reading and the Claude-written texts (`claude/`), tests |
| `web/` | The app: domain logic in `src/domain/`, the four panes in `src/pages/`, unit tests in `tests/`, end-to-end tests in `e2e/` |
| `.github/workflows/` | Deploy on every push to `main`; all checks on demand |

Built with Python (openpyxl, PyYAML, pytest), React, TypeScript, Vite, ECharts, SQLite (WebAssembly), Vitest and
Playwright. All people, plates and numbers in the data are made up.
