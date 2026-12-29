"""Measure three places in Antarctica where ice sank uphill while ice rose downhill.

Every dated REMA strip over a site is compared with the middle value of the strips from
before the event. Reuses the strip reader in ice_drops.py (same requirements file).

python3 scripts/lake_floods.py           measure, then write docs/data/lake-floods.json and the figures
python3 scripts/lake_floods.py --figure  redraw the figures, reading only the strips the maps need
"""
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import date

import matplotlib.pyplot as plt
import numpy as np
from ice_drops import PIXEL, ROOT, read_strip
from matplotlib.colors import LinearSegmentedColormap
from matplotlib.dates import DateFormatter, YearLocator
from rasterio.warp import transform

DATA = ROOT / "docs/data/lake-floods.json"
FIGURE = ROOT / "docs/assets/lake-floods.png"
PHONE_FIGURE = ROOT / "docs/assets/lake-floods-mobile.png"
CARD = ROOT / "docs/assets/lake-floods-card.png"
PATCH = 1500  # metres; radius of the circle whose middle value is reported
KEEP_OUT = 5000  # metres around each patch left out when lining maps up
ENOUGH = 3000  # pixels needed to fit the plane
EDGE = 1  # metres of change that marks the edge of a patch for the volume
RED, BLUE = "#d03b3b", "#2a78d6"


def strip_date(name):
    stamp = name.split("_")[3]
    return f"{stamp[:4]}-{stamp[4:6]}-{stamp[6:]}"


def projected(lat, lon):
    (x,), (y,) = transform("EPSG:4326", "EPSG:3031", [lon], [lat])
    return x, y


def layout(site):
    """Window centre and, for each patch, the distance of every pixel from its centre."""
    spots = {k: projected(p["lat"], p["lon"]) for k, p in site["patches"].items()}
    x, y = np.mean(list(spots.values()), axis=0)
    half = site["halfKm"] * 1000
    n = int(2 * half / PIXEL)
    rows, cols = np.mgrid[:n, :n]
    away = {k: np.hypot(x - half + (cols + .5) * PIXEL - px, y + half - (rows + .5) * PIXEL - py)
            for k, (px, py) in spots.items()}
    return x, y, half, rows, cols, away


def level(diff, quiet, rows, cols):
    """Remove a flat plane fitted to ground away from the patches."""
    use = quiet & np.isfinite(diff)
    if use.sum() < ENOUGH:
        return None
    use &= abs(diff - np.nanmedian(diff[use])) < 6
    for _ in range(3):
        if use.sum() < ENOUGH:
            return None
        fit = np.linalg.lstsq(np.c_[np.ones(use.sum()), rows[use], cols[use]], diff[use], rcond=None)[0]
        flat = diff - (fit[0] + fit[1] * rows + fit[2] * cols)
        use &= abs(np.nan_to_num(flat, nan=99)) < 2
    return flat


def compare(site, names):
    """Height change on each date against the middle of the maps from before the event."""
    x, y, half, rows, cols, away = layout(site)
    quiet = np.all([d > KEEP_OUT for d in away.values()], axis=0)
    with ThreadPoolExecutor(6) as pool:
        maps = dict(zip(names, pool.map(lambda n: read_strip(*n.split("/"), x, y, half), names)))
    early = [n for n in names if strip_date(n.split("/")[1]) < site["before"]]
    first = max(early, key=lambda n: np.isfinite(maps[n]).sum())
    lined = [level(maps[n] - maps[first], quiet, rows, cols) for n in early]
    base = maps[first] + np.nanmedian([m for m in lined if m is not None], axis=0)
    changes = {n: level(maps[n] - base, quiet, rows, cols) for n in names}
    return {n: c for n, c in changes.items() if c is not None}, away


def measure(site):
    changes, away = compare(site, site["strips"])
    dated = {k: [] for k in site["patches"]}
    used = set()
    for name, diff in changes.items():
        for key in dated:
            inside = away[key] < PATCH
            if np.isfinite(diff[inside]).mean() > 0.6:
                dated[key].append([strip_date(name.split("/")[1]), round(float(np.nanmedian(diff[inside])), 1)])
                used.add(name)
    scale = (1 + np.sin(np.radians(71))) / (1 + np.sin(np.radians(-site["patches"]["upper"]["lat"])))
    late = np.nanmedian([changes[n] for n in site["mapStrips"]], axis=0)
    volumes = {}
    for key, distance in away.items():
        sign = -1 if key == "upper" else 1
        nearest = distance == np.min(list(away.values()), axis=0)
        counted = nearest & (distance < 4000)
        patch = counted & (sign * late > EDGE)
        volumes[key] = {"millionM3": round(float(late[patch].sum() * (PIXEL / scale) ** 2 / 1e6)),
                        "coveredShare": round(float(np.isfinite(late[counted]).mean()), 2)}
    site["strips"] = [n for n in site["strips"] if n in used]
    site["maps"] = {k: sorted(v) for k, v in dated.items()}
    site["volumes"] = volumes
    return late


