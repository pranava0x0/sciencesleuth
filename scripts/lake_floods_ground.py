"""Test the three lake floods against radar ice thickness and ice speed.

1. Lows: does the ground under a patch hold a low where water would collect, and how often
   do the same radar flights cross a low at least that deep anywhere else?
2. Route: over many possible beds that fit the radar points, does water from the upper patch
   pass the lower one more often than it passes other lower ground the same distance away?
3. Stretch: ice also sinks where it stretches. Did the ice speed change enough to explain the fall?

Public data, no login: Bedmap survey points, REMA 32 m mosaic, ITS_LIVE speeds.
Needs requirements-ice-drops.txt plus requirements-lake-floods-ground.txt.
python3 scripts/lake_floods_ground.py [--figure]   writes docs/data/lake-floods-ground.json and the figure
"""
import heapq
import io
import json
import sys
import urllib.request
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "docs/data/lake-floods-ground.json"
FIGURE = ROOT / "docs/assets/lake-floods-ground.png"
POINTS = "https://storage.googleapis.com/opr_stac/bedmap/data/"
MOSAIC = "/vsicurl/https://pgc-opendata-dems.s3.us-west-2.amazonaws.com/rema/mosaics/v2.0/32m/"
SPEEDS = "s3://its-live-data/datacubes/v2-updated-october2024/"
# polar stereographic (EPSG:3031) kilometres
SITES = {
    "south-pole": dict(centre=(-70, -373), start=(-61.2, -370.7), ends=dict(lower=(-78.9, -375.5)),
                       files=["BAS_2015_POLARGAP_AIR_BM3"]),
    "marie-byrd": dict(centre=(-1193, -1007), start=(-1188, -1000.5),
                       ends=dict(middle=(-1192, -1006), lower=(-1198.5, -1013.5)),
                       files=["CRESIS_2009_AntarcticaTO_AIR_BM3", "UTIG_2013_GIMBLE_AIR_BM3"]),
    "queen-maud": dict(centre=(523, 1873), start=(519.4, 1871), ends=dict(lower=(526.5, 1875)),
                       files=["AWI_1995_DML2_AIR_BM2", "AWI_2003_DML9_AIR_BM2"]),
}
# flights that cross a patch: survey file, patch centre, half-window in km used to look for the rims of a low
FLIGHTS = {"south-pole": ("BAS_2015_POLARGAP_AIR_BM3", (-61.2, -370.7), "upper"),
           "marie-byrd": ("CRESIS_2009_AntarcticaTO_AIR_BM3", (-1198.5, -1013.5), "lower")}
ICE, BED = 0.917, 0.083  # weights of surface and bed height in the water-pressure height
HALF, CELLS = 30, 120    # route grid: half-width in km and cells across (500 m)
PASS = 2.5               # km; a route this close to a patch counts as reaching it
BEDS = 150


def survey(name):
    import pyarrow.parquet as pq
    from pyproj import Transformer
    table = pq.read_table(io.BytesIO(urllib.request.urlopen(POINTS + name + ".parquet").read()))
    parts = []
    for chunk in table["geometry"].chunks:  # each geometry is a 21-byte point: 5 bytes of header, then lon and lat
        offsets = np.frombuffer(chunk.buffers()[1], "i4")[chunk.offset:chunk.offset + len(chunk) + 1]
        assert (np.diff(offsets) == 21).all()
        parts.append(np.frombuffer(chunk.buffers()[2], "u1")[offsets[0]:offsets[-1]].reshape(-1, 21))
    lonlat = np.concatenate(parts)[:, 5:].copy().view("<f8")
    frame = table.drop(["geometry"]).to_pandas()
    x, y = Transformer.from_crs(4326, 3031, always_xy=True).transform(lonlat[:, 0], lonlat[:, 1])
    frame["x"], frame["y"] = x / 1e3, y / 1e3
    frame["surface"] = frame["surface_altitude (m)"].astype(float)
    frame["thick"] = frame["land_ice_thickness (m)"].astype(float)
    return frame


