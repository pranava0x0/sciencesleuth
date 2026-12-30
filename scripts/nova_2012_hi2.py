#!/usr/bin/env python3
"""Nova V5592 Sgr in STEREO HI-2, 20 June - 12 July 2012: forced photometry and blank-position test.

Makes docs/data/nova-2012-rise.csv and the false-alarm counts on nova-2012-rise.html.

Needs Python 3.10+, numpy, scipy, astropy. Usage:
  python nova_2012_hi2.py fetch  DATA_DIR          # about 2.3 GB from the STEREO Science Center
  python nova_2012_hi2.py run    TYCHO.tsv OUT_DIR DATA_DIR [DATA_DIR ...]

Images: https://stereo-ssc.nascom.nasa.gov/data/ins_data/secchi/secchi_hi/L2/{a,b}/img/hi_2/YYYYMMDD/
  names YYYYMMDD_HHMMSS_24h2A_br11.fts and ..._24h2B_br11.fts. "br11" is the level 2 product from which
  the archive has already subtracted an 11-day running background (mean of the lowest 25%).
Star list: Tycho-2 (VizieR I/259/tyc2), tab-separated, columns RAmdeg,DEmdeg,pmRA,pmDE,BTmag,VTmag, VTmag<9.8:
  https://vizier.cds.unistra.fr/viz-bin/asu-tsv?-source=I/259/tyc2&-out=RAmdeg,DEmdeg,pmRA,pmDE,BTmag,VTmag&VTmag=<9.8&-out.max=400000

Flux unit: 1 = magnitude 10 on the camera's own scale, magnitude = 10 - 2.5 log10(flux). The scale is tied to
Tycho VT for stars of BT-VT = 0; the camera is red-sensitive, so these are not visual magnitudes.
Times are UT at the spacecraft (DATE-AVG, mid-exposure). Time at Earth: 13.2 min (A), 10.9 min (B) earlier.
"""
import csv, datetime as dt, glob, hashlib, io, os, re, sys, time, urllib.request, warnings
import numpy as np
import scipy.ndimage as nd
from scipy.spatial import cKDTree
from astropy.io import fits
from astropy.wcs import WCS

warnings.simplefilter("ignore")
RA, DE = 275.11358, -27.74064            # nova, J2000 degrees
CELL = 0.0721                            # HI-2 pixel, degrees
SIGMA = 1.05                             # Gaussian PSF sigma, pixels
COLOUR = 0.43                            # camera magnitude = VT - 0.43 (BT-VT) + zero point
SEED, NBLANK = 20261230, 600
BASE = "https://stereo-ssc.nascom.nasa.gov/data/ins_data/secchi/secchi_hi/L2/"
T0 = dt.datetime(2012, 7, 1)
D2R, EPS = np.pi / 180, 23.4392911 * np.pi / 180


def hrs(month, day, hour=0):
    return (dt.datetime(2012, month, day, hour) - T0).total_seconds() / 3600


def ecl2eq(l, b):
    l, b = l * D2R, b * D2R
    s = np.sin(b) * np.cos(EPS) + np.cos(b) * np.sin(EPS) * np.sin(l)
    return np.arctan2(np.sin(l) * np.cos(EPS) - np.tan(b) * np.sin(EPS), np.cos(l)) / D2R % 360, np.arcsin(s) / D2R


def eq2ecl(a, d):
    a, d = a * D2R, d * D2R
    s = np.sin(d) * np.cos(EPS) - np.cos(d) * np.sin(EPS) * np.sin(a)
    return np.arctan2(np.sin(a) * np.cos(EPS) + np.tan(d) * np.sin(EPS), np.cos(a)) / D2R % 360, np.arcsin(s) / D2R


# ---------------------------------------------------------------- inputs
def fetch(out):
    os.makedirs(out, exist_ok=True)
    get = lambda u: urllib.request.urlopen(u, timeout=60).read()
    for sc in "ab":
        for j in range(23):
            day = (dt.date(2012, 6, 20) + dt.timedelta(j)).strftime("%Y%m%d")
            url = f"{BASE}{sc}/img/hi_2/{day}/"
            pattern = rf"{day}_\d{{6}}_24h2{sc.upper()}_br11\.fts"
            for name in sorted(set(re.findall(pattern, get(url).decode("latin1")))):
                path = os.path.join(out, name)
                if not os.path.exists(path):
                    data = get(url + name)
                    with open(path, "wb") as f:
                        f.write(data)
                    time.sleep(0.2)
            print(sc, day, flush=True)


