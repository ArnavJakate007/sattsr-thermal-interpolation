"""Draw the result charts from the tracked files under docs/results/.

The README shows two, each in a light and a dark version: the MAE summary and the
per-seed margins. The rest are linked from docs/results/figures.md.

Needs no checkpoint, data or untracked report, so it runs in a fresh clone:

    python scripts/make_result_charts.py
"""

from __future__ import annotations

import argparse
import json

import matplotlib.pyplot as plt
import numpy as np
from figure_style import (
    BACKGROUND,
    FARNEBACK,
    LINEAR,
    MUTED,
    RESULTS,
    SATTSR,
    TEAL,
    TEXT,
    TVL1,
    apply_style,
    save,
)

SEEDS = (1337, 2024, 7)
METHODS = (
    ("linear", "Linear", LINEAR),
    ("farneback", "Farneback", FARNEBACK),
    ("tvl1", "TV-L1", TVL1),
    ("model", "SatTSR", SATTSR),
)
#: Seed whose checkpoint was overwritten: its recorded value is drawn hollow.
UNVERIFIABLE = {("h1_1min__test_clean_classical_1min", 1337)}


def run(stem: str) -> dict:
    return json.loads((RESULTS / "runs" / f"{stem}.json").read_text(encoding="utf-8"))


def seeds_of(stem: str) -> list[dict]:
    return [run(f"{stem}_s{seed}") for seed in SEEDS]


#: The two experiments, in the order every chart shows them.
EXPERIMENTS = (
    ("1-minute spacing  ·  H1-1min  ·  3,273 triplets", "h1_1min__test_clean_classical_1min"),
    ("10-minute spacing  ·  H1′  ·  356 triplets", "h1prime__test_clean_classical"),
)


def scores(stem: str, metric: str, colours: dict[str, str]) -> list[tuple[str, float, str]]:
    """(name, value, colour) for every method scored on one experiment."""
    runs = seeds_of(stem)
    found = []
    for key, name, _ in METHODS:
        if key == "tvl1":
            if not stem.startswith("h1prime"):
                continue
            value = run("h1prime__baseline_tvl1")["mean_metrics"]["tvl1"][metric]
        elif key == "model":
            value = float(np.mean([r["summary"]["overall"][key][metric] for r in runs]))
        else:
            value = runs[0]["summary"]["overall"][key][metric]
        found.append((name, value, colours["sattsr" if key == "model" else key]))
    return found


def bars(ax, rows: list[tuple[str, float, str]], text: str, colour: str, size: float) -> None:
    """Horizontal bars from zero, each named on the axis and labelled at its end."""
    names, values, fills = zip(*rows, strict=True)
    y = np.arange(len(names))
    ax.barh(y, values, height=0.64, color=fills)
    for i, value in enumerate(values):
        ax.annotate(
            text.format(value),
            (value, i),
            xytext=(4, 0),
            textcoords="offset points",
            va="center",
            fontsize=size,
            color=colour,
        )
    ax.set_yticks(y, names, fontsize=size)
    ax.set_ylim(len(names) - 0.5, -0.5)
    ax.set_xlim(0, max(values) * 1.24)
    ax.set_xticks([])
    ax.grid(False)
    ax.spines["bottom"].set_visible(False)
    ax.tick_params(axis="y", length=0)


def mae_summary(theme: str) -> None:
    """The README's one results chart: mean absolute error on both experiments."""
    colours = apply_style(theme)
    fig, axes = plt.subplots(1, 2, figsize=(8.23, 2.5), layout="constrained")
    fig.suptitle(
        "Mean absolute error on held-out GOES-19, in kelvin (shorter is better)",
        fontsize=12,
        fontweight="bold",
    )
    headings = ("1-minute spacing", "10-minute spacing")
    for ax, heading, (_, stem) in zip(axes, headings, EXPERIMENTS, strict=True):
        bars(ax, scores(stem, "mae", colours), "{:.3f}", colours["text"], 10.5)
        ax.set_title(heading, fontsize=11, loc="left")
    save(fig, f"results/mae-summary-{theme}.png", dpi=200)