def profiles(frame, half):
    """Each flight in 250 m steps, with the depth of the closed low (metres of water-pressure height) at every step."""
    import pandas as pd
    out = []
    for flight, g in frame.groupby("trajectory_id", sort=False):
        g = g.sort_values("trace_number" if g.trace_number.nunique() > 0.9 * len(g) else "timestamp")
        g = g[(g.surface > 50) & (g.thick > 300)]
        if len(g) < 50:
            continue
        step = np.hypot(np.diff(g.x), np.diff(g.y))
        cuts = np.r_[0, np.flatnonzero(step > 0.6) + 1, len(g)]
        for a, z in zip(cuts[:-1], cuts[1:]):
            along = np.r_[0, np.cumsum(step[a:z - 1])]
            if along[-1] < 2 * half + 1:
                continue
            p = g.iloc[a:z]
            p = pd.DataFrame(dict(k=(along / 0.25).astype(int), x=p.x.values, y=p.y.values,
                                  surface=p.surface.values, bed=(p.surface - p.thick).values))
            p = p.groupby("k").median().rolling(4, center=True, min_periods=1).mean()
            head = (ICE * p.surface + BED * p.bed).values
            n, low = int(half / 0.25), np.full(len(head), np.nan)
            for i in range(n, len(head) - n):
                w = head[i - n:i + n + 1]
                low[i] = max(0, min(w[:n + 1].max(), w[n:].max()) - w[n])
            out.append(p.assign(head=head, low=low, flight=f"{flight}/{a}"))
    return pd.concat(out)


def lows(name, centre, half):
    p = profiles(survey(name), half)
    away = np.hypot(p.x - centre[0], p.y - centre[1])
    near = p[away < 2]
    window = max(3, len(near))
    deepest = p.dropna(subset=["low"]).groupby("flight").low.rolling(window, center=True).max().dropna()
    seen = near.low.max()
    return dict(halfWindowKm=half, closestKm=round(float(away.min()), 1), lowMetres=round(float(seen), 1),
                shareOfFlightsAsDeep=round(float((deepest >= seen).mean()), 2),
                flightKm=int(len(p.dropna(subset=["low"])) * 0.25)), p[away < 9]