def read_tycho(path):
    rows = []
    for line in open(path, encoding="utf8"):
        c = line.split("\t")
        if line[0] == "#" or len(c) < 6:
            continue
        try:
            a, d, pa, pd, v = float(c[0]), float(c[1]), float(c[2] or 0), float(c[3] or 0), float(c[5])
            bv = float(c[4]) - v if c[4].strip() else 0.6
        except ValueError:
            continue
        rows.append((a + pa * 15 / 3.6e6 / np.cos(d * D2R), d + pd * 15 / 3.6e6, bv, v))   # moved to epoch 2015
    return np.array(rows)


# ---------------------------------------------------------------- one image
def register(raw, bright):
    """Remove a smooth residual background, then find the shift between header WCS and bright stars."""
    h = fits.open(io.BytesIO(raw))[0]
    a, w = np.nan_to_num(h.data.astype(np.float32)), WCS(h.header, key="A")
    grid = np.median(a.reshape(64, 16, 64, 16).transpose(0, 2, 1, 3).reshape(64, 64, 256), 2)
    grid = nd.median_filter(grid, 3)
    u = (np.arange(1024) - 7.5) / 16
    a = a - nd.map_coordinates(grid, np.meshgrid(u, u, indexing="ij"), order=1, mode="nearest").astype(np.float32)
    ra, de, l, b = bright
    cl, cb = eq2ecl(*np.array([w.wcs.crval[0], w.wcs.crval[1]]))
    k = (abs((l - cl + 180) % 360 - 180) < 36) & (abs(b - cb) < 36)
    x, y = w.all_world2pix(ra[k], de[k], 0)
    g = np.hypot(x - 511, y - 511) < 440
    x, y, sx, sy = x[g], y[g], 0.0, 0.0
    for _ in range(3):
        off = []
        for px, py in zip(x + sx, y + sy):
            i, j = int(round(px)), int(round(py))
            s = a[j - 3:j + 4, i - 3:i + 4]
            s = s - np.median(s)
            if s.shape != (7, 7) or s.max() <= 0:
                continue
            s = np.clip(s - 0.15 * s.max(), 0, None)
            r = np.arange(-3, 4)
            off.append(((s * r).sum() / s.sum() + i - px, (s * r[:, None]).sum() / s.sum() + j - py))
        if len(off) < 8:
            return None
        m = np.median(off, 0)
        sx, sy = sx + m[0], sy + m[1]
    return a, w, sx, sy


YY, XX = np.mgrid[-8:9, -8:9]
DISC = np.hypot(XX, YY) <= 3.2


def fluxes(a, x, y):
    """Least-squares amplitude of a Gaussian of fixed position and width plus a constant, radius 3.2 px."""
    i, j = np.round(x).astype(int), np.round(y).astype(int)
    ok = (i > 8) & (i < 1015) & (j > 8) & (j < 1015)
    i2, j2 = np.where(ok, i, 500), np.where(ok, j, 500)
    v = a[j2[:, None, None] + YY, i2[:, None, None] + XX].astype(float)[:, DISC]
    p = np.exp(-((XX + (i - x)[:, None, None]) ** 2 + (YY + (j - y)[:, None, None]) ** 2) / 2 / SIGMA ** 2)[:, DISC]
    q = p - p.mean(1, keepdims=True)
    f = (q * (v - v.mean(1, keepdims=True))).sum(1) / (q ** 2).sum(1)
    f[~ok] = np.nan
    return f


