# Notes for Claude sessions in this repository

Read `SPEC.md` before changing anything. It holds the decisions (A1–H5, D-1 …), the data contract and the build plan.
The case itself is in `docs/assignment.md`; the handbook text in `docs/handbook.md`.

- Two stages in the pipeline (SPEC 5.6, I29): Stage A (`facts/`) turns every damage event into its case facts and is
  the only place that reads a text; Stage B (deadlines, triage, consistency, handbook, replies) decides on the case
  facts alone. A judge never reaches the Dataset or searches a message (`test_stage_b_reads_only_the_case_facts`).
- The Python pipeline in `prep/` decides everything: links, duplicates, lanes, deadlines, checks, suggested texts.
  The web app renders, sorts, groups, re-evaluates time-dependent states for the simulated clock and runs the
  live checks while Lena edits. Business rules never move into the app.
- No language-model calls at build time or in the app. Claude-written texts are committed files
  (`prep/claude/claude_answers.json`) and pass the same checks. Regenerating them is optional and needs `.env`
  (see `.env.example`); never commit `.env`.
- The AI reading of inbound texts is a committed file too (`prep/claude/message_readings.json`, schema in
  `rules.json` "reading", prompt in `prep/claude/reading_prompt.md`). Python checks every entry; an inbound text
  (customer or third party) without a valid reading never stays in the batch. `python -m kumulus_prep.read` can produce the file via API.
- Rules and phrase lists live only in `prep/rules.json`; every number, switch and the case setting (snapshot,
  calendar, handbook numbers, decisions such as "remind after 7 days") only in `prep/config.yaml` (SPEC I12).
  The pipeline merges both; the app reads them from the JSON and never hard-codes a threshold.
- The export is imported unchanged into SQLite (`raw_*` tables). Never modify raw rows; derived data goes into `tool_*` tables.
- The web app writes only `workspace.db` (Lena's work, SQLite WASM in the browser, OPFS). It opens `kumulus.db`
  read-only and never writes the Excel files, `raw_*` or `tool_*` tables (SPEC I3, section 14.2).
- Four panes: Overview, Claims, Activity, How it works (SPEC I1). Every count in the app is in work items (249), not claims (I2).
- Numbers shown in the app or written in docs come from the pipeline output, not from hand-typed values.
- UI language is English. German insurance terms (Teilkasko, Reparaturfreigabe, Personenschaden …) stay German
  and get a tooltip from the handbook glossary.

Commands:

```bash
cd prep && python -m pytest -q
cd prep && python -m kumulus_prep --input "../data/Kumulus - Claims Export 14 July 2026.xlsx" --out output   # also writes output/kumulus.db
cd prep && python -m kumulus_prep --input "../data/Kumulus - Claims Export 14 July 2026.xlsx" --append "../data/extra/new.xlsx" --out output   # new rows, never overwrites (CI appends data/extra/*.xlsx)
cd prep && python -m kumulus_prep --input "../data/Kumulus - Claims Export 14 July 2026.xlsx" --workspace workspace.db --out output   # Lena's work counts (P18)
cd prep && python -m kumulus_prep.read --db output/kumulus.db --todo   # texts without an AI reading
cd web && npm install && npm run data && npm run typecheck && npm run lint && npm test   # data: pipeline -> public/data
cd web && npm run dev   # http://localhost:5173
```
