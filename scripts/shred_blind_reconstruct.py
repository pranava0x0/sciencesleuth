#!/usr/bin/env python3
"""A reproducible, ground-truth-blind reconstruction baseline for LSU real puzzles.

Default mode reads only data/raw/new/shred-blind/inputs and writes predicted
orders and pixel-only mosaics.  --score is a separate, post-hoc action that
opens order.txt inside the source archive after predictions have been saved.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import time
import zipfile
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter1d
from scipy.optimize import linear_sum_assignment


ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "data/raw/new/shred-blind"
CASES = ("real1_27", "real2_56", "real3_39")


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def input_images(case: str) -> tuple[list[str], list[np.ndarray]]:
    paths = sorted((BASE / "inputs" / case).glob("*.png"), key=lambda p: int(p.stem))
    if not paths:
        raise SystemExit("No blind inputs found; run scripts/shred_blind_acquire.py first.")
    return [p.stem for p in paths], [np.asarray(Image.open(p).convert("RGB")) for p in paths]


def edge_signals(image: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Return standardized 1-D texture traces at left and right cut edges."""
    gray = image.astype(float).mean(axis=2) / 255.0
    # Averaging three columns dampens JPEG/paper noise while preserving glyphs
    # that cross a vertical cut. Removing slow illumination avoids a paper-tone
    # shortcut. This routine sees no page, ordering, mask, raw photo, or text.
    result = []
    for trace in (gray[:, :3].mean(axis=1), gray[:, -3:].mean(axis=1)):
        smooth = gaussian_filter1d(trace, 2.0)
        high = trace - gaussian_filter1d(trace, 25.0)
        signal = 0.70 * high + 0.30 * np.gradient(smooth)
        signal -= np.median(signal)
        result.append(signal / max(np.linalg.norm(signal), 1e-12))
    return result[0], result[1]


def aligned_distance(right: np.ndarray, left: np.ndarray) -> float:
    # Permit small scan-registration shifts but score only the common rows.
    values = []
    for shift in range(-8, 9):
        a = right[max(0, shift): len(right) + min(0, shift)]
        b = left[max(0, -shift): len(left) - max(0, shift)]
        values.append(1.0 - float(np.dot(a, b) / max(np.linalg.norm(a) * np.linalg.norm(b), 1e-12)))
    return min(values)


def raw_distance(right: np.ndarray, left: np.ndarray) -> float:
    """Deliberately simple baseline: no alignment, only raw boundary MSE."""
    return float(np.mean((right - left) ** 2))


def make_costs(images: list[np.ndarray]) -> tuple[np.ndarray, np.ndarray]:
    traces = [edge_signals(image) for image in images]
    n = len(images)
    recovered = np.full((n, n), np.inf)
    baseline = np.full((n, n), np.inf)
    for i, image_i in enumerate(images):
        raw_right = image_i.astype(float)[:, -2:].mean(axis=1) / 255.0
        for j, image_j in enumerate(images):
            if i == j:
                continue
            recovered[i, j] = aligned_distance(traces[i][1], traces[j][0])
            baseline[i, j] = raw_distance(raw_right, image_j.astype(float)[:, :2].mean(axis=1) / 255.0)
    return recovered, baseline


def assignment_path(cost: np.ndarray) -> list[int]:
    """One-to-one assignment, cycle removal, then cheapest component joining."""
    n = len(cost)
    finite = cost[np.isfinite(cost)]
    work = cost.copy()
    np.fill_diagonal(work, finite.max() + 100.0)
    rows, cols = linear_sum_assignment(work)
    successor = {int(i): int(j) for i, j in zip(rows, cols)}

    # Assignment produces directed cycles. Break its least credible edge in
    # every cycle, exposing starts/ends without using an answer key.
    seen: set[int] = set()
    for origin in range(n):
        if origin in seen:
            continue
        chain, index, node = [], {}, origin
        while node not in index and node not in seen:
            index[node] = len(chain); chain.append(node); seen.add(node); node = successor[node]
        if node in index:
            cycle = chain[index[node]:]
            worst = max(cycle, key=lambda item: cost[item, successor[item]])
            del successor[worst]

    # Repeatedly append the cheapest end->start join that cannot make a cycle.
    while len(successor) < n - 1:
        incoming = set(successor.values())
        ends = [i for i in range(n) if i not in successor]
        starts = [i for i in range(n) if i not in incoming]
        options = []
        for end in ends:
            for start in starts:
                if end == start:
                    continue
                node = start
                cycle = False
                while node in successor:
                    node = successor[node]
                    if node == end:
                        cycle = True; break
                if not cycle:
                    options.append((cost[end, start], end, start))
        _, end, start = min(options)
        successor[end] = start

    starts = list(set(range(n)) - set(successor.values()))
    if len(starts) != 1:
        raise RuntimeError("expected exactly one path start")
    order = [starts[0]]
    while order[-1] in successor:
        order.append(successor[order[-1]])
    return order