# ---------------------------------------------------------------- positions
def blank_positions(T, TL, TB, tree, paths):
    """600 random places within 6 deg, with Tycho crowding within a factor 3 of the nova's, on the chip in A and B."""
    V, light = T[:, 3], 10 ** (-0.4 * (T[:, 3] - 10))
    l, b = eq2ecl(np.array(RA), np.array(DE))
    cosb = np.cos(np.radians(b))

    def crowding(p, e):
        k = np.array(tree.query_ball_point((p, e), 4.5 * CELL), int)
        d = np.hypot(TL[k] - p, TB[k] - e) / CELL
        return (light[k] * np.exp(-d ** 2 / 2 / 1.5 ** 2)).sum()

    wcs = []
    for cam in "AB":
        for stamp in ("20120622_120921", "20120701_120921", "20120711_120921"):
            wcs.append(WCS(fits.getheader(next(p for p in paths[cam] if stamp in p)), key="A"))
    radius = lambda w, r, d: float(np.hypot(*(np.array(w.all_world2pix(r, d, 0)) - 511)))
    limit = [max(490, radius(w, RA, DE)) for w in wcs]
    c0, rng, out = crowding(l, b), np.random.default_rng(SEED), []
    while len(out) < NBLANK:
        p, e = l + rng.uniform(-6, 6) / cosb, b + rng.uniform(-6, 6)
        d0 = np.hypot((p - l) * cosb, e - b)
        if d0 > 6 or d0 < 0.6 or (out and np.hypot(*(np.array(out) - (p, e)).T).min() < 0.15):
            continue
        k = np.array(tree.query_ball_point((p, e), 11 * CELL), int)
        d = np.hypot(TL[k] - p, TB[k] - e) / CELL
        if (V[k] < 5).any() or ((V[k] < 6.5) & (d < 6)).any() or not c0 / 3 < crowding(p, e) < c0 * 3:
            continue
        r, dd = ecl2eq(p, e)
        if any(radius(w, r, dd) > m for w, m in zip(wcs, limit)):
            continue
        out.append((p, e))
    out = np.array(out)
    return ecl2eq(out[:, 0], out[:, 1])


def calibration_stars(T, TL, TB):
    """Stars VT 3.8-6.3 within 14 deg with no neighbour within 4 px less than 1.5 mag fainter."""
    k = abs(TB) < 29
    P, V, BV = np.c_[TL[k], TB[k]], T[k, 3], T[k, 2]
    s = np.where((V > 3.8) & (V < 6.3) & (BV < 2))[0]
    near = cKDTree(P).query_ball_point(P[s], 4 * CELL)
    s = s[[all(V[q] > V[a] + 1.5 for q in n if q != a) for a, n in zip(s, near)]]
    l, b = eq2ecl(np.array(RA), np.array(DE))
    s = s[(abs((P[s, 0] - l + 180) % 360 - 180) < 14) & (abs(P[s, 1] - b) < 14)]
    return (*ecl2eq(P[s, 0], P[s, 1]), V[s], BV[s])


# ---------------------------------------------------------------- analysis
def mad(x, axis=None):
    m = np.median(x, axis, keepdims=True)
    return 1.48 * np.median(abs(x - m), axis)


def measure(paths, bright, cal, ra, de):
    times, rows, used = [], [], []
    for p in paths:
        with open(p, "rb") as f:
            raw = f.read()
        h = fits.getheader(io.BytesIO(raw))
        if h["N_IMAGES"] < 90:                      # partial sums are not used
            continue
        r = register(raw, bright)
        if r is None:
            continue
        a, w, sx, sy = r
        x, y = w.all_world2pix(cal[0], cal[1], 0)
        x, y = x + sx, y + sy
        f = fluxes(a, x, y)
        g = (np.hypot(x - 511, y - 511) < 485) & (f > 0)
        zero = np.median(cal[2][g] - COLOUR * cal[3][g] + 2.5 * np.log10(f[g]))
        x, y = w.all_world2pix(ra, de, 0)
        times.append((dt.datetime.fromisoformat(h["DATE-AVG"]) - T0).total_seconds() / 3600)
        rows.append((fluxes(a, x + sx, y + sy) * 10 ** (-0.4 * (zero - 10))).astype(np.float32))
        used.append((os.path.basename(p), hashlib.sha256(raw).hexdigest()))
    o = np.argsort(times, kind="stable")
    t = np.array(times)[o]
    _, u = np.unique(np.round(t, 2), return_index=True)   # one archive image is present twice
    return t[u], np.array(rows)[o][u], [used[i] for i in o[u]]


