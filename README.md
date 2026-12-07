# Kumulus Claims Cockpit

Case study: *The morning after the hail*. On Monday 13 July 2026 a hailstorm hit Munich between 18:20 and 19:00.
Lena Huber, a claims handler at Kumulus Versicherung, starts at 08:00 the next morning with 270 claims:
210 from the storm and 60 she was already working on. This repository holds the tool she should use that morning.

The assignment is in [`docs/assignment.md`](docs/assignment.md). How the app is built, and why, is in [`SPEC.md`](SPEC.md).

## Status

| Part | State |
|---|---|
| Python pipeline `prep/` | Done (M2). 72 tests. Turns the claims export into `kumulus.db` and one JSON file for the app, and reads Lena's work back in (`--workspace`). |
| Web app `web/` | In progress: M3 to M6 done (skeleton, workspace database, simulated clock, Overview pane, Claims pane with list, case view, actions, live checks, holds and undo, batch approval, answer once, Activity pane with undo, handover and exports, How it works with evidence charts, joins, checks, handbook ledger and raw data; 97 tests on the real data). Next: tests at 1440 × 900, accessibility, code-splitting and deployment (M7). |
| Hosting | GitHub Pages once the repository is public (SPEC section 6). |
| Memo and work log | After the app. |

## What the pipeline finds in the export

```
270 claims -> 249 work items (21 duplicates merged, 69 policies linked, 11 orphan messages linked)
Lanes: today 3, safety 41, overdue 13, batch 58, review 94, follow_up 22, no_action 18
Deadlines today: 12:00 repair approval, 17:12 Personenschaden handover, 23:59 rental extension
All 213 pending AI drafts break at least one handbook rule; the suggested replies pass every check.
```

## Repository layout

| Folder | Content |
|---|---|
| `data/` | The case files as received: claims export, raw upload, handbook |
| `prep/` | Python pipeline `kumulus_prep` and its rules (`prep/rules.json`) |
| `web/` | Static React app: domain code in `web/src/domain/`, tests in `web/tests/` |
| `docs/` | Assignment and handbook text |
| `.github/workflows/` | CI: pipeline tests and data build on every push |

## Run the pipeline

```bash
cd prep
pip install -r requirements.txt
python -m kumulus_prep --input "../data/Kumulus - Claims Export 14 July 2026.xlsx" --out output
python -m pytest -q
```

`prep/README.md` explains each step, the lanes, the JSON and how to change the rules.

## Run the app

```bash
cd web
npm install
npm run data     # runs the pipeline and copies kumulus_data.json and kumulus.db to public/data/
npm run dev      # http://localhost:5173
npm test         # domain tests on the real data
```

## Built with

Claude (Anthropic, Opus 5.5) as pair programmer in claude.ai; Python 3 with openpyxl and pytest.
The web app uses React, TypeScript, Vite and ECharts (see `SPEC.md`). No language model runs inside the app.