def model_comparison() -> None:
    """MAE, RMSE and PSNR of every method, one row per experiment, axes from zero."""
    colours = apply_style()
    metrics = (
        ("mae", "MAE (K), lower is better", "{:.3f}"),
        ("rmse", "RMSE (K), lower is better", "{:.3f}"),
        ("psnr", "PSNR (dB), higher is better", "{:.1f}"),
    )
    fig = plt.figure(figsize=(8.8, 5.2), layout="constrained")
    fig.suptitle("Every method on the same held-out frames", fontsize=14, fontweight="bold")
    for sub, (heading, stem) in zip(fig.subfigures(2, 1), EXPERIMENTS, strict=True):
        sub.set_facecolor(BACKGROUND)
        sub.suptitle(heading, color=TEAL, fontsize=11.5)
        for ax, (metric, label, text) in zip(sub.subplots(1, 3), metrics, strict=True):
            bars(ax, scores(stem, metric, colours), text, TEXT, 9.5)
            ax.set_title(label, fontsize=10, loc="left")
    fig.supxlabel(
        "SatTSR is the mean of seeds 1337, 2024 and 7. TV-L1 was scored on H1′ only.",
        color=MUTED,
        fontsize=9,
    )
    save(fig, "results/model-comparison.png")


def seed_consistency(theme: str) -> None:
    """Per-seed MAE margin over Farneback with 95% week-block intervals."""
    colours = apply_style(theme)
    accepted, neutral = colours["sattsr"], colours["muted"]
    panels = (
        (
            "✗  First test, 10-minute (H1): REJECTED, 1 of 3 seeds",
            "test_10min__test_clean_classical",
            colours["text"],
        ),
        (
            "Same test re-run after a protocol fix (post-hoc: does not change the verdict)",
            "test_fixed__test_clean_classical",
            neutral,
        ),
        (
            "✓  New 10-minute hold-out (H1′): accepted, 3 of 3",
            "h1prime__test_clean_classical",
            accepted,
        ),
        (
            "✓  1-minute (H1-1min): accepted (hollow: checkpoint since overwritten)",
            "h1_1min__test_clean_classical_1min",
            accepted,
        ),
    )
    fig, axes = plt.subplots(4, 1, figsize=(8.23, 6.2), sharex=True, layout="constrained")
    fig.suptitle(
        "SatTSR's error advantage over Farneback, per training seed",
        fontsize=12,
        fontweight="bold",
    )
    for ax, (title, stem, colour) in zip(axes, panels, strict=True):
        for y, (seed, data) in enumerate(zip(SEEDS, seeds_of(stem), strict=True)):
            ci = data["intervals"]["mae_vs_farneback"]
            ax.plot([ci["lo"], ci["hi"]], [y, y], color=colours["sattsr"], lw=2)
            hollow = (stem, seed) in UNVERIFIABLE
            ax.plot(
                ci["estimate"],
                y,
                "o",
                ms=7,
                color=colours["background"] if hollow else colours["sattsr"],
                mec=colours["sattsr"],
                mew=2,
            )
            ax.annotate(
                f"{ci['estimate']:+.3f} K",
                (ci["hi"], y),
                xytext=(7, 0),
                textcoords="offset points",
                va="center",
                fontsize=9.5,
            )
        ax.axvline(0, color=colours["text"], lw=1, ls="--")
        ax.set_yticks(range(3), [f"seed {s}" for s in SEEDS], fontsize=9.5)
        ax.set_ylim(2.6, -0.6)
        ax.set_title(title, fontsize=10.5, color=colour, loc="left")
        ax.grid(axis="y", visible=False)
    axes[-1].set_xlim(-0.27, 0.34)
    axes[-1].set_xlabel(
        "MAE margin in kelvin: right of zero means SatTSR has the lower error\n"
        "bars are 95% block-bootstrap intervals (week blocks)",
        fontsize=10,
    )
    save(fig, f"results/seed-consistency-{theme}.png", dpi=200)