def light_curve(t, F, width=4):
    """Subtract each position's 28-30 June median, average in bins; error = scatter of the blank positions."""
    ref = (t >= hrs(6, 28)) & (t < hrs(7, 1))
    Y = F - np.nanmedian(F[ref], 0)
    good = ((abs(F) < 0.02).sum(0) <= 3) & np.isfinite(Y).all(0)      # drop places where the image is zero-filled
    good[0] = False
    mean = lambda q: Y[(t >= q) & (t < q + width)].mean(0)
    own = mad(np.array([mean(q)[0] for q in np.arange(hrs(6, 28), hrs(7, 1), width)]))
    out = []
    for q in np.arange(hrs(6, 20), hrs(7, 13), width):
        k = (t >= q) & (t < q + width)
        if k.any():
            m = mean(q)
            out.append((t[k].mean(), m[0], max(mad(m[good]), own), int(k.sum())))
    return out


def rises(t, F):
    med = lambda a, b: np.nanmedian(F[(t >= a) & (t < b)], 0)
    fixed = med(hrs(7, 3, 12), hrs(7, 5, 12)) - med(hrs(6, 28), hrs(7, 1, 12))
    steps = [q for q in np.arange(hrs(6, 23), hrs(7, 12), 4.0)
             if ((t >= q) & (t < q + 24)).sum() >= 8 and ((t >= q - 72) & (t < q)).sum() >= 20]
    return fixed, np.nanmax([med(q, q + 24) - med(q - 72, q) for q in steps], 0)


def run(tycho, out, dirs):
    os.makedirs(out, exist_ok=True)
    paths = {c: sorted({os.path.basename(p): p for d in dirs for p in glob.glob(os.path.join(d, f"2012*_24h2{c}_br11.fts"))
                        if "20120620" <= os.path.basename(p)[:8] <= "20120712"}.values(), key=os.path.basename) for c in "AB"}
    T = read_tycho(tycho)
    TL, TB = eq2ecl(T[:, 0], T[:, 1])
    tree = cKDTree(np.c_[TL, TB])
    k = (T[:, 3] > 2.5) & (T[:, 3] < 5.2)
    bright, cal = (T[k, 0], T[k, 1], TL[k], TB[k]), calibration_stars(T, TL, TB)
    br, bd = blank_positions(T, TL, TB, tree, paths)
    ra, de = np.r_[RA, br], np.r_[DE, bd]
    print(len(T), "Tycho stars,", len(cal[0]), "calibration stars,", len(br), "blank positions")
    curve, rise, hashes, whole = {}, {}, [], np.ones(NBLANK, bool)
    for c in "AB":
        t, F, used = measure(paths[c], bright, cal, ra, de)
        print(c, len(paths[c]), "files,", len(t), "images used")
        curve[c], rise[c] = light_curve(t, F), rises(t, F)
        whole &= ((abs(F) < 0.02).sum(0) <= 3)[1:]
        hashes += used
    listing = "".join(f"{h}  {n}\n" for n, h in sorted(hashes))
    with open(os.path.join(out, "inputs.sha256"), "w") as f:
        f.write(listing)
    print("SHA-256 of the sorted input list:", hashlib.sha256(listing.encode()).hexdigest())
    with open(os.path.join(out, "lightcurve_4h.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["mid_utc", "a_flux", "a_err", "b_flux", "b_err"])
        for a, b in zip(curve["A"], curve["B"]):
            assert abs(a[0] - b[0]) < 1.5            # same 4-hour bin in both cameras
            stamp = (T0 + dt.timedelta(hours=a[0])).strftime("%Y-%m-%dT%H:%M")
            w.writerow([stamp] + [f"{v:.2f}" for v in (a[1], a[2], b[1], b[2])])
    for j, name in enumerate(("same dates", "any dates")):
        A, B = rise["A"][j], rise["B"][j]
        print(f"{name}: nova rise A {A[0]:.2f}, B {B[0]:.2f}")
        for label, keep in (("all", np.ones(NBLANK, bool)), ("no zero-fill", whole)):
            for part in (1, 0.5, 0.25):
                a, b = (A[1:] >= part * A[0]) & keep, (B[1:] >= part * B[0]) & keep
                print(f"  {label} ({keep.sum()}), >= {part} of nova: A {a.sum()}, B {b.sum()}, both {(a & b).sum()}")


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "fetch":
        fetch(sys.argv[2])
    elif len(sys.argv) >= 5 and sys.argv[1] == "run":
        run(sys.argv[2], sys.argv[3], sys.argv[4:])
    else:
        sys.exit(__doc__)
