"""Shared colours and Matplotlib settings for the README figures.

Colour rules: orange means Farneback and nothing else, teal means SatTSR, and every
satellite image uses the dashboard's infrared scale (sattsr.viz.colormap).
"""

from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "docs" / "assets"
RESULTS = ROOT / "docs" / "results"

# Chart colours per page theme. The series steps were checked against their own
# surface with the dataviz palette validator; grey series are always also named.
THEMES = {
    "dark": {
        "background": "#101D2B",
        "text": "#E7EDF2",
        "muted": "#8FA5B5",
        "grid": "#2A4A60",
        "sattsr": "#1FA5A2",
        "farneback": "#D98632",
        "linear": "#8FA5B5",
        "tvl1": "#5F7688",
    },
    "light": {
        "background": "#FFFFFF",
        "text": "#1F2328",
        "muted": "#59636E",
        "grid": "#D1D9E0",
        "sattsr": "#00918C",
        "farneback": "#C26A14",
        "linear": "#8C959F",
        "tvl1": "#656D76",
    },
}
DARK = THEMES["dark"]

BACKGROUND = DARK["background"]
TEXT = DARK["text"]
MUTED = DARK["muted"]
GRID = DARK["grid"]
TEAL = "#43C4C1"  # SatTSR headings on the dark background
SATTSR = DARK["sattsr"]
FARNEBACK = DARK["farneback"]
LINEAR = DARK["linear"]
TVL1 = DARK["tvl1"]


def apply_style(theme: str = "dark") -> dict[str, str]:
    colours = THEMES[theme]
    background, text = colours["background"], colours["text"]
    muted, grid = colours["muted"], colours["grid"]
    plt.rcParams.update(
        {
            "figure.facecolor": background,
            "axes.facecolor": background,
            "savefig.facecolor": background,
            "text.color": text,
            "axes.labelcolor": text,
            "axes.titlecolor": text,
            "axes.edgecolor": grid,
            "xtick.color": muted,
            "ytick.color": muted,
            "xtick.labelcolor": text,
            "ytick.labelcolor": muted,
            "axes.grid": True,
            "grid.color": grid,
            "grid.linewidth": 0.6,
            "axes.axisbelow": True,
            "axes.spines.top": False,
            "axes.spines.right": False,
            "font.size": 11,
            "axes.titlesize": 12,
            "axes.titleweight": "bold",
            "legend.frameon": False,
        }
    )
    return colours


def save(fig: plt.Figure, relative: str, *, dpi: int = 160) -> Path:
    path = ASSETS / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=dpi, metadata={"Software": None})
    plt.close(fig)
    print(f"wrote {path.relative_to(ROOT).as_posix()}")
    return path


if __name__ == "__main__":
    argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    ).parse_args()
