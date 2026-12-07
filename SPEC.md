# Kumulus Claims Cockpit: specification

| | |
|---|---|
| Status | Draft 9 (`dev2`: do-not-drive first for older claims too; resend R1 exemption). Pipeline M2 and web M3–M7 done; live on GitHub Pages. Memo/work log (M8) still open. |
| Date | 7 December 2026 |
| Repository | `econlabs/Kumulus` (public; GitHub Pages at https://econlabs.github.io/Kumulus/) |
| Data basis | `data/Kumulus - Claims Export 14 July 2026.xlsx`, pipeline `kumulus_prep 0.1.0`, rules version `2026-12-04.1`, snapshot Tue 14 July 2026, 07:45 |
| Domain code | `web/src/domain/` (TypeScript; `npm test` in `web/` checks every number marked ✓ against the real data) |

Every decision in this document has a reason next to it. Numbers come from the pipeline output. A ✓ means the number is asserted by the web test suite (`web/tests/`) or by a pipeline test.

## Contents

1. [The situation in the data](#1-the-situation-in-the-data)
2. [Goals, non-goals and the four memo questions](#2-goals-non-goals-and-the-four-memo-questions)
3. [Lena's morning: the work plan](#3-lenas-morning-the-work-plan)
4. [Decision log](#4-decision-log)
5. [Architecture](#5-architecture)
6. [Build, CI and hosting](#6-build-ci-and-hosting)
7. [Data contract and pipeline changes](#7-data-contract-and-pipeline-changes)
8. [Panes and navigation](#8-panes-and-navigation)
9. [The Overview pane](#9-the-overview-pane)
10. [The Claims pane, part 1: the list](#10-the-claims-pane-part-1-the-list)
11. [The Claims pane, part 2: the case](#11-the-claims-pane-part-2-the-case)
12. [Batch approval and answer once (modes of the Claims pane)](#12-batch-approval-and-answer-once-modes-of-the-claims-pane)
13. [The one number](#13-the-one-number)
14. [Actions, the workspace database, clock, live checks and the Activity pane](#14-actions-the-workspace-database-clock-live-checks-and-the-activity-pane)
15. [Claude-written answers and the API key](#15-claude-written-answers-and-the-api-key)
16. [How it works page and raw data view](#16-how-it-works-page-and-raw-data-view)
17. [Visual design](#17-visual-design)
18. [Quality and tests](#18-quality-and-tests)
19. [Delivery plan and build order](#19-delivery-plan-and-build-order)
20. [Risks](#20-risks)
21. [Open points for Max](#21-open-points-for-max)
- [Appendix A: code drafts](#appendix-a-code-drafts)
- [Appendix B: CI workflow and config](#appendix-b-ci-workflow-and-config)

---

## 1. The situation in the data

The case (full text in `docs/assignment.md`): a hailstorm hit Munich on Monday 13 July 2026 between 18:20 and 19:00. Lena Huber starts at 08:00 on Tuesday with 270 claims, 210 from the storm and 60 older ones. For every incoming message an AI has already drafted a reply. She sends it, changes it or deletes it. We build the tool she should use this morning.

What the pipeline found, and what each finding means for the tool:

| # | Finding in the export | Consequence for the tool |
|---|---|---|
| F1 | 270 claims are 249 damage events: 21 customers reported the same damage twice (R4). ✓ | One work item per damage event. Duplicates are merged, and the customer gets one reply. |
| F2 | 69 claims arrived without a policy. The pipeline links all 69: 58 with high and 11 with medium confidence. In 6 cases the voice agent misheard the plate. ✓ | R1 (check the policy first) is only possible after linking. Each linked claim shows its evidence. The 11 links found by one identifier only (the phone number) must be confirmed by Lena before any reply goes out (D-11). |
| F3 | All 213 pending AI drafts break at least one rule. All 210 storm drafts confirm cover before anyone has assessed the damage (R1). 72 promise "you won't pay anything" despite a deductible. 124 ask again for photos the customer already sent. 40 promise a glass repair "within 48 hours", which the handbook doesn't back. ✓ | Lena must not simply send the AI drafts. The tool shows why each one is blocked and offers a checked replacement. |
| F4 | 28 storm cars have only Haftpflicht, so the hail damage is not covered. Every AI draft for them says it is. ✓ | A separate step. Telling a customer "not covered" always needs a human. |
| F5 | 3 hard deadlines fall today: Reparaturfreigabe (repair approval) to Autohaus Brandl by 12:00, Personenschaden (injury) handover by 17:12, and the rental car reaches day 14 at 23:59. ✓ | These three are pinned to the top with a countdown, and their messages are prepared. |
| F6 | 11 customers answered weeks ago (20 June – 10 July) by replying to the noreply address. Their claims still say "waiting on customer". ✓ | They have waited longest, so they get their own step: "Customers waiting too long". |
| F7 | 46 cars must not be driven (broken glass or water inside, R5): 41 from the storm (21 with nothing else open, 20 with something else open) and 5 older. ✓ | All 46 are in step 2, whatever else is open (I13, including older claims): the do-not-drive message with the Klarsicht offer goes out early; the simple ones come first. |
| F8 | 101 open questions fall into 13 types: 26 "please call me", 14 rental car, 13 "can I still drive it?", 10 "do you pay a flat amount?" and so on. ✓ | Lena answers each type once, and the answer fills every reply that needs it. |
| F9 | All 189 storm customers need a first reply within one working day (R7). The first is due Tue 18:34, 129 are due by midnight, 60 overnight, and the last Wed 07:36. ✓ | The one number and the day timeline are built around these deadlines. |
| F10 | Lena's own history serves as the test: of her 91 handled pre-storm drafts, the checks flag all 56 she edited or discarded. They leave 34 of the 35 she sent unchanged clean; the one exception names an amount. ✓ | Evidence that the checks match her judgement. It is also the basis of the autonomy policy: what she sent unchanged (document requests, status updates, acknowledgements, closures) is what the AI may send alone. |
| F11 | 31 storm cars stood at one place, the P+R Messestadt Ost in Riem. ✓ | One Dekra visit on site could assess all 31. The Overview names the place once (I26: a note in the storm panel with a link to the 31 cases); deciding the visit is the team lead's, an idea for the memo. |

---

## 2. Goals, non-goals and the four memo questions

### 2.1 Goals

| ID | Goal | How we know it is met |
|---|---|---|
| G1 | Within 10 seconds Lena sees what is due today, what is overdue, what needs her, and what can go out in one batch. | The Overview pane answers all four without scrolling at 1440 × 900. |
| G2 | No message leaves that breaks a handbook rule. | Every outgoing text passes the same checks: Python at build time, TypeScript live while editing. The parity test shows both give the same flags on 421 texts ✓. |
| G3 | Every item explains itself. | Each row and detail shows the step, the reason, the rule (R1–R7, MOB) and the quote it is based on. |
| G4 | Lena works through the list from the top down, as in a table. | There is one ordered worklist with grouping tabs, select-all and batch approval. |
| G5 | The tool shows whether the morning is going well. | The one number (section 13) changes with every reply. |
| G6 | It opens from a link with nothing to install. | The app is a static site, loads in under 2 seconds, and has no login. |
| G7 | It is reproducible. | Each push runs tests, rebuilds the data and deploys the site. |

### 2.2 Non-goals (what we leave out, and why)

| Left out | Why |
|---|---|
| Really sending messages | It is a prototype with synthetic data, and real channels need integration and sign-off. Every action is simulated and logged in `workspace.db` (E1, I3). |
| Login, roles, several handlers | The case is one handler on one morning. Roles add effort and show nothing new. |
| Editing policies or claims in the export | The system of record stays Kumulus's core system, and the imported Excel data stays unchanged. What Lena does (messages, handovers, on hold, closed, confirmed links) is recorded in her own database, `workspace.db` (I3), next to the data, never in it. |
| Live data and integration | The case gives an export snapshot. A new export is a new run of the pipeline. |
| A view for the team lead (H2) | The rental extension is prepared as a request to the team lead. Approving it happens in their own tool. |
| A language model running in the app | Determinism, cost, data protection, and the case's own question 3. Claude-written texts are files that pass the same checks (section 15). |
| Dark mode (F2) and phone layout | Lena works on a laptop. The app still works on a phone, but isn't designed for it. |

### 2.3 Where the app answers the memo questions

| Memo question | Answer in the product |
|---|---|
| What does your tool do for Lena this morning, and what in the data made you choose that? | The work plan (section 3) with its reasons, backed by findings F1–F11. |
| What did you leave out, and why? | Section 2.2, also on the How it works page. |
| Which messages may the AI send without a human, and which never? | The autonomy policy from `rules.json`. **May send alone:** acknowledgements, document requests, status updates and closures that pass every check (today: the 58 batch replies, all with a policy link confirmed by at least two identifiers, none with a broken mirror or light (I16)). **Never:** cover, amounts, deductibles or payouts (R1); repair approvals and rental extensions; anything involving a possibly injured person or fault (R2); messages to workshops, lawyers or other third parties; "not covered"; answers the handbook doesn't settle; customers who asked for a call or can't use the app; duplicates. It is shown on the batch view and the How it works page. |
| Which one number would tell Kumulus that the tool works? | The share of storm customers with a rule-compliant first reply within one working day (section 13). |

---

## 3. Lena's morning: the work plan

The work plan is the order in which Lena works. The Overview pane shows it, the Claims list follows it, and the default sort uses it.

**Principle (decision D-2):** first, what has consequences if it waits. Then the most customers served per minute. The slow judgement work comes last.

| Step | Items ✓ | What it is | Why it comes here | How Lena clears it | Due |
|---|---:|---|---|---|---|
| 1 Due now | 3 at 07:45 | The hard deadlines of the day (Reparaturfreigabe, Personenschaden handover, rental day 14), plus every item whose deadline falls within the next 2 hours or has passed today (D-14). At 17:30 that is 29 items, at 18:40 it is 60 if nothing was done ✓ | Missing any of them has consequences: the workshop slot is lost, the 24-hour injury rule is broken, or the rental becomes unapproved cost. | Check and send the prepared messages, internal first, then the customer | 12:00, 17:12, 23:59 |
| 2 Do-not-drive messages | 46 | Broken glass or water inside, **whatever else is open** (I13), storm and older. The ones with nothing else open come first; the others carry their other points in the same reply | Physical risk now: customers may drive to work this morning (R5). | One glance per simple message, then send; for the others fill in the open point or call. Each message offers Klarsicht Autoglas | This morning (R7: from 18:34); older ones already overdue |
| 3 Customers waiting too long | 15 | Already past R7, most of them for weeks (orphan noreply replies; glass cases moved to step 2), and 3 payouts Lena promised that are 6, 14 and 20 days late (I32) | They are already in breach, and every hour makes it worse. | Fill in the next step, then send | Overdue |
| 4 Ready for batch approval | 58 | Standard hail claims: policy linked by at least two identifiers, no glass, no broken mirror or light (I16), no open question, every check passes | A few minutes of sampling secure 58 of 189 first replies (30.7 % of the one number ✓). | Read samples, approve all | First due 18:35 |
| 5a Confirm the policy link | 3 | Standard replies, but the policy was found by the phone number only | Seconds of work: Lena checks the evidence and confirms. The reply names car and plate, so a wrong link would show a customer someone else's data (D-11). | Confirm the link, then send | R7 |
| 5b Open questions and decisions | 49 | 41 with questions the handbook doesn't answer; 8 with a broken mirror or light, where Lena decides whether R5 applies (I16) | 13 question types repeat, so answering each type once is the fastest path; the mirror decision is one line. | Answer once, then check and send | R7 |
| 5c Not covered | 20 | Haftpflicht only, car drivable (the other 8 are in step 2) | "Not covered" is never sent automatically. The wording matters, but the text is similar each time. | Check each reply, then send | R7 |
| 5d Calls | 18 | Asked for a call, or vulnerable (4 more are in step 2) | This is the slowest work: each call takes minutes, a checked reply seconds. | Call, log the call, send a short summary | R7 |
| 5e Lawyer letters | 4 | Anspruchsschreiben (lawyer's claim letter). The claimant is not the driver the customer named | The deadlines are later in the week. | Check the claimant, then answer | 17 – 24 July |
| 6 Follow-up | 15 | Unread app messages, no news from Dekra or a workshop for 14 days, an invoice not paid for 7 days, a customer silent for 7 days after Lena's question (I17; days in `config.yaml`); glass stalls sit in step 2 instead | Not urgent today, but nothing may stall unseen | Check and nudge | – |
| 7 Nothing to do today | 18 | Waiting on third parties within their time, or a thank-you only | – | Close where possible | – |

The plan splits the 249 items three ways ✓: **158 need Lena** (steps 1, 2, 3 and 5), **58 can go out in one approval** (step 4), and **33 need nothing sent today** (steps 6 and 7).

> **Change to the pipeline (P2):** the pipeline currently orders the lanes today, overdue, review, safety, batch. The work plan moves safety and batch ahead of review, for the two reasons in the table: physical risk in the morning, and 69 first replies for a few minutes of work. This changes `rules.json` only (`lanes.order`). Max to confirm (section 21).

---

## 4. Decision log

### 4.1 Decisions made with Max (questions A1–H5, 6 Dec 2026)

| ID | Topic | Decision | Reason |
|---|---|---|---|
| A1 | App technology | React + TypeScript + Vite, built as a static site | Clean structure, fast, standard tooling. Streamlit falls asleep after 12 hours without visitors and looks like an analysis tool, not a work tool. |
| A2 | Hosting | GitHub Pages, free, from a public repo. The repo stays private while we build and goes public when Pages goes live. Docker or another host may come later. | GitHub Free serves Pages only from public repositories. |
| A3 | Account and push | `econlabs/Kumulus`. Claude pushes directly | Max's private account, with no tie to his employer |
| A4 | Data refresh | A GitHub Action runs the Python pipeline on every push and rebuilds the site | When "the situation changes" onsite: edit the data or rules, push, and the site is updated in 1–2 minutes. |
| A5 | Repo layout | `data/`, `prep/`, `web/`, `docs/`, `.github/workflows/` in one repository | One place for the data, the logic, the app and the record |
| B1 | Secrets | A plain `.env` file (not encrypted), with `.env.example` committed with placeholders. `.env` is git-ignored, and only the Python script reads it. | A key in a static website is readable by every visitor. |
| B2 | What Claude writes in advance | Answers for the 13 question types, plus replies for today (3), overdue (13) and not covered (28). Everything else uses the checked template texts. | Quality where it matters, and a review surface we can still check |
| B3 | Questions the handbook doesn't settle | Claude proposes an answer, marked "Not covered by the handbook – Lena decides" | Lena gets a starting point, and the gap stays visible. |
| B4 | Checks on Claude texts | The same checks as the AI drafts. A text with a block flag never reaches the app. | One standard for every text |
| B5 | LLM provider for the optional script | Both Anthropic and any OpenAI-compatible API (e.g. LiteLLM). The choice is made only in `.env` (`LLM_PROVIDER`) and is invisible in the app. | Swappable, and it works with Max's LiteLLM setup |
| B6 | Text provenance | Badges: "AI draft (Kumulus)", "Template (rules)", "Claude suggestion", "Edited by Lena", "Lena's earlier message" | Lena and the assessors always see where a text comes from. |
| C1 | KPI tiles | All eight (section 9). **Revised by I7:** the Overview has a KPI strip of six (section 9.3); the queue clean-up and "the checks agree with Lena" tiles move to How it works. | |
| C2 | Charts | a) day timeline, b) storm intake per hour by channel, c) Sankey of the queue, d) why AI drafts are blocked, e) question types, g) day progress. **Revised by I7:** a (as the deadline wave), e and g stay on the Overview; b, c and d move to How it works (`#/how/evidence`); f (coverage) comes back as a segmented bar (I4). | h) districts stay a grouping tab in Claims. |
| C3 | The one number | Share of storm customers with a rule-compliant first reply within one working day. It starts at 0 of 189 | Section 13 |
| C4 | Clock | Snapshot Tue 07:45, plus a "simulate the day" slider | Range extended to Wed 08:00 (D-3) |
| C5 | Chart library | Apache ECharts | Timelines, Sankey, tooltips and an SVG renderer all come out of the box. |
| D1 | Layout | Inbox: worklist (a table) on the left, detail on the right | Lena works through rows the way she would in a table, and the detail stays in view. |
| D2 | Grouping | ~~Tabs above the list: Work plan, Due, Question, Channel, Coverage, Location~~ ~~**Revised by I26:** Work plan, Due, Questions~~ **Revised by I30:** one list, the work plan; deadlines, channel, cover and district are filters | Max: "very interactive, by groups"; revised 7 Dec |
| D3 | Sorting | Urgency by default. Switchable to due time, received or attention. Grouping and sorting are independent. | Section 10.3 |
| D4 | Detail view | Timeline, the AI draft with its problems marked, the suggestion side by side, and the actions. **Revised by I8:** the case opens with "what to do"; the reply box holds the checked suggestion; the AI draft with its marked problems opens next to it on demand (section 11). | |
| D5 | Review split | Questions and decisions 49, not covered 20, calls 18, lawyers 4 ✓, plus "confirm the policy link" 3 from D-11 (after I13 and I16) | Different kinds of work |
| D6 | Answer once | Yes | F8 |
| D7 | Batch approval | Yes: samples, then select all. **Now a mode of the Claims pane (I9).** | |
| E1 | Actions | Simulated. Nothing is sent. | |
| E2 | State | ~~Saved in the browser (localStorage), with a reset button~~ **Replaced by I3:** Lena's work goes into SQLite (`workspace.db`) in the browser; only UI preferences stay in localStorage. Reset stays. | |
| E3 | Live checks while editing | Yes. The TypeScript version of all checks is verified against Python (section 14.4). | |
| E4 | Internal messages | Handover cards (workshop, Personenschaden team, team lead) | |
| F1 | Style | Calm and professional: light, greys, one accent. It should look high quality, clean and tidy. **Since 6 Dec: Max's design reference** (midnight blue, copper accent, serif headings, square corners, no shadows; section 17). | |
| F2 | Dark mode | No | |
| F3 | Brand | A fictional Kumulus wordmark with a small cloud glyph | Kumulus is a fictional company. |
| F4 | Name | Kumulus Claims Cockpit | |
| F5 | Status colours | **Decided 6 Dec:** from Max's design reference: Cherry for critical, warning orange for "needs Lena", Pine Tree for good, midnight grey for neutral (section 17.3). Colour is never used alone; there is always an icon and a label. | |
| F6 | Screen | Laptop first, at 1440 px. It works on a phone but isn't optimised for one. | |
| G1 | Language | English | The case, the data and the assessors are English. |
| G2 | German terms | They stay German, with an English explanation in a tooltip taken from the handbook glossary | |
| G3 | "How it works" page | Yes | For the assessors |
| G4 | Raw data view | Yes, all 7 tabs, searchable. Since I1 a sub-page of How it works (`#/how/data/:tab`), read from `kumulus.db`. | Proves the prototype uses the sheet data |
| H1 | Left out | Real sending, login and roles, several handlers, editing policies, live data | Section 2.2 |
| H2 | Team-lead view | No | |
| H3 | QA | Screenshots, plus TypeScript tests that prove Python and the app judge the same | |
| H4 | Footer | Links to the repo and the work log, shown once the repo is public | |
| H5 | Delivery | One build, interim screenshots after the Overview, one feedback round | |

### 4.2 Decisions Claude made while writing this spec (please confirm)

| ID | Decision | Reason |
|---|---|---|
| D-1 | The repo is named `Kumulus`, not "Cumulus" | It matches the company in the case. Max created it under that name. |
| D-2 | **Approved by Max (6 Dec): the most urgent work first.** Work-plan order: today, safety, overdue, batch, review (confirm link, questions, not covered, calls, lawyers), follow-up, no action | Section 3. This changes `lanes.order` in `rules.json` (P2). |
| D-3 | **Left to Claude by Max (6 Dec).** The clock slider runs from Tue 07:45 to Wed 08:00, not 08:00–20:00. With new data the range moves with the snapshot (I11). | 60 storm first replies fall due overnight ✓. With 20:00 as the end, the slider could never show them. Ticks mark the working day. |
| D-4 | CSS Modules with design tokens, plus Radix UI primitives. No Tailwind. | Full control over a distinct, calm look. Radix gives accessible tooltips, tabs, dialogs and sliders. |
| D-5 | Hash routing (`#/claims/KS-26-104234`) | Deep links work on GitHub Pages without server rewrites, which helps the onsite walkthrough. |
| D-6 | Generated JSON is not committed. CI builds it from the data. | One source of truth, and no 2.6 MB diffs in every commit |
| D-7 | The deploy job runs only when the repo is public | No failed runs while it is private. Pages switches on automatically after the switch. |
| D-8 | Build order with priorities (section 19) | Three-day window: the link must work early and improve with each step. |
| D-9 | Counting rules for the one number: a logged call counts as a first reply, while resends and internal messages don't | R7 says "reply". A call is a reply. Section 13. |
| D-10 | Review sub-lanes use the precedence lawyer > not covered > call > questions > confirm link. A storm car that must not be driven goes to step 2 before this precedence applies (I13) | An item goes into the step whose work dominates. Example: a not-covered customer who also asked a question still needs the "not covered" message first. |
| D-11 | **Approved by Max (6 Dec).** Only items whose policy link rests on at least two identifiers can be batch-approved. The 11 links found by the phone number alone need Lena's confirmation before any reply goes out: 3 move from the batch to step 5a, and the other 8 keep their step (questions 4, step 2 3, not covered 1 ✓) but get the same gate. | We work with personal data. The standard reply names the car and the plate, so a wrong link would show a customer someone else's data. In doubt, a human checks. |
| D-12 | **Approved by Max (6 Dec).** A hard deadline that falls due on the (simulated) day pulls its item into step 1, whatever its lane. | No hard deadline may hide in a later step. Today this changes nothing, because the three hard deadlines are already in step 1 and the lawyer deadlines fall on 17–24 July. It matters for a later export or a new deadline onsite. ✓ (KS-26-107629 moves to step 1 on 17 July.) |
| D-14 | **Follows Max's rule "no deadline may be missed" (6 Dec).** Any item whose deadline falls within the next 2 hours, or has passed earlier today, moves into step 1 ("Due now"), whatever its step, and is sorted there by due time. | The work plan orders the day by consequence and speed, but a deadline always wins: an item due at 18:47 in step 5d can't wait behind items due at 22:00 in step 5b. ✓ (step 1 holds 3 items at 07:45, 29 at 17:30, 60 at 18:40 if nothing was done) |
| D-13 | **Approved by Max (6 Dec).** A deadline bar under the top bar on every screen: overdue count (21 work items at 07:45 after I14), the next hard deadline with its countdown, and anything due within 2 hours. It turns critical when a hard deadline is less than 2 hours away. Clicking it filters the worklist. | Deadlines stay in view even when Lena is deep in the batch or the answers view (section 10.5). |

### 4.3 Decisions on the panes and Lena's database (with Max, 6 Dec, evening)

Max described the app; Claude proposed refinements with reasons; Max accepted all of them ("genauso machen wir es").

| ID | Topic | Decision | Reason |
|---|---|---|---|
| I1 | Panes | Four tabs at the top: **Overview**, **Claims**, **Activity**, **How it works**. Lena works in Overview and Claims every day. Activity is the record of what was done. How it works is for the assessors and holds the raw data. This replaces the single "Cockpit" page and the separate batch and answer pages (I9). | Max: the Overview shows no single claims, only the summary; the claims are one switch away. Separating "what lies ahead" (Overview) from "what was done" (Activity) lets each page answer one question. |
| I2 | Counting unit | Every count in the app is in **work items** (Vorgänge): 249 = 270 claims minus 21 merged duplicates; 189 from the storm and 60 older ✓. How it works explains the difference (section 16.1). | A duplicate report is one piece of work for Lena, not two, and "done" must use the same unit as the list. |
| I3 | Where Lena's work is stored | **SQLite in the browser.** The pipeline's `kumulus.db` is loaded read-only. Everything Lena does goes into a second database, `workspace.db`, kept in the browser's private file system (OPFS). The Excel files are only imported; the app never writes raw or tool tables. Replaces E2 for all case data; UI preferences stay in localStorage. Section 14.2. | Max: every change to a claim (a message written, on hold, closed, …) belongs in SQLite, and the Excel is never touched again. GitHub Pages can't write to a server, so the database runs in the browser. |
| I4 | Part-to-whole charts | **Segmented bars, no pies:** work status today (open, handled, handed over, on hold, closed) and storm coverage (Teilkasko 84, Vollkasko 77, Haftpflicht 28 ✓). Event type and export status are not charted on the Overview. | One whole in up to 6 parts reads best as a segmented bar (dataviz guidance). Event type (210 of 270 claims are hail) and export status (211 of 270 are `new`) would be one big slice and thin slivers, and they say nothing about today's work. |
| I5 | Activity pane | Yes, as the fourth tab (section 14.6) | Audit trail, undo, the handover when someone else takes over, and the export of `workspace.db` |
| I6 | "Done today" | A work item counts as done today when the step it needs today is recorded in `workspace.db` (section 14.5). "Closed" is a separate number. | One definition for the KPI, the progress bars and the work-status bar |
| I7 | Overview content | KPI strip, the one number, deadline wave per hour, work plan by step, work status, storm coverage, "don't miss" counts, frequent questions, and an AI-draft tile. **Left out:** districts and channels. Charts b, c and d move to How it works. Section 9. | Every element on the Overview leads to an action; explanation belongs on How it works. |
| I8 | Claims pane | List on the left, the case on the right, as Max described, with these refinements: the list is grouped by work-plan step; multi-select and batch approval; the case opens with "what to do" before the history; the reply box is prefilled with the checked suggestion and checked live; concrete handbook actions instead of a generic "forward"; on hold only with a reason and a date; after each action the next case opens, with undo; "Send (simulated)"; keyboard shortcuts. Sections 10 and 11. | Each refinement saves clicks or removes a way to make a mistake (reasons in section 11). |
| I9 | Batch approval and answer once | Modes of the Claims pane (`#/claims/batch`, `#/claims/answers`), not separate pages | The work stays in one place, and Lena never leaves the list. |
| I11 | New data onsite: the clock and where the update runs | **Decided 6 Dec.** The time of new data is part of its file name, e.g. `data/extra/2026-07-14 1100 new messages.xlsx`; the pipeline moves the snapshot to the latest such time, prints it, and `--snapshot` overrides it (P19). Rows later than the snapshot are still reported (P16). Live in the session the update runs on Max's laptop (pipeline and local app, seconds); afterwards a push updates the shared link through CI. The clock slider (D-3) then runs from the new snapshot to the later of Wed 08:00 and snapshot + 24 hours. | Explicit and the same locally and in CI. A typo can't move the clock silently, because the run prints the new snapshot. |
| I10 | Lawyer letters | The handbook names no team for an Anspruchsschreiben, so the case offers "Send to the lawyer (Lena decides)" and no invented forwarding target. | Handbook gaps stay visible (B3). |

### 4.4 Decisions from the final review (with Max, 6 Dec, night)

Claude went through every column of the export and every work item against its status, lane, deadlines and messages, then through the spec against the data. Max approved every point. The pipeline changes are implemented (P20) and tested.

| ID | Topic | Decision | Reason |
|---|---|---|---|
| I12 | Where numbers and switches live | **`prep/config.yaml`**: the case setting (snapshot, calendar), the handbook's numbers (R2 24 h, R3 10 %, R1/R6 €2,000, R7 one working day, rental 14 days) and every decision where the handbook is silent (follow-up after 7 days, unread after 5, stale after 14, unpaid invoice after 7, partial glass out of the batch, do-not-drive first, due-now window 120 min …), each commented with its source. `rules.json` keeps the rules: phrase lists, intents, checks, handbook texts, matching weights. The pipeline merges both on every run and passes the values to the app in the JSON. | Max: decisions such as "remind after 7 days" belong in a config file where they can be turned to 5 or 14 days without touching code. |
| I13 | Do-not-drive first | **Every car that must not be driven (broken glass or water inside, R5) is in step 2, whatever else is open** — storm and older: 46 ✓. The ones with nothing else open come first; the others keep their other points as "Also open: …" in the reasons and in the same reply. Switch: `do_not_drive_first`. Tested: no such car sits in a later step. | Physical risk first (D-2). Older glass claims must not hide in overdue/follow-up while the morning batch runs. |
| I14 | Overdue is never hidden | `next_due` is the **earliest open deadline**; `next_hard_due` is the earliest hard deadline and orders step 1. Overdue at 07:45: **21 work items** (before: 16, because 4 lawyer cases and the rental case showed their later hard deadline). | No deadline may be missed, and an overdue reply is a missed deadline. One overdue number everywhere (Overview, deadline bar, Due tab). |
| I15 | AI reading v2: deadlines and amounts | The reading also lists every **deadline** for the claims team (date and time, with quote) and every **amount in euros**. A deadline only the AI finds becomes a hard deadline "Deadline in the text, found by the AI reading: check it": due today it pulls the case into step 1, later it keeps the case out of the batch. Amounts the reading finds count as known amounts for R1/R6. An inbound text of *anyone* (workshop, lawyer, assessor) without a valid reading keeps the case out of the batch, not only a customer's. | Text deadlines were found only by phrase patterns; a workshop writing "before 3 pm today" in a new wording would have been missed. On the case data the reading and the rules agree on all 5 deadlines and all 5 amounts ✓. |
| I16 | Broken mirror or light | **Out of the batch** until it is clear whether R5 ("broken glass: do not drive") applies; Lena decides per case (8 items move from the batch to step 5b). Switches: `partial_glass_out_of_batch: true`, `mirror_glass_counts_as_broken_glass: false`. Shown on How it works and in the autonomy policy. | The handbook doesn't say; the batch is what the AI may send alone. In doubt, a person checks. |
| I17 | Older claims that stall | To follow-up: an **invoice received and not paid and closed after 7 days** (3 Klarsicht invoices); **`in_review` while Lena's last message says Dekra will get in touch**, treated like waiting on the assessor (14 days; 1 item now, a second one reaches 14 days on Tuesday at 15:11); a **customer silent for 7 days** after Lena's question, read or sent by e-mail (4). Days in `config.yaml`. Follow-up 14 → 22, nothing to do 26 → 18 ✓. | Before, these sat in "nothing to do": Lena had promised a payment or a Dekra visit, or was waiting for an answer that never came. |
| I18 | Edge cases in the app | **On hold never hides a deadline:** a hard deadline today or any deadline within 2 hours pulls the item back (D-12, D-14), and the dialog warns. **A new inbound message after Lena's action reopens the case** ("New message after your reply"). **The clock can't move back behind Lena's last action;** to replay, "Start the morning again". The clock doesn't run by itself, so every action carries the simulated time Lena set (and the real time, shown in Activity). **A rejected policy link** sends the case to "Policy not found: ask the customer", with a reply that names neither car nor plate (the pipeline prepares it for every case with a link to confirm: `link_rejected_reply`, to the contact the customer gave, not the policy's). **"Not the same damage"** on a merged case records Lena's decision; the merged claim then gets its own case on the next pipeline run (P18). **Lena's actions are attached to claim ids as well as the work item**, so they find their case when new data changes which claim is the older one. | Each of these could otherwise break a rule (a missed deadline, a reply to the wrong person) or lose Lena's work. |
| I19 | Scope of R7 | The handbook says "reply to every **new claim** within one working day". The tool applies the same day to **every unanswered customer message** (18 older claims, most of them customers who answered Lena weeks ago). Listed as an assumption on How it works and in the memo. | Customers waiting for weeks are the clearest breach of service; but it is our reading, not the handbook's words. |

### 4.5 Decisions made while building the Claims pane and Activity (M4–M5, 7 Dec, please confirm)

| ID | Topic | Decision | Reason |
|---|---|---|---|
| I20 | What the batch promises | Batch approval lists what every reply has from the pipeline (`summary.batch`; labels in `rules.json` `lanes.batch_criteria`, tests in `build/batch.py`): a policy from the export or linked by at least two identifiers, cover for hail, no glass or water, no mirror or light, nobody hurt and no call asked for, no open question, every check passed, every text read by the AI, no contradicting sources. 58 of 58 for each ✓; 5 of 58 merged from repeat reports. | The sentence on the screen is the pipeline's gate, counted. If a criterion stopped holding for one reply, a test fails. |
| I21 | Taking a reply out of the batch | Unticking a row in batch approval takes the reply out **for this window only**: it shows as "Needs you" with the chip "out of the batch" until Lena ticks it again or sends it from the case. Nothing is written to `workspace.db`. | It is a way of working through the batch, not a decision about the case. A reload starts with the whole batch again. |
| I22 | Answer once | Approving an answer fills the open part of that type in every prepared reply. The filled reply is derived when it is shown (nothing is copied into the replies), so undoing the approval brings the parts back. The editor shows the live check of the draft in every reply it fills: how many would be ready, still need Lena, or be blocked, each flag with its replies. An answer can be approved even if some replies then carry a warning; a reply with a block flag still can't go out. Texts Lena wrote herself keep her words; the case offers "Fill in the approved answer". | One decision for many customers, while every reply is still checked as the text that would go out. |
| I23 | "Please call me" | The call guide comes first and links to step 5d; the short written answer ("I'll call you …") can be used as well. | A do-not-drive message (step 2) to a customer who asked for a call should not wait for the call. This changes 12.2. |
| I24 | The reply as it stands | One rule for "the reply now" in the list, the batch and the case: Lena's own text, else the prepared text with the approved answers, each judged by its own check (the pipeline's flags while the text is unchanged, the live check otherwise). Sending selected rows sends that text. | Without it, sending from the list would have sent the prepared text even after Lena edited it. |
| I25 | Undo in Activity | An action can be undone while nothing later on the same case stands; an approved answer while no later approval of the same question type stands. A batch can be undone as a whole from its filter. | Undoing an action under a later one would leave the record in a state Lena never saw. |
| I26 | Grouping tabs (revises D2; the tabs are superseded by I30) | Three tabs instead of six: **Work plan**, **Due** and **Questions**. A tab must change what Lena does next with the whole group: the work plan is the order of the morning, Due is the safety net for deadlines (sorted by due time, the most overdue first, whatever the sort menu says; the sort menu gives way to "Sorted by due time"), Questions holds only the cases with an open question (answer once, call list). Channel, cover and district become filters; the place with many storm cars is named once on the Overview (`on_site_assessment_min_cars` in config.yaml) with a link to its cases. Outside the work plan every row shows its step ("Step 3"). | Max, 7 Dec: "what is the added value of grouping by channel, cover or district?" None of the three changes the next action; six tabs times four sorts made orders that looked random (the Due tab sorted by step first). |
| I27 | Three logic fixes (7 Dec) | (1) **R7 in every lane:** an open reply deadline always gets a prepared customer reply, whatever the lane (`triage/messages.py`); before, only some lanes had a reply, so the 4 lawyer cases (step 5e) showed an overdue R7 and "nothing to send". When a lawyer wrote for the other side, the next step is a slot for Lena (`rules.json` `next_step_when_lawyer`) instead of "we will contact the other driver's side". (2) **A thank-you is not a request:** the ask-again checks ignore the clause that acknowledges what arrived (`checks.acknowledges_receipt`), in Python and in the live check alike; no flag on the 213 AI drafts changed, the false alarm on "Thank you for sending the sketch" is gone. (3) **The status says why:** `replyNeeds` returns the status with its reasons; the list shows the status, the case banner the reasons and the required actions still open (`requiredActions`), so "Ready" never hides a Dekra request still to send. | Max, 7 Dec: fix the cause, not the one case. |
| I28 | Lena's input and the live check (7 Dec) | (1) **A slot isn't customer text:** the checks read the text around a [[LENA]] slot, not the hint inside it (pipeline and live check); the hint in a mobility slot had raised a MOB flag on 14 replies. (2) **The mobility hint follows the policy** (`replies/texts.py` `MOBILITY_HINTS`): no mobility cover, or cover that doesn't pay while the car can be driven, each with a suggested answer; the not-covered hint keeps its wording, so the 44 Claude texts stay valid. (3) **A rental-car offer is judged against the facts:** MOB flags only a sentence that offers a rental car the policy, the cover or the car's state doesn't back (`checks.rental_refused`, `rental_condition`); a refusal or a correct offer is fine. On the 213 AI drafts one MOB warning goes, on a draft RENTAL_UNLIMITED still blocks. (4) **The screen:** the slots are cards under "Your input is required (n)": the customer's question, a note, the suggestion already in the field, "Put into the reply". The live check has two groups with a sentence each, "Can't be sent yet" and "Please check", and names every rule in words. | Max, 7 Dec: "not intuitive; what is Quality, what is MOB?" |
| I29 | Structure first, then judge (7 Dec) | The pipeline works in two stages (section 5.6). **Stage A** (`facts/`) turns the rows of each damage event (claims, policy, messages with their files, calls, AI drafts, the AI reading, Lena's work) into one structured record, the **case facts**; everything read out of a text happens there (the phrase lists of `rules.json` and the AI reading), each fact with its message and the words that state it. **Stage B** (`deadlines/`, `triage/`, `consistency/`, `handbook/`, `replies/`, the check context) decides on the case facts alone: no access to the export, no search in a customer's text. "Dekra or not" (R6) is one `if` on the largest amount the case facts list. The facts are stored: `facts` per work item in `kumulus_data.json` and the table `tool_case_facts` (one row per work item and section). A test scans Stage B for any access to the export or a text. Checks of an outgoing text (`checks/`) read that text, because the text is what they judge. | Max, 7 Dec: "The first step must transfer messages, claims and policies into a structured format; deciding and judging happens on that format. This architecture is important and shows clean work." Before, the deadline detectors, R6, the follow-up rules, the reply wording and three consistency checks still searched the texts themselves. |
| I30 | One list (7 Dec, revises I26) | The Claims list has no tabs: one list, the **work plan**. Its steps put first what goes wrong if it waits (the deadline of the day, the car that must not be driven, the customer already waiting too long), then the most customers per minute (the batch, answer once), and the clock sorts inside each step (10.3). The tab **Due** showed the same 249 cases by deadline: everything due in the next 2 hours or with a hard deadline today is already pulled into step 1 (D-12, D-14), the sort menu has "Due time", and the deadline bar's **"21 work items overdue" now opens the list filtered to those cases** (`?due=overdue`; the Overview's tiles use `overdue` and `next_24h`). The tab **Questions** was a tool for one task: "Answer once" in step 5b groups the cases by question type and fills every reply with that question, whatever its step. In the list, the policy link is a chip next to the claim id only where the tool made it ("Linked by tool", "Link to confirm", "No policy"), and the reply is one column of marks: channel, origin (Claude, template, Lena, her text resent) and the number of parts to fill in; "Why here" gets the room. | Max, 7 Dec: "do we really need the three tabs? why not one list clustered by urgency?" Pure clock order would put the 46 do-not-drive messages (R7 due in 10 to 14 h) behind a follow-up 20 days overdue and scatter the 58 batch replies, so the urgency is the work plan's; the tabs only showed every case in three places. |
| I31 | The case view in the order of the work (7 Dec) | Top to bottom: the head with the status (and "First the n required actions below"), **Required actions** as numbered rows (who it goes to, why, a dark button: internal messages and Dekra before the customer), the **reply** as the next number, **If needed** in a light card, then the evidence **folded to one line each**: "Why it's here" (step), "Handbook rules" ("4 to do · 1 fine · 6 don't apply"), "History" (messages, calls, the last one's time), "Policy, linking and documents". Every to-do stands once. The handbook rules show the **rule's own result for the case** (`case_status`, `case_why` in the ledger and in `tool_rule_checks`); a pending AI draft that breaks a rule is named at the reply ("AI draft DR-70640 isn't used: it breaks COVER and R2") instead of a red "violated" over a case whose reply is ready. Helper sentences that repeated on every case are gone. The case uses the pane's whole width and reads top to bottom, one card under the other (Max, 7 Dec: "use the space", then: one under the other reads more easily than side by side; a first version capped the column at 760 px and left the pane's sides empty, a second put the evidence next to the work from 1100 px). From 1100 px (the 1920 and 2560 px screens) "Why it's here" and the handbook rules start open; narrower, they are folded. A card Lena opens or closes stays so (UI preference). Required buttons are dark and read "Send to …" (Max, 7 Dec). | Max, 7 Dec: the right pane is better but not right yet; keep the boxes. Before, the buttons stood under the reply although step 1 says "internal handover first", "Send to Dekra" appeared four times, and "Violated (2)" stood in red under "Ready". |
| I32 | A late payout is a customer waiting too long (7 Dec) | A payout Lena promised that is late is step 3 "Customers waiting too long", not follow-up (`triage/lanes.py`; switch `late_payout_waits_too_long` in config.yaml). Its reply says what was promised and when, with a slot for what happened to the transfer, and asks Lena to check the payout first (`replies/older.py` `late_payout_reply`). Claude doesn't write this reply (B2 stays 13 overdue replies): its one open point is Lena's to say (`answers/targets.py`). The 3 payouts (6, 14 and 20 days late) move from step 6 to step 3: step 3 has 15, step 6 15; 158 need Lena, 33 nothing today. | Found with Max, 7 Dec: the deadline bar said 21 overdue, step 3 showed 12; the payout 20 days late sat at the bottom of the list. |
| I33 | Step 1 sorts by the Due column (7 Dec, revises 10.3) | Inside step 1 the earliest open deadline comes first, the one the Due column shows, so an overdue one leads: Tom Clarke's reply (R7, due 00:00, overdue by 7 h 45 min), then the Reparaturfreigabe at 12:00, then the Personenschaden handover at 17:12. Before, step 1 sorted by its hard deadlines (12:00, 17:12, 23:59) while the column showed the earliest deadline of any kind, so the list looked unsorted. The sort and the column now use one function (`dueOf` in `web/src/domain/steps.ts`, the earliest deadline Lena hasn't met), in every step. The other steps keep their order: overdue before due, then attention, then due time. | Max, 7 Dec: "why does 'overdue by 7 h 45 min' stand below 'in 4 h 15 min'?" |

---

## 5. Architecture

### 5.1 Overview

```
   data/ (the sheet as received, only ever imported)        prep/claude/*.json
   Claims Export .xlsx (+ data/extra/*.xlsx) ─────┐          (Claude texts, AI readings: committed, checked)
                                                  ▼                         │
                     ┌──────────────────────────────────────────┐           │
                     │ prep/  kumulus_prep (Python, deterministic)│◄──────────┘
                     │ import → kumulus.db (raw_*, unchanged)     │◄── prep/rules.json (rules, phrase lists)
                     │ link, merge, signals, deadlines, checks,   │◄── prep/config.yaml (numbers, switches)
                     │ lanes, suggested replies → tool_* tables   │    .env (optional, never in git):
                     └──────────────┬───────────────────────────┘    only for the scripts that call a model
                                    │ kumulus_data.json  +  kumulus.db
                                    ▼
   ┌──────────────────────────────────────────────────────────────────────────────────────────────┐
   │ web/  React + TypeScript, static build (Vite), ECharts                                        │
   │   main thread: Overview · Claims · Activity · How it works; simulated clock; live checks      │
   │   database worker (SQLite WASM): kumulus.db read-only  +  workspace.db read-write (OPFS)     │
   │   Lena's work → workspace.db only (messages, handovers, on hold, closed, links, answers)      │
   └──────────────────────────────────────────────────────────────────────────────────────────────┘
                                    ▼
                     GitHub Pages: https://econlabs.github.io/Kumulus/

   GitHub Action on every push: pytest → pipeline → vitest → vite build → deploy (when public)
```

### 5.2 Principles

1. **One brain.** Python decides links, duplicates, lanes, deadlines, checks and suggested texts. The app renders, sorts, groups, re-evaluates what depends on the clock (due states, countdowns, the one number) and checks the texts Lena edits.
2. **No AI at runtime.** Claude-written texts are files in the repo, checked like everything else.
3. **One set of rules for both languages.** The phrase lists live only in `rules.json` and travel inside the JSON. TypeScript ports only the logic. A parity test runs on every text the pipeline checked.
4. **Deterministic.** The same input always gives the same JSON. xlsx, CSV and the raw upload give identical output (tested).
5. **Nothing secret in the browser.**
6. **Time is a parameter.** Snapshot plus simulated "now". The viewer's own time zone never shifts a deadline (sections 7.3 and 14.3).
7. **Structure first, then judge (I29).** Stage A reads the export and every text once into the case facts; every decision reads those facts. A judge never opens a message to look for a phrase.
8. **Data in, work out, never mixed (I3).** The Excel files are only imported. `kumulus.db` is the pipeline's; the app opens it read-only. Everything Lena does is recorded in `workspace.db`, append-only, with the simulated and the real time. A view puts both together where the screen needs them (for example the message history).

### 5.3 Repository layout

```
Kumulus/
├── README.md               overview, status, quick start
├── SPEC.md                 this document
├── CLAUDE.md               rules for Claude sessions in this repo
├── .env.example            placeholder keys for the optional answer script (M2)
├── data/                   the case files as received + README (hashes, tabs)
├── docs/
│   ├── assignment.md       the case text
│   ├── handbook.md         the handbook as plain text
│   ├── memo.md             (M8) the one-page memo
│   └── worklog.md          (M8) record of how we worked, tools used
├── prep/
│   ├── kumulus_prep/       packages: util, store, read, linking, signals, facts (Stage A), deadlines, checks,
│   │                       replies, triage, consistency, handbook (Stage B), build; modules loader, history,
│   │                       paths (each with a docstring)
│   ├── claude/             message_readings.json, reading_prompt.md (P17); claude_answers.json, prompts/answers.md (P5)
│   ├── rules.json          the rules: phrase lists, intents, checks, handbook texts, matching weights
│   ├── config.yaml         numbers, switches and the case setting, commented with their source (I12)
│   ├── tests/              pytest
│   └── output/             generated, git-ignored
├── web/                    (M3) the app
│   ├── public/data/        generated by CI or `npm run data`, git-ignored
│   ├── src/
│   │   ├── domain/         types, time, steps, sorting, grouping, alerts, metric, progress, placeholders, checks
│   │   ├── db/             database worker (SQLite WASM), workspace schema and migrations, typed queries
│   │   ├── state/          UI state (Zustand), selectors over the data and the workspace
│   │   ├── components/     UI building blocks
│   │   ├── charts/         ECharts wrapper, theme, the Overview charts and the How it works charts
│   │   ├── pages/          Overview, Claims (list, case, batch mode, answers mode), Activity, HowItWorks
│   │   └── styles/         tokens.css, global.css
│   └── tests/              vitest + Playwright
└── .github/workflows/ci.yml
```

### 5.4 Runtime

The browser loads `index.html` and the JS bundle, then fetches `data/kumulus_data.json` (228 KB gzip ✓) and starts the database worker. The worker loads `data/kumulus.db` read-only into memory and opens `workspace.db` from the browser's private file system (OPFS), creating it on the first visit. Load sequence: fetch, then check `meta.schema_version`, then open both databases and check that the workspace belongs to this data (section 14.2), then build indexes (work item by id, claim to item), then render. If loading fails, the app shows what went wrong and the command that fixes it.

### 5.5 Technology choices

| Concern | Choice | Reason |
|---|---|---|
| UI | React 19, TypeScript strict | Standard and typed. The data contract is checked at compile time. |
| Build | Vite | Fast, static output, base path per environment |
| Charts | Apache ECharts (tree-shaken imports, SVG renderer) | Timelines, Sankey, tooltips, crisp text |
| Table | TanStack Table + TanStack Virtual | Grouping, sorting, row selection, virtual rows for the raw data |
| Accessible primitives | Radix UI (tooltip, tabs, dialog, popover, slider, checkbox, collapsible) | Keyboard and screen-reader behaviour built in; we own the look |
| Lena's work | SQLite WASM (`@sqlite.org/sqlite-wasm`, the SQLite project's own build) in a Web Worker, VFS `opfs-sahpool` | Real SQLite in the browser, persistent across reloads. `opfs-sahpool` needs no COOP/COEP headers, which GitHub Pages can't set; the price is one tab at a time (section 14.2). |
| UI state | Zustand; only preferences (tab, sort, filters, open sections) persist, in localStorage | Small and explicit. Case data never lives here (I3). |
| Routing | React Router, hash router | Deep links on GitHub Pages (D-5) |
| Styling | CSS Modules + `tokens.css` custom properties | D-4 |
| Fonts | Source Serif 4 (headings) and Raleway (interface), self-hosted via Fontsource | Section 17.5. No external font CDN. |
| Icons | Lucide | Consistent 1.5 px stroke, MIT |
| Tests | Vitest, Testing Library, Playwright | Unit, parity, component and screenshot tests |
| Lint | ESLint (typescript-eslint), Prettier | |

Versions are the current stable ones at build time, pinned in `web/package-lock.json`.

---

### 5.6 Two stages: the case facts, then the decisions (I29)

```
 raw_* (unchanged)     Stage A: structure (facts/)                     Stage B: judge
 claims, policies ──►  one record per damage event, the case facts ──► deadlines/   from the statements and times
 messages + files      case       ids, event, storm, statuses, intake form            in the facts
 calls + transcripts   customer   what the customer told us (signals/:  triage/     situation, lane, messages,
 AI drafts                        phrase rules + AI reading)                        actions, screen fields
 AI readings           lena       Dekra commissioned, paid and closed,  consistency/ 16 comparisons of facts
 Lena's work (P18)                payout promises                       handbook/   R1–R7 on the facts:
                       workshop   approval requests, assessor's figure              R6 = one if on max(amounts)
                       lawyer     claim letters, the driver named        checks/     context of a text from
                       rental     rentals, ready date                                 the facts
                       amounts    every amount stated, with its words
                       reading    what only the AI reading found
                       mentions   brands and plates the customer named
                       records    the rows themselves, each message with
                                  its files and what was read in it
```

Every fact keeps where it comes from: the message id, the time and the words (`quote`). Stage B gets the case facts of one case (`judge_case(facts, rules, cal, now)`) and nothing else; the test `test_stage_b_reads_only_the_case_facts` fails if a judge reaches the export or searches a text. The phrases Stage A reads with are in `rules.json` (`signals`, `deadline_patterns`); the AI reading is a committed file (P17). What the case facts hold, per section, is in `facts/__init__.py`; the exported part in `web/src/domain/types.ts` (`CaseFacts`).

Outputs: `work_items[].facts` in `kumulus_data.json` (the customer section is the item's `signals`, the policy its `policy`, the records its `timeline` and `policy_matches`, so nothing is copied twice) and `tool_case_facts` in `kumulus.db`, one row per work item and section (249 × 8).

What changed with I29 besides the structure: an amount the data states always counts for R1 and R6. Before, the amounts were collected from the deadlines, so an amount dropped out when Lena met its deadline (in the sample workspace, the lawyer's €4,767 then came only from the AI reading of the same letter) and a payout promise only counted while the claim was `payout_pending`. On the case data the output is otherwise unchanged, compared value by value for the plain run and two workspace runs; the amounts the AI reading found moved from `signals.amounts_read` (read by nothing else) to `facts.reading.amounts`. The JSON grows by 19 KB gzip (334 to 353 KB).

## 6. Build, CI and hosting

### 6.1 Local commands

```bash
# pipeline
cd prep && pip install -r requirements.txt
python -m kumulus_prep --input "../data/Kumulus - Claims Export 14 July 2026.xlsx" --out output
python -m pytest -q

# web (M3)
cd web && npm install
npm run data        # runs the pipeline and copies kumulus_data.json and kumulus.db to web/public/data/
npm run dev         # http://localhost:5173
npm test            # vitest (domain, parity, components)
npm run e2e         # Playwright screenshots at 1440 × 900
npm run build       # web/dist
```

### 6.2 CI

One workflow, three jobs (full YAML in appendix B):

1. **pipeline:** Python 3.13, `pytest`, then the pipeline. The JSON is uploaded as an artifact. This job exists already and runs on every push.
2. **web** (M3): Node 22, `npm ci`, typecheck, lint, vitest including the parity test, then `vite build` with `BASE_PATH=/<repo>/`. On `main` the site is uploaded as the Pages artifact.
3. **deploy** (M7): only on `main` and only when the repository is public (D-7), using `actions/deploy-pages`.

### 6.3 Base path

GitHub Pages serves project sites under `/<repo>/`. `vite.config.ts` reads `BASE_PATH` (CI sets it from the repo name), so a rename of the repo doesn't break the site. Data is fetched relative to `import.meta.env.BASE_URL`.

### 6.4 Going public (M7)

1. Decided on 6 Dec: public now, for testing.
2. Settings → General → Change visibility → Public.
3. Settings → Pages → Source: "GitHub Actions".
4. Re-run the latest workflow on `main` (or push). The deploy job now runs, and the site is at `https://econlabs.github.io/Kumulus/`.

**Since 7 Dec (Max):** deploying and checking are two workflows. `deploy.yml` runs on every push to `main`: it builds the data and the app in one job and publishes them, live about a minute after the push. `checks.yml` holds every check (pipeline tests, the AI reading file, typecheck, lint, unit and end-to-end tests) and runs only when started by hand (Actions → Checks → Run workflow), when Max asks for it. A push to `dev` runs nothing. The price: a broken state reaches the public site unchecked.

Alternative if the case material should stay private: keep this repository private and publish only the built site (`web/dist`) to a second, public repository with Pages, or host on a service that deploys from private repositories. Section 20, risk 2.

### 6.5 Later: Docker

A `Dockerfile` that serves `web/dist` with nginx is about ten lines. It is out of scope now (A2).

---

## 7. Data contract and pipeline changes

### 7.1 Files

| File | Written by | Read by | Committed |
|---|---|---|---|
| `prep/claude/message_readings.json` (P17) | Claude in the chat (B2), or `python -m kumulus_prep.read` via API (B1) | pipeline | yes |
| `prep/output/kumulus.db` (P16) | pipeline: raw import + results | pipeline; the app (read-only, copied to `web/public/data/`); anyone with a SQLite viewer; offered for download in the app | no (built in CI) |
| `workspace.db` (I3) | the app: everything Lena does | the app; the pipeline later (P18); anyone after "Download my work" | never (lives in each browser's private file system) |
| `prep/output/kumulus_data.json` | pipeline | app | no (D-6) |
| `prep/output/report.md` | pipeline | memo, humans | no |
| `prep/claude/claude_answers.json` (P5) | Claude (in the chat session), or `python -m kumulus_prep.answers --generate` | pipeline | yes |
| `prep/config.yaml` (I12) | Max, by hand | pipeline (merged into the rules, passed to the app in the JSON) | yes |
| `.env` | Max | `kumulus_prep.answers --generate` and `kumulus_prep.read` only | never |

### 7.2 `kumulus_data.json` (schema version 1)

| Key | Content | Used for |
|---|---|---|
| `meta` | snapshot 07:45, workday start, handler, storm, rules version, generator; P1 adds `schema_version`, `data_version` | clock, state key |
| `rules` | handbook texts (R1–R7, MOB, covers), thresholds and switches (from `config.yaml`, I12; the raw file in `meta.config`), autonomy policy, lanes, coverage logic; P6 adds `checks` and `intents`, P7 adds `glossary` | tooltips, live checks, How it works |
| `summary` | queue clean-up, lane counts, storm coverage, pending-draft flag counts, suggested-reply stats, question clusters, Lena baseline | tiles, charts |
| `deadlines` | 28 deadlines with work item, lane and customer ✓ | timeline markers |
| `work_items` | 249 items in pipeline order (`rank`) | worklist, detail |
| `claims` | 270 claims keyed by id, each with `work_item_id`, `duplicate_of` and `policy_match` | intake chart, raw view links |
| `policies` | 249 policies keyed by id | detail |
| `orphan_messages` | how each of the 11 unlinked messages was linked | detail, How it works |
| `lena_history` | per handled draft: Lena's action, our verdict, flags, what her edit removed | evidence tile, How it works |

A work item carries: ids (master and duplicates), storm flag, event, opened time, intake channels, statuses, location, coverage check, reply channel, signals (glass, water, injury, documents, questions, dates, frustration…), deadlines and `next_due`, lane, reasons, open questions, customer, headline, coverage line, tags, actions, AI drafts with flags and verdict, suggested messages with check and approval mode, attention score, policy matches, policy and timeline (messages, drafts, calls with transcript). Since I29 every item also carries `facts`, the case facts the pipeline decided on (section 5.6). The complete TypeScript types are in `web/src/domain/types.ts` (appendix A1). The web tests read the real JSON through these types, and all their assertions pass ✓.

### 7.3 Time handling

All timestamps are Europe/Berlin wall-clock strings without an offset (`2026-07-14T08:00`), as in the sheet. The app maps them to "wall-clock minutes" with `Date.UTC` and formats with `timeZone: 'UTC'`, so a viewer in New York sees the same 18:34 as one in Munich. 13–15 July has no daylight-saving change, so no offset is needed.

### 7.4 Pipeline changes for the app (milestone M2)

| ID | Change | Why | Test |
|---|---|---|---|
| P1 | **Implemented 7 Dec** (`build/versions.py`). `meta.schema_version = 1`. `meta.data_version` = first 12 hex characters of SHA-256 over every imported file (its hash in `import_log`), the merged rules (rules.json + config.yaml, by content), every readings file and `claude_answers.json` | The app refuses unknown schemas. Saved state is keyed by data version, so a new export (onsite) starts fresh. | version changes when rules, config or readings change |
| P2 | **Implemented 7 Dec.** `rules.json → lanes.order = [today, safety, overdue, batch, review, follow_up, no_action]` (D-2); `rank` follows, review in the order of its sub-steps | The work plan | first 3 ranks are today, ranks 4–49 safety (I13: simple ones first; 46 items including older glass) |
| P3 | **Implemented 7 Dec** (`triage/sub_lanes.py`). `work_items[].sub_lane` for review items (precedence D-10), counts in `summary.lanes.review.sub_lanes`, order, precedence and labels in `rules.json → lanes.review_sub_lanes` | D5 | 49 / 20 / 18 / 4 ✓ (after I13, I16) |
| P4 | **Implemented 7 Dec** (`replies/compose.py`). Keyed slots: `[[LENA#<intent>: …]]` for question slots, plus `suggested_messages[].slots = [{key, prompt}]` (`placeholders` stays for compatibility) | Answer once can fill all slots of a type. | slot count by key matches question clusters |
| P5 | **Implemented 7 Dec** (`answers/`, `prep/claude/claude_answers.json`, 60 texts). Merge `prep/claude/claude_answers.json` (section 15.4): check each text, drop it if blocked or stale, set `origin: "claude"` and `handbook_gap`, add answers to `question_clusters[].answer` | B2–B4, B6 | stale hash dropped; block dropped; count report |
| P6 | **Implemented 7 Dec.** Export `rules.checks` and `rules.intents` into the JSON, with `intent_handling`, `matching`, `reading`, `glossary` and `config` (each config key's comment from the file, for the table on How it works) | Live checks use the same patterns (E3) | parity test in CI |
| P7 | **Implemented 7 Dec.** `rules.json → glossary` (20 terms, each with its handbook source) from the handbook ("German terms in the data" + covers + Selbstbeteiligung, Reparaturfreigabe, Dekra, Klarsicht Autoglas), exported | G2 tooltips | every German tag in the UI has a glossary entry |
| P8 | ~~`output/raw_tabs.json`~~ **Dropped (I3):** the raw data view reads the `raw_*` tables of `kumulus.db`, which the app loads anyway. | G4 | row counts 270 / 249 / 583 / 741 / 304 / 40 / 868 from `kumulus.db` ✓ (P16 tests) |
| P10 | **Implemented 7 Dec** (`triage/sub_lanes.py`). Link confidence (D-11): `config.yaml → batch_min_link_confidence: high` (a switch, so it lives in config.yaml, I12). A batch candidate with a medium link goes to review with `sub_lane = "confirm_link"`. Every item with a medium link gets the action "Confirm policy link", and its replies carry the block flag `LINK_UNCONFIRMED` (marked `gate: true`, because it is about the data, not the text) until the link is confirmed (the app lifts it when Lena confirms). `summary.suggested_customer_replies` counts these 11 separately (`gated_until_link_confirmed`), so `with_block_flags` stays 0. | We work with personal data; a wrong link would show someone else's car and plate. | batch 58, confirm link 3, 11 items gated ✓ (after I16) |
| P11 | **Implemented 7 Dec** (`deadlines/record.py`, `build/csv_exports.py`). Deadline provenance, stored per deadline and per claim. Each deadline gets `source = {type: "computed" \| "text" \| "mixed", from: "claims.opened_at" \| "messages.MSG-…" \| "claims.notes", quote}` and a one-line `why` ("R7: claim opened 13.07. 18:37, no reply yet, + 1 working day"). Each claim gets `next_due` with the same fields. The pipeline also writes `output/deadlines.csv`, one row per deadline (work item, claim, kind, rule, due time, hard, source type, source, quote, why), and the raw data view shows it as an eighth tab, "Deadlines". | Max: every claim needs its due time and the reason, computed and stored where anyone can check it. Today the due time and rule are stored, but the source is only implicit for R7. | every deadline has a source; CSV rows = 218 |
| P12 | **Implemented 7 Dec** (`linking/joins.py`, `build/csv_exports.py`, table `tool_joins`). Transparent joins, computed on every run. (1) Every policy link stores its points per identifier: `points = [{identifier: "plate", on_claim: "M-JG 8991", on_policy: "M-JK 8991", points: 2, note: "one character differs"}, …]`, the total, the confidence rule (high ≥ 6, medium ≥ 4, lead over the runner-up ≥ 1 point) and the runner-up with its score. The 201 links from the export get the same breakdown, as a cross-check. (2) Every orphan message stores *all* methods that were tried (claim number in the subject, sender address → policy → claim) and whether they agree. (3) Every duplicate merge stores both claims, channels and times, the shared policy and event date, and why the kept claim is kept (the older one, R4). (4) `output/joins.csv`: one row per join (kind, from, to, method, score, confidence, points, runner-up, status). (5) `summary.joins` with counts per status, including **open**: unresolved claims, unlinked messages and unconfirmed medium links. (6) Invariant tests: every claim, message and policy ends in exactly one state; nothing is silently open. | Max: how we join must be traceable, recomputed before every start, with confidence and score always visible. | 69 + 201 links with points; 11 messages, 8 with two agreeing methods and 3 by sender only ✓; 21 merges; open = 0 now |
| P13 | **Implemented 7 Dec** (`linking/joins.py`, rules.json `districts`). Voice calls: (1) the join call → claim is direct via `claim_id` (40 of 40, no scoring); the pipeline cross-checks the call against the claim and stores the result in the joins (name, plate, phone 40 of 40 equal; captured policy number 9 of 9 equal to the claim's; location 37 of 40 equal, the 3 others differ only in the district name). (2) District aliases in `rules.json` ("Messestadt Riem" → "Riem"), so the district filter doesn't split one place in two (a tab until I26). | The claims tab already carries what the voice agent captured; the calls tab adds the transcript (via `call_id`), the caller's phone for SMS replies and the call time. The cross-check proves the copy is faithful. | 40 calls linked; district Riem holds 41 |
| P14 | **Implemented 7 Dec** (`consistency/`, table `tool_consistency`). Plausibility checks between sources, on every run (Max, 6 Dec: "always check whether the information contradicts itself"). Each check compares two sources for the same fact and stores `consistency = [{check, sources, a, b, result: ok \| conflict \| info, rule}]` per work item, plus counts in `summary.consistency`. A **conflict** adds the reason "Sources contradict: …", makes the item ineligible for the batch and shows both sides with their source; the customer's own latest words win over a form, and Lena decides. The list of checks and today's results is in section 16.3. | Data from a voice agent, forms, customers and the export can disagree. Nothing that contradicts itself may go out unchecked. | counts in 16.3 asserted by tests |
| P15 | **Implemented 6 Dec** (`prep/kumulus_prep/handbook.py`, 3 tests). Handbook ledger per work item: after all tabs are joined and all facts are collected, every rule of the handbook is evaluated for every item and recorded as `rule_checks = [{rule, applies, status: ok \| action \| violation \| not_applicable, why, evidence, source}]`, 11 entries per item (covers, deductible, items inside the car, mobility, R1–R7). R6 becomes an explicit decision per item: a known amount (estimate, assessor, lawyer) over or under €2,000, or "amount unclear → Dekra". | Today every rule is applied, but spread over several modules; nothing shows in one place that every rule was checked for every claim. R6 is decided per event type, not per item. | 249 × 11 entries, none missing ✓; counts in 16.4 and in `report.md` |
| P16 | **Implemented 6 Dec** (`prep/kumulus_prep/store.py`, 6 tests). SQLite store between the export and the pipeline. Every run imports the export **unchanged** into `raw_*` tables (one per tab, plus the README; each row keeps the import it came from in `_import` and its row in that file in `_row`; primary and foreign keys declared; dangling references and conflicts go to `import_issues`, nothing is repaired). The pipeline reads only from these tables and writes its results into `tool_*` tables: policy links with score and evidence, message links, work items and which claims they merge, deadlines, draft checks, the handbook ledger. Views: `v_claim_overview`, `v_open_links`, `v_unlinked_messages`, `v_policies_with_several_events`. New data onsite: a complete new export replaces the export file and builds a fresh database; extra rows go into `data/extra/*.xlsx` (CI appends them in name order) or locally `python -m kumulus_prep --input export.xlsx --append extra.xlsx`. Append adds new rows and never overwrites an existing one (a differing row is logged as a conflict). A message whose `claim_id` names no claim in the data goes to the orphan linking instead of being lost. A sheet the pipeline doesn't know is stored as `raw_<name>` and a new column is added; both are reported, nothing in the file is dropped. Rows later than the snapshot are not used by the pipeline (it works as of 07:45) and are reported as a warning; `--snapshot` moves the clock so the same rules use them. `report.md` and the CI run summary start with the import table and that warning. | Max (6 Dec): the Excel is the input, not the database; the data stays unchanged; joins and integrity become checkable with SQL, and the database file can be downloaded and opened by anyone. | every cell of the export equal in the database ✓; 0 import issues; 0 broken foreign keys; 11 open links (the medium ones); JSON from the database = JSON from the xlsx ✓; append: 2 new rows, 1 conflict kept out, 1 dangling reference logged and the message linked as an orphan ✓; a 10:15 message "windscreen has a crack" is reported at 07:45 and moves the claim to safety at 11:00 ✓ |
| P17 | **Implemented 6 Dec** (`prep/kumulus_prep/read.py`, `prep/claude/reading_prompt.md`, `prep/claude/message_readings.json`, rules.json `reading`, 5 tests). **AI reading of every inbound text** (405 messages with text, 40 call transcripts). Per text one JSON entry: raw text, SHA-256, and the parameters the text states (glass, water inside, drivable, injury, police, frustration, reported before, needs the car, vulnerable, call wanted, full-cover belief, leased, company car, business use, belongings, reply needed, questions by type), each with a verbatim quote. Python checks every entry (allowed values, quote really in the text, text unchanged); an entry that fails is invalid. **Combination:** rules OR reading for everything that raises attention, rules AND reading for what lowers it (no reply needed). **Safety rule:** a inbound text without a valid reading (since I15 also a workshop's, lawyer's or assessor's) never stays in the batch, "no action" or follow-up; it goes to review, a more urgent lane stays. Three question types only the reading can set: `status`, `next_steps` (both answered by the standard reply) and `other` (Lena answers). **B2 now:** Claude read all 445 texts in the chat with the same prompt and parameters and the file was built with `--from-notes`; no API call. **B1 later, as a switch:** `python -m kumulus_prep.read --db output/kumulus.db --missing-only` calls Anthropic or an OpenAI-compatible endpoint (LiteLLM) with `.env` and writes the same file; never in CI or the app. Onsite: `--todo` lists the texts without a reading; their readings go next to the extra file as `<name>.readings.json`. Outputs: `reading` per timeline text, `signals.reading` per item (unread, found only by the AI, disagreements), `summary.reading`, tables `tool_text_units`, `tool_message_readings`, `tool_reading_comparison`, view `v_unread_texts`, report section. | Max (6 Dec): reading free text needs intelligence; rules only catch phrasings we know (the probe: 8 of 11 new sentences wrong). "im Zweifel lieber prüfen lassen": without a reading, a person reads. | 445 of 445 texts valid; findings both 422, rules only 28, reading only 22; 0 lane changes on the case data (the rules were written from these texts); a message "My windshield got cracked" stays in the batch with rules only, goes to safety with the reading and to review without one ✓; API path tested with a stub ✓ |
| P18 | **Implemented 7 Dec** (`prep/kumulus_prep/workspace/`: `schema.sql`, `reader.py`, `resolve.py`, `links.py`, `messages.py`, `case.py`, `summary.py`; rules.json `workspace`; 2 tests). `python -m kumulus_prep --workspace workspace.db`: the pipeline reads Lena's work back in, read-only. Her replies to customers and logged calls count as outbound messages (R7 met); a handover or a message to someone else meets the deadline it names, only where rules.json `workspace.deadline_met_by` allows that action to that party (Personenschaden handover, repair approval to the workshop, rental extension request to the team lead, the lawyer answered (I10), an AI-found text deadline); a confirmed link lifts the D-11 gate, a rejected one leaves the claim without a policy; "not the same damage" makes the claim a case of its own; a closed case needs nothing more; a case on hold waits in follow-up until its date (`on_hold.lane_after` says where it goes back), unless a deadline is due within the due-now window or overdue (I18). A message after Lena closed a case or put it on hold opens it again. Only rows made by the run's snapshot count; later rows, rows whose claims are not in the data and deadline names an action can't meet are listed in `meta.workspace` and the report, never dropped silently. The raw tables stay unchanged; her rows are read from `workspace.db`, never copied into `raw_*`; the workspace file goes into the data version. | Onsite, new data must not undo the morning's work: rebuild `kumulus.db` with the new rows, read the downloaded workspace, and every deadline she met stays met. | a workspace with one sent batch reply: R7 met for that item; an on-hold item stays out of the batch until its date ✓ (plus: undone reply not counted, hold pulled back by an overdue deadline, close reopened by a later message, Personenschaden handover and lawyer answer met, handover naming R7 not applied, confirmed/rejected link, split, unknown claim and later row reported, raw tables identical) |
| P19 | **Implemented 7 Dec** (`build/snapshot.py`). Snapshot from the file names in `data/extra/` (`YYYY-MM-DD HHMM …`): the latest time wins unless `--snapshot` is given; the run prints the snapshot it used; CI passes the same. | The clock must move with new data without a manual step in CI. | a file named `2026-07-14 1100 x.xlsx` sets the snapshot to 11:00; `--snapshot` wins; no time in the name changes nothing |
| P20 | **Implemented 6 Dec** (final review, 7 tests); **extended 7 Dec on `dev2`**: do-not-drive first also for older claims; R1 flags stripped on `resend_of_lena_message`. `prep/config.yaml` holds every number and switch (I12); rules.json keeps the rules and phrase lists. | Final review of 6 Dec, all points approved by Max; safety scope widened on `dev2` | lane safety 46 (25 with more open), lane overdue 12, follow-up 18, batch 58, no_action 18; **deadline overdue (I14) 21** (not the same as lane overdue); AI deadlines and amounts agree with the rules on all 5 texts ✓ |
| P9 | **Implemented 7 Dec.** Net amounts confirmed: the repair-approval deadline says "Both amounts are net (confirmed)" instead of the assumption, and the README assumption 1 is updated | Max confirmed the numbers are net. €3,860 estimate against €3,910 assessor: within 10 %, so Lena may approve (R3). | text check |

---

## 8. Panes and navigation

Four panes, switched with tabs at the top (I1). Lena lives in the first two.

| Tab | Route | What it answers | Who uses it |
|---|---|---|---|
| **Overview** | `#/` | "What lies ahead today, and how far am I?" No single claims, only the summary (section 9). | Lena, every morning and in between |
| **Claims** | `#/claims`, `#/claims/KS-26-104234` | "Which case now, and what do I do with it?" List on the left, the case on the right (sections 10 and 11). | Lena, all day |
| | `#/claims/batch` | Batch approval as a mode of the list (section 12.1, I9) | Lena |
| | `#/claims/answers` | Answer once as a mode of the list (section 12.2, I9) | Lena |
| **Activity** | `#/activity` | "What has been done, by whom, when?" The log from `workspace.db`, with undo, export and the handover (section 14.6). | Lena, a colleague taking over, an auditor |
| **How it works** | `#/how` and its sub-pages: `#/how/units`, `#/how/joins`, `#/how/checks`, `#/how/handbook`, `#/how/reading`, `#/how/evidence`, `#/how/data/:tab` | "Why does the tool say this, and can I trust it?" (section 16) | The assessors |

**Top bar (56 px, on every pane):** the wordmark (cloud glyph, "Kumulus" and "Claims Cockpit") on the left, then the four tabs; the Claims tab carries a count ("158 need you"). On the right: the clock ("Tue 14 Jul, 07:45" with a "Simulate the day" popover containing the slider and quick jumps) and a menu "My work" with "Download my work (workspace.db)", "Load my work…" and "Start the morning again" (reset, with a confirmation that offers the download first).

**Deadline bar (D-13):** directly under the top bar on every pane, for example "21 work items overdue. Next hard deadline: Reparaturfreigabe 12:00, in 4 h 15 min." Details in section 10.5.

**Footer:** "Prototype with synthetic data from the case. Nothing is sent." Links to the repo and the work log appear once the repo is public (H4).

---

## 9. The Overview pane

### 9.1 Purpose and unit

The Overview is what Lena sees when she logs in. It shows no single claims, only what lies ahead and how far she is (I1). Every element on it leads to an action: a click opens the Claims pane filtered to exactly those work items (I7). Explanations and evidence live on How it works.

**Unit (I2):** every count is in work items. 270 claims become 249 work items after 21 duplicates are merged: 189 from the storm and 60 older ✓. "Done" is counted in the same unit as the list.

### 9.2 Layout at 1440 × 900

```
┌──────────────────────────────────────────────────────────────────────────────────────────────────┐
│ ☁ Kumulus Claims Cockpit   Overview  Claims (151)  Activity  How it works   Tue 14 Jul, 07:45 ▾ ≡│
│ ⚠ 21 work items overdue   Next hard deadline: Reparaturfreigabe 12:00, in 4 h 15 min      [Show] │
├──────────────────────────────────────────────────────────────────────────────────────────────────┤
│ Storm customers with a rule-compliant first reply in time   0 of 189   ▕░░░░░░░░░░▏  next 18:34 │
├────────────┬──────────────┬─────────────┬──────────────────┬──────────────────────────────────────┤
│ 249        │ 0 of 249     │ 21          │ 191              │ 3 hard deadlines today               │
│ work items │ done today 0%│ overdue     │ due within 24 h  │ 12:00 · 17:12 · 23:59                │
├────────────┴──────────────┴─────────────┴──────────────────┴──────────────────────────────────────┤
│ Deadlines per hour, Tue 08:00 → Wed 08:00                       ◆12:00     ◆17:12          ◆23:59 │
│ ▁                                                                    ▃▆█▇█▁ ▁▁▁▁▁ ▃▆▂            │
├─────────────────────────────────────────────────┬────────────────────────────────────────────────┤
│ Work plan by step                               │ Don't miss                                     │
│ 1 Due now 3 · 2 Do-not-drive 46 · 3 Waiting 12  │ 46 must not drive · 1 possible injury          │
│ 4 Batch 58 · 5 Judgement 94 · 6 18 · 7 18       │ 1 vulnerable · 38 need the car · 26 want a call│
│ Work status today  ▕████████████████████▏ open  │ 45 frustrated · 11 links to confirm · 4 lawyers│
├─────────────────────────────────────────────────┼────────────────────────────────────────────────┤
│ Storm coverage ▕Teilkasko 84│Vollkasko 77│HP 28▏│ Frequent questions (ranked bars)               │
│ AI drafts: 213 waiting, 0 sendable as written   │ Call 26 · Rental 14 · Can I drive 13 · …       │
└─────────────────────────────────────────────────┴────────────────────────────────────────────────┘
```

Everything fits at 1440 × 900 without scrolling (G1). The clock moves every number on the pane.

### 9.3 The KPI strip

| Tile | Value at 07:45 | Definition | Click |
|---|---|---|---|
| Work items | 249 (189 storm, 60 older) ✓ | `work_items.length` | How it works, "Claims and work items" |
| Done today | 0 of 249 (0 %) | Work items whose step for today is recorded in `workspace.db` (I6, section 14.5); "closed" is shown as a sub-line | Activity |
| Overdue | 21 ✓ | Work items whose earliest open deadline lies before the simulated now (I14) | Claims, "Due" tab, overdue group |
| Due within 24 h | 191 ✓ (131 on Tuesday, 60 on Wednesday before 07:36) | Earliest open deadline within 24 hours of the simulated now | Claims, "Due" tab |
| Hard deadlines today | 3: 12:00 Reparaturfreigabe, 17:12 Personenschaden, 23:59 rental extension ✓ | `hard` deadlines due today, each with a countdown | Opens the case |
| The one number | 0 of 189; first due 18:34 ✓ | Section 13; shown as the hero line above the strip | Section 13 explanation on How it works |

Tile contract (dataviz guidance): a sentence-case label without a colon, the value in semibold proportional figures, an optional sub-line, and an optional meter. No delta arrows, because there is no previous period.

### 9.4 Charts and counts

Each element has a title that states the finding, a tooltip on each mark, a "Show as table" toggle, and never depends on colour alone.

| Element | Question it answers | Data at 07:45 | Form | Click |
|---|---|---|---|---|
| **Deadlines per hour** (chart a) | "When does the work fall due?" The most important chart: the morning looks calm, the evening isn't. | Before 18:00 only 2 deadlines (12:00, 17:12); 18:00–23:59 129 first replies; Wed 00:00–04:59 16; Wed 05:00–07:36 44 ✓. The rental's day 14 at 23:59 is a diamond (its item is already overdue, I14) | Columns per hour from the simulated now to Wed 08:00, stacked into answered in time (good), open (neutral) and missed (critical); diamonds with labels for the hard deadlines; a 2 px accent line for "now" | A column filters Claims to the work items due in that hour; a diamond opens the case |
| **Work plan by step** | "What needs which kind of work?" | Steps 1–7 (section 3): 3, 46, 15, 58, then 5a–5e 3 / 49 / 20 / 18 / 4, then 15 and 18 ✓; the header line "158 need you · 58 in one approval · 33 nothing to send today" ✓ | Horizontal bars in step order (the order carries meaning), each with "x of n done" | A bar opens Claims grouped by that step |
| **Work status today** | "How far am I?" | open 249 at 07:45; then open, handled, handed over, on hold, closed from `workspace.db` | Tall segmented bar, 5 parts at most (I4), with a legend | A segment filters Claims (or Activity for the done parts) |
| **Storm coverage** | "How many get a 'not covered'?" | Teilkasko 84, Vollkasko 77, Haftpflicht 28 ✓ (hail on Haftpflicht is not covered) | Tall segmented bar, 3 parts (I4) | Haftpflicht opens step 5c |
| **The storm: one place** (I26) | "Where could one visit settle many claims?" | 31 storm cars at P+R Messestadt Ost, Riem ✓ (F11; shown from `on_site_assessment_min_cars` = 10 on) | One line under the cover bar, in the same panel (labelled "The storm"); the bottom row is now 4 + 4 + 4 columns so it fits 1440 × 900 | "Show the 31 cases" opens `#/claims?place=…` |
| **Don't miss** | "Where can a mistake hurt someone or escalate?" | must not drive 46 (41 from the storm), possible injury 1, vulnerable 1, needs the car 38, wants a call 26, frustrated 45, lawyer letters 4 (deadlines 17–24 July) ✓; policy link to confirm 11 (D-11) | Count tiles; a number is the chart here | Each opens Claims filtered to that tag |
| **Frequent questions** (chart e) | "Which answer saves the most time?" | Call 26, rental car 14, can I drive 13, flat amount 10, PDR 9, leasing 8, registration document 5, workshop booked out 4, premium 4, holiday 3, drive-in 2, tree 2, cost estimate 1 ✓ | Ranked horizontal bars, one hue; answered types get a check mark | A bar opens answer-once mode for that type |
| **AI drafts** | "Can Lena just send what the AI wrote?" | 213 waiting, 0 sendable as written; 208 checked replies prepared, 58 ready for the batch ✓ | One tile with the top three reasons | How it works, "Why the AI drafts are blocked" |

Every count on this pane comes from `kumulus_data.json` or `workspace.db`; the values at 07:45 marked ✓ are asserted by the web tests.

**Left out, on purpose (I7):**
- **Event type and export status:** one dominant value each (210 of 270 hail, 211 of 270 `new`); they say nothing about today's work. They appear on How it works and in the raw data.
- **Districts** (Riem 41, Isarvorstadt 27 …): they don't change what Lena does; the district filter in Claims keeps them one click away (I26). The one place that matters, 31 storm cars at one address, is a note in the storm panel.
- **Reply channels** (app, e-mail, WhatsApp, SMS): chosen per case automatically; each row shows its channel, and the filter narrows the list to one (I26).

### 9.5 Where the earlier charts went

Chart b (storm intake per hour by channel), chart c (Sankey from 270 claims to the steps) and chart d (why the AI drafts are blocked) explain *why* the list looks as it does. They move to How it works (`#/how/evidence`), together with the queue clean-up and the "checks agree with Lena" evidence. Their content is unchanged (section 16.1).

---

## 10. The Claims pane, part 1: the list

The Claims pane is split in two, as Max described (I1, I8): the list on the left (40 % of the width to start with) and the open case on the right (section 11). Lena drags the line between them to give the list more room, from 30 to 75 % (arrow keys, Home and End move it too; a double-click resets it); the width is kept as a UI preference in localStorage (14.2). The list is already sorted when the pane opens: the most urgent work first, with its due time. A click on a row opens the case on the right; the URL follows (`#/claims/KS-26-104234`), so every case can be linked.

**Why grouped by step and not one list sorted by time (I8):** urgency has two sides, the deadline and the risk. A customer with a cracked windscreen whose first reply is due at 19:00 must still come before a standard reply due at 18:34, because the customer may drive to work with the cracked glass this morning (R5). The work-plan steps (D-2) carry the risk; within a step the time decides; and anything due within 2 hours jumps to step 1 (D-14). So no deadline is hidden by the grouping.

### 10.1 One list (I30; D2 and I26 before)

There are no tabs: the list is the work plan, grouped by its steps, with counts at 07:45 ✓: 1 Due now 3, 2 Do-not-drive messages 46, 3 Customers waiting too long 15, 4 Ready for batch approval 58, 5a Confirm the policy link 3, 5b Open questions and decisions 49, 5c Not covered 20, 5d Calls 18, 5e Lawyer letters 4, 6 Follow-up 15, 7 Nothing to do today 18. Empty steps are hidden; "On hold" comes last, collapsed.

**Deadlines** are a filter and a sort, not a second view of the same cases: the deadline bar's "21 work items overdue" opens the list filtered to them (`?due=overdue`, still grouped by step: 1 in step 1, 1 in step 2, 15 in step 3, 4 in step 5e), the Overview's tiles open `due=overdue` and `due=next_24h`, a column of the day timeline a due hour; the sort menu has "Due time". **Questions** are grouped only to answer them: "Answer once" (step 5b) lists the cases with an open question by question type, the most asked first (Please call me 26, Rental car 14, Can I still drive it? 13, Flat amount 10, PDR 9, Leasing 8, Registration document 5, Workshop booked out 4, Premium 4, Holiday 3, Drive-in assessment 2, Parked under a tree 2, Cost estimate 1), and each row there shows its step ("Step 3"). **Channel, cover and district** are filters (`channel`, `coverage`, `district` in the URL), and `place` opens the cases at one address (the Overview's on-site note, F11).

Each group header shows the title, `x of n done`, and the group's action where one applies: "Approve n selected" (batch), "Answer once" (questions), "Call list" (calls).

### 10.2 Table columns (rows 40 px, tabular figures)

| Column | Content |
|---|---|
| ☐ | Selection. The header checkbox selects every *ready* row in the group: no block flag and no open slot. |
| Status | Icon and label: *Needs you*, *Ready*, *Blocked*, *Done*. Colours from section 17.3. |
| Due | Countdown ("in 4 h 15 min", "overdue by 24 days"), with the exact time on hover |
| Customer | Name, claim id, a "+1 merged" chip for duplicates and, only where the tool made the policy link, "Linked by tool", "Link to confirm" or "No policy" (score and confidence on hover, P12; I30) |
| Damage | Headline, e.g. "Hail: dents on all panels; drivable" |
| Why here | The first reason and rule badges (R1 … R7, MOB); it has the room the link and reply columns took before I30 |
| Reply | Marks, with the words on hover: the channel (app, email, WhatsApp, SMS), the origin (Claude, template, Lena's edit, her own text resent, an approved answer) and the number of parts left to fill in |

The column names stand once, in a row of their own above the first group, and stay at the top of the list while it scrolls; the grey group headers stick right below them (Max, 7 Dec). Next to an open case the row names only the columns that are shown. Done rows fade and sink to the end of their group. "Show done" toggles them. Keyboard: `j`/`k` next/previous, `Enter` open, `x` select, `a` approve (only when ready), `e` edit, `/` search, `Esc` close.

**Multi-select and group actions (I8).** The checkbox column and the group header make the 58 batch replies one approval instead of 58 openings: "Select all ready" in the group header, then "Send n (simulated)" (section 12.1). The same works for "Checked, nothing to do" in step 7.

**After an action, the next case opens (I8).** Sending, handing over, putting on hold or closing moves the row to the end of its group and opens the next row of the same group. An "Undo" link stays in the confirmation for 10 seconds and in Activity for the rest of the day.

**On hold (I8, I18).** An item put on hold leaves its group for a collapsed group "On hold" at the end of the list, showing the date it comes back and the reason. When the simulated clock reaches that date, it returns to its step by itself. An item can't be put on hold without a reason and a date, so nothing disappears silently. **On hold never hides a deadline:** a hard deadline today, or any deadline within the next 2 hours, pulls the item back into step 1 (D-12, D-14), and the hold dialog says so before Lena confirms.

**A new message reopens the case (I18).** If new data brings an inbound message on a case after Lena's last action on it, the case counts as open again and shows "New message after your reply" at the top.

### 10.3 Sorting, in one paragraph (D3)

**Default: urgency.** The list is ordered by four keys, one after the other:

1. **Work-plan step** (section 3): hard deadlines first, nothing-to-do last.
2. **Due state against the simulated clock:** overdue before due in the next 2 hours before later today before tomorrow before later before none. In step 1 the Due column decides instead, the earliest open deadline first, so an overdue one leads: Tom Clarke's reply (overdue since 00:00), then the Reparaturfreigabe at 12:00, then the Personenschaden handover at 17:12 (I33). Everywhere the due time is the one the Due column shows: the earliest deadline Lena hasn't met.
3. **Attention score**, highest first. This is a sum from the signals: possible injury +5, vulnerable customer +3, frustration 0–3 (chased twice, "on hold for forty minutes"), needs the car +1, asked for a call +1, must not drive +1, and +2 for each customer date within 4 days (holiday, "need the car on Wednesday"). In this export it ranges from 0 to 5.
4. **Due time**, then **oldest claim first**.

Lena can switch to **Due time** (earliest deadline across all steps), **Received** (first come, first served) or **Attention** (most fragile customers first). Any sort works with any filter. The sort menu explains each option in one line. Because the due state is computed against the simulated clock, items move up by themselves as their deadline passes. The code is `comparator()` in `web/src/domain/sorting.ts` (appendix A2).

### 10.4 Filters and search

The filter row sits above the table and applies to the whole worklist: status (needs you, ready, blocked, done), tags (glass broken, wants a call, reported twice, plate misheard, needs the car …), channel, coverage, district, flag (from chart d), and the deadline: overdue (the deadline bar), due within 24 hours (the Overview tile) or a due hour (from chart a) (I30). Search covers name, plate, claim id, policy id, e-mail and phone. Active filters show as removable chips, with "Clear all".

### 10.5 Deadlines: where they come from and how none is missed

Every deadline is computed by the pipeline per work item, from all claims, messages and calls of the merged group. Each one carries its rule, its due time, whether it is *hard*, and the message it comes from. The earliest open one becomes `next_due` (I14: also when a later deadline is hard, so an overdue reply is never hidden), the earliest hard one `next_hard_due`, and all of them form the top-level list of 28 ✓. A deadline that only the AI reading finds in a text joins them as a hard deadline "check it" (I15).

| Deadline | Rule | Source in the data | Due time | Date comes from | Items | When |
|---|---|---|---|---|---:|---|
| Reparaturfreigabe | R3 | The workshop's message (approve by 12:00; slot 14 Jul 13:00; next free slot 4 Aug) and the assessor's figure | as stated by the workshop | **text**: the workshop names the time | 1 | Tue 12:00 |
| Personenschaden handover | R2 | The customer's message of 13 Jul 17:12 (cyclist, ambulance) | report + 24 hours | **mixed**: text detects the injury, the rule sets 24 h from the message time | 1 | Tue 17:12 |
| Rental day 14 | MOB | Claim note "Rental: Isar Mobil since 01.07."; the workshop: ready around 22 Jul | end of day 14 | **mixed**: start date from the note, 14 days from the handbook | 1 | Tue 23:59 |
| Lawyer letter | R1 | Anspruchsschreiben "within 14 days" | letter date + 14 days | **text**: the lawyer sets the period; 14 days is the default in `config.yaml` | 4 | 17, 23, 23, 24 Jul ✓ |
| Promised payout | Lena's own promise | Her message "transfer within five working days", status still `payout_pending` | promise + 5 working days | **text**: Lena's own words | 3 | overdue since 24 Jun – 8 Jul |
| First reply | R7 | Claim opened, or the first unanswered customer message | + 1 working day (weekends and holidays from `config.yaml`) | **computed** from timestamps and the handbook rule, no text needed | 208 | storm: Tue 18:34 – Wed 07:36 ✓; 18 already overdue |
| Customer dates (soft) | – | "I need the car on Wednesday", "leaving on holiday on Saturday" | not a deadline; +2 attention | **text**: the customer's words | 10 | Wed 15 / Sat 18 Jul |

**How much falls due when ✓** (each work item counted once, by its earliest deadline):

| Earliest deadline | Items | What it means for Lena |
|---|---:|---|
| Already before today | 20 | 17 first replies overdue (13 customers waiting too long, 4 lawyer cases) and 3 promised payouts |
| Tuesday | 132 | The rental case's first reply (due 00:00, so already overdue at 07:45: with I14 the overdue count is 20 + 1 = 21 ✓), the 2 hard deadlines 12:00 and 17:12, and 129 first replies, almost all due from 18:34 on, after a normal working day. The rental's day 14 at 23:59 is that case's second deadline |
| Wednesday, 00:00–07:36 | 60 | First replies for claims that came in overnight. They fall due *before* Lena starts on Wednesday at 08:00, so in practice they are Tuesday work too |
| No deadline | 37 | Follow-up and nothing-to-do items |

So if "within one working day" means 24 hours (assumption 3 in `prep/README.md`), 212 items need an answer on Tuesday. If it means "by the end of the next working day", the 60 overnight claims could wait until Wednesday evening. The handbook doesn't say which; the tool uses the stricter reading, and the memo names the assumption. Text deadlines are not extra items on top of the 208 first replies: they sit on the same work items (the 3 hard deadlines, for example, belong to items that also have an R7 deadline), and each item counts once.

**Two kinds of deadline.** Only one is computed purely from data fields: the first reply (R7), from the claim's opening time or the customer's message time plus one working day. The claim ids carry no dates, and the export has no due-date column. Everything else needs text: a workshop, a lawyer, Lena herself or the customer names a time or a period, the pipeline finds it with the patterns in `rules.json → deadline_patterns`, and where the handbook sets the period (24 hours for R2, 14 days for the rental) the rule supplies the rest. A new kind of deadline onsite means a new pattern in `rules.json`, not new code.

The only deadline before noon is the Reparaturfreigabe. If it is missed, the workshop drops the slot of 14 July and the next free one is 4 August, three weeks later.

**How nothing is missed:**

1. **Step 1 holds every hard deadline of the day.** The pipeline puts them there, and D-12 keeps doing it in the app as the clock moves.
2. **Within every step, overdue comes first,** then due in the next 2 hours, then later today (section 10.3).
3. **The deadline bar** (D-13) shows the overdue count and the next hard deadline on every screen.
4. **The day timeline** marks the hard deadlines and the R7 waves, and the "now" line shows how close they are.
5. **The Due tab and the Due-time sort** give a pure deadline view at any moment.
6. **The one number counts missed replies,** so a missed R7 deadline shows up as a number, not just a colour.

**The honest limit: the data says *when* things are due, not how long they take.** What the export does contain about time, and why none of it measures effort:

| Data | Values | Why it is not handling time |
|---|---|---|
| AI draft created → Lena sent it (`ai_drafts.created_at`, `sent_at`, 78 sent drafts) | 4 to 240 minutes | Waiting time in her queue, not working time. Discarded drafts have no time at all. |
| Gaps between Lena's sends on one day | median 61 min, at most 11 sends a day | Normal days with 60 claims; she did other work in between. It says nothing about her maximum pace. |
| Voice-agent calls (`voice_calls.duration_s`, 40 calls) | 170 to 240 s | Intake by a bot, not a human callback with explanations. |

So the tool estimates urgency (computed from the data) but not effort, and shows no invented minutes per item. Whether one handler can finish 151 decisions before 18:34 is a staffing question; the work plan front-loads the fast work, and the timeline shows early if the evening wave will be missed. Because every action is logged with its time (section 14.1), real handling times per step would be measured after the first day in production. That is a point for the memo.

---

## 11. The Claims pane, part 2: the case

The case opens on the right, sticky, with its own scroll. **It opens with what to do, not with the history (I8):** with 249 work items, reading every thread from the top costs minutes per case, and the pipeline already knows why the case is here and what the handbook requires. The history is one scroll away.

### 11.1 Sections, top to bottom

**Revised again 7 Dec (I31): in the order of the work, the evidence folded, the boxes kept.** (1) The head: name, claim, the status banner with its reasons and "First the n required actions below", car, policy, cover, next deadline, what has been done. (2) **Required actions**, numbered: each row names who it goes to and why (the deadline it meets, R6's reason, the link's evidence) and has one dark button ("Send to the Personenschaden team", "Send to Dekra", "Confirm policy link", "Send to the lawyer", "Call the customer and log it"); once done it reads "Sent to …, 07:52". (3) The **reply to the customer** with the next number; a pending AI draft that breaks rules is named under it ("AI draft DR-70640 isn't used: it breaks COVER and R2"). (4) **If needed**, light: log a call nobody asked for, not the same damage, hold, close, reopen, undo. (5) to (8) the evidence, each card with a one-line summary: **Why it's here** ("Step 1, Due now"), **Handbook rules** ("4 to do · 1 fine · 6 don't apply", the rule's own result for the case), **History** ("2 messages · last Mon 21:47"), **Policy, linking and documents** ("KV-4672063 · from the export · 0 files"). The case fills the pane, one card under the other in this order (Max: easier to read than side by side); from 1100 px the first two evidence cards start open, narrower they are folded. A card Lena opens or closes stays so. The paragraph below records the first revision of the same day.

**Revised 7 Dec (Max: "the right pane is very full, how do I see what to do?").** Every part is a card of its own. The status (Needs you, Ready, Blocked, Done) is a wide, centred banner under the name with one sentence on what it asks of Lena. "Work status" is now "What has been done" (open reads "Nothing yet"). "Step N: …" is now **Case summary**, with the work-plan step in its subtitle. The handbook check is its own card, **Handbook rules**, grouped under one heading each: Violated, To do, Fine (in green, the rules listed by name), then one grey line for the rules that don't apply. The reply's send button reads "Send to the customer (simulated)" and says that it sends only this reply; what the reply promises stands under "Before you send". The buttons are split into **Required actions** (large, centred, "Do all n", each opens its own prepared message and goes out on its own: handovers, Dekra, the lawyer, a link decision, a call the customer asked for, "checked" in step 7) and **If needed** (log a call nobody asked for, not the same damage, hold, close, reopen, undo). The R7 deadline reads "Reply due (R7)", because many replies are not the first.


1. **Header.** Title and name ("Ms Ursula Popescu"), claim id and merged duplicates, plate and vehicle, the policy id with a link chip ("From the export", or "Linked by the tool, high confidence" with the evidence on hover, e.g. for KS-26-114474: plate, phone and name match the policy), the coverage line with German terms as tooltips, the deadline chip with countdown, and the work status (open, handled, handed over, on hold until …, closed) from `workspace.db`.
2. **Why it is here and what the handbook requires.** Step and reasons, each with its rule badge and the customer's own words. Example from the data (KS-26-117501): Glass broken (R5), "Crack right across the windscreen, from the hail." (WhatsApp, Tue 05:31). Below it the handbook check of this case (P15, section 16.4): violations and required actions first, the rules that are fine collapsed into one line.
3. **Reply.** The reply box is **prefilled with the checked suggestion** (I8), with its provenance badge (template, Claude suggestion, edited by Lena). Lena edits instead of writing from scratch.
   - `[[LENA]]` slots appear as inline fields showing the customer's quote and the hint; an approved answer-once text fills them.
   - The channel and the recipient come from the data (app, e-mail, WhatsApp, SMS for voice claims) and are shown, not chosen.
   - The live check bar says *Ready*, *Needs your input (n)* or *Blocked (n)*, with the reasons (section 14.4).
   - **"Send (simulated)"** is enabled only without block flags and open slots, and for the 11 medium links only after "Confirm policy link" (D-11); when disabled, the reason stands next to it. The label says "simulated", because nothing leaves the prototype (E1).
   - **"Show the AI draft"** opens the Kumulus AI draft next to the reply, read-only, with its problems underlined at the flag's evidence and the rule on hover ("R1: confirms cover before anyone has checked policy and damage"); flags without a text position are listed under it as "Missing". "Discard AI draft" records the decision. (D4, kept as an option so the reply stays the main thing.)
   - Lena may also write a reply of her own in the same box; the same checks apply.
4. **Actions.** Buttons for the steps the handbook fixes, so Lena clicks instead of writing (Max: "Sachen, die deterministisch sind, kann sie einfach anklicken"). Only the buttons that apply to this case are shown, taken from the handbook check, the deadlines and the signals (table 11.2). There is no generic "forward": Lena *is* claims, and the handbook names the real recipients (I8, I10).
5. **History.** Inbound messages on the left and outbound on the right, each with a channel icon, time, read receipt and attachments; Lena's own messages from `workspace.db` marked "Sent by Lena (simulated), 09:12"; calls with the captured fields and a collapsible transcript; the AI drafts and Lena's earlier decisions on them. Under every inbound text, one line shows what the AI read (P17), for example "AI read: glass broken, 'Windscreen has a crack.'", or a warning "Not read by the AI yet, read it yourself".
6. **Policy, linking and documents.** Policy fields, the points per identifier, score, confidence, the runner-up and the plate discrepancy ("reported M-JG 8991, policy M-JK 8991"); open by default when the tool made the link. Documents by type (photos, Gutachten, KVA, Rechnung, Anzeige, Unfallskizze, Wildunfallbescheinigung) with their dates.

At the bottom: "Previous", "Next", and "Undo the last action".

### 11.2 The action buttons

Every button writes one action into `workspace.db` (section 14.1) and, where it produces a message, the message itself. The required actions are dark (primary), the optional ones under "If needed" light; a prepared message to another party always reads "Send to …" (Max, 7 Dec). "Done today" says whether the action completes the step this item needs today (I6, section 14.5).

| Button | Handbook | Shown when | Writes to `workspace.db` | Done today |
|---|---|---|---|---|
| Send (simulated) | R7 and every check | a customer reply is suggested or written | `app_messages` (channel, recipient, text, provenance, check result) + `send_reply` | yes, when the customer reply is the step |
| Send n selected (simulated) | autonomy policy | items selected in the batch group | one `send_reply` per item, sharing a `batch_id` | yes |
| Log call | D-9 | the customer asked for a call, is vulnerable, or Lena chooses to call | `log_call` with a short note; counts as the first reply | yes |
| Send to the Personenschaden team | R2 (within 24 hours) | a person may be hurt | `app_internal` (to the team, text, due 17:12 for KS-26-104111) + `send_internal` | yes, it is the step |
| Send to the workshop (Reparaturfreigabe) | R3 | a workshop estimate and an assessor figure exist; **enabled only if the estimate is at most 10 % above the assessor figure** (€3,860 against €3,910 for KS-26-104234 ✓) | `app_internal` to the workshop | yes (hard deadline 12:00) |
| Send to the team lead (rental extension) | Mobility cover (day 14) | the rental reaches day 14 | `app_internal` to the team lead | yes (hard deadline 23:59) |
| Send to Dekra | R6 | the handbook check says "may exceed €2,000 or cost unclear" and no Dekra report or appointment exists | `app_internal` to Dekra | no, the customer reply stays the step |
| Offer Klarsicht | R5 | broken glass or water inside | makes sure the Klarsicht paragraph is in the reply (adds it if missing) | with the reply |
| Send to the lawyer (Lena decides) | I10 | an Anspruchsschreiben | `app_messages` to the lawyer; never batch | yes, when it is due |
| Confirm or reject the policy link | D-11 | the link is medium confidence | `app_link_decisions`; confirming lifts `LINK_UNCONFIRMED`; **rejecting** moves the case to "Policy not found: ask the customer", with a reply that asks for the policy number and names neither car nor plate (I18) | no, it unlocks the reply |
| Not the same damage | R4, I18 | the case merges two claims | `app_actions` (`split`, with Lena's reason); the case shows both claims separately as "split by Lena"; the next pipeline run (P18) makes the second claim its own case | no |
| Put on hold | – | always | `app_item_state` = on hold, **with a reason and a date (both required)** | yes |
| Close | – | nothing is open on the case | `app_item_state` = closed | yes, and counts as closed |
| Checked, nothing to do | – | step 7, for one item or the whole group | `checked` | yes |
| Reopen, Undo | – | after any action | a new action that cancels the earlier one (nothing is deleted) | removes it |

## 12. Batch approval and answer once (modes of the Claims pane)

Both are modes of the Claims pane (I9): the list stays on the left, grouped for the task, and the right side shows the batch panel or the answer editor instead of a single case. Lena never leaves the list.

### 12.1 Batch approval (D7), `#/claims/batch`

```
┌ Ready for batch approval ──────────────────────────────────────────────────────────────────────────────────────┐
│ 58 standard hail replies. Every check passes, and none needs a decision.                                       │
│ What every one of them has: a policy linked by at least two identifiers, no cover or amount statement, no      │
│ broken glass or water, no broken mirror or light, no open question, duplicates merged into one reply, no       │
│ request for photos the customer already sent, and every text read by the AI. Under the autonomy policy the AI  │
│ may send these alone; today Lena approves the batch.                                                           │
├────────────────────────────────────────────────────────────────────────────────────────────────────────────────┤
│ Samples  [Show 5 others]                                                                                       │
│ ▸ Mr Huber, KS-26-110372 (app). Reported twice, merged. "Thank you for reporting the hail damage to your…"     │
│ ▸ …                                                                                                            │
├────────────────────────────────────────────────────────────────────────────────────────────────────────────────┤
│ ☑ All 58 (by channel: app 31, email 16, WhatsApp 4, SMS 7)          [Send 58 replies (simulated)]              │
└────────────────────────────────────────────────────────────────────────────────────────────────────────────────┘
```

Samples are random, and "Show 5 others" draws new ones. Each sample expands to the full text with its checks. Lena can untick single items in the list on the left; these fall back to their step as "Needs you". The confirmation is "Sent 58 replies (simulated)", with "Undo" for 10 seconds and in Activity afterwards. All 58 are written to `workspace.db` in one transaction with a shared `batch_id`. The mode opens from the batch group header in the list, from the Overview's work-plan bar, or from `#/claims/batch`.

### 12.2 Answer once (D6), `#/claims/answers`

The list on the left is grouped by question type, ordered by count; the right side shows the editor for the selected type. Each type shows:
- the customers' quotes (all of them, collapsible) and how many replies contain the slot
- the basis: a handbook rule (e.g. R5 for "Can I still drive it?", MOB for the rental car) or the badge "Not covered by the handbook – Lena decides" (B3)
- the suggested answer, written by Claude in advance (section 15), editable, with live checks
- "Use this answer in n replies". Approving it fills every open slot with this key (P4) and writes `approve_answer` and the text into `workspace.db` (`app_answers`). Replies Lena has already edited by hand are not overwritten; they show "An approved answer is available" instead.

"Please call me" (26) is answered by a call. The panel shows the call guide first and links to step 5d (Calls); the short written answer ("I'll call you …") can be used as well, so a written first reply doesn't wait for the call (I23).

---

## 13. The one number

**Definition.** The share of storm damage events (189 ✓, with duplicates counted once) whose first response was *rule-compliant* and arrived *in time*:

- **Rule-compliant:** a customer reply sent without any block flag and without an open `[[LENA]]` slot at the moment of sending, or a logged phone call. R7 says "reply", and a call is a reply (D-9). Internal messages and resends of older texts don't count.
- **In time:** at or before the item's R7 due time (24 hours after the report, skipping weekends).

**Display.** "0 of 189" (≥ 48 px, the only hero number on the screen), a meter in three parts (in time, open, missed), and the sub-line "Next due 18:34. 129 due by midnight." ✓

**Behaviour** ✓ (verify run): 0 of 189 at 07:45. After the batch approval at 09:30 it is 58 of 189 (30.7 %). If nothing else happened until Wed 08:00, the result would be 58 in time and 131 missed.

**Why this number.** It joins speed (R7) and correctness (R1–R7) in one figure, and it measures what the customer experiences. It can't be gamed: a fast but wrong reply doesn't count (blocked texts can't be sent), and a correct but late one doesn't count either.

**In production** (for the memo): the same figure from the send log, per day of the Kumul (storm event), with a weekly audited sample of sent replies to confirm that "no block flag" really means "correct". Target ≥ 95 %. Secondary, shown only on How it works: the share of AI drafts sent unchanged (Lena's baseline 38.5 %).

---

## 14. Actions, the workspace database, clock, live checks and the Activity pane

### 14.1 Every action is a row (E1, I3)

Every click that changes a case appends one row to `app_actions` in `workspace.db`: what (`type`), on which work item and claim, the simulated time (the clock) and the real time, the data version it was made on, and the details (`payload`). Where the action produces something, the same transaction writes it to its own table:

| Action type | Also writes | Effect in the app |
|---|---|---|
| `send_reply` | `app_messages`: the outbound text, channel, recipient, provenance, live-check result | Item handled; counts for the one number when it is the first reply (section 13) |
| `send_internal` | `app_internal`: recipient team (Personenschaden, workshop, team lead, Dekra), text, the deadline it answers | Item handed over; the deadline is met |
| `log_call` | `app_messages` with channel `call` and Lena's note | Counts as the first reply (D-9) |
| `approve_answer` | `app_answers`: question type and text | Fills keyed slots (P4) |
| `confirm_link`, `reject_link` | `app_link_decisions` | Lifts or keeps the D-11 gate |
| `hold`, `close`, `reopen`, `checked` | `app_item_state`: state, hold date, reason | Moves the item in the list (section 10) |
| `discard_ai_draft`, `edit_text` | `app_texts`: Lena's current text per item (autosaved while typing) | Keeps her edits across reloads |
| `undo` | nothing new; marks the earlier action and its rows as undone | Nothing is ever deleted, so Activity shows the whole morning |

The log is append-only. The current state of a case is derived from it, and the derived tables are kept in step in the same transaction, so a query never sees half an action.

### 14.2 The workspace database (I3)

**Two databases, two owners:**

| Database | Owner | Opened as | Contents |
|---|---|---|---|
| `kumulus.db` | the pipeline | read-only, loaded from `data/kumulus.db` into memory | `raw_*` (the Excel, unchanged), `tool_*` (links, items, deadlines, checks, readings), `import_log` |
| `workspace.db` | the app | read-write, in the browser's private file system (OPFS) | `app_session`, `app_actions`, `app_messages`, `app_internal`, `app_item_state`, `app_link_decisions`, `app_answers`, `app_texts` (schema in appendix A6) |

The worker attaches `kumulus.db` to `workspace.db`, so views can join both. Example: `v_messages_all` = the imported messages plus Lena's sent ones, which the case history shows (section 11.1).

**Technology:** the SQLite project's own WebAssembly build (`@sqlite.org/sqlite-wasm`) in a Web Worker, so no query ever blocks the screen. The storage layer is the `opfs-sahpool` VFS: it keeps the file across reloads and needs no COOP/COEP headers, which GitHub Pages can't send.

**One tab at a time:** `opfs-sahpool` supports one connection. A second tab detects this through the Web Locks API and opens read-only with the note "Open in another tab. Close it to work here."

**Fallback:** if the browser offers no OPFS (some private windows), the workspace runs in memory, and a banner says "Your work isn't saved in this window. Use Download my work before closing it."

**"My work" menu (top bar):**
- *Download my work* saves `workspace.db`; it opens in any SQLite viewer.
- *Load my work…* opens a saved `workspace.db`, for example on another laptop during the walkthrough.
- *Start the morning again* offers the download first, then starts with an empty workspace.

**New data (onsite):**
- `app_session` stores the `data_version` the work was done on.
- When a new `kumulus.db` arrives, the workspace stays.
- Every action also stores all claim ids of its case (I18). After new data it is attached to the case that now holds any of these claims, even if the case got a new id (for example because an older report of the same damage arrived). Actions whose claims no longer exist are listed in Activity as "not found in the new data"; nothing is dropped silently.
- A new inbound message after Lena's last action reopens the case (I18, section 10).
- With P18 the pipeline reads the downloaded workspace back in, so deadlines Lena met stay met after a rebuild.

**What stays in localStorage:** only UI preferences (tab, grouping, sort, filters, open sections). They aren't case data, and losing them costs nothing.

**What is never written:** the Excel files, `kumulus.db`, and any `raw_*` or `tool_*` table.

### 14.3 The simulated clock (C4, D-3)

"Now" is the snapshot (07:45) plus an offset. The slider runs from Tue 07:45 to Wed 08:00 in 5-minute steps, with ticks for the working day and quick jumps to 08:00, 12:00, 17:12, 18:34 (first R7), 23:59 and Wed 08:00. Moving the clock recomputes due states, countdowns, sort order and the one number immediately, and never changes the action log. The clock doesn't tick by itself, so the walkthrough stays reproducible; every action carries the simulated time Lena set, and Activity also shows the real time. **The clock can't move back behind Lena's last action (I18)**, because the record would otherwise contain replies "from the future"; to replay the morning, "Start the morning again". With new data the range starts at the new snapshot and ends at the later of Wed 08:00 and the snapshot plus 24 hours (I11). The due-now window and every other number come from `config.yaml` (I12).

### 14.4 Live checks (E3)

The TypeScript port (`web/src/domain/checks.ts`, appendix A4) implements every check of `checks/rules.py::check_draft`:

- duplicate
- the three cover checks and items covered
- the two deductible checks
- not covered
- amount
- the five unsupported promises
- mobility
- the R5 checks (no drive warning, no Klarsicht offer, intake conflict, drive warning without glass)
- the R2 checks (injury ignored, fault talk)
- the five "asks again" checks
- unanswered questions
- deferring a hard deadline
- third-party recipient
- tone
- stale wording
- vulnerable customer and callback requested

It adds two new checks: **OPEN_SLOT** (block), so that no reply leaves with a `[[LENA]]` part, and **LINK_UNCONFIRMED** (block, D-11), so that no reply leaves while a medium-confidence policy link is unconfirmed. The patterns come from the JSON (P6), never from a copy.

**Parity result ✓: 0 differences between Python and TypeScript on all 213 AI drafts and all 208 suggested customer replies.** CI repeats this test on every push.

While Lena types, the check runs debounced (150 ms). Inline marks follow the match positions, and the check bar updates. "Approve and send" stays disabled while a block flag or an open slot remains, and the reason is shown next to the button.


### 14.5 "Done today" and the work status (I6)

A work item counts as **done today** when the step it needs today is recorded in `workspace.db`:

| Step | Done today when |
|---|---|
| 1 Due now | every hard deadline due today on the item is met (handover, Reparaturfreigabe, rental request sent) and the customer reply it needs is sent or a call is logged |
| 2 Do-not-drive, 3 Waiting too long, 4 Batch, 5a–5e | the customer reply is sent (no block flag, no open slot) or a call is logged; for 5e the lawyer is answered |
| 6 Follow-up | the nudge is sent, or the item is put on hold with a date |
| 7 Nothing to do today | "Checked, nothing to do" (one click for the whole group), or closed |
| any step | put on hold with a reason and a date, or closed |

"Closed" is a second, separate number: the case needs nothing more at all. A merged duplicate is never counted on its own (I2).

The **work status** of each item is exactly one of: open, handled (reply sent or call logged), handed over (internal handover sent and nothing else due today), on hold (until a date), closed. The segmented bar on the Overview (section 9.4) shows these five; "done today" is everything except open.

### 14.6 The Activity pane (I5), `#/activity`

The record of the day, read from `workspace.db`.

- **Log:** one row per action, newest first. Each row shows the simulated time (and the real time on hover), the work item and customer (a link that opens the case), what was done, the text that was sent or the handover that went out, and the batch it belonged to.
- **Filters:** by action type, by step, by batch, and by "sent to customers" against "internal".
- **Undo** on each row while nothing later on the same case depends on it; an undo is itself a row.
- **Summary:** done today, closed, on hold (with their dates), customer replies sent, handovers sent, calls logged, and the one number at the current clock.
- **Handover (E4):** a short list for a colleague taking over: what is still open by step, what is on hold until when, which hard deadlines are left, and Lena's notes. It can be copied as text.
- **Export:** *Download my work* (the same as in the top bar) and a CSV of the log.
- **Not found in the new data:** after a data change, actions whose case no longer exists (section 14.2).

---

## 15. Claude-written answers and the API key

### 15.1 What Claude writes (B2)

| Set | Count | Content |
|---|---:|---|
| Answer-once texts | 13 | 12 text answers, one per question type, plus a short call guide for "Please call me" (what to cover on the phone). Where the handbook has no rule (flat amount, premium, leasing, registration document, drive-in points, tree, holiday), the answer is marked as a handbook gap (B3). |
| Today | 6 | The customer reply and the internal message for each of the 3 hard deadlines |
| Overdue | 13 | Apology for the wait, confirmation of what the customer sent (police reference, certificate, sketch) and the next step |
| Not covered | 28 | A clear, kind "your Haftpflicht doesn't cover hail damage to your own car", with answers to the customer's other questions in the same text (20 in review, 8 in step 2 with the do-not-drive paragraph) |

All 60 are written and merged ✓: 0 stale, 0 blocked; 7 answer-once texts are marked as handbook gaps.

Everything else keeps the checked template texts.

### 15.2 How (no API call needed)

1. `python -m kumulus_prep.answers --export-context contexts.json` writes the input context per target (customer messages, policy, signals, the handbook rules that apply, the template text) and its SHA-256 hash.
2. Claude writes the texts **in this development session** following `prep/claude/prompts/answers.md`; `python -m kumulus_prep.answers --from-notes notes.json` adds the hashes, checks every text and writes `prep/claude/claude_answers.json`. The prompt and the chat are part of the work record.
3. The pipeline merges them on every run (P5, 15.4); `python -m kumulus_prep.answers --check` reports stale or blocked texts.

### 15.3 Optional regeneration via API (B1, B5)

`python -m kumulus_prep.answers --generate` reads `.env`, calls the configured provider (through `kumulus_prep/llm.py`, shared with the AI reading) with the same prompt, and writes the same file. It is never run in CI or in the app.

```dotenv
# .env.example: copy to .env and fill in. .env is git-ignored.
# Only the prep scripts that call a model read this file: python -m kumulus_prep.answers --generate (P5) and
# python -m kumulus_prep.read (P17). The web app and CI never do.

# "anthropic" or "openai_compatible" (e.g. a LiteLLM proxy)
LLM_PROVIDER=anthropic

ANTHROPIC_API_KEY=your-anthropic-api-key
ANTHROPIC_MODEL=claude-opus-5-5

OPENAI_BASE_URL=http://localhost:4000/v1
OPENAI_API_KEY=your-api-key
OPENAI_MODEL=your-model-name
```

### 15.4 Merge rules (P5)

```jsonc
// prep/claude/claude_answers.json
{
  "prompt_version": "1",
  "written_with": "Claude Opus 5.5 (claude.ai session, 2026-12-0x)",
  "answers": [
    { "key": "question:flat_amount", "text": "…", "handbook_gap": true, "basis": [], "input_hash": "3f9a…" },
    { "key": "item:KS-26-104234:customer", "text": "…", "handbook_gap": false, "basis": ["R3"], "input_hash": "a81c…" }
  ]
}
```

1. **Stale guard:** if `input_hash` differs from the current context hash (because the data changed, e.g. onsite), the text is dropped and the template is used. The report lists it.
2. **Checks:** `check_draft` runs on the text with the item's context. Any block flag means the text is dropped and listed in `report.md`.
3. **Provenance:** merged texts get `origin: "claude"`, `handbook_gap`, `input_hash` and the replaced `template_text`. They replace the template message for that item, or fill `question_clusters[].answer` (with a call guide for "Please call me"). `question_clusters[].open_slots` counts the keyed slots answer once still fills (a Claude text may answer a question in its own words).
4. **Never auto-send:** a Claude text is never batch-eligible. Lena approves each one.

---

## 16. How it works page and raw data view

### 16.1 How it works (G3)

This page is written for the assessors and reads top to bottom. Each numbered part has its own sub-route (`#/how/…`) so it can be linked in the walkthrough.

1. The morning in numbers (findings F1–F11)
2. **Claims and work items** (`#/how/units`, I2): 270 claims in the export; 21 are second reports of the same damage (same policy, same event date, R4) and are merged into the older claim; that leaves 249 work items, 189 from the storm and 60 older ✓. Why the app counts work items everywhere: a duplicate is one piece of work and one reply, and "done" must use the same unit as the list. Shown with the event types (210 hail claims and 10 other types) and the export statuses (211 `new`), which are not on the Overview (I4, I7).
3. **Where the data comes from and where Lena's work goes** (I3): the Excel is imported unchanged into `kumulus.db`; the pipeline writes its results next to it; Lena's work goes into `workspace.db` in her browser; nothing ever writes back to the Excel. A diagram of the two databases and the "My work" download.
4. What the tool does: the pipeline steps, with a diagram
5. The rules: R1–R7, MOB and the covers, with the check that enforces each one
6. **The AI reading of the inbound texts** (`#/how/reading`, P17): what the reading is, how Python checks it, how it is combined with the rules, the comparison table (both, rules only, reading only), and why an unread text never goes out in the batch
7. The autonomy policy: what the AI may send alone and what never (memo question 3). Below it, **the rules we added where the handbook is silent**, each with its switch in `config.yaml` (I12): do-not-drive first (I13), the earliest deadline counts (I14), a deadline only the AI finds is checked by a person (I15), a broken mirror or light stays out of the batch until Lena decides whether R5 applies (I16), follow-up after 7 days for unpaid invoices and silent customers and after 14 days for Dekra (I17)
8. **Evidence** (`#/how/evidence`): the queue clean-up (270 claims → 249 work items: 21 duplicates merged, 69 policies linked, 6 plates corrected, 11 messages linked); the checks against Lena's 91 decisions as a 2 × 2 table, plus which flags her edits removed; and the three charts that moved here from the Overview (I7, table below)
9. The one number and how to measure it in production
10. Assumptions (**R7 also covers every unanswered customer message, not only new claims (I19)**; **a broken mirror or light keeps a reply out of the batch until it is clear whether R5 applies (I16)**; every number and switch with its source is in `config.yaml` (I12), shown here as a table; net amounts confirmed; rental day 1 is the pick-up day; a working day is 24 hours skipping weekends; hail goes to Dekra; a repair invoice ends "do not drive"; texts are English translations; `payout_pending` means not paid yet; **4 photos count as a complete set**: the handbook has no photo rule and Lena never asked for photos herself, the number comes from the AI drafts' "all four sides of the car"; it only changes the wording of the reply — none, "please send photos"; 1–3, a polite "if you can, please also…"; 4 or more, "that is all we need" — never a step, a deadline or a block, because Dekra assesses hail damage anyway, R6; documents are recognised by file name only)
11. What we left out, and why
12. Glossary of German terms
13. The joins, the plausibility checks, the handbook check per claim and the raw data (sections 16.2–16.5)

**The evidence charts** (moved from the Overview, I7; unchanged otherwise):

| Chart | Question it answers | Data | Form and encoding | Interaction |
|---|---|---|---|---|
| **b Storm intake per hour** | "Why does the evening wave hit tonight?" | 210 storm claims by `opened_at` hour and intake channel: app 112, voice 40, email 34, WhatsApp 24 ✓. Peaks 20:00–22:59, second wave 05:00–07:45 | Stacked columns, 4 categorical slots in fixed order, with a legend | Hover. The subtitle notes that R7 makes the same wave fall due 24 hours later. |
| **c Where the work items go** | "What happened to the 270 claims?" | `summary.queue` + lanes | Sankey: 270 claims → 21 merged duplicates and 249 work items → the 7 steps, with neutral grey links and step nodes in status colours with labels | Click a step node to filter the worklist. |
| **d Why the AI drafts are blocked** | "What would have gone out wrong?" | `summary.pending_drafts.flag_counts`: confirms cover 178, asks for photos again 124, unanswered questions 79, deductible ignored 72, no Klarsicht offer 43, glass in 48 h 40, cover the policy doesn't give 34 … ✓ | Ranked horizontal bars, one hue. The label names the flag and the handbook rule it enforces (R1, R5, …). The top 10, with the rest folded into "Other". | Click a bar to filter the worklist to items with that flag. |

### 16.2 Joins (`#/how/joins`, P12)

How every record is connected, in three tables. All values come from the run that built the site, so the page is always as fresh as the data.

| Table | Rows ✓ | Columns |
|---|---:|---|
| Policy links | 270 claims (69 linked by the tool, 201 from the export, cross-checked) | claim, channel, policy, method, **score with a points breakdown** (e.g. plate +4, phone +4, name +2 = 10), **confidence chip**, runner-up, notes (e.g. plate misheard), status (confirmed / needs confirmation / open) |
| Message links | 11 replies to the noreply address | message, sender, subject, linked claim, **every method and whether they agree** (8: claim number in the subject *and* sender address; 3: sender address only) |
| Duplicate merges | 21 pairs | kept claim, merged claim, channels and times, shared policy and event date, reason ("older claim kept, R4") |

What the export shows, joined: the 69 claims without a policy are 31 voice calls, 24 WhatsApp messages and 14 e-mails. 48 of them belong to the 48 policies that have no other claim. The other 21 are the second report of a damage event already in the queue: 17 voice calls (11 with the exact plate, 6 with a misheard one) that came *before* an app or e-mail report of the same car, and 4 WhatsApp messages that came after an app report. R4 keeps the older claim, so in the 17 voice pairs the voice claim stays and the later app or e-mail claim is merged into it. Example: Lukas Huber, M-AX 1743E, calls at 18:37 (KS-26-110372) and reports again in the app at 02:17 (KS-26-116497). 270 claims minus 21 merged = 249 damage events = 249 policies.

A badge in the top bar shows **open joins** (now 0). If a future export brings a claim nobody can link, it appears here as "open", its work item goes to Lena with "No policy could be matched", and the count turns critical.

In the Claims list, a **Link** column shows the confidence chip for every row ("Export", "Tool, high 10", "Tool, medium 4"). In the case view, the policy section is open by default whenever the tool made the link, and shows the same points breakdown.

### 16.3 Plausibility checks (P14)

Every run compares sources that describe the same fact. Results on the export, as the pipeline computes them (`summary.consistency`, `report.md`) ✓:

| # | Check | Sources compared | Result now |
|---|---|---|---|
| 1 | Name, phone, e-mail and plate on the claim against the policy | claims ↔ policies | 6 plates differ (misheard by the voice agent, one character); 0 names, phones or e-mails differ |
| 2 | What the voice agent captured against the claim | voice_calls ↔ claims | name, plate, phone, damage 40 of 40 equal; policy number 9 of 9; location 37 of 40, the 3 others only name the district differently |
| 3 | Intake form against the customer's own words (glass, water, drivable) | intake summary ↔ messages and transcripts | **2 conflicts:** form says "Glass broken: no", customer writes "There is glass all over the seats." The customer's words win and both items are flagged |
| 4 | Event type and date against the storm | claims | all 210 hail claims dated 13 July and opened after 18:20; 1 other claim on the storm day (manoeuvring damage at 17:12, before the storm) stays a non-storm claim |
| 5 | Both claims of a duplicate pair agree | claims ↔ claims | 21 of 21 pairs: same policy, date and event type |
| 6 | Claim status against what has arrived | status ↔ messages | **11** claims say "waiting on customer" although the customer answered (via the noreply address) |
| 7 | Promises against status | Lena's messages ↔ status | **3** payouts promised "within five working days", still `payout_pending` |
| 8 | Lawyer's claimant against the driver the customer named | letter ↔ customer messages | **4 of 4** differ (owner vs driver?), checked before any answer |
| 9 | Customer's belief against the policy | customer text ↔ coverage | **1** customer believes they are fully covered; the policy doesn't pay for the damage |
| 10 | Car and plate mentioned in texts against the policy | messages ↔ policies | 61 brand mentions and 64 plates: 0 contradictions |
| 11 | Workshop estimate against the assessor | messages | 1 approval: €3,860 against €3,910, both net (confirmed), within 10 % |
| 12 | Rental end against the date the car is ready | claim note ↔ workshop message | **1:** ready around 22 July, 8 days after day 14 |
| 13 | Timestamps (read before sent, sent before drafted) | messages, drafts | 0 |
| 15 | Attachments against messages | attachments ↔ messages | `attachment_count` matches the files 583 of 583; every file's claim equals its message's claim; the 6 files without a claim sit on noreply replies and follow their message when it is linked |
| 16 | "Photos attached" in a text against the files | messages ↔ attachments | 6 messages say so without a file on that message; in all 6 the photos came in a separate message on the same claim, so no conflict (info) |
| 14 | Every outgoing text against the facts | AI drafts and suggestions ↔ policy, signals, handbook | the 30+ checks of section 14.4: 421 texts, 299 with at least one flag |

The export is consistent apart from the rows in bold and the six misheard plates; each of them is shown in the item's detail ("Sources disagree") and on the How it works page. The 22 conflicts are on 22 work items, all outside the batch; each carries the reason "Sources contradict: …".

### 16.4 Handbook check per claim (P15)

Order of work for every claim, on every run: **collect, then judge.** First all 7 tabs are read and joined (policy, duplicates, messages, attachments, calls and transcripts, section 16.2), and all facts of the damage event are collected with their source (signals, documents, dates, amounts). Only then is each handbook rule evaluated against those facts. The case view shows the result as a checklist, "Handbook check", one line per rule.

| Handbook | How it is evaluated | For | Applies now |
|---|---|---|---|
| Covers: Haftpflicht, Teilkasko, Vollkasko | event type → required cover, compared with the policy's cover | all 249 | 29 not covered (28 hail on Haftpflicht, 1 other) |
| Deductible; hail uses the Teilkasko deductible even on Vollkasko | the policy's deductible for the required cover; texts must not promise "you pay nothing" | all 249 | known for 214 covered items; 72 AI drafts ignore it |
| Items inside the car are not covered (Hausrat) | customer texts mention items; texts must not say they are covered | all 249 | 2 customers mention items |
| Mobility cover up to 14 days; longer needs team-lead approval before day 14 ends | the policy's mobility cover; a running rental → day-14 deadline; texts about rental cars are flagged | all 249 | 63 policies with mobility cover; 1 rental reaches day 14 today |
| R1 No cover or amount before the policy is checked; above €2,000 wait for the assessor | policy link must exist (and be confirmed, D-11); every outgoing text checked | all items, all 421 texts | all 213 pending drafts blocked |
| R2 Possible injury: Personenschaden team within 24 h, no fault talk | injury signal over all texts and transcripts; deadline; checks on texts | all 249 | 1 |
| R3 Reparaturfreigabe if the estimate is at most 10 % above the assessor | estimate and assessor amounts from the workshop's messages | all 249 | 1, within the limit (both net) |
| R4 Second claim for the same event: merge into the older, reply once | same policy and event date | all 270 claims | 21 merged |
| R5 Broken glass or water: must not be driven, offer Klarsicht | glass and water over intake, texts and transcripts; a glass invoice ends it | all 249 | 46 must not be driven (41 storm); 5 already repaired |
| R6 Dekra if the damage may exceed €2,000 or the cost is unclear | per item, in this order: assessor's report received → ok; Dekra already commissioned (status, or Lena's message "Dekra will contact you") → ok; paid and closed → ok; glass damage goes to Klarsicht → ok; a known amount over €2,000 → Dekra, under → ok; otherwise "amount unclear → Dekra"; a stolen car has nothing to assess | all 249 | 212 need Dekra (189 storm and 19 other claims with no amount, 4 lawyer claims over €2,000); 35 ok; 2 thefts not applicable ✓ |
| R7 Reply to every new claim within one working day | from the claim's opening or the first unanswered customer message | all 249 | 208 replies owed; 41 owe none (the last word was ours, a thank-you, or waiting on a third party) |

Result over all items (from `report.md`; *violation* = a pending AI draft breaks the rule and is blocked):

| Rule | Applies | Violation | Action | OK | Not applicable |
|---|---:|---:|---:|---:|---:|
| Covers | 249 | 29 | 0 | 220 | 0 |
| Deductible | 214 | 66 | 0 | 148 | 35 |
| Items inside the car | 2 | 0 | 2 | 0 | 247 |
| Mobility cover | 15 | 1 | 14 | 0 | 234 |
| R1 | 249 | 162 | 5 | 82 | 0 |
| R2 | 1 | 1 | 0 | 0 | 248 |
| R3 | 1 | 0 | 1 | 0 | 248 |
| R4 | 21 | 21 | 0 | 0 | 228 |
| R5 | 51 | 3 | 43 | 5 | 198 |
| R6 | 247 | 0 | 212 | 35 | 2 |
| R7 | 208 | 0 | 208 | 0 | 41 |

The German terms of the handbook are used where the data uses them: in file names (Gutachten, KVA, Rechnung, Unfallskizze, Wildunfallbescheinigung, Anspruchsschreiben, Anzeige), in customer texts (Polizeiinspektion with the reference number, Wildunfallbescheinigung, Teilkasko, Hausrat) and in the tool's own texts and tooltips (Personenschaden, Reparaturfreigabe, Selbstbeteiligung, P7).

### 16.5 Raw data (G4), `#/how/data/:tab`

Read from the `raw_*` tables of `kumulus.db` (P8 dropped, I3), so the view shows exactly what was imported, with the import log above it (file, SHA-256, rows per tab, issues). Tabs for README and the 7 sheets, with row counts. The table is virtualised, with a search box and per-column filters. Id cells link across: a claim id jumps to its row or work item, a policy id to the policy, a message id to the message. Rows the tool changed carry a badge, for example "Policy linked by the tool" on 69 claims and "Linked by the tool" on 11 messages. This view proves that the prototype uses the data from the sheet.

---

## 17. Visual design

The design follows Max's design reference of 6 Dec 2026 (colours, type, shape and their roles). The app carries the fictional Kumulus name and wordmark.

### 17.1 Direction

**Serious, calm, editorial.** A very dark midnight blue carries text and primary actions, copper is the only accent and is used sparingly, and the page is almost white. Headings are set in a serif at normal weight, the interface in a sans. **Every corner is square (0 px radius) and nothing casts a shadow.** Structure comes from 1 px dividers and whitespace.

One element is allowed to stand out: the **day timeline** in the hero row, Lena's day on a clock with a copper "now" line moving through it. The **deadline bar** (D-13) uses the reference's dark announcement bar, so the most important information of the day sits in the place the design reserves for announcements.

### 17.2 Colour tokens

| Token | Hex | Role (from the reference) | Contrast |
|---|---|---|---|
| `--page` | `#F7F7F8` | page background (midnight 50) | |
| `--surface` | `#FFFFFF` | panels, table, charts | |
| `--surface-muted` | `#F2F3F5` | table header, neutral chips (midnight 100) | |
| `--ink` | `#051132` | primary text, headings, primary buttons (midnight 600) | 17.3 : 1 on page |
| `--ink-2` | `#37415B` | secondary text, nav links, button hover (midnight 500) | 10.2 : 1 |
| `--ink-3` | `#666D81` (M7: a shade darker than the reference's `#697084`) | tertiary text, placeholders, strong borders (midnight 400) | 5.2 : 1 on white, at least 4.56 : 1 on every tinted surface (axe found 4.36 : 1 on the copper-tinted open row) |
| `--line` | `#CDCFD6` | dividers, borders, disabled (midnight 200) | |
| `--pressed` | `#040E28` | primary button pressed (midnight 700) | |
| `--bar` | `#030A1E` | deadline bar background, text `#F2F3F5` (midnight 800) | |
| `--accent` | `#9C4D11` | links, icons, focus ring, the "now" line (copper 700); hover `#6A3710`, pressed `#3E1F07` | 6.0 : 1 on white |
| `--accent-weak` | `#FAEFE6` | selected row (copper 100) | |

Buttons: **primary** filled `#051132` with text `#F7F7F8`, hover `#37415B`, pressed `#040E28`, 12 × 24 px padding. **Secondary** is text only in `#051132`, optionally with a copper icon. Inputs are white with a 1 px `#CDCFD6` border.

### 17.3 Status colours (F5, from the reference's feedback colours)

| Status | Meaning in the app | Mark (dots, bars, meter) | Text | Background / border | Icon |
|---|---|---|---|---|---|
| critical | overdue, hard deadline under 2 h, blocked text | Cherry `#A31104` | `#A31104` (8.0 : 1) | `#FAF3F2` / `#EDCFCD` | circle-alert |
| attention | needs Lena: a decision, a fill-in, a warn flag | Warning `#CB6E17` | `#B44D12` (5.2 : 1) | `#FFFBEA` / `#FFF3C4` | triangle-alert |
| good | ready, done, replied in time | Pine Tree `#2C8454` (M7: a shade darker than `#2D8756`, so white text inside a bar reaches 4.6 : 1) | `#246C45` (6.0 : 1) | `#F4F9F7` / `#D5E7DD` | circle-check |
| neutral | nothing to do today | `#697084` | `#37415B` | `#F2F3F5` / `#CDCFD6` | circle-minus |

The reference's own text colours for warning (`#CB6E17`, 3.6 : 1) and success (`#2D8756`, 4.5 : 1) are too light for small text, so text uses the darker steps of the same ramps; the marks keep the reference colours. Status colour always comes with an icon and a label. Copper (accent) and warning orange are related hues, so copper never fills a status chip: it marks interaction (links, focus, "now"), not state.

### 17.4 Chart colours

| Use | Colours | Check |
|---|---|---|
| Categorical (chart b, four intake channels) | app `#3B62A8`, voice `#C8641C`, email `#8A6FC2`, WhatsApp `#6E7F2A`, in this order | derived from the reference (midnight-family blue, copper, plus a violet and an olive that keep clear of the status colours); passes all six checks of the dataviz validator: lightness band, chroma floor, colour-blind separation, normal-vision floor, contrast ≥ 3 : 1 |
| Single series (charts d, e) | `#37415B` | one hue, as the dataviz rules ask for ranked bars |
| Day timeline (chart a), Sankey nodes (chart c), meters | the status colours of 17.3 | state, so status tokens |
| Axes, gridlines | `#CDCFD6`, labels `#37415B` | solid 1 px hairlines |

The reference's own blues, greys and greens are too muted for a categorical chart (they fail the validator's chroma and colour-blind checks), which is why chart b uses the derived set.

### 17.5 Typography

| Role | Font | Size (app scale) | Weight | Notes |
|---|---|---|---|---|
| Page title (H1) | Source Serif 4 | 32 px, line height 1.1, −0.025em | 400 | not bold, as in the reference |
| Section title (H2) | Source Serif 4 | 26 px | 400 | |
| Panel title (H3) | Source Serif 4 | 22 px | 400 | customer name in the case view |
| Hero number | Source Serif 4 | 56 px | 400 | "0 of 189"; the one large figure on the screen |
| Body | Raleway | 15 px, line height 1.55 | 400 | |
| Table and labels | Raleway | 13–14 px | 500 | |
| Buttons | Raleway | 14 px, +0.0093em | 600 | |
| Section label | Raleway | 11 px, +0.1em, upper case | 700 | copper 700 `#9C4D11` (the reference uses copper 600, which is too light at 11 px). Only for the section labels of the Overview (Deadlines per hour, Work plan, Don't miss, Frequent questions) |

- Both fonts are self-hosted via Fontsource (no font CDN).
- Raleway shows old-style figures by default. The app turns on `font-variant-numeric: lining-nums` everywhere and adds `tabular-nums` in tables, countdowns and axes, so numbers line up.
- The reference's IBM Plex Mono micro text is not used: small data labels stay in Raleway.
- German terms carry `lang="de"`.

### 17.6 Shape, spacing and motion

- **Radius 0 px everywhere:** buttons, panels, inputs, chips, meters, bar ends. Charts are the one exception, which keep 2 px rounded data ends so thin bars don't look clipped.
- **No shadows.** Floating layers (tooltip, popover, dialog, sticky bar) get a 1 px `#697084` border instead.
- Borders: 1 px standard, 2 px for focus and selected row (copper), 4 px for the left edge of a critical row.
- Spacing scale from the reference: 4, 8, 12, 16, 24, 40 px. Panel padding 16–24 px.
- Layout: 12-column grid at 1440 px, 32 px outer margin, 24 px gutter, left-aligned.
- Motion only in answer to an action: the hero meter fills and the number counts up when a batch is approved (300 ms), and done rows fade (150 ms). `prefers-reduced-motion` turns both off.

### 17.7 Copy rules

Buttons say what happens, and the toast repeats the verb:

| Button | Toast |
|---|---|
| Approve and send | Sent |
| Send 58 replies (simulated) | Sent 58 replies (simulated) |
| Confirm policy link | Link confirmed |
| Log call | Call logged |
| Send handover | Handover sent |
| Start the morning again | Morning reset to 07:45 |

Errors say what went wrong and what to do; they don't apologise. Empty states invite the next step ("All done in this step. Next: 5a Confirm the policy link").

### 17.8 Accessibility

- WCAG 2.2 AA contrast for all text (values in 17.2 and 17.3).
- Full keyboard use, with a visible 2 px copper focus ring.
- Tooltips also appear on focus.
- Every chart has a table view.
- Colour is never the only signal.
- Reduced motion is respected.
- Landmarks and headings are in order.

---

## 18. Quality and tests

| Level | What | Tool |
|---|---|---|
| Pipeline | The existing 43 tests (among them: store and append never overwrite, every text has a valid AI reading, the reading catches what the rules miss, an AI-only deadline escalates, do-not-drive first, overdue never hidden, partial glass never in the batch, stalled older claims followed up, a changed `config.yaml` value changes the result), plus P1–P7, P9–P14: sub-lane counts 49 / 20 / 18 / 4, lane order, schema and data version, keyed slots, Claude merge (stale and blocked texts dropped), raw tab row counts, the net-amount text | pytest |
| Architecture (I29) | Stage B never reaches the export or searches a text (a scan of its modules); every work item carries its case facts; R6 follows the largest amount; 249 × 8 rows in `tool_case_facts` | pytest |
| Domain | The verify assertions become unit tests: time, work plan, sorting, grouping, the one number, slots | Vitest |
| Parity | TypeScript checks against Python flags on every AI draft and suggested reply. Zero differences allowed. | Vitest in CI |
| Workspace (I3) | Schema and migrations; every action type writes its rows in one transaction; the I18 edge cases (on hold with a deadline today returns to step 1; a new inbound message after Lena's action reopens the case; the clock refuses to move behind the last action; a rejected link leads to the reply without car and plate; "Not the same damage" is recorded; actions re-attach by claim id after new data); undo marks, never deletes; "done today" and the work status derived from the log match section 14.5 for every step; `v_messages_all` = imported + sent; a workspace from an older data version lists the actions it can't place; nothing ever writes to `kumulus.db` | Vitest (sqlite-wasm in Node) |
| UI state | Preferences persist; case data never in localStorage | Vitest |
| Components | Worklist selection and batch, the approve button's disabled reasons, slot filling | Testing Library |
| End to end | Screenshots of Overview, Claims (list and case), batch mode, answers mode, Activity, How it works and raw data at 1440 × 900. Flows: approve the batch, and the one number becomes 58 of 189 and "done today" 58 of 249; reload the page, and both stay (OPFS); put an item on hold, move the clock past its date, and it returns; download the workspace and open it in a second browser with "Load my work"; a second tab opens read-only. | Playwright |
| Manual | Numbers on screen against `report.md`, keyboard walkthrough, Chrome / Firefox / Safari | Checklist |

**Budgets:** JS under 450 KB gzip, data 228 KB gzip ✓. Interactive in under 2 seconds on broadband. Lighthouse performance and accessibility ≥ 90.

---

## 19. Delivery plan and build order

| Milestone | Content | Size | Max gets |
|---|---|---|---|
| M0 ✓ | Repo, data, pipeline, CI | done | the repo |
| M1 ✓ | This spec, with verified code drafts | done | `SPEC.md` for review |
| M2 ✓ | Pipeline changes, all implemented 7 Dec: P1–P7, P9–P14, P18, P19 (sub-steps, schema and data version, keyed slots, glossary, deadline provenance, joins, plausibility checks, workspace read-back, snapshot from file names) and the Claude answers (15.1). **Must come before M3:** some numbers the app shows (the sub-steps, the confirm-link gate) are today computed only by the TypeScript drafts, and business rules must not move into the app. | M | report with counts, and the texts to read |
| M3 ✓ | **Done 7 Dec.** Web skeleton: Vite, tokens, top bar with the four tabs, deadline bar, clock, data loading, database worker with `kumulus.db` and an empty `workspace.db`; the **Overview pane** (section 9) | M | **interim screenshots** (H5) |
| M4 ✓ | **Done 7 Dec.** **Claims pane:** the list (tabs, sort, filters, search, multi-select), the case (section 11) with the action buttons writing to `workspace.db`, live checks, on hold, undo | L | screenshots and a short screen recording |
| M5 ✓ | **Done 7 Dec.** Batch mode and answer-once mode, internal handovers, the **Activity pane** with export and "Load my work" (decisions I20–I25) | M | |
| M6 ✓ | **Done 7 Dec.** **How it works** with its sub-pages: units, data flow, AI reading, evidence charts b–d, joins, checks, handbook, raw data from `kumulus.db` (loaded only when opened) | M | |
| M7 | **Done 7 Dec, except going live.** Tests, Playwright screenshots, accessibility pass (axe: no serious or critical finding on any pane), code-splitting (first load 334 kB gzip), CI runs the end-to-end tests and deploys from `main` while public. **Open for Max:** merge `dev` into `main`, make the repository public and set Pages to "GitHub Actions" (6.4); then the site is live | S | the link |
| M8 | Feedback round, memo (one page), work log | S | memo and record |

**If time runs short (D-8),** the build order guarantees a working link: M3 and M4 before everything else (Overview and Claims make the tool usable), then M5 (batch and answer once make it fast), then M6 (evidence and depth). Nothing in the decision log is dropped; it is only sequenced.

Commits follow the milestones, one or more per milestone with clear messages, because the history is part of the work record.

---

## 20. Risks

| # | Risk | Mitigation |
|---|---|---|
| 1 | The scope against a three-day window | Build order in section 19. The deploy job is ready from M3, so the link works the moment the repo goes public (section 21, point 2). Until then Max gets screenshots. |
| 2 | A public repo exposes the case material (export, handbook, assignment text), which other candidates could find | Max decides when to go public. Alternative: the source stays private and only `web/dist` is published (section 6.4). The built site contains the derived data either way. |
| 3 | The rule-based checks are tuned to this export; onsite, new phrasings may slip through | Phrase lists in `rules.json`, numbers in `config.yaml`; every inbound text also gets an AI reading, and where it finds more than the rules, the case leaves the batch (I15); push and the site rebuilds in about 2 minutes; parity tests keep app and pipeline aligned |
| 4 | Claude texts go stale after a data change | Input hash guard (15.4); the template is the fallback |
| 5 | GitHub Pages or Actions unavailable during the walkthrough | `npm run build` gives a `dist/` folder that any static host or a local server can serve |
| 6 | Lena's work from an older data version | `workspace.db` stores the data version; actions whose case no longer exists are listed in Activity, never dropped; P18 lets the pipeline read the workspace back in |
| 8 | The browser offers no OPFS (some private windows) or the tab is opened twice | In-memory fallback with a visible banner and "Download my work"; a second tab opens read-only (Web Locks) |
| 9 | Each browser keeps its own workspace, so two assessors see different states | Intended for a demo; "Download my work" and "Load my work" move a state between machines |
| 7 | The viewer's time zone shifts deadlines | Wall-clock-as-UTC handling (7.3) |

---

## 21. Open points for Max

1. **Going public:** done (repo public; Pages live). Possibly private again at the end if the case material should not stay public (risk 2).
2. **Footer links (H4):** shown once public. OK?
3. **New data in the onsite session (P16, P17), decided 6 Dec (I11):** new texts first count as unread and go to review; Claude reads them in the chat (`--todo` lists them) and the readings file goes next to the extra file. The time of the new data comes from its file name (P19); the update runs on Max's laptop during the session and through CI afterwards.
4. **M8 still open:** one-page memo and work log. Pipeline and web app are built; numbers in this spec match the pipeline on `dev2`.

**Terminology:** *lane* overdue (step 3, currently 12 work items) is not the same as *deadline* overdue (I14: earliest open deadline before the simulated now, currently 21). Both appear in the UI; they answer different questions.
---

## Appendix A: code drafts

The drafts moved into the app in M3 (`web/src/domain/`); `npm test` in `web/` checks them against the real data. The excerpts below show the drafts as reviewed; the code has since been split into smaller modules (steps, sorting, grouping, alerts, progress).

### A1 Data contract (excerpt from `types.ts`)

```ts
export type Lane = 'today' | 'overdue' | 'review' | 'safety' | 'batch' | 'follow_up' | 'no_action';
export type SubLane = 'lawyer' | 'not_covered' | 'call' | 'questions';

export interface WorkItem {
  id: string;                    // = master claim id
  rank: number;                  // pipeline order
  claim_ids: string[];
  duplicate_claim_ids: string[];
  storm: boolean;
  opened_at: LocalDateTime;
  location: string;              // "Street, District"
  coverage_check: CoverageCheck; // required cover, coverage, covers_event, deductible, mobility
  reply_channel: ReplyChannel;
  signals: Signals;              // glass, water, injury, docs, intents, dates, frustration …
  deadlines: Deadline[];
  next_due: Deadline | null;
  lane: Lane;
  sub_lane?: SubLane;            // P3
  reasons: string[];
  open_questions: Quote[];
  customer: Customer;
  headline: string;
  tags: string[];
  actions: WorkAction[];
  ai_drafts: AiDraft[];          // text, flags, verdict
  suggested_messages: SuggestedMessage[]; // text with [[LENA]] slots, check, approval_mode, origin
  attention: number;
  policy: Policy;
  timeline: TimelineEvent[];     // messages, drafts, calls with transcript
  // … full list in web/src/domain/types.ts
}
```

### A2 Work plan and urgency sort (excerpt from `workplan.ts`)

```ts
/** Review sub-lane. The pipeline sets `sub_lane` (P3); this fallback uses the same precedence (D-10). */
export function subLaneOf(it: WorkItem): SubLane | undefined {
  if (it.lane !== 'review') return undefined;
  if (it.sub_lane) return it.sub_lane;
  if (it.deadlines.some((d) => d.kind === 'lawyer_response')) return 'lawyer';
  if (!it.coverage_check.covers_event) return 'not_covered';
  if (it.signals.callback_requested || it.signals.vulnerable) return 'call';
  return 'questions';
}

function urgencyKey(it: WorkItem, clock: Clock, isMet?: MetCheck): Key {
  const stepId = stepOf(it, clock, isMet);
  const step = STEP_RANK.get(stepId) ?? 99;
  const due = dueOf(it, isMet);                   // the Due column: the earliest deadline Lena hasn't met
  const dueMin = due ?? Number.MAX_SAFE_INTEGER;
  if (stepId === 'today') return [step, dueMin, it.opened_at];   // step 1 by the Due column (I33)
  if (it.lane === 'safety') {                     // do-not-drive: the simple ones before those with more open
    const more = it.reasons.some((r) => r.startsWith('Also open:')) ? 1 : 0;
    return [step, more, DUE_BUCKET_RANK[dueBucket(due, clock)], -it.attention, dueMin, it.opened_at];
  }
  return [step, DUE_BUCKET_RANK[dueBucket(due, clock)], -it.attention, dueMin, it.opened_at];
}

export function comparator(sort: SortBy, clock: Clock, isDone: (id: string) => boolean = () => false, isMet?: MetCheck) {
  return (a: WorkItem, b: WorkItem): number => {
    const done = Number(isDone(a.id)) - Number(isDone(b.id)); // done items sink to the bottom
    if (done !== 0) return done;
    const ua = urgencyKey(a, clock, isMet);
    const ub = urgencyKey(b, clock, isMet);
    switch (sort) {
      case 'urgency':   return compareKeys(ua, ub);
      case 'due':       return compareKeys([dueOf(a, isMet) ?? Number.MAX_SAFE_INTEGER, ...ua], [dueOf(b, isMet) ?? Number.MAX_SAFE_INTEGER, ...ub]);
      case 'received':  return compareKeys([a.opened_at, a.id], [b.opened_at, b.id]);
      case 'attention': return compareKeys([-a.attention, ...ua], [-b.attention, ...ub]);
    }
  };
}
```

Verify output at 07:45 ✓:

```
today       KS-26-104413  due 00:00  attention 1  Tom Clarke      (reply overdue; hard deadline 23:59)
today       KS-26-104234  due 12:00  attention 0  Ursula Popescu
today       KS-26-104111  due 17:12  attention 5  Hannes Thaler
safety      KS-26-110327  due 18:36  attention 2  Rosa Schulz
safety      KS-26-110811  due 19:08  attention 2  Emma Hofmann
```

### A3 The one number (excerpt from `metric.ts`)

```ts
/** A first reply counts when it was sent without block flags and without open [[LENA]] slots, or when Lena called. */
export function isCompliantFirstReply(a: UserAction): boolean {
  if (a.type === 'log_call') return true;
  if (a.type !== 'send_reply') return false;
  return (a.payload?.blockFlags?.length ?? 0) === 0 && (a.payload?.openSlots ?? 0) === 0;
}

export function heroMetric(items: WorkItem[], log: UserAction[], now: Minutes): HeroMetric {
  // earliest compliant first reply per item
  // per storm item: in time | late | missed (due < now, no reply) | open
  // share = inTime / total; nextDue; dueToday (open, due before midnight)
}
```

### A4 Live checks (excerpt from `checks.ts`)

```ts
/** Python compiles with IGNORECASE | MULTILINE; the JS equivalent is 'im'. Patterns come from the JSON (P6). */
export function rx(pattern: string): RegExp { /* cached new RegExp(pattern, 'im') */ }

export function checkText(text: string, ctx: CheckContext, C: CheckPatterns, intents: IntentSpec[]): Flag[] {
  // R4 duplicate · R1 cover (no policy / wrong cover / before assessment), items covered,
  // deductible ignored, not covered, amount · unsupported promises · mobility
  // R5 drive warning, Klarsicht, intake conflict · R2 injury handover, fault talk
  // asks-again (photos, location, police ref, certificate, sketch) · unanswered questions
  // deferring a hard deadline · third-party recipient · tone · stale wording · vulnerable / callback
  // new: OPEN_SLOT (block) while a [[LENA]] slot is left
}
```

### A5 Slots and answer once (`placeholders.ts`)

```ts
const SLOT = /\[\[LENA(?:#([a-z_]+))?:\s*([\s\S]*?)\]\]/g;

/** Fill every open slot with this key, right to left so offsets stay valid. */
export function applyAnswer(text: string, key: string, answer: string): string {
  return parseSlots(text).filter((s) => s.key === key).reverse().reduce((t, s) => fillSlot(t, s, answer), text);
}
```

### A6 Workspace database (`web/src/db/`, M3–M4)

The canonical DDL is `prep/kumulus_prep/workspace/schema.sql`: the app creates `workspace.db` from that file and the pipeline reads it back with it (P18), so both always use the same tables. Summary (two columns added by P18 on `app_messages`: `to_party` and `answers_deadline`):

```sql
-- workspace.db: written only by the app (I3). Never written: the Excel files, kumulus.db, raw_*, tool_*.
CREATE TABLE app_session (key TEXT PRIMARY KEY, value TEXT NOT NULL);
  -- schema = 1, data_version, created_at, clock_offset_min

CREATE TABLE app_actions (                       -- append-only log; the state is derived from it
  id           INTEGER PRIMARY KEY,
  at_sim       TEXT NOT NULL,                    -- simulated time, wall clock (7.3)
  at_real      TEXT NOT NULL,
  type         TEXT NOT NULL CHECK (type IN ('send_reply','send_internal','log_call','approve_answer',
                 'confirm_link','reject_link','split','hold','close','reopen','checked','discard_ai_draft','edit_text','undo')),
  work_item_id TEXT, claim_id TEXT, batch_id TEXT,
  claim_ids    TEXT NOT NULL DEFAULT '[]',         -- every claim of the case (I18): re-attaches after new data
  undoes       INTEGER REFERENCES app_actions(id),
  undone       INTEGER NOT NULL DEFAULT 0,
  data_version TEXT NOT NULL,
  payload_json TEXT NOT NULL DEFAULT '{}'
);
CREATE TABLE app_messages (                      -- what Lena sent (simulated) and logged calls
  id TEXT PRIMARY KEY,                           -- APP-MSG-0001
  action_id INTEGER NOT NULL REFERENCES app_actions(id),
  work_item_id TEXT NOT NULL, claim_id TEXT NOT NULL,
  channel TEXT NOT NULL,                         -- app | email | whatsapp | sms | call
  to_party TEXT NOT NULL DEFAULT 'customer',     -- customer | lawyer | workshop | assessor | other
  recipient TEXT, subject TEXT, body TEXT NOT NULL,
  provenance TEXT NOT NULL,                      -- template | claude | ai_draft_edited | lena
  answers_deadline TEXT,                         -- the deadline kind this message meets (P18), if any
  check_json TEXT NOT NULL, sent_at_sim TEXT NOT NULL, undone INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE app_internal (                      -- handovers
  id TEXT PRIMARY KEY, action_id INTEGER NOT NULL REFERENCES app_actions(id),
  work_item_id TEXT NOT NULL, to_team TEXT NOT NULL,   -- personenschaden | workshop | team_lead | dekra
  subject TEXT, body TEXT NOT NULL, answers_deadline TEXT, sent_at_sim TEXT NOT NULL,
  undone INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE app_item_state (
  work_item_id TEXT PRIMARY KEY,
  state TEXT NOT NULL CHECK (state IN ('open','handled','handed_over','on_hold','closed')),
  hold_until TEXT, reason TEXT,
  action_id INTEGER REFERENCES app_actions(id), updated_at_sim TEXT NOT NULL,
  CHECK (state <> 'on_hold' OR (hold_until IS NOT NULL AND reason IS NOT NULL))
);
CREATE TABLE app_link_decisions (claim_id TEXT PRIMARY KEY, policy_id TEXT,
  decision TEXT NOT NULL CHECK (decision IN ('confirmed','rejected')), action_id INTEGER REFERENCES app_actions(id));
CREATE TABLE app_answers (intent TEXT PRIMARY KEY, text TEXT NOT NULL, action_id INTEGER REFERENCES app_actions(id));
CREATE TABLE app_texts (work_item_id TEXT PRIMARY KEY, text TEXT NOT NULL, updated_at_real TEXT NOT NULL);

-- with kumulus.db attached as k (read-only):
CREATE TEMP VIEW v_messages_all AS
  SELECT message_id AS id, claim_id, sent_at, channel, direction, author, body, 'export' AS source FROM k.raw_messages
  UNION ALL
  SELECT id, claim_id, sent_at_sim, channel, 'outbound', 'Lena Huber', body, 'lena' FROM app_messages WHERE undone = 0;
```

```ts
// web/src/db/client.ts – the main thread talks to the worker; every write is one transaction
export interface WorkspaceClient {
  open(dataVersion: string): Promise<{ persisted: boolean; readOnly: boolean; foreignActions: number }>;
  act(a: NewAction): Promise<ActionRow>;                  // writes app_actions + its rows (14.1)
  sendBatch(items: BatchItem[]): Promise<ActionRow[]>;    // one transaction, shared batch_id
  undo(actionId: number): Promise<void>;                  // appends 'undo', marks rows undone
  query<T>(sql: string, params?: unknown[]): Promise<T[]>;
  download(): Promise<Blob>;                              // workspace.db
  load(file: File): Promise<void>;                        // "Load my work"
  reset(): Promise<void>;                                 // after the download offer
}
```

### A7 Component tree (M3–M6)

```
<App>
  <DataProvider>                 fetch kumulus_data.json + schema check + indexes
  <DbProvider>                   database worker: kumulus.db (read-only) + workspace.db (OPFS), single-tab lock
    <Shell>                      TopBar (Wordmark, Tabs, Clock, MyWorkMenu), DeadlineBar, Footer
      <OverviewPage>             #/        HeroLine, KpiStrip, DeadlinesPerHour (a), WorkPlanBars, WorkStatusBar,
                                           CoverageBar, DontMissTiles, FrequentQuestions (e), AiDraftTile
      <ClaimsPage>               #/claims  and  #/claims/:id
        <ClaimList>              GroupTabs, SortMenu, FilterRow, Search, WorkTable (TanStack), OnHoldGroup
        <CaseView>               CaseHeader, WhyHere, HandbookCheck, ReplyBox (Slots, CheckBar, AiDraftCompare),
                                 ActionBar, History (ReadingLine per inbound text), PolicyEvidence, Documents, PrevNext
        <BatchPanel/>            #/claims/batch
        <AnswersPanel/>          #/claims/answers
      <ActivityPage/>            #/activity  Log, Filters, Undo, Summary, Handover, Export
      <HowItWorksPage>           #/how  Units, DataFlow, Pipeline, Rules, Reading, Autonomy, Evidence (b, c, d),
                                 OneNumber, Assumptions, LeftOut, Glossary, Joins, Checks, Handbook, RawData (#/how/data/:tab)
```

### A8 ECharts wrapper (sketch)

```tsx
export function Chart({ option, onEvents, height, title }: ChartProps) {
  const el = useRef<HTMLDivElement>(null);
  const chart = useRef<echarts.ECharts>();
  useEffect(() => {
    chart.current = echarts.init(el.current!, 'kumulus', { renderer: 'svg' });
    const ro = new ResizeObserver(() => chart.current?.resize());
    ro.observe(el.current!);
    return () => { ro.disconnect(); chart.current?.dispose(); };
  }, []);
  useEffect(() => { chart.current?.setOption(option, { notMerge: true }); }, [option]);
  useEffect(() => { /* bind onEvents (click → filter / open item) */ }, [onEvents]);
  return <figure aria-label={title}><div ref={el} style={{ height }} /></figure>;
}
```

---

## Appendix B: CI workflow and config

### B1 `.github/workflows/ci.yml` (target state after M7)

```yaml
name: CI
on:
  push:
  pull_request:
  workflow_dispatch:

permissions:
  contents: read

concurrency:
  group: ci-${{ github.ref }}
  cancel-in-progress: true

jobs:
  pipeline:
    runs-on: ubuntu-latest
    defaults: { run: { working-directory: prep } }
    steps:
      - uses: actions/checkout@v7
      - uses: actions/setup-python@v7
        with: { python-version: "3.13", cache: pip, cache-dependency-path: prep/requirements.txt }
      - run: pip install -r requirements.txt
      - run: python -m pytest -q
      - run: python -m kumulus_prep --input "../data/Kumulus - Claims Export 14 July 2026.xlsx" --out output
      - uses: actions/upload-artifact@v7
        with: { name: kumulus-data, path: prep/output/, retention-days: 14 }

  web:
    needs: pipeline
    runs-on: ubuntu-latest
    defaults: { run: { working-directory: web } }
    steps:
      - uses: actions/checkout@v7
      - uses: actions/setup-node@v7
        with: { node-version: 22, cache: npm, cache-dependency-path: web/package-lock.json }
      - uses: actions/download-artifact@v8
        with: { name: kumulus-data, path: web/public/data }
      - run: npm ci
      - run: npm run typecheck && npm run lint && npm test
      - run: npm run build
        env: { BASE_PATH: "/${{ github.event.repository.name }}/" }
      - uses: actions/upload-pages-artifact@v5
        if: github.ref == 'refs/heads/main'
        with: { path: web/dist }

  deploy:
    needs: web
    if: github.ref == 'refs/heads/main' && !github.event.repository.private   # D-7
    runs-on: ubuntu-latest
    permissions: { pages: write, id-token: write }
    environment: { name: github-pages, url: "${{ steps.deployment.outputs.page_url }}" }
    steps:
      - id: deployment
        uses: actions/deploy-pages@v5
```

### B2 `web/vite.config.ts`

```ts
import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

export default defineConfig({
  base: process.env.BASE_PATH ?? '/',   // "/Kumulus/" on GitHub Pages
  plugins: [react()],
  build: { target: 'es2022', sourcemap: true },
});
```

### B3 `web/package.json` scripts

```json
{
  "scripts": {
    "data": "cd ../prep && python -m kumulus_prep --input \"../data/Kumulus - Claims Export 14 July 2026.xlsx\" --out output && cp output/*.json ../web/public/data/",
    "dev": "vite",
    "build": "tsc -b && vite build",
    "typecheck": "tsc -b --noEmit",
    "lint": "eslint .",
    "test": "vitest run",
    "e2e": "playwright test"
  }
}
```
