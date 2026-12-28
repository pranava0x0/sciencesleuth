"""Rebuild the dated Venable surface profiles from the public elevation maps.

Reads every REMA strip named in docs/data/venable-section.json, ties each one to the floating
shelf next door, samples it at the radar positions and derives the ground from radar thickness.
Radar thickness itself comes from the CReSIS Open Polar Server (segment 20111116_02, medians
about 250 m long along the flight) and is stored in the same file, with
the shelf points (segment 20171125_03) that fix the floating level.

python3 scripts/venable_profiles.py --check   compare with the saved values
python3 scripts/venable_profiles.py           rewrite them
"""
import json
import re
import sys
import warnings
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

from ice_drops import PIXEL, read_strip

DATA = Path(__file__).resolve().parent.parent / "docs/data/venable-section.json"
EPOCHS = {"Nov 2014": ("2014", "2015"), "Sep 2019": ("20190901", "20200101"), "Dec 2021": ("20210901", "20220201"),
          "Nov 2022": ("20221101", "20221201"), "Oct 2024": ("20241001", "20241015")}
SHELF_EDGE = -1840e3  # map x; the shelf lies on the seaward side of this line
SHELF_TOP = 45  # metres; floating ice stands lower than this


def middle(stack):
    return np.nanmedian(stack, axis=0)


def profiles(record):
    x, y, half = record["strips"]["grid"]
    names = record["strips"]["names"]
    dates = np.array([re.search(r"_(\d{8})_", n).group(1) for n in names])

    def load(name):
        cell, strip = name.split("/")
        return read_strip(cell, strip, x, y, half)

    with ThreadPoolExecutor(12) as pool:
        maps = np.stack(list(pool.map(load, names)))
    east = x - half + (np.arange(maps.shape[2]) + 0.5) * PIXEL
    reference = middle(maps[(dates >= "2014") & (dates < "2017")])
    shelf = (east[None, :] < SHELF_EDGE) & (reference < SHELF_TOP)
    offsets = []
    for one in maps:
        gap = (one - reference)[shelf]
        offsets.append(np.nanmedian(gap) if np.isfinite(gap).mean() > 0.1 else np.nan)
    offsets = np.array(offsets)
    usable = np.isfinite(offsets) & (abs(offsets) < 10)

    def sample(one, px, py):
        col, row = int((px - (x - half)) / PIXEL), int((y + half - py) / PIXEL)
        reach = int(130 / PIXEL)
        window = one[row - reach:row + reach + 1, col - reach:col + reach + 1]
        return np.nanmedian(window) if np.isfinite(window).sum() >= 4 else np.nan

    # On the shelf the ice floats, so its surface follows its thickness; C is the offset of that line.
    ratio = 1 - record["constants"]["rho_i"] / record["constants"]["rho_w"]
    floating = np.nanmedian([sample(reference, px, py) - ratio * thick for px, py, thick in record["shelf_radar"]])
    where = [(a * 1000, b * 1000) for a, b in zip(record["x_km"], record["y_km"])]
    heights = np.array([[sample(m - o, *p) if ok else np.nan for p in where] for m, o, ok in zip(maps, offsets, usable)])
    epoch = lambda lo, hi: middle(heights[(dates >= lo) & (dates < hi)])
    surfaces = {label: epoch(*span) for label, span in EPOCHS.items()}
    first = epoch("2011", "2014")
    for lo, hi in (("2014", "2015"), ("2015", "20161101"), ("20161101", "20170601")):
        first = np.where(np.isfinite(first), first, epoch(lo, hi))
    # Radar timing assumes solid ice; the snow layer's air makes the true thickness slightly larger.
    ground = first - np.array(record["radar_thickness_m"]) - 0.437 * record["constants"]["firn_air_m"]
    return surfaces, ground, offsets, float(floating)


def main():
    warnings.filterwarnings("ignore", "All-NaN slice|Mean of empty")
    record = json.loads(DATA.read_text())
    surfaces, ground, offsets, floating = profiles(record)
    for label, new in [*surfaces.items(), ("ground", ground)]:
        old = np.array(record["bed_m"] if label == "ground" else record["surfaces_m"][label], dtype=float)
        gap = np.abs(new - old)
        print(f"{label}: {np.isfinite(gap).sum()} points, typical gap {np.nanmedian(gap):.1f} m, largest {np.nanmax(gap):.1f} m")
    print(f"shelf line offset C: {floating:.2f} m, saved {record['constants']['C']:.2f} m")
    if "--check" not in sys.argv:
        clean = lambda values: [None if np.isnan(v) else round(float(v), 1) for v in values]
        record["surfaces_m"] = {label: clean(new) for label, new in surfaces.items()}
        record["bed_m"] = clean(ground)
        record["constants"]["C"] = round(floating, 2)
        record["strips"]["shelfOffsetM"] = clean(offsets)
        DATA.write_text(json.dumps(record, indent=1) + "\n")


if __name__ == "__main__":
    main()
