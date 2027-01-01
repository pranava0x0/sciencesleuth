"""Recompute the translated-crop checks for the published PLOS ONE Figure 6."""
import argparse
from hashlib import sha256
from itertools import combinations
import json
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter
from scipy.signal import fftconvolve


SOURCE_HASH = "f6327a2f04297206fd532bf9226601f0a0d39c1b2500c57ac4723910430b3bfb"
PANELS = {
    f"{figure} {condition}/{sign}": (x, y)
    for figure, condition, y in (("6A", "DV", 140), ("6A", "DH", 525),
                                 ("6B", "DV", 1053), ("6B", "DH", 1442))
    for sign, x in (("−", 298), ("+", 685))
}
PANEL_SIZE = 370
PATCH_SIZE = 64
GRID = range(35, 281, 45)


def best_translation(source, target):
    window = np.ones((PATCH_SIZE, PATCH_SIZE))
    sums = fftconvolve(target, window, mode="valid")
    squared_sums = fftconvolve(target ** 2, window, mode="valid")
    norm = np.sqrt(np.maximum(squared_sums - sums ** 2 / window.size, 1e-8))
    best = (-1.0, None, None)
    for y in GRID:
        for x in GRID:
            patch = source[y:y + PATCH_SIZE, x:x + PATCH_SIZE].copy()
            patch -= patch.mean()
            scores = fftconvolve(target, patch[::-1, ::-1], mode="valid")
            scores /= norm * np.linalg.norm(patch)
            row, column = np.unravel_index(scores.argmax(), scores.shape)
            score = float(scores[row, column])
            if score > best[0]:
                best = (score, (x, y), (int(column), int(row)))
    return best


def audit(path):
    if sha256(path.read_bytes()).hexdigest() != SOURCE_HASH:
        raise ValueError("Expected the 2068-by-1828 publisher Figure 6 PNG (SHA-256 mismatch).")
    with Image.open(path) as figure:
        pixels = np.array(figure.convert("L"), dtype=float)
    pixels -= gaussian_filter(pixels, sigma=3)
    panels = {name: pixels[y:y + PANEL_SIZE, x:x + PANEL_SIZE] for name, (x, y) in PANELS.items()}
    matches = []
    for left, right in combinations(panels, 2):
        forward = best_translation(panels[left], panels[right])
        reverse = best_translation(panels[right], panels[left])
        score, left_xy, right_xy = forward if forward[0] >= reverse[0] else (reverse[0], reverse[2], reverse[1])
        matches.append({"left": left, "right": right, "score": round(score, 6),
                        "left_xy": left_xy, "right_xy": right_xy})
    return sorted(matches, key=lambda match: -match["score"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("figure", type=Path)
    print(json.dumps(audit(parser.parse_args().figure), ensure_ascii=False, indent=2))
