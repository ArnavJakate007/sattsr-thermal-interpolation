"""Draw the README animation: observed cadence beside the cadence with SatTSR frames.

Left: only the observed frames, 20 minutes apart. Right: the same frames with a
SatTSR frame synthesised between each pair and labelled so. The window is not picked
by eye: it is centred on the recorded H1' median-error case, two input pairs before
and two after. The full mesoscale field is shown, on the dashboard's infrared scale.
The centre frame's error must match the recorded value or the script stops.

Needs the checkpoint and frame cache, neither of which is public.

    python scripts/make_loop.py
"""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timedelta
from pathlib import Path

import matplotlib
import numpy as np
import torch
from figure_style import ASSETS, BACKGROUND, MUTED, ROOT, TEAL, TEXT
from make_comparison_figures import error, git_commit, load_model, select
from PIL import Image, ImageDraw, ImageFont

from sattsr.data.index import load_cached, scan_cache
from sattsr.infer.recursive import _predict
from sattsr.viz.colormap import bt_to_rgb

CHECKPOINT = "clean_classical_s1337"
TABLE = "h1prime__test_clean_classical_s1337"
STEP = timedelta(minutes=10)
TICKS_EACH_SIDE = 5  # five 10-minute ticks before and after the centre frame
PANEL, GAP, HEAD, FOOT = 420, 16, 52, 48
TICK_MS, HOLD_MS = 550, 1600


def font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    name = "DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"
    return ImageFont.truetype(str(Path(matplotlib.get_data_path()) / "fonts" / "ttf" / name), size)


def panel(kelvin: np.ndarray) -> Image.Image:
    return Image.fromarray(bt_to_rgb(kelvin), "RGB").resize((PANEL, PANEL), Image.BICUBIC)


def nearest(refs: list, target: datetime):
    best = min(refs, key=lambda r: abs(r.timestamp - target))
    if abs(best.timestamp - target) > timedelta(seconds=60):
        raise SystemExit(f"STOPPED: no cached frame within 60 s of {target}")
    return best


def draw(left, right) -> Image.Image:
    """One animation tick. Each side is (image, timestamp, synthetic)."""
    canvas = Image.new("RGB", (2 * PANEL + 3 * GAP, HEAD + PANEL + FOOT), BACKGROUND)
    pen = ImageDraw.Draw(canvas)
    headings = ("Observed: every 20 min", "With SatTSR: every 10 min")
    for index, ((image, stamp, synthetic), heading) in enumerate(
        zip((left, right), headings, strict=True)
    ):
        x = GAP + index * (PANEL + GAP)
        pen.text((x, 14), heading, font=font(25, True), fill=TEAL if index else TEXT)
        canvas.paste(image, (x, HEAD))
        if synthetic:
            pen.rectangle((x, HEAD, x + PANEL - 1, HEAD + PANEL - 1), outline=TEAL, width=6)
        label = "SYNTHETIC" if synthetic else "observed"
        pen.text(
            (x, HEAD + PANEL + 11),
            label,
            font=font(24, synthetic),
            fill=TEAL if synthetic else MUTED,
        )
        clock = f"{stamp:%H:%M} UTC"
        width = pen.textlength(clock, font=font(24))
        pen.text((x + PANEL - width, HEAD + PANEL + 11), clock, font=font(24), fill=TEXT)
    return canvas


def main() -> None:
    argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    ).parse_args()
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    model, cfg, digest = load_model(CHECKPOINT, device)
    case = select(TABLE)[0]
    centre = datetime.fromisoformat(case["timestamp"])
    day = f"{centre:%Y%m%d}"
    refs = [
        r for r in scan_cache(ROOT / "cache" / "goes19_1min", "goes19") if r.path.parent.name == day
    ]
    targets = [centre + STEP * k for k in range(-TICKS_EACH_SIDE, TICKS_EACH_SIDE + 1)]
    truths = [nearest(refs, t) for t in targets]
    fields = [load_cached(r) for r in truths]

    frames, errors = [], {}
    for i in range(1, len(truths), 2):  # odd ticks are synthesised
        sat, _ = _predict(
            model,
            fields[i - 1],
            fields[i + 1],
            device=device,
            norm=cfg.data.normalization,
            tile_size=cfg.train.tile_size,
            tile_overlap=cfg.train.tile_overlap,
            t=0.5,
            batch_size=8,
            want_variance=False,
        )
        errors[truths[i].timestamp.isoformat()] = float(np.nanmean(error(sat, fields[i])))
        frames.append(sat)

    recorded = case["recorded"]["model"]
    measured = errors.get(case["timestamp"])
    if measured is None or abs(measured - recorded) > 1e-3:
        raise SystemExit(f"STOPPED: centre MAE {measured} differs from recorded {recorded}")

    images = []
    for i, ref in enumerate(truths):
        held = i - (i % 2)  # the last observed frame at or before this tick
        left = (panel(fields[held]), truths[held].timestamp, False)
        if i % 2:
            right = (panel(frames[i // 2]), ref.timestamp, True)
        else:
            right = (panel(fields[i]), ref.timestamp, False)
        images.append(draw(left, right))

    # One palette for every frame, so still areas do not flicker.
    sheet = Image.new("RGB", (images[0].width, images[0].height * len(images)))
    for i, image in enumerate(images):
        sheet.paste(image, (0, i * image.height))
    palette = sheet.quantize(colors=255, method=Image.MEDIANCUT, dither=Image.Dither.NONE)
    indexed = [im.quantize(palette=palette, dither=Image.Dither.NONE) for im in images]

    path = ASSETS / "loop-cadence.gif"
    durations = [TICK_MS] * (len(indexed) - 1) + [HOLD_MS]
    indexed[0].save(
        path,
        save_all=True,
        append_images=indexed[1:],
        duration=durations,
        loop=0,
        optimize=True,
    )
    path.with_suffix(".json").write_text(
        json.dumps(
            {
                "script": "scripts/make_loop.py",
                "git_commit": git_commit(),
                "checkpoint_sha256": digest,
                "window_rule": "centred on the H1' nearest-rank median of SatTSR per-sample MAE",
                "centre_time": case["timestamp"],
                "observed_times": [r.timestamp.isoformat() for r in truths[::2]],
                "synthetic_mae_k": {k: round(v, 6) for k, v in errors.items()},
                "colour_scale": "sattsr.viz.colormap.IR_STOPS",
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
        newline="\n",
    )
    print(f"wrote {path.name} ({path.stat().st_size / 1e6:.1f} MB, {len(indexed)} ticks)")


if __name__ == "__main__":
    main()
