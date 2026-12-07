# prep: the `kumulus_prep` pipeline

Pre-processing for Lena's morning cockpit (Kumulus case study, hailstorm of 13 July 2026).

It reads the claims export (the Excel file or one CSV per tab), cleans up the queue, checks every
pending AI draft against the Claims Handbook, sorts the work into lanes and writes one JSON file
that the prototype loads. No LLM calls, no network, about three seconds per run, the same result every run.
What a language model read in each inbound text comes from a committed file (`claude/message_readings.json`),
checked on every run; see "AI reading" below.

```
270 claims -> 249 work items (21 duplicates merged, 69 policies linked, 11 orphan messages linked)
Lanes: today 3, safety 46, overdue 15, batch 58, review 94, follow_up 15, no_action 18
Deadlines today: 12:00 KS-26-104234 repair approval; 17:12 KS-26-104111 Personenschaden handover;
                 23:59 KS-26-104413 rental extension
```

## Quick start

```bash
cd prep
pip install -r requirements.txt
python -m kumulus_prep --input "../data/Kumulus - Claims Export 14 July 2026.xlsx" --out output
python -m pytest -q            # 67 tests in tests/, by topic

# new rows during the onsite session (any tabs, .xlsx or CSV folder): added, never overwritten
python -m kumulus_prep --input "../data/Kumulus - Claims Export 14 July 2026.xlsx" --append "../data/extra/new rows.xlsx" --out output
# or onto an existing database, then re-run from it
python -m kumulus_prep.store --db output/kumulus.db --append "new rows.xlsx"
python -m kumulus_prep --input output/kumulus.db --out output
```

CI appends every `.xlsx` in [`../data/extra/`](../data/extra/README.md) in name order. A file named with its time
(`2026-07-14 1100 new claims.xlsx`) moves the snapshot to that time (P19); `--snapshot` always wins. Rows later
than the snapshot are stored but not used, and the run warns about them. Sheets the pipeline doesn't know are stored as their own `raw_*` table and reported.

Every run goes through a SQLite database, `output/kumulus.db`:

| Layer | Tables | Content |
|---|---|---|
| Raw (unchanged) | `raw_claims`, `raw_policies`, `raw_messages`, `raw_attachments`, `raw_ai_drafts`, `raw_voice_calls`, `raw_voice_transcripts`, `raw_readme` | The export cell by cell; `_import` is the import (→ `import_log`), `_row` the row in that file. Keys and foreign keys declared. |
| Import | `import_log`, `import_issues` | Which file was imported when (SHA-256), rows per tab; dangling references and conflicts. |
| Results | `tool_policy_links`, `tool_message_links`, `tool_work_items`, `tool_work_item_claims`, `tool_deadlines`, `tool_draft_checks`, `tool_rule_checks`, `tool_text_units`, `tool_message_readings`, `tool_reading_comparison`, `tool_run` | What the pipeline derived, rebuilt on every run. |
| Views | `v_claim_overview`, `v_open_links`, `v_unlinked_messages`, `v_policies_with_several_events`, `v_unread_texts` | Checks that nothing stays open. |

Options:

| Option | Meaning |
|---|---|
| `--input` | The export as `.xlsx`, or a folder with one CSV per tab (Google Sheets: File > Download > CSV) |
| `--snapshot "2026-07-14 11:30"` | Re-run the morning at another time: deadlines, countdowns and lanes move with it |
| `--rules other_rules.json` | Use changed business rules (see below) |
| `--config other.yaml` | Use other numbers and switches (default `config.yaml`, see below) |
| `--out output` | Folder for `kumulus_data.json` and `report.md` |
| `--workspace workspace.db` | Lena's work from the app ("Download my work") counts in this run (P18, see below) |

## Lena's work read back from the app (P18)

Onsite, new data must not undo the morning's work. The app keeps everything Lena does in `workspace.db`
(tables in [`kumulus_prep/workspace/schema.sql`](kumulus_prep/workspace/schema.sql), the same file the app uses).
After "Download my work":

```bash
python -m kumulus_prep --input "../data/Kumulus - Claims Export 14 July 2026.xlsx" \
    --append "../data/extra/2026-07-14 1100 new rows.xlsx" --workspace ~/Downloads/workspace.db --out output
```