def improvement() -> None:
    """PSNR margin over each baseline, per experiment, including the rejected one."""
    studies = (
        ("H1-1min\n1-minute, accepted", "h1_1min__test_clean_classical_1min"),
        ("H1′\n10-min mesoscale, accepted", "h1prime__test_clean_classical"),
        ("H1 as run\n10-minute, REJECTED", "test_10min__test_clean_classical"),
    )
    fig, axes = plt.subplots(
        1, 2, figsize=(8.8, 4.2), sharey=True, sharex=True, layout="constrained"
    )
    fig.suptitle("PSNR margin of SatTSR over each baseline (dB)", fontsize=14, fontweight="bold")
    for ax, (other, name, colour) in zip(
        axes,
        (("linear", "over linear blending", LINEAR), ("farneback", "over Farneback", FARNEBACK)),
        strict=True,
    ):
        for y, (_, stem) in enumerate(studies):
            margins = []
            for data in seeds_of(stem):
                overall = data["summary"]["overall"]
                margins.append(overall["model"]["psnr"] - overall[other]["psnr"])
            mean = float(np.mean(margins))
            rejected = "REJECTED" in studies[y][0]
            ax.barh(
                y,
                mean,
                height=0.5,
                color=colour,
                alpha=0.4 if rejected else 1.0,
                hatch="///" if rejected else None,
            )
            ax.plot(margins, [y] * 3, "o", ms=5, color=TEXT, mec=BACKGROUND, mew=1)
            ax.annotate(
                f"mean {mean:+.2f}",
                (max(*margins, mean), y),
                xytext=(8, 0),
                textcoords="offset points",
                va="center",
                fontsize=9.5,
            )
        ax.axvline(0, color=TEXT, lw=1)
        ax.set_title(name, fontsize=11)
        ax.grid(axis="y", visible=False)
    axes[0].set_yticks(range(len(studies)), [label for label, _ in studies], fontsize=9.5)
    axes[0].set_ylim(len(studies) - 0.5, -0.5)
    axes[0].set_xlim(-1.5, 10.5)
    fig.supxlabel(
        "dots: seeds 1337, 2024, 7  ·  difference of per-run mean PSNR  ·  "
        "do not compare rows: different test sets",
        color=MUTED,
        fontsize=9,
    )
    save(fig, "results/performance-improvement.png")


def uncertainty() -> None:
    """Reliability diagrams from the recorded calibration bins."""
    fig, axes = plt.subplots(
        1, 3, figsize=(8.8, 4.2), sharex=True, sharey=True, layout="constrained"
    )
    fig.suptitle(
        "Predicted uncertainty against actual error  ·  160 test triplets per seed\n"
        "dashed: perfect  ·  rule: z-spread in [0.90, 1.10], calibration error < 0.20 K",
        fontsize=11.5,
        fontweight="bold",
    )
    records = [
        json.loads((RESULTS / "calibration" / f"cal_s{seed}.json").read_text("utf-8"))
        for seed in SEEDS
    ]
    # One square range that holds every recorded bin, so no point is cut off.
    top = 1.05 * max(
        max(b["predicted"], b["observed"])
        for data in records
        for stratum in ("all", "convective")
        for b in data[stratum]["bins"]
    )
    for ax, seed, data in zip(axes, SEEDS, records, strict=True):
        ax.plot([0, top], [0, top], color=MUTED, lw=1, ls="--")
        for stratum, label, colour, marker in (
            ("all", "all pixels", TEAL, "o"),
            ("convective", "cold cloud (< 235 K)", TEXT, "^"),
        ):
            bins = data[stratum]["bins"]
            ax.plot(
                [b["predicted"] for b in bins],
                [b["observed"] for b in bins],
                marker=marker,
                ms=4.5,
                lw=1.6,
                color=colour,
                label=label,
            )
        z, err = data["all"]["z_spread"], data["all"]["calibration_error"]
        passes = 0.90 <= z <= 1.10 and err < 0.20
        ax.set_title(
            f"seed {seed}: {'meets rule' if passes else 'misses rule'}",
            fontsize=11,
            color=TEAL if passes else TEXT,
        )
        ax.text(
            0.04,
            0.96,
            f"z-spread {z:.3f}\ncal. error {err:.3f} K",
            transform=ax.transAxes,
            va="top",
            fontsize=9.5,
        )
        ax.set_aspect("equal")
        ax.set_xlim(0, top)
        ax.set_ylim(0, top)
    axes[0].set_ylabel("observed RMSE (K)")
    axes[2].legend(loc="lower right", fontsize=8.5)
    fig.supxlabel("predicted σ (K)", fontsize=10.5)
    save(fig, "results/uncertainty-calibration.png")


def main() -> None:
    argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    ).parse_args()
    for theme in ("light", "dark"):
        mae_summary(theme)
        seed_consistency(theme)
    apply_style()
    model_comparison()
    improvement()
    uncertainty()


if __name__ == "__main__":
    main()
