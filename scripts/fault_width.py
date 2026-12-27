"""Spatial holdouts on the two frozen San Andreas chords. Standard library + curl."""
import argparse
from collections import Counter, defaultdict
from hashlib import sha256
import json
import math
from pathlib import Path
from statistics import mean, median
import subprocess

ROOT = Path(__file__).resolve().parents[1]
PLAN = ROOT / "data/research/fault-width-plan.md"
REPORT = ROOT / "docs/data/fault-width.json"
PLAN_HASH = "3bce366a2273031f3656375b61f7779cef8ff4bae2dc7985b890f51900b707b5"
SOURCE = "https://www.sciencebase.gov/catalog/file/get/62a3c998d34ec53d2770be4c?f=__disk__d2%2F75%2Fee%2Fd275ee28a570249a7afa5f331a8c55228d04eab8"
PIN = "284c132727890437ceb0341b9f8db436f10caa0d9f60f55026ef931578d61e78"
LINES = {
    "Creeping": ((36+35.7/60, -121-11.2/60), (36+3.9/60, -120-37.7/60)),
    "Carrizo": ((35+35.8/60, -120-8.8/60), (35+8.9/60, -119-41.5/60)),
}
MODELS = {"narrow": 1, "broad": 15, "linear": 0}


def parse(data):
    lines = data.decode("ascii").splitlines()
    if (len(lines) != 4993 or lines[13].split() != "lon lat Ve Vn Se Sn Ren".split()
            or not lines[0].endswith("Version: 1.0")):
        raise ValueError("Unexpected USGS header or row count")
    rows = []
    for line in lines[14:]:
        lon, lat, east, north, se, sn, corr = values = tuple(map(float, line.split()))
        if not (all(map(math.isfinite, values)) and 180 < lon < 360 and -90 < lat < 90
                and se > 0 and sn > 0 and abs(corr) <= 1):
            raise ValueError("Bad GPS record")
        rows.append((lon - 360, lat, east, north, se, sn, corr))
    return rows


def retrieve():
    data = subprocess.check_output(["curl", "-fsSL", "--proto", "=https", "--max-time", "45",
                                    "--max-filesize", "350000", SOURCE])
    if sha256(data).hexdigest() != PIN:
        raise ValueError("USGS source bytes changed")
    return parse(data)


def project(line, rows):
    (lat, lon), (endlat, endlon) = line
    scale = 111.195 * math.cos(math.radians((lat + endlat) / 2))
    dx, dy = (endlon-lon)*scale, (endlat-lat)*111.195
    length = math.hypot(dx, dy)
    a, b = dx/length, dy/length
    points = []
    for lng, phi, ve, vn, *_ in rows:
        e, n = (lng-lon)*scale, (phi-lat)*111.195
        s, x = a*e + b*n, -b*e + a*n
        if 0 <= s <= length and abs(x) <= 40:
            points.append((x, s, -a*ve-b*vn, -b*ve+a*vn))
    return length, points


def pool(points, size, length):
    groups = defaultdict(list)
    for i, (x, s, v, p) in enumerate(points):
        key = (math.floor(x/size), math.floor(s/size)) if size else i
        groups[key].append((x, s, v, p))
    cells = []
    for group in groups.values():
        x, s, v, p = map(median, zip(*group))
        cells.append((x, min(3, int(4*s/length)), v, p))
    return sorted(cells)


def coverage(cells):
    folds = [sum(c[1] == f for c in cells) for f in range(4)]
    near = [sum(0 < sign*x <= 15 for x, *_ in cells) for sign in (-1, 1)]
    train = [min((sum(0 < sign*x and g != f for x, g, *_ in cells)
                 for f in range(4) if folds[f]), default=0) for sign in (-1, 1)]
    return dict(n=len(cells), folds=folds, near=near, minimum_training=train,
                eligible=len(cells) >= 20 and folds.count(0) <= 1 and min(near) >= 3 and min(train) >= 2)


def fit(cells, width, shift=0, component=2, central=False):
    def feature(x):
        return math.atan((x-shift)/width) if width else x
    records = [(feature(c[0]), int(abs(c[0]) <= 10) if central else c[1], c[component])
               for c in cells]
    errors, fits = [], []
    for f in ([1] if central else range(4)):
        test = [(x, y) for x, g, y in records if g == f]
        if not test:
            fits.append(None)
            continue
        train = [(x, y) for x, g, y in records if g != f]
        mx, my = map(mean, zip(*train))
        denom = sum((x-mx)**2 for x, y in train)
        if not denom:
            raise ValueError("Unidentifiable model")
        slope = sum((x-mx)*(y-my) for x, y in train)/denom
        intercept = my-slope*mx
        err = [abs(y-(intercept+slope*x)) for x, y in test]
        errors.extend(err)
        fits.append([round(k, 7) for k in (intercept, slope, mean(err))])
    return dict(mae=round(mean(errors), 7), fits=fits)


