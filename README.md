# SatTSR

**Temporal super-resolution for geostationary thermal-infrared imagery, evaluated on three sensors**

[![CI](https://github.com/ArnavJakate007/sattsr-thermal-interpolation/actions/workflows/ci.yml/badge.svg)](https://github.com/ArnavJakate007/sattsr-thermal-interpolation/actions/workflows/ci.yml)

<p align="center">
  <img src="docs/assets/loop-cyclone-fani.gif" width="100%" alt="Animation of Cyclone Fani in infrared, in two panels: INSAT-3DR scans every 60 minutes on the left, and the same sequence with a synthesised frame between each pair, labelled synthetic, on the right">
</p>

<sub>Cyclone Fani on 2 May 2019, seen by INSAT-3DR, a day held out from training. Left: observed scans 60 minutes apart. Right: SatTSR adds the frame between each pair, marked synthetic. Over the nine synthetic frames, mean absolute error is 4.41 K against 4.51 K for Farneback optical flow, lower on eight. This is one day, not a study result, and the headline result below is from GOES-19. Three of the day's scans are shifted by up to 0.45° from the others, which shows as a jump and adds to both errors. Data Source MOSDAC/SAC/ISRO. https://mosdac.gov.in, doi:10.19038/SAC/10/3RIMG_L1C_ASIA_MER (<a href="docs/assets/loop-cyclone-fani.json">provenance</a>).</sub>

SatTSR synthesises the thermal-infrared frame between two real satellite scans and marks it as synthetic. Models are trained or fine-tuned per sensor (GOES-19, Himawari-8, INSAT-3DR); there is no single universal model.

**Headline result.** On held-out 1-minute GOES-19 data, mean PSNR is **+2.59 dB above linear interpolation** (pre-registered; one of the three checkpoints has since been overwritten). The absolute gain is small: mean absolute error falls from 0.190 K to 0.140 K. At 10-minute spacing, where the differences show in pictures, it is 0.872 K, against 0.949 K for Farneback optical flow and 1.575 K for linear blending.

[Results](#results) · [Dashboard](#dashboard) · [How it works](#how-it-works) · [Quickstart](#installation-and-quickstart) · [Limitations](#limitations-and-future-work) · [Documentation](#documentation-and-references)

---

## The problem

A geostationary imager revisits a scene at a fixed interval, and whatever the cloud tops do between two scans is not observed. Synthesising the missing instant gives a denser sequence. It does not create new observations: every synthesised frame is an estimate, and is labelled as one.

The research question is narrow: **does a learned correction on top of classical optical flow beat strong simple baselines, under rules fixed before the test data was scored?**

## Results

### What the error looks like

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/crop-median-dark.png">
    <img src="docs/assets/crop-median-light.png" width="100%" alt="Zoomed patch of one held-out case: the observed frame, then linear, Farneback and SatTSR reconstructions with their error maps. Linear has much larger error; Farneback and SatTSR are close, 1.61 K and 1.56 K">
  </picture>
</p>

A zoomed patch of the median 10-minute test case, chosen by rule: where linear blending has its largest error. Linear blending smears moving cloud. Farneback and SatTSR both follow the motion and are close to each other. Over the whole field the errors are 2.49 K (linear), 0.98 K (Farneback) and 0.88 K (SatTSR).

Full comparisons, median and 90th-percentile cases: [10-minute](docs/assets/reconstruction-comparison.png) · [1-minute](docs/assets/reconstruction-comparison-1min.png).

### Error on the full test sets

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/results/mae-summary-dark.png">
    <img src="docs/assets/results/mae-summary-light.png" width="100%" alt="Mean absolute error. 1-minute: linear 0.190 K, Farneback 0.331 K, SatTSR 0.140 K. 10-minute: linear 1.575 K, Farneback 0.949 K, TV-L1 1.870 K, SatTSR 0.872 K">
  </picture>
</p>

| | 1-minute | 10-minute, mesoscale |
|:---|---:|---:|
| Test triplets | 3,273 | 356 |
| SatTSR PSNR margin over linear | +2.59 dB | +4.62 dB |
| SatTSR PSNR margin over Farneback | +7.51 dB | +0.75 dB |

SatTSR values are means of seeds 1337, 2024 and 7. The two test sets are not comparable with each other. At 1 minute Farneback is weaker than linear blending, so **the margin over linear is the informative one**. All metrics are in [the full set of charts](docs/results/figures.md).

### Every seed, including the test that failed

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/results/seed-consistency-dark.png">
    <img src="docs/assets/results/seed-consistency-light.png" width="100%" alt="SatTSR's error advantage over Farneback for each training seed with 95% intervals. The first 10-minute test crosses zero and was rejected; the new 10-minute hold-out and the 1-minute test are positive in all three seeds">
  </picture>
</p>

| Pre-registered question | Verdict | Record |
|:---|:---|:---|
| Does the 10-minute model beat Farneback? (first test) | ❌ **Rejected**: 1 of 3 seeds. A later re-run traced this to a missing-data fill deviation; the verdict stands | [H1](docs/test-result.md) |
| Do the same models beat it on a new hold-out? | ✅ 3 of 3 seeds, +0.075 to +0.079 K | [H1′](docs/h1prime-result.md) |
| Does a 1-minute model beat Farneback? | ✅ 3 of 3 seeds, +0.19 K, 11 of 11 weeks; one checkpoint later overwritten | [H1-1min](docs/h1-1min-result.md) |
| Does it beat linear blending on PSNR? | ✅ Mean +2.59 dB; holds on seeds 2024 and 7 alone | [H2-1min](docs/h1-1min-result.md) |
| Does classical flow beat a learned flow network (RAFT-lite)? | ✅ +1.24 dB, and +1.05 dB on the new hold-out | [H2](docs/test-result.md), [H2′](docs/h1prime-result.md) |
| Is a 408,560-parameter model non-inferior to the 1,126,544-parameter one? | ✅ 3 of 3 seeds | [H4′](docs/h1prime-result.md) |

### Uncertainty

SatTSR can also predict a per-pixel standard deviation, σ. The pre-registered calibration rule was met by **2 of 3 seeds**; seed 1337 missed it (z-spread 0.891, lower limit 0.90). In the most uncertain cold-cloud pixels, seeds 2024 and 7 **underestimate** their error, so σ should not be read as a bound. See the [calibration charts](docs/results/figures.md#uncertainty).

### Other sensors

INSAT-3DR, confirmatory, 30-minute spacing:

| Test | Seeds 7 / 1337 / 2024 | Verdict |
|:---|:---|:---|
| Fine-tuned model vs Farneback, MAE margin | +0.107 / +0.123 / +0.112 K | ✅ Accepted |
| Fine-tuned vs GOES-trained model without fine-tuning, PSNR margin | +0.403 / +0.384 / +0.404 dB | ✅ Accepted |
| Classical flow vs RAFT-lite, PSNR margin | +0.221 / +0.107 / +0.137 dB | ✅ Accepted |

Ten test days per seed, so intervals are indicative ([multi-seed](docs/insat-multiseed-result.md), [RAFT ablation](docs/insat-raft-multiseed-result.md)). The cyclone animation at the top is the only INSAT imagery on this page.

A [Himawari-8 retrain](docs/himawari-sweep-result.md) was also positive against Farneback, but it is exploratory and **not** pre-registered. It and the unfinished convection studies are listed in [other studies](docs/studies.md).

## Dashboard

A FastAPI service with a React front end plays observed and synthesised frames. The screenshots show one held-out GOES-19 day, run with a variance checkpoint; the figures on screen describe that day only and are not a study result.

<p align="center">
  <img src="docs/assets/dashboard/overview.png" width="100%" alt="SatTSR dashboard: run summary, frame player showing a synthetic frame, and metadata panels">
</p>

<p align="center">
  <img src="docs/assets/dashboard/advantage.png" width="100%" alt="Advantage map over one synthetic frame with its legend: tiles where the model has lower error, where Farneback does, and where they are approximately equal">
</p>

**The advantage map** compares each 32-pixel tile with the held-out observation. Green hatching: SatTSR has the lower error. Purple hatching: Farneback does. Dots: equal within ±0.05 K. It describes one frame and is not a significance test.

Features: playback at original or interpolated cadence; error, advantage, uncertainty and flow overlays; pixel inspection; NetCDF, SVG and PNG export. Start it with `uvicorn web.app:app`, open http://localhost:8000 and enter the dashboard from the landing page.

## How it works

| Stage | What happens |
|:---|:---|
| **Input** | Two brightness-temperature frames of the same scene, and the target time between them |
| **Motion** | Classical Farneback optical flow gives a first estimate of where clouds moved |
| **Correction** | A small network (IFNet) refines the motion and blends the two warped frames; RefineNet adds a bounded correction |
| **Output** | One frame at that time, written to NetCDF with `synthetic=1`; optionally a per-pixel uncertainty |
| **Sensors** | One model per sensor domain: trained on GOES-19, fine-tuned for INSAT-3DR, retrained for Himawari-8 |

<details>
<summary><b>System architecture</b></summary>

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/system-architecture-dark.svg">
    <img src="docs/assets/system-architecture-light.svg" width="100%" alt="System diagram: sensor readers build a frame cache; training and evaluation read it; inference writes flagged NetCDF products served by FastAPI to a React dashboard">
  </picture>
</p>

Sensor-specific readers regrid each scan to a common grid and cache it in kelvin. Training and evaluation read the cache. Inference fills missing pixels, tiles the field, runs the model and writes a product that the dashboard serves.

</details>

<details>
<summary><b>Model architecture</b></summary>

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/model-architecture-dark.svg">
    <img src="docs/assets/model-architecture-light.svg" width="720" alt="Model diagram: Farneback flow is scaled to the target time, refined by three IFBlocks, the two warped frames are fused by a mask, and RefineNet adds a residual; an optional head predicts variance">
  </picture>
</p>

- **Optical flow.** Farneback flow is computed in both directions and scaled to the target time. A learned RAFT-lite variant was tested and did worse. The configuration default is `raft`; the headline experiments set `classical`.
- **IFNet.** Three blocks, coarse to fine, correct the flow and a blending mask.
- **RefineNet.** A two-level U-Net adds a residual limited to ±0.5 of the normalised range.
- **Variance head (optional).** A small extra branch, present only in variance checkpoints.

</details>

## Installation and quickstart

```bash
git clone https://github.com/ArnavJakate007/sattsr-thermal-interpolation.git
cd sattsr-thermal-interpolation
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
```

**The trained weights are not released**, so none of these commands runs the model. Their recorded SHA-256 hashes are in [reproducibility](docs/reproducibility.md#checkpoint-hashes).

| Task | Command |
|:---|:---|
| Run the tests | `pytest tests/ -q -m "not slow"` |
| Redraw the result charts from public data | `python scripts/make_result_charts.py` |
| Smoke-test the pipeline (linear blend of random noise) | `python scripts/demo_synthetic.py` |
| Install download extras | `pip install -e ".[dev,download]"` |
| Download GOES-19 data | `python scripts/download_goes19.py` |

The full command list is in [docs/commands.md](docs/commands.md).

## Technology stack

| Layer | Tools |
|:---|:---|
| Model and training | Python 3.11+, PyTorch |
| Scientific data | NumPy, SciPy, pandas, xarray, netCDF4, pyproj, OpenCV, scikit-image |
| Command line and config | Typer, Pydantic, YAML |
| Service | FastAPI, Uvicorn |
| Front end | React, TypeScript, Vite, D3, Chart.js, Leaflet |
| Quality | pytest, Ruff, Vitest, GitHub Actions |

## Repository structure

```text
src/sattsr/     models, data, training, losses, evaluation, inference, sensor readers
configs/        named experiment configurations
scripts/        data download, training, evaluation and figure generators
experiments/    frozen split manifests and study records
web/            FastAPI app, React source (frontend/) and the built front end (static/)
tests/          pytest suite
docs/           pre-registrations, results, paper, figures and assets
```

## Limitations and future work

**Limitations**

- **Not independently reproducible.** The published summaries make the numbers traceable, but model errors cannot be recomputed from this repository ([reproducibility](docs/reproducibility.md)).
- **One checkpoint is unverifiable.** The 1-minute seed-1337 file was overwritten after scoring.
- **Narrow data.** GOES-19 mesoscale scenes, weighted towards active weather; one thermal band; 8 to 11 test weeks, so intervals are indicative.
- **Missing regimes.** The 1-minute test set has no cyclonic scenes, only 50 growing-cooling cases and no vigorous ones. The 10-minute mesoscale set has neither growing nor vigorous cases.
- **Small absolute gains.** 0.05 K over linear at 1 minute; about 0.08 K over Farneback at 10 minutes.
- **Untested uses.** Densifying a 10-minute sequence to 1-minute resolution (nine frames per gap) has not been validated.
- **Not operational.** No forecasting or warning value is claimed or tested.

**Future work**

- Release weights with their recorded hashes.
- Test on scenes with rapid convective growth and on more sectors.
- Validate multi-frame densification.
- Complete the registered or unfinished studies.

## Documentation and references

| Topic | Where |
|:---|:---|
| Result summaries and how they were calculated | [docs/results/](docs/results/README.md) |
| All result charts | [docs/results/figures.md](docs/results/figures.md) |
| Exploratory and unfinished studies | [docs/studies.md](docs/studies.md) |
| Checkpoint hashes, verification levels, data terms | [docs/reproducibility.md](docs/reproducibility.md) |
| Glossary | [docs/glossary.md](docs/glossary.md) |
| Commands | [docs/commands.md](docs/commands.md) |
| Other result records | [calibration](docs/calibration-rerun-result.md) · [TV-L1](docs/tvl1-baseline-result.md) |
| Claims audit | [docs/claims-audit.md](docs/claims-audit.md) |
| Paper draft | [docs/paper/](docs/paper/) |
| Contributing | [CONTRIBUTING.md](CONTRIBUTING.md): register a hypothesis in `docs/` before scoring test data |

**Built and reused.** IFNet is adapted from [RIFE](https://github.com/megvii-research/ECCV2022-RIFE) (ECCV 2022); the classical baseline is OpenCV's Farneback flow. The sensor pipeline, frozen splits, pre-registration workflow, provenance flag, variance head and dashboard are this project's work.

**Data.** GOES-19: [NOAA GOES-R](https://www.goes-r.gov/). Himawari-8: Japan Meteorological Agency. INSAT-3DR product `3RIMG_L1C_ASIA_MER`, DOI `10.19038/SAC/10/3RIMG_L1C_ASIA_MER`; Data Source MOSDAC/SAC/ISRO, https://mosdac.gov.in. Each product is subject to its agency's terms.

**Author.** Arnav Jakate, [@ArnavJakate007](https://github.com/ArnavJakate007). No license has been chosen for this repository yet.
