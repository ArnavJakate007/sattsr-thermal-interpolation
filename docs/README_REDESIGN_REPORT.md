# README redesign: change report

Date: 2026-12-24. Scope: documentation and visuals only. Nothing under `src/`, `configs/`, `experiments/`, `web/`, `reports/` or `tests/` changed, and no model was trained.

## Files

**Modified:** `README.md`.

**Created:**

- `docs/assets/`: animation, diagrams, comparison figures, result charts, dashboard screenshots and provenance files
- `docs/results/`: result summaries and per-sample tables exported from the recorded reports
- `docs/studies.md`, `docs/reproducibility.md`, `docs/glossary.md`, `docs/commands.md`, this report
- `scripts/`: `export_result_summaries.py`, `figure_style.py`, `make_comparison_figures.py`, `make_diagrams.py`, `make_loop.py`, `make_result_charts.py`, `capture_dashboard.mjs`

Detail that left the README (per-seed tables, checkpoint hashes, integrity notes, glossary, command list) is in the documents above. The older figures in `docs/figures/` are kept but no longer shown in the README.

## Figures and their sources

Paths are relative to `docs/assets/`.

| Figure | Source | Redrawn from a clone? |
|---|---|---|
| `loop-cyclone-fani.gif` | Saved INSAT-3DR run for 2 May 2019, `insat_v4_s1337`; window centred on the storm's mean best-track longitude (`loop-cyclone-fani.json`) | No: needs the run |
| `crop-median-light.png`, `-dark.png` | The H1′ median case; the window where linear blending has its largest error (`crop-median.json`) | No |
| `system-architecture-*.svg`, `model-architecture-*.svg` | The source code | Yes |
| `reconstruction-comparison.png`, `-1min.png` | GOES-19 frame cache and checkpoints; cases chosen from `docs/results/samples/` | No |
| `results/mae-summary-*.png`, `seed-consistency-*.png`, `model-comparison.png`, `performance-improvement.png` | `docs/results/` | Yes |
| `results/uncertainty-calibration.png` | `docs/results/calibration/` | Yes |
| `results/uncertainty-cases.png` | GOES-19 frame cache, `var_s1337` | No |
| `dashboard/overview.png`, `advantage.png` | Screenshots of the local app showing a GOES-19 run for 2026-01-15, made with `var_s1337` | No |

The comparison cases are the nearest-rank median and 90th percentile of SatTSR's per-sample error. The generator stops if a redrawn case differs from the recorded error by more than 0.001 K.

## Not produced

- **INSAT comparison figures:** INSAT results are reported as text. The only INSAT imagery in the README is the cyclone animation (see the third pass).
- **Himawari figures:** no per-sample summaries were exported for Himawari; its results are text from `docs/himawari-sweep-result.md`.
- **Motion-tab screenshot:** not captured, as the run has no motion-vector product.

## How numbers were checked

- GOES-19 values come from `docs/results/`. The exporter stops unless per-sample means equal the report summaries and the recorded H1, H1′ and H1-1min MAE-margin intervals are reproduced.
- INSAT, Himawari and G2 to G4 values are copied from their result documents in `docs/`.
- Parameter counts were counted on the built model.

## Checks run

| Check | Result |
|---|---|
| Local links, images and anchors in the five new or changed documents | 53 checked, none broken |
| SVG files parse; new text files scanned for local paths and credentials | No problems |
| Layout at 912 px and 390 px | No broken images, no sideways page overflow |
| `ruff check`, `ruff format --check` | Pass |
| Front end: typecheck, tests, build to a temporary folder | Pass, 168 tests |
| Fresh clone: install, synthetic demo, result charts, `sattsr --help` | Pass; redrawn charts identical |
| Fresh clone: fast Python tests | 953 passed, none failed |
| GitHub's rendering of the pushed branch, 1280 px and 390 px | No broken images, no sideways page overflow |
| CI on the pull request | Lint, pyright, front-end build and tests on Python 3.11, 3.12 and 3.13 pass |

The first fresh-clone test run failed: four of the new scripts had no `--help`, which `tests/test_scripts.py` requires. The scripts were fixed; the test was not changed.

**Not checked:** the quickstart by hand on Linux or macOS (the manual run was on Windows), and `scripts/download_goes19.py`.

## Remaining limitations

- Dense charts are small on a phone and need to be opened to read.
- Redrawing the model-output figures on a GPU changes a few pixels by at most 3 of 255.
- `docs/results/` adds about 13 MB and `docs/assets/` about 9 MB.
- The exporter and the model-output generators need reports, caches or weights that are not published.
- `docs/claims-audit.md` was not re-run against the new README wording.
- Still open, outside this change: the `/dashboard` address returns 404, no license is chosen, and weights are not released.

## Second pass, 2026-12-28

A visual review found the figures unreadable at GitHub's display width and no moving image. Changes:

- Added the cadence animation in place of the composed hero image, and a zoomed crop in place of the full comparison grid. The grids are linked.
- All satellite imagery now uses the dashboard's infrared scale. Orange means Farneback only.
- The README keeps two charts, each with a light and a dark version. The rest moved to `docs/results/figures.md`, and the exploratory studies to `docs/studies.md`.
- Two dashboard screenshots instead of five; the advantage map is shown with the app's legend.
- Results come before the architecture, which is now collapsed. The observation-gap schematic and the badge strip were removed.

## Third pass, 2026-12-28

The GOES-19 animation was replaced with one of Cyclone Fani, at the owner's request.

- The owner chose to publish INSAT-derived frames, observed and synthetic, with the MOSDAC credit and DOI. MOSDAC's [data dissemination guidelines](https://www.mosdac.gov.in/look/DOCS/mosdac-data-guidelines_english.pdf) do not allow redistributing downloaded products and do allow distributing value-added products. They do not say which of those a picture of an observed frame is.
- The 00:15, 00:45 and 05:45 UTC scans are shifted by 7 to 9 grid cells (0.35° to 0.45°) relative to the others, found by phase correlation of consecutive observations. The cause was not traced. All nine synthetic frames are kept in the quoted errors.
- The generator stops if a synthetic frame's error differs from the run's validation record by more than 0.001 K.
