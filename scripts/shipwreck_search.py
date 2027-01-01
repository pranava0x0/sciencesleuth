"""Screen NOAA bathymetry for raised objects and replay charted wreck controls."""
import argparse
from hashlib import sha256
import json
from math import asinh, atan, cos, degrees, hypot, log, radians, sinh, tan
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage


ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "data/evidence/shipwreck-search.json"
EARTH_RADIUS_M = 6378137
RELIEF_THRESHOLD_M = 0.55


def lonlat(x, y):
    return [degrees(x / EARTH_RADIUS_M), degrees(atan(sinh(y / EARTH_RADIUS_M)))]


def projected(lon, lat):
    return EARTH_RADIUS_M * radians(lon), EARTH_RADIUS_M * asinh(tan(radians(lat)))


def read_grid(path, expected_hash):
    if sha256(path.read_bytes()).hexdigest() != expected_hash:
        raise ValueError(f"Unexpected source bytes for {path.name}")
    with Image.open(path) as image:
        keys = image.tag_v2[34735]
        web_mercator = any(keys[offset:offset + 4] == (3072, 0, 1, 3857)
                           for offset in range(4, len(keys), 4))
        if image.mode != "F" or not web_mercator:
            raise ValueError("Expected a float32 Web Mercator depth GeoTIFF")
        pixel_x, pixel_y, _ = image.tag_v2[33550]
        column, row, _, x0, y0, _ = image.tag_v2[33922]
        if column != 0 or row != 0 or min(pixel_x, pixel_y) <= 0:
            raise ValueError("Expected a north-up grid tied at the upper-left corner")
        depth = np.array(image, dtype=np.float32)
    middle_latitude = lonlat(0, y0 - depth.shape[0] * pixel_y / 2)[1]
    scale = cos(radians(middle_latitude))
    return depth, (x0, y0, pixel_x, pixel_y), (pixel_x * scale, pixel_y * scale)


def local_relief(depth, dx, dy):
    # Both source windows are entirely shallower than 180 m. Exclude dry or invalid grid cells.
    wet = (depth >= -180) & (depth <= -3)
    valid = wet.astype(np.float32)
    values = np.where(wet, depth, 0)
    averages, support = [], []
    for scale in (2, 15):
        sigma = (scale / dy, scale / dx)
        weights = ndimage.gaussian_filter(valid, sigma)
        averages.append(ndimage.gaussian_filter(values, sigma) / np.maximum(weights, 1e-7))
        support.append(weights)
    usable = wet & (support[0] > 0.97) & (support[1] >= 0.96)
    return np.where(usable, averages[0] - averages[1], np.nan)


def scan(depth, relief, transform, metres):
    x0, y0, pixel_x, pixel_y = transform
    dx, dy = metres
    labels, count = ndimage.label(relief > RELIEF_THRESHOLD_M, structure=np.ones((3, 3)))
    boxes = ndimage.find_objects(labels)
    counts = np.bincount(labels.ravel())
    results = []
    for label in np.flatnonzero((counts >= 12) & (counts <= 600)):
        if label == 0:
            continue
        box = boxes[label - 1]
        row, col = np.nonzero(labels[box] == label)
        row += box[0].start
        col += box[1].start
        coordinates = np.column_stack([col * dx, row * dy])
        centered = coordinates - coordinates.mean(axis=0)
        axes = np.linalg.eigh(np.cov(centered.T))[1]
        width, length = np.ptp(centered @ axes, axis=0) + min(dx, dy)
        height = float(np.percentile(relief[row, col], 95))
        if not (15 <= length <= 150 and 3 <= width <= 48 and length / width >= 1.7 and height >= 0.9):
            continue
        x = x0 + (col.mean() + 0.5) * pixel_x
        y = y0 - (row.mean() + 0.5) * pixel_y
        results.append({"longitude_latitude": lonlat(x, y), "length_m": float(length),
                        "width_m": float(width), "relief_p95_m": height,
                        "median_depth_m": -float(np.median(depth[row, col])), "cells": len(row),
                        "rank_score": height * max(1, log(length / width))})
    results.sort(key=lambda hit: -hit["rank_score"])
    return count, results


def compare_control(control, relief, transform, metres, hits):
    x0, y0, pixel_x, pixel_y = transform
    dx, dy = metres
    lon, lat = control["longitude_latitude"]
    x, y = projected(lon, lat)
    col, row = int((x - x0) / pixel_x), int((y0 - y) / pixel_y)
    radius = round(20 / min(dx, dy))
    top, bottom = max(0, row - radius), max(0, row + radius + 1)
    left, right = max(0, col - radius), max(0, col + radius + 1)
    patch = relief[top:bottom, left:right]
    finite = patch[np.isfinite(patch)]

    def distance(hit):
        hx, hy = projected(*hit["longitude_latitude"])
        return hypot((hx - x) * dx / pixel_x, (hy - y) * dy / pixel_y)

    nearest = min(enumerate(hits, 1), key=lambda pair: distance(pair[1]), default=None)
    return {"name": control["name"], "peak_relief_in_20_m_window": float(finite.max()) if finite.size else None,
            "nearest_screen_rank": nearest[0] if nearest else None,
            "nearest_screen_distance_m": distance(nearest[1]) if nearest else None}