def independent_successors(cost: np.ndarray) -> list[int]:
    return [int(np.argmin(row)) for row in cost]


def mosaic(images: list[np.ndarray], order: list[int], output: Path) -> None:
    # A narrow gap visibly distinguishes fragments. No inpainting or new pixels.
    height = max(image.shape[0] for image in images)
    width = sum(images[index].shape[1] for index in order) + 3 * (len(order) - 1)
    canvas = Image.new("RGB", (width, height), (220, 220, 220))
    x = 0
    for index in order:
        image = Image.fromarray(images[index])
        canvas.paste(image, (x, 0)); x += image.width + 3
    canvas.thumbnail((2400, 1800))
    canvas.save(output, quality=92)


def solve_case(case: str) -> dict[str, object]:
    ids, images = input_images(case)
    costs, baseline_costs = make_costs(images)
    order = assignment_path(costs)
    output = BASE / "runs" / case
    output.mkdir(parents=True, exist_ok=True)
    mosaic(images, order, output / "reconstruction.jpg")
    result: dict[str, object] = {
        "case": case,
        "created_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "blind_protocol": "Only numbered PNGs in inputs/ were read. order.txt, gt, raw photos, and masks were absent from inputs/.",
        "method": "global one-to-one assignment over vertically shift-tolerant edge texture correlation; cycles broken and chains joined by the same cost.",
        "simple_baseline": "independent raw two-column grayscale MSE successor (no shift, no one-to-one constraint).",
        "fragment_ids": ids,
        "predicted_order": [ids[index] for index in order],
        "predicted_successor": {ids[order[i]]: ids[order[i + 1]] for i in range(len(order) - 1)},
        "baseline_successor": {ids[i]: ids[j] for i, j in enumerate(independent_successors(baseline_costs))},
        "input_sha256": {name: digest(BASE / "inputs" / case / f"{name}.png") for name in ids},
        "mosaic": str((output / "reconstruction.jpg").relative_to(ROOT)),
    }
    path = output / "prediction.json"
    path.write_text(json.dumps(result, indent=2) + "\n")
    return result


def parse_order(source: zipfile.ZipFile, case: str) -> list[str]:
    # This is deliberately called only by --score, after prediction.json exists.
    text = source.read(f"DocDataset/stripes/{case}/order.txt").decode("utf-8")
    return text.split()


def score_case(case: str) -> dict[str, object]:
    path = BASE / "runs" / case / "prediction.json"
    if not path.exists():
        raise SystemExit(f"Missing blind prediction for {case}; run without --score first.")
    prediction = json.loads(path.read_text())
    with zipfile.ZipFile(BASE / "DocDataset.zip") as source:
        truth = parse_order(source, case)
    if set(truth) != set(prediction["fragment_ids"]):
        raise RuntimeError(f"Unexpected answer-key fragment IDs for {case}")
    actual = dict(zip(truth[:-1], truth[1:]))
    recovered = prediction["predicted_successor"]
    baseline = prediction["baseline_successor"]
    report = {
        "case": case,
        "score_protocol": "Post-hoc: prediction.json was loaded before opening order.txt from the source ZIP.",
        "n_fragments": len(truth),
        "testable_adjacencies": len(actual),
        "recovered_correct_adjacencies": sum(recovered.get(a) == b for a, b in actual.items()),
        "baseline_correct_adjacencies": sum(baseline.get(a) == b for a, b in actual.items()),
        "prediction_sha256_at_scoring": digest(path),
        "answer_key_sha256": hashlib.sha256(" ".join(truth).encode()).hexdigest(),
    }
    (BASE / "runs" / case / "score.json").write_text(json.dumps(report, indent=2) + "\n")
    return report


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--score", action="store_true", help="post-hoc score saved predictions against withheld order.txt")
    parser.add_argument("--case", choices=CASES)
    args = parser.parse_args()
    cases = (args.case,) if args.case else CASES
    reports = [score_case(case) if args.score else solve_case(case) for case in cases]
    print(json.dumps(reports, indent=2))


if __name__ == "__main__":
    main()