def surface(centre):
    import rasterio
    from rasterio.enums import Resampling
    from rasterio.windows import from_bounds
    x0, x1 = (centre[0] - HALF) * 1e3, (centre[0] + HALF) * 1e3
    y0, y1 = (centre[1] - HALF) * 1e3, (centre[1] + HALF) * 1e3
    grid = np.full((CELLS, CELLS), np.nan)
    for row in {int((y + 3.1e6) // 1e5) for y in (y0, y1)}:
        for col in {int((x + 3.1e6) // 1e5) for x in (x0, x1)}:
            tile = f"{row:02d}_{col:02d}"
            with rasterio.open(f"{MOSAIC}{tile}/{tile}_32m_v2.0_dem.tif") as f:
                a = f.read(1, window=from_bounds(x0, y0, x1, y1, f.transform), out_shape=grid.shape,
                           boundless=True, fill_value=-9999, resampling=Resampling.average)
            grid = np.where(np.isnan(grid) & (a > -100), a, grid)
    assert not np.isnan(grid).any(), "gap in the surface map"
    return grid


def route(head, start):
    """Fill hollows from the edges inward, then follow the spill path from the start cell."""
    n, head = CELLS, head.ravel()
    filled, down, queue = np.full(n * n, np.inf), np.full(n * n, -1), []
    for i in range(n * n):
        if i // n in (0, n - 1) or i % n in (0, n - 1):
            filled[i] = head[i]
            queue.append((head[i], i))
    heapq.heapify(queue)
    while queue:
        level, i = heapq.heappop(queue)
        for r in range(max(0, i // n - 1), min(n, i // n + 2)):
            for c in range(max(0, i % n - 1), min(n, i % n + 2)):
                j = r * n + c
                if filled[j] == np.inf:
                    filled[j], down[j] = max(head[j], level), i
                    heapq.heappush(queue, (filled[j], j))
    path = []
    while start >= 0:
        path.append(start)
        start = down[start]
    return path


def one_bed(job):
    """One random bed that passes through the radar points; which patches does the route reach?"""
    from scipy.spatial.distance import cdist
    seed, bump, spread, centre, start, ends, top, points = job
    rng = np.random.default_rng(seed)
    axis = np.arange(CELLS) * 0.5 - HALF + 0.25
    gx, gy = np.meshgrid(centre[0] + axis, centre[1] - axis)
    cells, m = np.c_[gx.ravel(), gy.ravel()], 300
    waves = rng.standard_normal((m, 2)) * np.sqrt(rng.gamma(1.0, 1, (m, 1))) / bump  # gives exactly the spread in cov()
    phase = rng.uniform(0, 2 * np.pi, m)

    def field(q):
        return np.sqrt(2 / m) * spread * np.cos(q @ waves.T + phase).sum(1)

    def cov(a, b):
        return spread ** 2 / (1 + cdist(a, b) ** 2 / (2 * bump ** 2))

    at, value = points[:, :2], points[:, 2]
    miss = value - value.mean() - field(at) - rng.normal(0, 25, len(at))
    bed = value.mean() + field(cells) + cov(cells, at) @ np.linalg.solve(cov(at, at) + np.eye(len(at)) * 25 ** 2, miss)
    begin = int(np.argmin(np.hypot(*(cells - start).T)))
    path = cells[route(ICE * top + BED * bed.reshape(top.shape), begin)]

    def reached(spot):
        return np.hypot(*(path - spot).T).min() < PASS

    out = {}
    for name, end in ends.items():
        reach = np.hypot(end[0] - start[0], end[1] - start[1])
        turn = np.arange(0, 2 * np.pi, np.pi / 18)
        ring = np.c_[start[0] + reach * np.cos(turn), start[1] + reach * np.sin(turn)]
        heights = [top.ravel()[np.argmin(np.hypot(*(cells - s).T))] for s in ring]
        lower = ring[np.array(heights) < top.ravel()[begin] - 5]
        out[name] = (reached(end), np.mean([reached(s) for s in lower]))
    return out


def routes(site):
    import pandas as pd
    s = SITES[site]
    top = surface(s["centre"])
    f = pd.concat([survey(n)[["x", "y", "thick"]] for n in s["files"]])
    f = f[(abs(f.x - s["centre"][0]) < HALF) & (abs(f.y - s["centre"][1]) < HALF) & (f.thick > 100)]
    row = ((s["centre"][1] - f.y + HALF) * 2).astype(int).clip(0, CELLS - 1)
    col = ((f.x - s["centre"][0] + HALF) * 2).astype(int).clip(0, CELLS - 1)
    f = f.assign(bed=top[row, col] - f.thick, gx=f.x.round(), gy=f.y.round())
    points = f.groupby(["gx", "gy"], as_index=False).bed.median().values
    spread = max(120, points[:, 2].std())
    result = {}
    for bump in (3.0, 8.0):
        jobs = [(i, bump, spread, s["centre"], s["start"], s["ends"], top, points) for i in range(BEDS)]
        with ProcessPoolExecutor() as pool:
            runs = list(pool.map(one_bed, jobs, chunksize=5))
        for name in s["ends"]:
            result.setdefault(name, []).append(dict(
                bumpKm=bump, reached=round(float(np.mean([r[name][0] for r in runs])), 2),
                otherLowerGround=round(float(np.mean([r[name][1] for r in runs])), 2)))
    return dict(beds=BEDS, radarPoints=len(points), patches=result)


def speeds(cube, box):
    import dask
    import s3fs
    import xarray as xr
    dask.config.set(scheduler="threads", num_workers=12)
    ds = xr.open_zarr(s3fs.S3FileSystem(anon=True).get_mapper(SPEEDS + cube), consolidated=True)
    part = ds[["vx", "vy"]].sel(x=slice(box[0], box[1], 2), y=slice(box[3], box[2], 2)).load()
    gap = ds.date_dt.values
    gap = gap.astype("m8[D]").astype(float) if gap.dtype.kind == "m" else gap
    return part.vx.values, part.vy.values, *np.meshgrid(part.x.values, part.y.values), ds.mid_date.values, gap


def stretch(site, cube_at, centre, flow, during, sunk, thick):
    """Spreading of the ice across a patch, along and across the flow: during the fall against before it.

    Each direction compares speeds 2.5 km either side of the centre. Their sum is what thins the ice."""
    centre, reach, parts = np.array(centre) * 1e3, 2500, {}
    for name, way in dict(along=np.array(flow), across=np.array([-flow[1], flow[0]])).items():
        edges = []
        for side in (-1, 1):
            spot = centre + side * reach * way
            vx, vy, x, y, mid, gap = speeds(cube_at(spot), (spot[0] - 1200, spot[0] + 1200, spot[1] - 1200, spot[1] + 1200))
            near = np.hypot(x - spot[0], y - spot[1]) < 1000
            pull = np.nanmedian(vx[:, near] * way[0] + vy[:, near] * way[1], 1)
            edges.append({(str(t)[:16], round(float(g), 1)): v for t, g, v in zip(mid, gap, pull) if g >= 20 and np.isfinite(v)})
        shared = sorted(set(edges[0]) & set(edges[1]))
        when = np.array([np.datetime64(t, "D").astype(float) / 365.25 + 1970 for t, _ in shared])
        diff = np.array([edges[1][k] - edges[0][k] for k in shared])
        a, b = diff[(when >= during[0]) & (when < during[1])], diff[when < during[0] - 0.3]
        error = [1.86 * np.median(abs(v - np.median(v))) / len(v) ** 0.5 for v in (a, b)]
        parts[name] = dict(pairs=len(a), pairsBefore=len(b), change=round(float(np.median(a) - np.median(b)), 1),
                           error=round(float(np.hypot(*error)), 1))
    return dict(site=site, during=during, **parts, change=round(sum(p["change"] for p in parts.values()), 1),
                error=round(float(np.hypot(*(p["error"] for p in parts.values()))), 1),
                needed=round(sunk / (during[1] - during[0]) / thick * 2 * reach, 1))


def draw(data):
    import matplotlib.pyplot as plt
    plt.rcParams.update({"font.size": 12, "text.color": "#0b0b0b", "axes.edgecolor": "#c3c2b7"})
    fig, axes = plt.subplots(2, 1, figsize=(8, 9.6), layout="constrained")
    titles = {"south-pole": "Near the South Pole: under the upper patch, January 2016",
              "marie-byrd": "Marie Byrd Land: under the lower patch, January 2010"}
    for axis, (site, title) in zip(axes, titles.items()):
        p = np.array(data["lows"][site]["profile"])
        km, top, bed = p.T
        axis.fill_between(km, bed, top, color="#dbe9f6")
        axis.fill_between(km, bed.min() - 150, bed, color="#8a7a66")
        axis.plot(km, top, color="#2a78d6", lw=2)
        axis.axvspan(-1.5, 1.5, color="#d03b3b", alpha=0.13, lw=0)
        axis.text(0, bed.min() + 0.55 * (top.max() - bed.min()), "ice that\nlater moved", ha="center", color="#8f1f1f")
        axis.text(km.min() + 0.4, bed.min() - 100, "rock", color="white")
        axis.text(km.min() + 0.4, top.min() - 170, "ice", color="#1d4f8c")
        axis.set(title=title, xlim=(km.min(), km.max()), ylim=(bed.min() - 150, top.max() + 120),
                 xlabel="kilometres along the flight", ylabel="height, metres")
        axis.title.set_fontsize(13)
        axis.spines[["top", "right"]].set_visible(False)
    fig.savefig(FIGURE, dpi=130, metadata={"Software": None})


def main():
    if "--figure" in sys.argv:
        return draw(json.loads(DATA.read_text()))
    found = {}
    for site, (name, centre, patch) in FLIGHTS.items():
        tests = []
        for half in (5, 8):
            numbers, near = lows(name, centre, half)
            tests.append(numbers)
        near = near[near.flight == near.assign(d=np.hypot(near.x - centre[0], near.y - centre[1])).sort_values("d").flight.iloc[0]]
        xy = near[["x", "y"]].values
        way = np.linalg.svd(xy - xy.mean(0), full_matrices=False)[2][0]
        km = (xy - centre) @ way
        found[site] = dict(patch=patch, survey=name, tests=tests, profile=[
            [round(float(k), 2), round(float(s)), round(float(b))] for k, s, b in sorted(zip(km, near.surface, near.bed)) if abs(k) <= 8])
    def marie(spot):
        a, b = (20, 950000) if spot[1] > -1e6 else (30, 1050000)  # the two speed maps meet at y = -1,000 km
        return f"S70W1{a}/ITS_LIVE_vel_EPSG3031_G0120_X-1150000_Y-{b}.zarr"

    def queen(spot):
        return "S70E010/ITS_LIVE_vel_EPSG3031_G0120_X550000_Y1850000.zarr"

    data = dict(
        note="Checks of docs/data/lake-floods.json against radar and ice speed. 'lows': the deepest closed low in water-pressure height "
             "within 2 km of a patch on the radar flight that crosses it, and the share of all such stretches of the same survey with one at least as deep. "
             "'routes': share of simulated beds whose water route passes within 2.5 km of a patch, and the same share averaged over other lower ground "
             "at the same distance. 'stretch': change in how fast the two sides of a patch move apart, along plus across the flow, metres a year, against the change needed to explain the fall.",
        lows=found, routes={site: routes(site) for site in SITES},
        stretch=[stretch("marie-byrd", marie, (-1188, -1000.5), (-.4, -.92), (2020.95, 2021.7), 3.0, 1591),
                 stretch("marie-byrd", marie, (-1188, -1000.5), (-.4, -.92), (2020.95, 2023.0), 4.8, 1591),
                 stretch("queen-maud", queen, (519.4, 1871), (.63, .77), (2018.3, 2019.7), 4.0, 2236)])
    DATA.write_text(json.dumps(data, indent=1) + "\n")
    draw(data)


if __name__ == "__main__":
    main()