def run(data_dir, manifest):
    results = {}
    for region in manifest["regions"]:
        if region.get("window") == "withheld" and not (data_dir / region["file"]).exists():
            # This region's input is not published; replay the others. Any other missing file is an error.
            results[region["id"]] = {"skipped": "input file not present"}
            continue
        depth, transform, metres = read_grid(data_dir / region["file"], region["sha256"])
        relief = local_relief(depth, *metres)
        count, hits = scan(depth, relief, transform, metres)
        area = int(np.isfinite(relief).sum()) * metres[0] * metres[1] / 1e6
        results[region["id"]] = {"usable_area_km2": area, "raised_regions": count, "survivors": len(hits),
                                 "controls": [compare_control(c, relief, transform, metres, hits)
                                              for c in region["controls"]], "ranked_returns": hits}
    return results


def rounded(results):
    """Copy the results with positions rounded to 0.1 degree, for output that may be shared."""
    return {region: {**found, "ranked_returns": [
        {**hit, "longitude_latitude": [round(value, 1) for value in hit["longitude_latitude"]]}
        for hit in found.get("ranked_returns", [])]} if "ranked_returns" in found else found
            for region, found in results.items()}


def draw_figure(data_dir, manifest, results, destination):
    """Render the documented controls and the highest-ranked Golden Gate return."""
    from matplotlib import pyplot as plt

    golden_gate, rocky_point = manifest["regions"]
    checks = {source["file"]: source for source in manifest["verification_sources"]}
    fernstream = golden_gate["controls"][0]["longitude_latitude"]
    rocky_wreck = rocky_point["controls"][0]["longitude_latitude"]
    lead = results["golden-gate"]["ranked_returns"][0]["longitude_latitude"]
    panels = (
        ("Fernstream · 2010", checks["shipwreck-gg-fernstream-1188.tif"], fernstream),
        ("Fernstream · 2013", checks["shipwreck-gg-fernstream-59.tif"], fernstream),
        ("Rocky Point · charted wreck", rocky_point, rocky_wreck),
        ("Golden Gate · unidentified return", golden_gate, lead),
    )
    fig, axes = plt.subplots(2, 2, figsize=(8.3, 7.3), layout="constrained")
    for ax, (title, item, location) in zip(axes.flat, panels):
        depth, transform, metres = read_grid(data_dir / item["file"], item["sha256"])
        x0, y0, sx, sy = transform
        dx, dy = metres
        x, y = projected(*location)
        col, row = int((x - x0) / sx), int((y0 - y) / sy)
        half_cols, half_rows = round(85 / dx), round(85 / dy)
        left, right = max(0, col - half_cols), min(depth.shape[1], col + half_cols + 1)
        top, bottom = max(0, row - half_rows), min(depth.shape[0], row + half_rows + 1)
        crop = np.ma.masked_outside(depth[top:bottom, left:right], -180, -3)
        extent = [(left - col - 0.5) * dx, (right - col - 0.5) * dx,
                  (row - bottom + 0.5) * dy, (row - top + 0.5) * dy]
        image = ax.imshow(crop - np.ma.median(crop), cmap="cividis", extent=extent,
                          vmin=-8, vmax=8, interpolation="nearest")
        ax.scatter(0, 0, edgecolors="white", facecolors="none", s=65, linewidths=0.9)
        ax.set(title=title, xlim=(-85, 85), ylim=(-85, 85), xlabel="East (m)", ylabel="North (m)")
        ax.set_xticks([-50, 0, 50])
        ax.set_yticks([-50, 0, 50])
    fig.colorbar(image, ax=axes, shrink=0.88, label="Seabed elevation relative to panel median (m)")
    fig.savefig(destination, dpi=168)
    plt.close(fig)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, default=ROOT / "data/raw")
    parser.add_argument("--figure", type=Path, help="also render the comparison figure")
    args = parser.parse_args()
    manifest = json.loads(MANIFEST.read_text())
    results = run(args.data_dir, manifest)
    if args.figure and any("skipped" in found for found in results.values()):
        parser.exit(2, "The figure needs every region's input, including the withheld one.\n")
    if args.figure:
        draw_figure(args.data_dir, manifest, results, args.figure)
    print(json.dumps(rounded(results), indent=2, allow_nan=False))