| Lena's row | Counts as |
|---|---|
| a reply to the customer, a logged call | an outbound message on its claim: R7 met, "waiting for a reply" ends |
| a handover, a message to someone else | meets the deadline it names, where `rules.json` → `workspace.deadline_met_by` allows that action to that party (Personenschaden team, workshop approval, rental request to the team lead, the lawyer answered) |
| a confirmed / rejected policy link | lifts the D-11 gate / leaves the claim without a policy, so its case asks the customer |
| "not the same damage" | the claim becomes a case of its own |
| closed | "Nothing to do today", until a new message arrives |
| on hold | in follow-up until its date (`on_hold.lane_after` says where it goes back), unless a deadline is due within the due-now window or overdue |

Only rows made by the run's snapshot count. Later rows, rows whose claims are not in the data and deadline names
an action can't meet are listed in `meta.workspace` and in the report, never dropped silently. The workspace is
opened read-only and nothing is copied into the raw tables; the file goes into the data version.

## AI reading of the inbound texts (P17)

Every inbound text (405 messages with text, 40 call transcripts) has one entry in `claude/message_readings.json`:
the raw text, its SHA-256 and the parameters it states, each with a verbatim quote. The parameters and allowed
values are in `rules.json` (`reading`), the instructions in `claude/reading_prompt.md`.

```bash
python -m kumulus_prep.read --db output/kumulus.db --check claude/message_readings.json   # validate a file
python -m kumulus_prep.read --db output/kumulus.db --todo        # texts without a valid reading (JSON, as the API gets them)
python -m kumulus_prep.read --db output/kumulus.db --dry-run     # the prompt
python -m kumulus_prep.read --db output/kumulus.db --from-notes notes.json --out "../data/extra/01 x.readings.json"
python -m kumulus_prep.read --db output/kumulus.db --missing-only   # via API (needs ../.env, see ../.env.example)
```

- **Checked, not trusted.** An entry is invalid if a value isn't allowed, a quote isn't in the text, or the text
  changed since it was read. Invalid or missing = unread.
- **Combined with the rules.** One source is enough to raise attention (glass, injury, a question ...); lowering
  it ("no reply needed") needs both.
- **Unread never goes out unseen.** A work item with an unread inbound text (customer, workshop, lawyer, assessor) can't stay in the batch, in "no action"
  or in follow-up; it goes to review. A more urgent lane stays.
- **Who read it.** For the case: Claude in the chat session, same prompt, no API call (B2). Later: the same
  command via API (B1), switched on by `.env`; never in CI or in the app.
- **Onsite.** New texts are unread first (review). `--todo` lists them; their readings go next to the extra
  file as `<name>.readings.json` and are picked up automatically.

## What the pipeline does

| Step | Module | What happens | Handbook |
|---|---|---|---|
| 1. Import | `store.py` | Imports all 7 tabs unchanged into SQLite (`raw_*`), with keys and foreign keys; reports dangling references. | |
| 1b. Load | `loader.py` | Reads the raw tables, drops empty rows, types dates and numbers. xlsx, CSV and the database give identical results. | |
| 2. Link policies | `linking.py` | 69 claims have no `policy_id`. Each is matched by plate, phone, e-mail, name and stated policy number, with a score and a confidence. Plates the voice agent misheard (6) are matched with a one-character tolerance and flagged for correction. | R1 |
| 3. Link orphan messages | `linking.py` | 11 messages have no `claim_id`: customers answered the noreply notification. They are linked by claim number in the subject or by the sender's address. | R7 |
| 4. Find duplicates | `linking.py` | Same policy and same event date = one damage event. The oldest claim is the master. 21 duplicates, 189 real storm events. | R4 |
| 5. Case facts (Stage A) | `facts/` | Everything about one damage event in one structured record: the case, the policy, what the customer told us (step 5b), what Lena, workshops and lawyers wrote, rentals, every amount stated, what only the AI reading found. Every text is read here and only here; each fact keeps its message and its words. The steps after this decide on the case facts alone (SPEC 5.6, I29). | |
| 5b. Read the customer | `signals/` | Across app, e-mail, WhatsApp, phone notes, call transcripts and intake form: glass, water, injury, documents sent, questions asked, call requests, frustration, dates ("holiday on Saturday"). Phrase rules and the AI reading are combined (rules OR reading raises attention, both are needed to lower it). Everything can be computed "as of" a point in time. | R2, R5 |
| 6. Deadlines (Stage B) | `deadlines/` | From the case facts: repair approval slot (R3), Personenschaden 24 h (R2), rental day 14 (mobility), lawyer letters (14 days), promised payouts, reply within one working day (R7). | R2, R3, R7 |
| 7. Check drafts | `checks.py` | Every pending AI draft gets flags with severity `block` / `warn`: cover promised, deductible ignored, cover on a liability-only policy, no do-not-drive warning, duplicate reply, promises the handbook does not back, questions left unanswered, documents asked for again. | R1-R7 |
| 8. Triage | `triage.py` | One work item per damage event, sorted into a lane with reasons, actions and a merged timeline. | |
| 9. Suggest replies | `replies.py` | Handbook-grounded replies. Anything the handbook doesn't settle becomes a `[[LENA: ...]]` placeholder. Our own suggestions run through the same checks. | |
| 9b. Handbook ledger | `handbook/` | After everything is collected, every handbook rule (covers, deductible, items in the car, mobility, R1–R7) is evaluated for every work item: applies, status (violation / action / ok / not applicable), reason, evidence, source. R6 is one `if` on the largest amount in the case facts, after the assessor's report and what Lena's messages state. | all |
| 10. Ground truth | `history.py` | Lena's 91 pre-storm decisions (sent / edited / discarded) are used to test the checks. | |

