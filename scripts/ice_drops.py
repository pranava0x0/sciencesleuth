"""Measure eight sudden drops in the height of Antarctic ice from public elevation maps.

Each site compares one dated REMA strip from before the drop with one from after it.
The strips are read straight from the public bucket, so nothing has to be downloaded first.
Needs numpy, rasterio and matplotlib in a local environment (requirements-ice-drops.txt).

python3 scripts/ice_drops.py           measure, then write docs/data/ice-drops.json and the figures
python3 scripts/ice_drops.py --figure  redraw the figures from the public files only
"""
import json
import os
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

os.environ.setdefault("GDAL_DISABLE_READDIR_ON_OPEN", "EMPTY_DIR")
os.environ.setdefault("CPL_VSIL_CURL_ALLOWED_EXTENSIONS", ".tif")

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import rasterio
from matplotlib.colors import LinearSegmentedColormap
from matplotlib.dates import DateFormatter, YearLocator
from rasterio.enums import Resampling
from rasterio.transform import from_origin
from rasterio.vrt import WarpedVRT
from rasterio.warp import transform

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "docs/data/ice-drops.json"
FIGURE = ROOT / "docs/assets/ice-drops.png"
PHONE_FIGURE = ROOT / "docs/assets/ice-drops-mobile.png"
BUCKET = "/vsicurl/https://pgc-opendata-dems.s3.us-west-2.amazonaws.com/rema/strips/s2s041/2m/"
PIXEL = 32  # metres
FLOOR = 5  # metres of lowering counted in area and volume


def read_strip(cell, name, x, y, half):
    """One strip on a square grid centred on x, y (EPSG:3031); bad pixels become NaN."""
    n = int(2 * half / PIXEL)
    grid = from_origin(x - half, y + half, PIXEL, PIXEL)

    def band(suffix, nodata, resampling):
        with rasterio.open(f"{BUCKET}{cell}/{name}{suffix}", overview_level=3) as src:
            with WarpedVRT(src, crs="EPSG:3031", transform=grid, width=n, height=n,
                           resampling=resampling, src_nodata=nodata, nodata=nodata) as view:
                return view.read(1)

    height = band("_dem.tif", -9999.0, Resampling.bilinear).astype("f4")
    height[(height < -1000) | (band("_bitmask.tif", 1, Resampling.nearest) != 0)] = np.nan
    return height


def change(site):
    """After minus before, with a flat plane fitted to the surroundings removed."""
    (x,), (y,) = transform("EPSG:4326", "EPSG:3031", [site["lon"]], [site["lat"]])
    half = site["halfKm"] * 1000
    before, after = (read_strip(site["cell"], site[k], x, y, half) for k in ("before", "after"))
    diff = after - before
    rows, cols = np.mgrid[:diff.shape[0], :diff.shape[1]]
    away = np.hypot(rows - diff.shape[0] / 2, cols - diff.shape[1] / 2) * PIXEL
    ring = np.isfinite(diff) & (away > 0.65 * half)
    ring &= abs(diff - np.nanmedian(diff[ring])) < 6
    terms = np.c_[np.ones(ring.sum()), rows[ring], cols[ring]]
    a, b, c = np.linalg.lstsq(terms, diff[ring], rcond=None)[0]
    diff -= a + b * rows + c * cols
    return diff, away, float(np.nanstd(diff[ring]))


def measure(site):
    diff, away, scatter = change(site)
    # The map projection stretches ground areas away from 71 S; undo that.
    south = np.radians(-site["lat"])
    scale = (1 + np.sin(np.radians(71))) / (1 + np.sin(south))
    cell_area = (PIXEL / scale) ** 2
    near = away < 0.6 * site["halfKm"] * 1000
    low = near & (diff < -FLOOR)
    return diff, {
        "deepestM": round(float(-np.nanmin(diff[near])), 1),
        "areaKm2": round(float(low.sum() * cell_area / 1e6), 2),
        "volumeMillionM3": round(float(-diff[low].sum() * cell_area / 1e6), 1),
        "surroundingScatterM": round(scatter, 1),
        "coveredShare": round(float(np.isfinite(diff[near]).mean()), 2),
    }


def draw(sites, maps, laser):
    colours = LinearSegmentedColormap.from_list(
        "drop", ["#6b1818", "#d64545", "#f0b9b0", "#efeee9", "#a9c9ee", "#2a78d6", "#123f78"])
    colours.set_bad("#ffffff")
    ink, soft = "#0b0b0b", "#52514e"
    plt.rcParams.update({"font.size": 11, "axes.edgecolor": "#c3c2b7", "text.color": ink,
                         "axes.labelcolor": soft, "xtick.color": soft, "ytick.color": soft})
    wide = plt.subplots(2, 2, figsize=(11.5, 9), gridspec_kw={"width_ratios": [1, 1.35]})
    phone = plt.subplots(4, 1, figsize=(5.2, 17), gridspec_kw={"height_ratios": [1.25, 1, 1.25, 1]})
    for path, (figure, axes) in ((FIGURE, wide), (PHONE_FIGURE, phone)):
        for (map_axis, line_axis), key in zip(axes.reshape(2, 2), ("venable", "ninnis")):
            site = next(s for s in sites if s["id"] == key)
            draw_map(figure, map_axis, site, maps[key], colours)
            draw_laser(line_axis, site, laser[key])
        figure.tight_layout()
        path.parent.mkdir(exist_ok=True)
        figure.savefig(path, dpi=120, metadata={"Software": None})


def draw_map(figure, axis, site, diff, colours):
    half = site["halfKm"]
    shown = axis.imshow(diff, cmap=colours, vmin=-50, vmax=50, extent=(-half, half, -half, half))
    axis.set_title(f"{site['name']}: height change\n{site['beforeDate']} to {site['afterDate']}", loc="left", fontsize=12)
    axis.set(xlabel="km", ylabel="km")
    bar = figure.colorbar(shown, ax=axis, fraction=0.045, pad=0.03)
    bar.set_label("metres")
    bar.outline.set_visible(False)


def draw_laser(axis, site, series):
    days, heights = zip(*((date.fromisoformat(d), h) for d, h in series["heights"]))
    axis.plot(days, heights, color="#2a78d6", lw=2, marker="o", ms=7, mec="white", mew=1.5)
    axis.set_title(f"{site['name']}:\n{series['title']}", loc="left", fontsize=12)
    axis.set_ylabel(series["unit"])
    axis.xaxis.set_major_locator(YearLocator())
    axis.xaxis.set_major_formatter(DateFormatter("%Y"))
    axis.grid(axis="y", color="#e6e5df", lw=0.8)
    axis.set_axisbelow(True)
    axis.spines[["top", "right"]].set_visible(False)


def main():
    record = json.loads(DATA.read_text())
    with ThreadPoolExecutor(4) as pool:
        results = list(pool.map(measure, record["sites"]))
    maps = {}
    for site, (diff, numbers) in zip(record["sites"], results):
        maps[site["id"]] = diff
        print(site["id"], numbers)
        if "--figure" not in sys.argv:
            site["measured"] = numbers
    if "--figure" not in sys.argv:
        DATA.write_text(json.dumps(record, indent=1, ensure_ascii=False) + "\n")
    draw(record["sites"], maps, record["laser"])


if __name__ == "__main__":
    main()
