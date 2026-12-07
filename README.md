# Kumulus Claims Cockpit

Case study: *The morning after the hail*. On Monday 13 July 2026 a hailstorm hit Munich between 18:20 and 19:00.
Lena Huber, a claims handler at Kumulus Versicherung, starts at 08:00 the next morning with 270 claims:
210 from the storm and 60 she was already working on. This repository holds the tool she should use that morning.

The assignment is in [`docs/assignment.md`](docs/assignment.md). How the app is built, and why, is in [`SPEC.md`](SPEC.md).

The app runs at **https://econlabs.github.io/Kumulus/**. It is a prototype with the synthetic data from the case:
nothing is sent, and Lena's work stays in the browser that made it.

## Status

| Part | State |
|---|---|
| Python pipeline `prep/` | Done (M2). 77 tests. Turns the claims export into `kumulus.db` and one JSON file for the app, and reads Lena's work back in (`--workspace`). Two stages: first every damage event becomes one structured record (the case facts), then every decision is made on those facts alone (SPEC 5.6). |
| Web app `web/` | Built (M3 to M7): Overview, Claims (list, case, batch approval, answer once), Activity and How it works, with the workspace database in the browser and the simulated clock. 105 unit and domain tests on the real data, 25 end-to-end tests at 1440 × 900 (panes, flows, accessibility scan). |
| Hosting | Live on GitHub Pages: https://econlabs.github.io/Kumulus/. Every push to `main` builds and deploys in about a minute (`.github/workflows/deploy.yml`), without the checks. The checks (`checks.yml`: pipeline tests, typecheck, lint, unit and end-to-end tests) run only when started by hand (SPEC 6.4). |
| Memo and work log | After the app. |

## What the pipeline finds in the export

```
270 claims -> 249 work items (21 duplicates merged, 69 policies linked, 11 orphan messages linked)
Lanes: today 3, safety 46, overdue 12, batch 58, review 94, follow_up 18, no_action 18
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
npm run build && npm run e2e   # end-to-end tests at 1440 x 900 (Playwright; CHROME_PATH=... to use an installed Chrome)
```

What the app keeps: Lena's work goes into `workspace.db` in the browser's private storage. "My work" downloads it
(it opens in any SQLite viewer), loads a saved one, or starts the morning again. The pipeline reads a downloaded
workspace back with `--workspace`, so deadlines she met stay met after a rebuild.

## Built with

Claude (Anthropic, Opus 5.5) as pair programmer in claude.ai; Python 3 with openpyxl and pytest.
The web app uses React, TypeScript, Vite and ECharts (see `SPEC.md`). No language model runs inside the app.