def late_map(site):
    early = [n for n in site["strips"] if strip_date(n.split("/")[1]) < site["before"]]
    changes, _ = compare(site, early + site["mapStrips"])
    return np.nanmedian([changes[n] for n in site["mapStrips"]], axis=0)


def draw(sites, maps):
    colours = LinearSegmentedColormap.from_list(
        "change", ["#6b1818", "#d64545", "#f0b9b0", "#efeee9", "#a9c9ee", "#2a78d6", "#123f78"])
    colours.set_bad("#ffffff")
    plt.rcParams.update({"font.size": 11, "axes.edgecolor": "#c3c2b7", "text.color": "#0b0b0b",
                         "axes.labelcolor": "#52514e", "xtick.color": "#52514e", "ytick.color": "#52514e"})
    wide = plt.subplots(2, 3, figsize=(13.5, 8.6), height_ratios=[1.15, 1])
    phone = plt.subplots(6, 1, figsize=(5.2, 25), height_ratios=[1.25, 1] * 3)
    for path, figure, pairs in ((FIGURE, wide[0], wide[1].T), (PHONE_FIGURE, phone[0], phone[1].reshape(3, 2))):
        for (top, bottom), site in zip(pairs, sites):
            shown = draw_map(top, site, maps[site["id"]], colours)
            bar = figure.colorbar(shown, ax=top, fraction=0.045, pad=0.03)
            bar.set_label("metres")
            bar.outline.set_visible(False)
            draw_series(bottom, site)
        figure.tight_layout()
        figure.savefig(path, dpi=120, metadata={"Software": None})
    plt.imsave(CARD, plt.imread(FIGURE)[103:444, 93:441], metadata={"Software": None})  # first map, for the home page


def draw_map(axis, site, late, colours):
    x, y, half, *_ = layout(site)
    side = half / 1000
    shown = axis.imshow(late, cmap=colours, vmin=-6, vmax=6, extent=(-side, side, -side, side))
    for key, patch in site["patches"].items():
        px, py = projected(patch["lat"], patch["lon"])
        spot = ((px - x) / 1000, (py - y) / 1000)
        axis.annotate(patch["label"], spot, (spot[0] + patch["labelAt"][0], spot[1] + patch["labelAt"][1]),
                      ha="center", arrowprops={"arrowstyle": "-", "color": "#52514e", "lw": 0.8},
                      bbox={"fc": "white", "ec": "none", "pad": 1, "alpha": 0.8})
    axis.set_title(f"{site['name']}\n{site['mapTitle']}", loc="left", fontsize=12)
    axis.set(xlabel="km", ylabel="km", xticks=range(-10, 11, 5), yticks=range(-10, 11, 5))
    return shown


def draw_series(axis, site):
    series = site[site["show"]]
    for key, colour in (("upper", RED), ("lower", BLUE)):
        days, metres = zip(*((date.fromisoformat(d), m) for d, m in series[key]))
        axis.plot(days, metres, "o", color=colour, ms=7, mec="white", mew=1, label=site["patches"][key]["label"])
    axis.axhline(0, color="#c3c2b7", lw=1, zorder=0)
    axis.set(ylim=(-7, 7), xlim=(date(2013, 7, 1), date(2027, 1, 1)), ylabel="height change, metres")
    axis.set_title("From laser passes" if site["show"] == "laser" else "From dated maps", loc="left", fontsize=11)
    axis.xaxis.set_major_locator(YearLocator(4))
    axis.xaxis.set_major_formatter(DateFormatter("%Y"))
    axis.grid(axis="y", color="#e6e5df", lw=0.8)
    axis.set_axisbelow(True)
    axis.spines[["top", "right"]].set_visible(False)
    axis.legend(frameon=False, loc="upper left", handletextpad=0.2)


def main():
    record = json.loads(DATA.read_text())
    redraw = "--figure" in sys.argv
    maps = {}
    for site in record["sites"]:
        maps[site["id"]] = late_map(site) if redraw else measure(site)
        print(site["id"], len(site["strips"]), site.get("volumes"))
    if not redraw:
        DATA.write_text(json.dumps(record, indent=1, ensure_ascii=False) + "\n")
    draw(record["sites"], maps)


if __name__ == "__main__":
    main()