## What it finds in this export

- **3 hard deadlines today:**
  - KS-26-104234: repair approval to Autohaus Brandl by 12:00. The estimate is €3,860 net against the assessor's €3,910, within the 10% limit.
  - KS-26-104111: Personenschaden handover by 17:12; a cyclist was taken away by ambulance. The AI draft promises cover on a Teilkasko policy.
  - KS-26-104413: rental car day 14 ends today, but the car is ready only on 22 July. The AI draft promises unlimited rental.
- **11 customers answered weeks ago** (police reference, game certificate, sketch) by replying to the noreply notification. Their claims still say "waiting on customer".
- **4 lawyer letters** with 14-day deadlines (17–24 July). In all four, the claimant is not the other driver the policyholder named.
- **28 storm cars are liability-only (Haftpflicht):** the hail damage is not covered. Every AI draft for them says it is.
- **All 213 pending drafts are blocked.** All 210 storm drafts confirm cover; 72 promise "you won't pay" despite a deductible. 124 ask for photos the customer already sent, and 40 promise a glass repair "within 48 hours". Leasing (10), flat-amount (11) and call-back (11) promises appear that the handbook doesn't back.
- **Lena's history as the check of the checks:** the flags catch 56 of the 56 drafts she edited or discarded. They leave 34 of the 35 drafts she sent unchanged clean; the one exception names an amount, which always needs a human.

See `output/report.md` for the full numbers and the top of Lena's list.

## Claude-written texts (P5)

Where a template can only leave slots, Claude wrote the text in the development session (no API call): one
answer per question type for "answer once" (13), the messages of the three hard deadlines (6), the replies to the
customers who waited too long (13), and the "not covered" replies (28). They are in `claude/claude_answers.json`,
each with the hash of the context it was written from. On every run a text is used only if its context is
unchanged and it passes every check; it is marked `origin: "claude"` and is never sent without Lena.

```bash
python -m kumulus_prep.answers --export-context contexts.json   # what Claude writes from
python -m kumulus_prep.answers --from-notes notes.json           # build claude/claude_answers.json
python -m kumulus_prep.answers --check                           # stale or blocked texts? (exit 1 if any)
python -m kumulus_prep.answers --generate                        # optional: through the API, needs .env
```

## Lanes