def compare(cells, required):
    summary = coverage(cells)
    if not summary["eligible"]:
        return summary
    models = {name: fit(cells, w) for name, w in MODELS.items()}
    winner = models[required]
    other = models["narrow" if required == "broad" else "broad"]
    summary.update(models=models, reduction=round(1-winner["mae"]/other["mae"], 6),
                   beats_line=winner["mae"] < models["linear"]["mae"],
                   falling=all(f[1] < 0 for f in winner["fits"] if f))
    summary["passed"] = (winner["mae"] <= .8*other["mae"] and
                         summary["beats_line"] and summary["falling"])
    return summary


def analyze(rows):
    counts = Counter(r[:2] for r in rows)
    result = dict(plan=PLAN_HASH, source=SOURCE, sha256=PIN, rows=len(rows),
                  multiplicities={str(k): v for k, v in Counter(counts.values()).items()},
                  component_sd_over_two=sum(max(r[4:6]) > 2 for r in rows), sections={})
    for name, line in LINES.items():
        length, points = project(line, rows)
        required = "narrow" if name == "Creeping" else "broad"
        cells = pool(points, 4, length)
        section = dict(length_km=round(length, 3), required=required,
                       primary=compare(cells, required),
                       unpooled=compare(pool(points, 0, length), required),
                       coarse=compare(pool(points, 8, length), required))
        section["component_sd_over_two"] = len(project(line, [r for r in rows if max(r[4:6]) > 2])[1])
        if section["primary"]["eligible"]:
            section["controls"] = {
                key: {model: fit(cells, w, shift, axis)["mae"] for model, w in MODELS.items() if w}
                for key, shift, axis in [("SW", -10, 2), ("NE", 10, 2), ("perpendicular", 0, 3)]}
            section["exploratory"] = {
                "held_inside_10km": sum(abs(c[0]) <= 10 for c in cells),
                "fits": {model: fit(cells, w, central=True)["fits"][0] for model, w in MODELS.items()}}
        section["cells"] = [[round(x, 2), f, round(v, 2), round(p, 2)] for x, f, v, p in cells]
        result["sections"][name] = section
    return result


def check_display(part):
    """Replay from rounded chart points. Source-level sensitivity runs require --live."""
    cells = part["cells"]
    if any(len(c) != 4 or c[1] not in range(4) or abs(c[0]) > 40 or
           not all(map(math.isfinite, c)) for c in cells):
        raise ValueError("Invalid display point")
    primary = compare(cells, part["required"])
    for key in ("eligible", "n", "folds", "near", "minimum_training", "passed", "falling", "beats_line"):
        if primary[key] != part["primary"][key]:
            raise ValueError("Coverage or outcome mismatch")

    def close(x, y):
        if not abs(x - y) <= .02:
            raise ValueError("Chart and source results disagree")

    for name, w in MODELS.items():
        source = part["primary"]["models"][name]
        derived = primary["models"][name]
        close(derived["mae"], source["mae"])
        if len(source["fits"]) != 4:
            raise ValueError("Missing fold")
        for actual, expected in zip(derived["fits"], source["fits"]):
            if len(expected) != 3:
                raise ValueError("Missing fit component")
            for a, b in zip(actual, expected):
                close(a, b)
        exp = part["exploratory"]
        if sum(abs(c[0]) <= 10 for c in cells) != exp["held_inside_10km"]:
            raise ValueError("Central strip size changed")
        for a, b in zip(fit(cells, w, central=True)["fits"][0], exp["fits"][name]):
            close(a, b)
        if w:
            for key, shift, axis in [("SW", -10, 2), ("NE", 10, 2), ("perpendicular", 0, 3)]:
                close(fit(cells, w, shift, axis)["mae"], part["controls"][key][name])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--live", action="store_true", help="check all results from original pinned bytes")
    mode.add_argument("--write", action="store_true", help="generate receipt from pinned bytes")
    args = parser.parse_args()
    if sha256(PLAN.read_bytes()).hexdigest() != PLAN_HASH:
        raise SystemExit("Plan changed")
    if args.write or args.live:
        actual = analyze(retrieve())
        if args.write:
            REPORT.write_text(json.dumps(actual, indent=2) + "\n")
        elif json.loads(REPORT.read_text()) != actual:
            raise SystemExit("Receipt mismatch")
    receipt = json.loads(REPORT.read_text())
    if receipt["sha256"] != PIN or receipt["plan"] != PLAN_HASH or set(receipt["sections"]) != set(LINES):
        raise SystemExit("Wrong receipt")
    for name, part in receipt["sections"].items():
        check_display(part)
        for label in ("primary", "coarse", "unpooled"):
            t = part[label]
            print(name, label, {k:v for k,v in t.items() if k != "models"},
                  {k:v["mae"] for k,v in t.get("models", {}).items()})
        print(part.get("controls"), "large SD", part["component_sd_over_two"])
