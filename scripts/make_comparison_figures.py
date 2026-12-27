"""Draw the README reconstruction figures from held-out GOES-19 frames.

The README shows a zoomed crop of the median case (in a light and a dark version);
the full comparison grids are linked from it. Every satellite image uses the
dashboard's infrared scale. The crop is not chosen by eye: it is the window where
linear blending has its largest mean error.

Needs the checkpoints and the frame cache, neither of which is public. The samples
are not chosen by eye: for each study the triplets are ordered by SatTSR's recorded
per-sample MAE (ties: earlier timestamp) and the nearest-rank median and 90th
percentile are taken, k = ceil(q * n). Each panel's MAE is recomputed and compared
with the recorded value; a difference above 0.001 K stops the script.

    python scripts/make_comparison_figures.py
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import subprocess
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import torch
from figure_style import (
    ASSETS,
    FARNEBACK,
    MUTED,
    RESULTS,
    ROOT,
    SATTSR,
    TEAL,
    TEXT,
    apply_style,
    save,
)
from matplotlib.colors import LinearSegmentedColormap, ListedColormap
from matplotlib.patches import Rectangle

sys.path.insert(0, str(ROOT / "scripts"))

from export_result_summaries import triplets_for  # noqa: E402

from sattsr.config import Config  # noqa: E402
from sattsr.data.index import load_cached  # noqa: E402
from sattsr.eval.baselines import farneback_warp, linear_blend  # noqa: E402
from sattsr.infer.recursive import _predict  # noqa: E402
from sattsr.models.interpolator import build_model  # noqa: E402
from sattsr.train.checkpoint import load_checkpoint  # noqa: E402
from sattsr.viz.colormap import bt_to_rgb  # noqa: E402

QUANTILES = ((0.5, "median"), (0.9, "90th percentile"))
MISSING = "#B04FC4"
DIFF = LinearSegmentedColormap.from_list("diff", [FARNEBACK, "#2B3A49", SATTSR])
BT_RANGE = (180.0, 310.0)
BT = ListedColormap(bt_to_rgb(np.linspace(*BT_RANGE, 1024))[:, :] / 255).with_extremes(bad=MISSING)
CROP = 72  # pixels on a side, of the 210-pixel mesoscale field
ERR = plt.get_cmap("magma").with_extremes(bad=MISSING)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def git_commit() -> str:
    return subprocess.run(
        ["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True, check=True
    ).stdout.strip()


def select(table: str) -> list[dict]:
    """The nearest-rank median and 90th-percentile triplets of one recorded run."""
    path = RESULTS / "samples" / f"{table}.csv"
    with path.open(encoding="utf-8", newline="") as fh:
        rows = list(csv.DictReader(fh))
    model = [r for r in rows if r["method"] == "model" and r["mae_k"]]
    ordered = sorted(model, key=lambda r: (float(r["mae_k"]), r["timestamp_utc"]))
    cases = []
    for q, label in QUANTILES:
        k = math.ceil(q * len(ordered))
        stamp = ordered[k - 1]["timestamp_utc"]
        cases.append(
            {
                "label": label,
                "q": q,
                "k": k,
                "n": len(ordered),
                "timestamp": stamp,
                "category": ordered[k - 1]["category"],
                "recorded": {
                    r["method"]: float(r["mae_k"])
                    for r in rows
                    if r["timestamp_utc"] == stamp and r["mae_k"]
                },
            }
        )
    return cases


def load_model(name: str, device: torch.device):
    path = ROOT / "checkpoints" / name / "best.pt"
    payload = torch.load(path, map_location="cpu", weights_only=False)
    cfg = Config.model_validate(payload["config"])
    model = build_model(cfg.model)
    load_checkpoint(path, model, strict=True)
    return model.eval().to(device), cfg, sha256(path)


def error(pred: np.ndarray, truth: np.ndarray) -> np.ndarray:
    return np.abs(pred.astype(np.float64) - truth)


def reconstruct(case: dict, source: str, model, cfg, device) -> dict:
    triplet = triplets_for(source)[case["timestamp"]]
    i0, truth, i2 = (load_cached(r) for r in (triplet.t0, triplet.t1, triplet.t2))
    t = float(triplet.t)
    norm = cfg.data.normalization
    sat, variance = _predict(
        model,
        i0,
        i2,
        device=device,
        norm=norm,
        tile_size=cfg.train.tile_size,
        tile_overlap=cfg.train.tile_overlap,
        t=t,
        batch_size=8,
        want_variance=getattr(model, "variance", None) is not None,
    )
    frames = {
        "model": sat,
        "farneback": farneback_warp(i0, i2, t, data_range=norm.data_range),
        "linear": linear_blend(i0, i2, t),
    }
    mae = {name: float(np.nanmean(error(frame, truth))) for name, frame in frames.items()}
    for name, recorded in case["recorded"].items():
        if abs(mae[name] - recorded) > 1e-3:
            raise SystemExit(
                f"STOPPED: {case['timestamp']} {name} MAE {mae[name]:.4f} K differs from "
                f"the recorded {recorded:.4f} K"
            )
    return {
        "i0": i0,
        "truth": truth,
        "i2": i2,
        "frames": frames,
        "mae": mae,
        "variance": variance,
        "times": [r.timestamp for r in (triplet.t0, triplet.t1, triplet.t2)],
    }


def panel(ax, image, title, *, colour=TEXT, **kwargs):
    drawn = ax.imshow(np.ma.masked_invalid(image), interpolation="nearest", **kwargs)
    ax.set_title(title, fontsize=9.5, color=colour, pad=4)
    ax.set_xticks([])
    ax.set_yticks([])
    ax.grid(False)
    for spine in ax.spines.values():
        spine.set_visible(False)
    return drawn


def comparison(filename: str, heading: str, table: str, source: str, checkpoint: str, device):
    model, cfg, digest = load_model(checkpoint, device)
    cases = select(table)
    for case in cases:
        case["result"] = reconstruct(case, source, model, cfg, device)

    errors = [
        error(frame, case["result"]["truth"])
        for case in cases
        for frame in case["result"]["frames"].values()
    ]
    stacked = np.concatenate([e[np.isfinite(e)] for e in errors])
    err_max = float(np.ceil(np.percentile(stacked, 99) * 10) / 10)
    lo, hi = BT_RANGE

    # Fixed positions in inches: (left, top) measured from the top-left corner.
    width, height = 10.4, 9.75
    size, gap, left = 1.56, 0.12, 0.22
    fig = plt.figure(figsize=(width, height))

    def place(col: int, top: float, w: float = size, h: float = size):
        x = left + col * (size + gap)
        return fig.add_axes((x / width, 1 - (top + h) / height, w / width, h / height))

    def write(x: float, top: float, text: str, **kwargs):
        fig.text(x / width, 1 - top / height, text, va="top", **kwargs)

    write(width / 2, 0.12, heading, ha="center", fontsize=13.5, fontweight="bold")
    for index, case in enumerate(cases):
        result = case["result"]
        t0, t1, t2 = result["times"]
        base = 0.52 + index * 4.2
        write(
            width / 2,
            base,
            f"{case['label'].capitalize()} case  ·  {t1:%Y-%m-%d %H:%M:%S} UTC  ·  "
            f"{case['category']}  ·  rank {case['k']} of {case['n']}",
            ha="center",
            fontsize=10.5,
            color=TEAL,
        )
        first, second = base + 0.52, base + 0.52 + size + 0.34
        top_row = (
            (result["i0"], f"input {t0:%H:%M:%S}", TEXT),
            (result["i2"], f"input {t2:%H:%M:%S}", TEXT),
            (result["truth"], "observed middle", TEXT),
            (result["frames"]["linear"], "linear", MUTED),
            (result["frames"]["farneback"], "Farneback", FARNEBACK),
            (result["frames"]["model"], "SatTSR (synthetic)", TEAL),
        )
        for col, (image, title, colour) in enumerate(top_row):
            bt = panel(place(col, first), image, title, colour=colour, cmap=BT, vmin=lo, vmax=hi)
        errs = {n: error(f, result["truth"]) for n, f in result["frames"].items()}
        gain = errs["farneback"] - errs["model"]
        span = float(np.ceil(np.nanpercentile(np.abs(gain), 99) * 10) / 10)
        case["span"] = span
        write(
            left,
            second + 0.05,
            "mean absolute error (K)\n"
            f"linear      {result['mae']['linear']:.3f}\n"
            f"Farneback  {result['mae']['farneback']:.3f}\n"
            f"SatTSR     {result['mae']['model']:.3f}\n\n"
            "Farneback vs SatTSR:\n"
            "teal = SatTSR closer\n"
            f"orange = Farneback closer\nrange ±{span:g} K",
            fontsize=9.2,
            linespacing=1.35,
        )
        panel(place(2, second), gain, "error difference", cmap=DIFF, vmin=-span, vmax=span)
        for col, name in zip((3, 4, 5), ("linear", "farneback", "model"), strict=True):
            err = panel(
                place(col, second), errs[name], "absolute error", cmap=ERR, vmin=0, vmax=err_max
            )

    for col, mappable, label, extend in (
        (0, bt, "brightness temperature (K)  ·  dashboard infrared scale", "neither"),
        (3, err, "absolute error (K)  ·  one scale for every error panel", "max"),
    ):
        ax = place(col, 9.2, w=3 * size + 2 * gap, h=0.14)
        fig.colorbar(mappable, cax=ax, orientation="horizontal", extend=extend)
        ax.set_title(label, fontsize=9, color=MUTED)
        ax.tick_params(labelsize=8.5)
    save(fig, filename, dpi=170)

    sidecar = {
        "figure": filename,
        "script": "scripts/make_comparison_figures.py",
        "git_commit": git_commit(),
        "checkpoint": f"checkpoints/{checkpoint}/best.pt",
        "checkpoint_sha256": digest,
        "recorded_run": f"docs/results/runs/{table}.json",
        "selection_rule": "order by SatTSR per-sample MAE (ties: earlier time); k = ceil(q * n)",
        "brightness_temperature_range_k": [lo, hi],
        "error_range_k": [0, err_max],
        "cases": [
            {
                "q": c["q"],
                "k": c["k"],
                "n": c["n"],
                "target_time": c["timestamp"],
                "category": c["category"],
                "input_times": [
                    c["result"]["times"][0].isoformat(),
                    c["result"]["times"][2].isoformat(),
                ],
                "mae_k": {k: round(v, 6) for k, v in c["result"]["mae"].items()},
                "difference_range_k": c["span"],
            }
            for c in cases
        ],
    }
    path = (ASSETS / filename).with_suffix(".json")
    path.write_text(json.dumps(sidecar, indent=2) + "\n", encoding="utf-8", newline="\n")
    return cases


def uncertainty_cases(device) -> None:
    model, cfg, digest = load_model("var_s1337", device)
    cases = select("calibration_rerun__var_s1337")
    fig, axes = plt.subplots(2, 4, figsize=(9.6, 5.1), layout="constrained")
    fig.suptitle(
        "Does the predicted uncertainty sit where the error is?  ·  variance head, seed 1337",
        fontsize=12.5,
        fontweight="bold",
    )
    records = []
    for row, case in zip(axes, cases, strict=True):
        result = reconstruct(case, "configs/var_s1337.yaml", model, cfg, device)
        truth, sat = result["truth"], result["frames"]["model"]
        sigma = np.sqrt(result["variance"])
        err = error(sat, truth)
        top = float(np.ceil(max(np.nanpercentile(sigma, 99), np.nanpercentile(err, 99))))
        lo, hi = BT_RANGE
        panel(
            row[0],
            truth,
            f"observed  {result['times'][1]:%Y-%m-%d %H:%M}",
            cmap=BT,
            vmin=lo,
            vmax=hi,
        )
        panel(row[1], sat, "SatTSR (synthetic)", colour=TEAL, cmap=BT, vmin=lo, vmax=hi)
        panel(row[2], sigma, "predicted σ", cmap=ERR, vmin=0, vmax=top)
        drawn = panel(
            row[3],
            err,
            f"absolute error (MAE {result['mae']['model']:.3f} K)",
            cmap=ERR,
            vmin=0,
            vmax=top,
        )
        row[0].set_ylabel(f"{case['label']} case", color=TEAL, fontsize=10)
        bar = fig.colorbar(drawn, ax=row[2:], shrink=0.85, extend="max")
        bar.set_label("K (same scale for σ and error)", fontsize=8.5)
        records.append(
            {
                "q": case["q"],
                "k": case["k"],
                "n": case["n"],
                "target_time": case["timestamp"],
                "mae_k": round(result["mae"]["model"], 6),
                "scale_max_k": top,
            }
        )
    fig.supxlabel(
        "σ is a per-pixel standard deviation, not a bound; see the calibration chart for how "
        "well it matches error overall",
        color=MUTED,
        fontsize=9,
    )
    save(fig, "results/uncertainty-cases.png", dpi=170)
    path = ASSETS / "results" / "uncertainty-cases.json"
    path.write_text(
        json.dumps(
            {
                "script": "scripts/make_comparison_figures.py",
                "git_commit": git_commit(),
                "checkpoint_sha256": digest,
                "cases": records,
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
        newline="\n",
    )


def worst_window(err: np.ndarray, size: int) -> tuple[int, int]:
    """Top-left corner of the size x size window with the largest mean error.

    Windows with any missing pixel are skipped.
    """
    views = np.lib.stride_tricks.sliding_window_view(err, (size, size))
    score = views.mean(axis=(2, 3))  # NaN wherever the window has a missing pixel
    return tuple(int(v) for v in np.unravel_index(np.nanargmax(score), score.shape))


def crop_figure(device) -> None:
    """The README's zoomed crop of the H1' median case, light and dark."""
    model, cfg, digest = load_model("clean_classical_s1337", device)
    case = select("h1prime__test_clean_classical_s1337")[0]
    result = reconstruct(case, "mesoscale", model, cfg, device)
    truth, frames = result["truth"], result["frames"]
    top, left = worst_window(error(frames["linear"], truth), CROP)
    window = (slice(top, top + CROP), slice(left, left + CROP))
    errs = {n: error(f, truth)[window] for n, f in frames.items()}
    err_max = float(np.ceil(np.percentile(np.concatenate([e.ravel() for e in errs.values()]), 98)))
    crop_mae = {n: float(e.mean()) for n, e in errs.items()}

    for theme in ("light", "dark"):
        colours = apply_style(theme)
        # 8.23 in wide at 200 dpi: shown on GitHub at half size, so 10 pt reads as 14 px.
        fig, axes = plt.subplots(2, 4, figsize=(8.23, 4.3), layout="constrained")
        fig.get_layout_engine().set(w_pad=0.03, h_pad=0.03, wspace=0.02, hspace=0.04)
        columns = (
            ("observed", truth, colours["text"]),
            ("linear", frames["linear"], colours["text"]),
            ("Farneback", frames["farneback"], colours["farneback"]),
            ("SatTSR (synthetic)", frames["model"], colours["sattsr"]),
        )
        for ax, (title, image, colour) in zip(axes[0], columns, strict=True):
            bt = panel(ax, image[window], title, colour=colour, cmap=BT, vmin=180, vmax=310)
            ax.title.set_fontsize(11)

        # Bottom left: the whole field, with the crop outlined.
        panel(
            axes[1][0],
            truth,
            "where the crop is",
            colour=colours["text"],
            cmap=BT,
            vmin=180,
            vmax=310,
        )
        axes[1][0].add_patch(Rectangle((left, top), CROP, CROP, fill=False, lw=2.5, ec="#FF2BD6"))
        for ax, name in zip(axes[1][1:], ("linear", "farneback", "model"), strict=True):
            drawn = panel(
                ax,
                errs[name],
                f"error {crop_mae[name]:.2f} K",
                colour=colours["text"],
                cmap=ERR,
                vmin=0,
                vmax=err_max,
            )
        for ax in axes[1]:
            ax.title.set_fontsize(10.5)

        for mappable, row, label, extend in (
            (bt, axes[0], "brightness temperature (K)", "neither"),
            (drawn, axes[1], "absolute error (K)", "max"),
        ):
            bar = fig.colorbar(mappable, ax=row, shrink=0.9, aspect=14, pad=0.012, extend=extend)
            bar.set_label(label.replace(" (", "\n("), fontsize=8.5, color=colours["muted"])
            bar.ax.tick_params(labelsize=8.5)
            bar.outline.set_visible(False)
        save(fig, f"crop-median-{theme}.png", dpi=200)
    apply_style()

    path = ASSETS / "crop-median.json"
    path.write_text(
        json.dumps(
            {
                "script": "scripts/make_comparison_figures.py",
                "git_commit": git_commit(),
                "checkpoint_sha256": digest,
                "case": {"target_time": case["timestamp"], "k": case["k"], "n": case["n"]},
                "crop_rule": "window with the largest mean linear-blend error",
                "crop_top_left_size": [top, left, CROP],
                "full_field_mae_k": {k: round(v, 6) for k, v in result["mae"].items()},
                "crop_mae_k": {k: round(v, 6) for k, v in crop_mae.items()},
                "error_scale_max_k": err_max,
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
        newline="\n",
    )
    print(json.dumps({"crop": crop_mae, "full": result["mae"]}))


def main() -> None:
    argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    ).parse_args()
    apply_style()
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    crop_figure(device)
    comparison(
        "reconstruction-comparison.png",
        "Held-out GOES-19, 10-minute spacing (H1′): inputs 20 minutes apart",
        "h1prime__test_clean_classical_s1337",
        "mesoscale",
        "clean_classical_s1337",
        device,
    )
    comparison(
        "reconstruction-comparison-1min.png",
        "Held-out GOES-19, 1-minute spacing (H1-1min): inputs 2 minutes apart",
        "h1_1min__test_clean_classical_1min_s2024",
        "configs/paper_classical_1min.yaml",
        "paper_classical_1min_s2024",
        device,
    )
    uncertainty_cases(device)


if __name__ == "__main__":
    main()