| Lane | Meaning | How Lena approves the reply |
|---|---|---|
| `today` | Hard deadline today (approval slot, injury handover, rental day 14, or a deadline only the AI reading found) | `check_and_send`, plus internal notes for the team lead and the Personenschaden team |
| `overdue` | The customer sent what we asked for and is still waiting | `fill_in` (next step, e.g. commission Dekra) |
| `review` | Needs judgement: not covered, call requested, vulnerable customer, questions the handbook doesn't answer, lawyer letters, a broken mirror or light (does R5 apply?), an unread text | `fill_in` the `[[LENA]]` parts |
| `safety` | Broken glass or water inside: do-not-drive message and Klarsicht (R5), **whatever else is open**, storm and older (`do_not_drive_first`); the simple ones sort first, the others list "Also open: …" | `check_and_send` |
| `batch` | Standard hail claim: policy checked, no glass, no broken mirror or light, no open questions, every text read | `batch`: every check passes, approve all at once |
| `follow_up` | Not urgent: payouts promised but pending, app messages never opened, no news from Dekra or a workshop for 14+ days (also `in_review` when Lena's last message says Dekra will get in touch), an invoice received but not paid for 7+ days, a customer silent for 7+ days after Lena's question | |
| `no_action` | Waiting on third parties, or "reopened" only because the customer said thank you | |

**Same question, many customers:** `summary.question_clusters` groups the open questions. Examples: 26 call requests, 14 asking about a rental car, 13 "can I still drive it?" and 10 "do you pay a flat amount?". Lena can answer each question once.

## Output: `kumulus_data.json`

Top-level keys:

| Key | Content |
|---|---|
| `meta` | Snapshot time, source file, rules version, storm |
| `rules` | Handbook rules (R1–R7, covers), thresholds, autonomy policy, lane labels: for tooltips in the UI |
| `summary` | Queue clean-up counts, lane counts, flag counts, suggested-reply stats, Lena baseline, question clusters |
| `deadlines` | All hard deadlines plus overdue replies and payouts, sorted by due time |
| `work_items` | The list Lena works through, already sorted (`rank`) |
| `claims` | Every claim with `work_item_id`, `duplicate_of` and `policy_match` (method, confidence, evidence) |
| `policies` | All 249 policies |
| `orphan_messages` | How each unlinked message was linked |
| `lena_history` | Per handled draft: Lena's action, our verdict, flags, what her edit removed |

A work item (most useful fields):

```jsonc
{
  "id": "KS-26-110372", "rank": 141, "lane": "batch", "lane_label": "...",
  "claim_ids": ["KS-26-110372", "KS-26-116497"], "duplicate_claim_ids": ["KS-26-116497"],
  "storm": true, "headline": "Hail: Minor dents on roof; drivable", "coverage_line": "Vollkasko, Teilkasko deductible €150, mobility no",
  "customer": {"name": "...", "title": "Mr", "phone": "...", "email": "...", "contact": "..."},
  "policy": {...}, "coverage_check": {"required_cover": "Teilkasko", "covers_event": true, "deductible": 150},
  "signals": {"glass_broken": false, "must_not_drive": false, "injury": false, "docs": {"photos": 2},
              "intents": [...], "customer_dates": [...], "frustration": 2, ...},
  "deadlines": [{"kind": "reply_sla", "rule": "R7", "due_at": "2026-07-14T18:37", "state": "today", ...}],
  "next_due": {...}, "reasons": ["..."], "tags": ["Reported 2x", "Chased 2x", ...],
  "actions": [{"type": "merge", "rule": "R4", "text": "Merge KS-26-116497 (app) into the older claim KS-26-110372."}, ...],
  "ai_drafts": [{"draft_id": "DR-70590", "verdict": "block", "flags": [{"id": "COVER_STATEMENT", "severity": "block", "rule": "R1", "message": "...", "evidence": "..."}]}],
  "suggested_messages": [{"to": "customer", "channel": "app", "text": "...", "placeholders": [], "before_sending": [],
                          "approval_mode": "batch", "check": {"verdict": "ok", "auto_send_eligible": true, "flags": []}}],
  "auto_send_eligible": true,
  "timeline": [{"kind": "call"|"message"|"draft", "at": "...", ...}],
  "facts": {"schema": "case-facts-v1", "case": {...}, "lena": {...}, "workshop": {...}, "lawyer": {...},
            "rental": {...}, "amounts": [{"eur": 4767.0, "kind": "lawyer_claim", "quote": "...", "text": "message:MSG-11012"}],
            "reading": {...}, "mentions": [...]}
}
```

`facts` holds the case facts the item was decided on (SPEC 5.6); the table `tool_case_facts` in `kumulus.db` has the
same, one row per work item and section.

## Changing numbers and rules (`config.yaml`, `rules.json`)

Two files, two kinds of change:

- **`config.yaml`: numbers, switches and the case setting.** The snapshot and calendar (`case`, `calendar`), the
  handbook's numbers (`handbook`) and every decision where the handbook is silent (`decisions`), each commented
  with its source. A changed situation is a one-line edit:
  - Remind silent customers after 5 or 14 days instead of 7: `decisions.remind_customer_after_days`.
  - Unpaid invoices: `decisions.stale_days_invoice_unpaid`; Dekra or a workshop silent: `decisions.stale_days_waiting_on_third_party`.
  - The team lead extends rentals to 21 days: `handbook.rental_max_days`.
  - Mirror glass should count as broken glass (R5): `decisions.mirror_glass_counts_as_broken_glass: true`;
    let a broken mirror or light go out in the batch: `decisions.partial_glass_out_of_batch: false`.
  - Do-not-drive cars with other open points back in their review step: `decisions.do_not_drive_first: false`.
  - A different approval tolerance: `handbook.approval_tolerance_pct`.
  - A public holiday: `calendar.holidays`.
  - Later in the day: `case.snapshot` or `--snapshot "2026-07-14 12:30"`. At 12:30 the repair approval shows as 30 minutes overdue.
- **`rules.json`: the rules.** Phrase lists, intents, checks, handbook texts, lanes, the autonomy policy, the AI
  reading schema. Numbers don't belong here; the pipeline refuses a `rules.json` that still has `thresholds`,
  `snapshot` or `calendar`.
  - Let the AI send safety messages without review: add `"safety"` to `autonomy.auto_send_lanes`.
  - A new phrase the AI must never use: add it to `checks.unsupported_promises`.

Both files go into `meta` (rules version, the config as used), so every number in the app can be traced.

## Assumptions (state them in the memo)

1. The assessor's €3,910 and the workshop's €3,860 are both net (confirmed by the case owner), so the estimate is 1.3 % below the assessor's figure and may be approved (R3).
2. Rental day 1 is the pick-up day (01.07.), so day 14 is today.
3. "Within one working day" means 24 hours, skipping weekends. A message received at the weekend counts from Monday 00:00.
4. Hail claims need Dekra (R6), so cover and amounts wait for the assessor's report (R1). Suggested replies never confirm cover before that.
5. A repair invoice ends the "do not drive" rule for a glass claim.
6. Customer texts are English translations; suggested replies are English to match.
7. `payout_pending` means "not paid yet"; overdue promises are flagged for a check, not as errors.
8. R7 ("reply to every new claim within one working day") also covers every unanswered customer message on an older claim (SPEC I19).
9. A broken mirror or light is not "broken glass" for R5 until Lena decides; until then the reply stays out of the batch (SPEC I16).

## Limits

- Free-text understanding combines phrase rules (`rules.json`, tuned on this export) with the AI reading
  (`claude/message_readings.json`). The rules alone miss new phrasings: of 11 test sentences not in the export
  ("My windshield got cracked", "Die Frontscheibe hat einen Sprung", "My wife cut her hand on the glass" ...) they
  got 8 wrong. That is why the reading exists and why an unread text never goes out in the batch.
- PDF contents (assessor's reports, estimates, invoices) are not in the export; amounts come from message text.
- The voice-agent plate check tolerates one wrong or swapped character. Two errors would need a human.

## Files

```
kumulus_prep/          the pipeline; every module starts with a docstring that says what it does
  __main__.py          command line: python -m kumulus_prep
  paths.py             where rules, config, Claude's files, extra data and .env are
  util/                config loading, text matching, normalisation, dates and working days
  store/               export -> SQLite unchanged (raw_*), results next to it (tool_*); python -m kumulus_prep.store
  loader.py            raw tables -> typed rows with indexes
  read/                AI reading of the inbound texts: units, prompt, validation, files, API; python -m kumulus_prep.read
  answers/             Claude-written texts: targets, contexts and hashes, merge, API; python -m kumulus_prep.answers
  consistency/         plausibility checks between sources (P14)
  llm.py               the API client of the optional scripts (Anthropic or OpenAI-compatible)
  linking/             claim -> policy, orphan message -> claim, duplicates (R4)
  signals/             what the customer told us (rules), combined with the AI reading
  facts/               Stage A: the case facts of every damage event; the only step that reads a text
  deadlines/           deadlines from the statements and times in the case facts, and the AI reading
  checks/              text checks against the handbook, verdict and autonomy
  replies/             suggested replies (storm, not covered, step 1, older claims)
  triage/              Stage B: work items: situation, drafts, lanes, reading overrides, messages, actions, order
  handbook/            the handbook ledger: every rule for every work item (P15)
  workspace/           Lena's work read back from the app's workspace.db (P18); schema.sql is the app's schema too
  history.py           Lena's pre-storm handling as ground truth
  build/               the run: steps in order, JSON assembly, summary counts, Markdown report
rules.json             rules and phrase lists
config.yaml            numbers, switches and the case setting, commented with their source
tests/                 80 tests by topic (store, reading, queue and links, deadlines and lanes, checks, handbook,
                       work plan, joins, consistency, Claude texts, workspace read-back, case facts)
../data/           the claims export and handbook (synthetic data from the case), at the repository root
output/            kumulus_data.json (for the prototype), report.md (numbers for the memo)
```

Built with Claude (Anthropic) as a pair programmer; the conversation is part of the record of how I worked.
