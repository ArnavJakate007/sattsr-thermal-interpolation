"""Draw the README animation: Cyclone Fani at the observed cadence beside SatTSR's.

Left: only the observed INSAT-3DR frames, 60 minutes apart. Right: the same frames
with a SatTSR frame between each pair, labelled synthetic. Both come from a saved
run, so no model is loaded here. The square window is not placed by eye: it spans
the run's full latitude range and is centred on the storm's mean best-track
longitude. Each synthetic frame's error must match the run's validation record or
the script stops.

Needs runs/insat-cyclone-fani/, which is not public (configs/demo_insat_cyclone_fani.yaml).

    python scripts/make_loop.py
"""

from __future__ import annotations

import argparse
import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path

import matplotlib
import numpy as np
import xarray as xr
from figure_style import ASSETS, BACKGROUND, MUTED, ROOT, TEAL, TEXT
from make_comparison_figures import git_commit
from PIL import Image, ImageDraw, ImageFont

from sattsr.viz.colormap import bt_to_rgb

RUN = ROOT / "runs" / "insat-cyclone-fani"
CHECKPOINT = ROOT / "checkpoints" / "insat_v4_s1337" / "best.pt"
OUTPUT = ASSETS / "loop-cyclone-fani.gif"
DOI = "10.19038/SAC/10/3RIMG_L1C_ASIA_MER"
CREDIT = "Data Source MOSDAC/SAC/ISRO. https://mosdac.gov.in"
PANEL, GAP, HEAD, FOOT = 420, 16, 52, 80
TICK_MS, HOLD_MS = 450, 1600


def font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    name = "DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"
    return ImageFont.truetype(str(Path(matplotlib.get_data_path()) / "fonts" / "ttf" / name), size)


def panel(kelvin: np.ndarray) -> Image.Image:
    return Image.fromarray(bt_to_rgb(kelvin), "RGB").resize((PANEL, PANEL), Image.BICUBIC)


def storm_window(track: list[dict], times: list[datetime], lon: np.ndarray, size: int) -> slice:
    """Columns of a window `size` wide, centred on the storm's mean longitude."""
    knots = [datetime.fromisoformat(p["time"]).timestamp() for p in track]
    centre = np.interp([t.timestamp() for t in times], knots, [p["lon"] for p in track]).mean()
    start = int(np.abs(lon - centre).argmin()) - size // 2
    start = min(max(start, 0), lon.size - size)
    return slice(start, start + size)


def draw(left, right) -> Image.Image:
    """One animation tick. Each side is (image, timestamp, synthetic)."""
    canvas = Image.new("RGB", (2 * PANEL + 3 * GAP, HEAD + PANEL + FOOT), BACKGROUND)
    pen = ImageDraw.Draw(canvas)
    headings = ("Observed: every 60 min", "With SatTSR: every 30 min")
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
    # Burnt in, so the source travels with the file if it is copied elsewhere.
    source = f"Cyclone Fani, 2 May 2019, INSAT-3DR  ·  {CREDIT}"
    pen.text((GAP, HEAD + PANEL + 50), source, font=font(17), fill=MUTED)
    return canvas


def main() -> None:
    argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    ).parse_args()
    manifest = json.loads((RUN / "manifest.json").read_text(encoding="utf-8"))
    validation = json.loads((RUN / "validation.json").read_text(encoding="utf-8"))
    with xr.open_dataset(RUN / "output.nc") as run, xr.open_dataset(RUN / "validation.nc") as held:
        fields = run.brightness_temperature.values
        synthetic = run.synthetic.values.astype(bool)
        truth = held.truth.values
        lon = run.lon.values
        times = [
            datetime.fromisoformat(str(t)).replace(tzinfo=UTC)
            for t in np.datetime_as_string(run.time.values, unit="s")
        ]
    if not np.array_equal(synthetic, np.arange(len(times)) % 2 == 1):
        raise SystemExit("STOPPED: expected observed and synthetic frames to alternate")

    errors = {}
    for record in validation["frames"]:
        i = record["index"]
        measured = float(np.nanmean(np.abs(fields[i] - truth[i])))
        if abs(measured - record["model"]["mae"]) > 1e-3:
            raise SystemExit(f"STOPPED: frame {i} MAE {measured} differs from the record")
        errors[times[i].isoformat()] = measured
    if len(errors) != int(synthetic.sum()):
        raise SystemExit("STOPPED: not every synthetic frame has a validation record")

    columns = storm_window(manifest["event"]["track"], times, lon, fields.shape[1])
    fields = fields[:, :, columns]

    images = []
    for i, stamp in enumerate(times):
        last = i - (i % 2)  # the last observed frame at or before this tick
        left = (panel(fields[last]), times[last], False)
        right = (panel(fields[i]), stamp, bool(synthetic[i]))
        images.append(draw(left, right))

    # One palette for every frame, so still areas do not flicker.
    sheet = Image.new("RGB", (images[0].width, images[0].height * len(images)))
    for i, image in enumerate(images):
        sheet.paste(image, (0, i * image.height))
    palette = sheet.quantize(colors=255, method=Image.MEDIANCUT, dither=Image.Dither.NONE)
    indexed = [im.quantize(palette=palette, dither=Image.Dither.NONE) for im in images]

    durations = [TICK_MS] * (len(indexed) - 1) + [HOLD_MS]
    indexed[0].save(
        OUTPUT,
        save_all=True,
        append_images=indexed[1:],
        duration=durations,
        loop=0,
        optimize=True,
    )
    OUTPUT.with_suffix(".json").write_text(
        json.dumps(
            {
                "script": "scripts/make_loop.py",
                "git_commit": git_commit(),
                "sensor": manifest["sensor"],
                "data_doi": DOI,
                "data_credit": CREDIT,
                "checkpoint": CHECKPOINT.parent.name,
                "checkpoint_sha256": hashlib.sha256(CHECKPOINT.read_bytes()).hexdigest(),
                "window_rule": "full latitude range; square centred on the mean best-track "
                "longitude over the run",
                "window_longitude": [
                    round(float(lon[columns][0]), 3),
                    round(float(lon[columns][-1]), 3),
                ],
                "observed_times": [t.isoformat() for t in times[::2]],
                "synthetic_mae_k": {k: round(v, 6) for k, v in errors.items()},
                "colour_scale": "sattsr.viz.colormap.IR_STOPS",
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
        newline="\n",
    )
    print(f"wrote {OUTPUT.name} ({OUTPUT.stat().st_size / 1e6:.1f} MB, {len(indexed)} ticks)")


if __name__ == "__main__":
    main()
