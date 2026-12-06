# Kumulus Claims Cockpit

Case study: *The morning after the hail*. On Monday 13 July 2026 a hailstorm hit Munich between 18:20 and 19:00.
Lena Huber, a claims handler at Kumulus Versicherung, starts at 08:00 the next morning with 270 claims:
210 from the storm and 60 she was already working on. This repository holds the tool she should use that morning.

The assignment is in [`docs/assignment.md`](docs/assignment.md). How the app is built, and why, is in [`SPEC.md`](SPEC.md).

## Status

| Part | State |
|---|---|
| Python pipeline `prep/` | Done. 23 tests. Turns the claims export into one JSON file for the app. |
| Web app `web/` | Specified in `SPEC.md`; build next. |
| Hosting | GitHub Pages once the repository is public (SPEC section 6). |
| Memo and work log | After the app. |

## What the pipeline finds in the export

```
270 claims -> 249 work items (21 duplicates merged, 69 policies linked, 11 orphan messages linked)
Lanes: today 3, overdue 13, review 103, safety 21, batch 69, follow_up 14, no_action 26
Deadlines today: 12:00 repair approval, 17:12 Personenschaden handover, 23:59 rental extension
All 213 pending AI drafts break at least one handbook rule; the suggested replies pass every check.
```

## Repository layout

| Folder | Content |
|---|---|
| `data/` | The case files as received: claims export, raw upload, handbook |
| `prep/` | Python pipeline `kumulus_prep` and its rules (`prep/rules.json`) |
| `web/` | Static React app (planned) |
| `docs/` | Assignment, handbook text, verified code drafts for the spec |
| `.github/workflows/` | CI: pipeline tests and data build on every push |

## Run the pipeline

```bash
cd prep
pip install -r requirements.txt
python -m kumulus_prep --input "../data/Kumulus - Claims Export 14 July 2026.xlsx" --out output
python -m pytest -q
```

`prep/README.md` explains each step, the lanes, the JSON and how to change the rules.

## Built with

Claude (Anthropic, Opus 5.5) as pair programmer in claude.ai; Python 3 with openpyxl and pytest.
The web app uses React, TypeScript, Vite and ECharts (see `SPEC.md`). No language model runs inside the app.
