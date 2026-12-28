"""Roman commissioning images of KIC 7300182 (K07833.01): companion search and limits.

Run after scripts/roman_fetch.py, with the isolated environment:
    .venv-roman/bin/python scripts/roman_kepler_field.py [--data DIR] [--quick]

Inputs (in --data, default the session scratchpad): the two L2 calibrated WFI05 F146
exposures of visit 0108702036001001010, their L1 ramps, the WFI05 saturation reference,
a Gaia DR3 cone, program 1087 L2 footprints from MAST and the KOI cumulative table.
Output: docs/data/roman-kepler-field.json and PNG figures in docs/assets/roman/.

Method summary (details in docs/ROMAN-METHOD.md)
1. Astrometry: Gaia DR3 positions propagated with proper motion to the exposure
   mid-time, projected with each file's own gwcs, compared to Gaussian centroids of
   isolated unsaturated stars.
2. Point-spread function (PSF) of a faint companion: an empirical 3x-oversampled
   effective PSF from isolated unsaturated stars on the same detector and exposure.
3. Target model: reference stars of similar Gaia G on the same detector/exposure,
   aligned to the target by cubic-spline resampling, combined by least squares
   (gap-filled references) with a constant background, fitted over 2-40 pixels.
4. Detection: matched filter with the companion PSF, signal-to-noise normalised by
   the robust scatter in 2-pixel annuli. Same procedure on comparison stars (null test).
5. Limits: injection of companion PSFs at 8 position angles and 13 separations,
   recovery when the matched-filter signal-to-noise at the injected position >= threshold.
"""
import argparse
import csv
import hashlib
import json
import math
import os
import sys
import warnings

import numpy as np
from scipy import ndimage, optimize
from scipy.interpolate import RectBivariateSpline

warnings.simplefilter("ignore")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = "/tmp/claude-0/s/377031289547/scratchpad/roman"
OUT_JSON = os.path.join(ROOT, "docs", "data", "roman-kepler-field.json")
OUT_FIG = os.path.join(ROOT, "docs", "assets", "roman")

VISIT = "r0108702036001001010"
EXPOSURES = ["0001", "0002"]
TARGET_GAIA = 2077210462561453952
TARGET_KP = 14.321            # NASA Exoplanet Archive cumulative table, koi_kepmag
DIP_PPM = 276.0               # site measurement, docs/KEPLER-METHOD.md
DKP_MAX = -2.5 * math.log10(2 * DIP_PPM * 1e-6)   # 50%-deep eclipse diluted to 276 ppm: 8.15 mag
DKP_MAX_ARCHIVE_DEPTH = -2.5 * math.log10(2 * 549.3e-6)  # with the archive koi_depth 549.3 ppm: 7.40 mag

# DQ bits (roman_datamodels.dqflags.pixel)
DO_NOT_USE, SATURATED, JUMP_DET = 1, 2, 4

HALF = 44                     # reference-subtraction stamp half width, pixels
EPSF_HALF = 8                 # companion PSF half width, pixels
OVERSAMPLE = 3
FIT_RMIN, FIT_RMAX = 2.0, 40.0
SEPARATIONS = [0.2, 0.3, 0.4, 0.5, 0.75, 1.0, 1.25, 1.5, 2.0, 2.5, 3.0, 3.5, 4.0]
N_PA = 8
DMAG_GRID = np.arange(0.0, 12.01, 0.25)
THRESHOLD = 5.0
RNG_SEED = 783303


PRIOR_WORK = {
    "searched": "2026-12-20, arXiv export API (https://export.arxiv.org/api/query), sorted by submission date",
    "queries": ["all:Roman AND all:commissioning", "abs:Roman AND abs:Kepler", "abs:Roman AND abs:astrometry AND abs:Gaia",
                "abs:Roman AND abs:\"planet host\"", "abs:Roman AND abs:WFI AND abs:PSF", "all:Roman AND all:\"first images\"",
                "abs:Roman AND abs:\"eclipsing binar\""],
    "relevant": [
        {"arxiv": "2612.19240", "title": "The Roman GBTDS Commissioning Catalog", "note": "PSF model across the focal plane, bulge fields; not the Kepler field"},
        {"arxiv": "2612.25358", "title": "Weak Lensing with the Nancy Grace Roman Space Telescope: Abell 3128", "note": "PSF residuals in F158"},
        {"arxiv": "2612.13605", "title": "Pixel Clarity", "note": "image viewer"},
    ],
    "finding": "No paper found that uses program 1087, the Kepler field, KOI host imaging or Roman-Gaia astrometry of these tiles. Absence from arXiv does not rule out unpublished work.",
}


# ----------------------------------------------------------------------------- io

def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load_gaia(path):
    rows = list(csv.DictReader(open(path)))

    def col(k):
        return np.array([float(r[k]) if r[k] not in ("", None) else np.nan for r in rows])
    g = {k: col(k) for k in ("ra", "dec", "pmra", "pmdec", "phot_g_mean_mag", "phot_bp_mean_mag",
                             "phot_rp_mean_mag", "ruwe", "ra_error", "dec_error",
                             "pmra_error", "pmdec_error")}
    g["source_id"] = np.array([int(r["source_id"]) for r in rows])
    g["ipd_frac_multi_peak"] = col("ipd_frac_multi_peak")
    return g


def propagate(g, year):
    """Linear proper-motion propagation from J2016.0 (parallax ignored: <3 mas here)."""
    dt = year - 2016.0
    pmra = np.nan_to_num(g["pmra"]); pmdec = np.nan_to_num(g["pmdec"])
    dec = g["dec"] + pmdec * dt / 3.6e6
    ra = g["ra"] + pmra * dt / 3.6e6 / np.cos(np.radians(g["dec"]))
    err = np.sqrt(np.nan_to_num(g["ra_error"]) ** 2 + (np.nan_to_num(g["pmra_error"]) * dt) ** 2
                  + np.nan_to_num(g["dec_error"]) ** 2 + (np.nan_to_num(g["pmdec_error"]) * dt) ** 2) / math.sqrt(2)
    return ra, dec, err  # err: mean per-axis Gaia error at epoch, mas


def load_exposure(data, exp):
    import roman_datamodels as rdm
    from astropy.time import Time
    base = f"{VISIT}_{exp}_wfi05_f146"
    m = rdm.open(os.path.join(data, base + "_cal.asdf"))
    e = {"name": base, "exp": exp,
         "img": np.asarray(m.data, dtype=float), "err": np.asarray(m.err, dtype=float),
         "dq": np.asarray(m.dq), "wcs": m.meta.wcs}
    t0, t1 = m.meta.exposure.start_time, m.meta.exposure.end_time
    tm = Time((t0.mjd + t1.mjd) / 2, format="mjd")
    e["mjd_mid"] = float(tm.mjd); e["year_mid"] = float(tm.jyear)
    e["meta"] = {"start_time": str(t0.isot), "exposure_time_s": float(m.meta.exposure.exposure_time),
                 "read_pattern": [list(map(int, r)) for r in m.meta.exposure.read_pattern],
                 "ma_table": str(m.meta.exposure.ma_table_name),
                 "guide_mode": str(m.meta.guide_star.guide_mode),
                 "jitter_quality": str(m.meta.guide_star.jitter_quality),
                 "jitter_major_mas": float(m.meta.guide_star.jitter_major),
                 "jitter_minor_mas": float(m.meta.guide_star.jitter_minor),
                 "engineering_quality": str(m.meta.exposure.engineering_quality),
                 "calibration_software_version": str(m.meta.calibration_software_version),
                 "crds_context": str(m.meta.ref_file.crds.context),
                 "epsf_reference": str(m.meta.ref_file.epsf),
                 "cal_steps_incomplete": [k for k, v in m.meta.cal_step.to_flat_dict().items() if v == "INCOMPLETE"]
                 if hasattr(m.meta.cal_step, "to_flat_dict") else None,
                 "pipeline_wcs_fit": {"nmatches": int(m.meta.wcs_fit_results.nmatches),
                                      "rmse_arcsec": float(m.meta.wcs_fit_results.rmse),
                                      "mae_arcsec": float(m.meta.wcs_fit_results.mae)},
                 "units": "DN/s (flux step not applied; conversion_megajanskys %.4f MJy/sr per DN/s)"
                 % float(m.meta.photometry.conversion_megajanskys)}
    e["uncal_path"] = os.path.join(data, base + "_uncal.asdf")
    return e


def pix(wcs, ra, dec):
    x, y = wcs.invert(np.atleast_1d(ra), np.atleast_1d(dec))
    x, y = np.asarray(x, dtype=float), np.asarray(y, dtype=float)
    off = ~(np.isfinite(x) & np.isfinite(y))   # far outside the detector the inverse is undefined
    x[off] = -1e6; y[off] = -1e6
    return x, y


def jacobian(wcs, x, y, h=5.0):
    """d(east, north)/d(x, y) in arcsec per pixel at (x, y)."""
    r0, d0 = wcs(x, y)
    rx, dx = wcs(x + h, y)
    ry, dy = wcs(x, y + h)
    c = math.cos(math.radians(d0))
    return np.array([[(rx - r0) * c, (ry - r0) * c], [dx - d0, dy - d0]]) * 3600 / h


# ---------------------------------------------------------------------- centroids

def gauss_centroid(img, err, bad, x0, y0, half=3):
    xi, yi = int(round(x0)), int(round(y0))
    sl = (slice(yi - half, yi + half + 1), slice(xi - half, xi + half + 1))
    d, s, b = img[sl], err[sl], bad[sl]
    if d.shape != (2 * half + 1, 2 * half + 1) or b.any() or not np.isfinite(d).all():
        return None
    yy, xx = np.mgrid[yi - half:yi + half + 1, xi - half:xi + half + 1]
    w = 1 / np.where(np.isfinite(s) & (s > 0), s, np.inf)

    def res(p):
        a, xc, yc, sig, bg = p
        return ((a * np.exp(-((xx - xc) ** 2 + (yy - yc) ** 2) / (2 * sig ** 2)) + bg - d) * w).ravel()
    p0 = [d.max() - np.median(d), x0, y0, 0.8, np.median(d)]
    try:
        r = optimize.least_squares(res, p0, bounds=([0, x0 - 2, y0 - 2, 0.3, -np.inf], [np.inf, x0 + 2, y0 + 2, 3, np.inf]))
    except Exception:
        return None
    if not r.success:
        return None
    return r.x[1], r.x[2], r.x[3], r.x[0]


# ---------------------------------------------------------------------- astrometry

def astrometry(e, g, gaia_ra, gaia_dec, gaia_err):
    x, y = pix(e["wcs"], gaia_ra, gaia_dec)
    G = g["phot_g_mean_mag"]
    on = (x > 12) & (x < 4075) & (y > 12) & (y < 4075)
    bad = ((e["dq"] & DO_NOT_USE) > 0) | ~np.isfinite(e["img"])
    sat = (e["dq"] & SATURATED) > 0
    # isolation: no other Gaia source within 2 arcsec brighter than G+4
    from scipy.spatial import cKDTree
    pts = np.c_[gaia_ra * np.cos(np.radians(42.9)), gaia_dec] * 3600
    tree = cKDTree(pts)
    rows = []
    for i in np.where(on & (G > 15.0) & (G < 21.0) & np.isfinite(g["pmra"]))[0]:
        nb = [j for j in tree.query_ball_point(pts[i], 2.0) if j != i and G[j] < G[i] + 4]
        if nb:
            continue
        xi, yi = int(round(x[i])), int(round(y[i]))
        if sat[yi - 3:yi + 4, xi - 3:xi + 4].any():
            continue
        c = gauss_centroid(e["img"], e["err"], bad, x[i], y[i])
        if c is None:
            continue
        ra_m, dec_m = e["wcs"](c[0], c[1])
        de = (float(ra_m) - gaia_ra[i]) * math.cos(math.radians(gaia_dec[i])) * 3.6e6
        dn = (float(dec_m) - gaia_dec[i]) * 3.6e6
        if math.hypot(de, dn) > 300:
            continue
        rows.append((G[i], de, dn, gaia_err[i], x[i], y[i], c[2]))
    a = np.array(rows)
    out = {"n_matched": int(len(a)), "selection": "Gaia G 15-21, five/six-parameter solutions, no Gaia source within 2 arcsec brighter than G+4, no saturated or DO_NOT_USE pixel in 7x7 box, |offset|<0.3 arcsec",
           "centroid": "circular Gaussian + constant, 7x7 pixels, weights 1/err", "bins": []}
    def rob(v):
        return float(1.4826 * np.median(np.abs(v - np.median(v))))
    for lo, hi in [(15, 18), (18, 19), (19, 20), (20, 21), (15, 21)]:
        s = (a[:, 0] >= lo) & (a[:, 0] < hi)
        if s.sum() < 5:
            continue
        out["bins"].append({"G_range": [lo, hi], "n": int(s.sum()),
                            "median_east_mas": round(float(np.median(a[s, 1])), 2),
                            "median_north_mas": round(float(np.median(a[s, 2])), 2),
                            "robust_rms_east_mas": round(rob(a[s, 1]), 2),
                            "robust_rms_north_mas": round(rob(a[s, 2]), 2),
                            "median_gaia_epoch_error_mas": round(float(np.median(a[s, 3])), 2)})
    return out, a


# ------------------------------------------------------------------------ ePSF

def build_epsf(e, g, gx, gy):
    """Empirical, 3x oversampled effective PSF of unsaturated isolated stars."""
    G = g["phot_g_mean_mag"]
    bad = ((e["dq"] & DO_NOT_USE) > 0) | ~np.isfinite(e["img"])
    sat = (e["dq"] & SATURATED) > 0
    from scipy.spatial import cKDTree
    tree = cKDTree(np.c_[gx, gy])
    n = 2 * EPSF_HALF * OVERSAMPLE + 1
    samples = [[] for _ in range(n * n)]
    used = []
    H = EPSF_HALF + 6
    for i in np.where((G > 17.3) & (G < 19.3) & (gx > 40) & (gx < 4048) & (gy > 40) & (gy < 4048))[0]:
        if len([j for j in tree.query_ball_point([gx[i], gy[i]], 25) if j != i and G[j] < 21.5]) > 0:
            continue
        xi, yi = int(round(gx[i])), int(round(gy[i]))
        sl = (slice(yi - H, yi + H + 1), slice(xi - H, xi + H + 1))
        if bad[sl].sum() > 0 or sat[sl].any():
            continue
        c = gauss_centroid(e["img"], e["err"], bad, gx[i], gy[i])
        if c is None or abs(c[0] - gx[i]) > 1 or abs(c[1] - gy[i]) > 1:
            continue
        st = e["img"][sl]
        yy, xx = np.mgrid[yi - H:yi + H + 1, xi - H:xi + H + 1]
        r = np.hypot(xx - c[0], yy - c[1])
        bg = np.median(st[(r > EPSF_HALF + 1.5) & (r < H)])
        flux = (st - bg)[r <= EPSF_HALF].sum()
        if flux <= 0:
            continue
        dx, dy = xx - c[0], yy - c[1]
        sel = (np.abs(dx) <= EPSF_HALF) & (np.abs(dy) <= EPSF_HALF)
        ix = np.round((dx[sel] + EPSF_HALF) * OVERSAMPLE).astype(int)
        iy = np.round((dy[sel] + EPSF_HALF) * OVERSAMPLE).astype(int)
        v = (st - bg)[sel] / flux
        for a, b, val in zip(iy, ix, v):
            if 0 <= a < n and 0 <= b < n:
                samples[a * n + b].append(val)
        used.append((i, c[0], c[1], flux))
    grid = np.array([np.median(s) if len(s) >= 3 else np.nan for s in samples]).reshape(n, n)
    # fill sparse cells by local mean, then light smoothing at the oversampled scale
    for _ in range(3):
        nanm = ~np.isfinite(grid)
        if not nanm.any():
            break
        fill = ndimage.generic_filter(np.where(nanm, 0, grid), np.sum, size=3) / np.maximum(
            ndimage.generic_filter((~nanm).astype(float), np.sum, size=3), 1)
        grid[nanm] = fill[nanm]
    grid = ndimage.gaussian_filter(grid, 0.5)
    ax = (np.arange(n) / OVERSAMPLE) - EPSF_HALF
    spl = RectBivariateSpline(ax, ax, grid, kx=3, ky=3, s=0)

    def epsf(dx, dy):
        dx = np.asarray(dx, float); dy = np.asarray(dy, float)
        v = spl.ev(dy, dx)
        v[(np.abs(dx) > EPSF_HALF) | (np.abs(dy) > EPSF_HALF)] = 0.0
        return v
    # renormalise so that the sum over integer pixels for a centred star is 1 (r <= EPSF_HALF)
    yy, xx = np.mgrid[-EPSF_HALF:EPSF_HALF + 1, -EPSF_HALF:EPSF_HALF + 1]
    norm = epsf(xx, yy)[np.hypot(xx, yy) <= EPSF_HALF].sum()
    final = lambda dx, dy: epsf(dx, dy) / norm  # noqa: E731
    return final, used, {"n_stars": len(used), "G_range": [17.3, 19.3], "oversample": OVERSAMPLE,
                         "half_width_pix": EPSF_HALF, "flux_definition": "sum within r<=8 pixels after local background"}


# ------------------------------------------------------------- stamps & alignment

def stamp(e, xc, yc, half=HALF):
    xi, yi = int(round(xc)), int(round(yc))
    sl = (slice(yi - half, yi + half + 1), slice(xi - half, xi + half + 1))
    d = e["img"][sl].copy(); dq = e["dq"][sl].copy(); er = e["err"][sl].copy()
    if d.shape != (2 * half + 1, 2 * half + 1):
        return None
    bad = ((dq & DO_NOT_USE) > 0) | ~np.isfinite(d)
    return {"d": d, "dq": dq, "err": er, "bad": bad, "x0": xi - half, "y0": yi - half,
            "xc": xc - (xi - half), "yc": yc - (yi - half)}


def fill_core(s, epsf):
    """Fill DO_NOT_USE/NaN pixels with a scaled companion-PSF model so spline resampling does not ring."""
    yy, xx = np.mgrid[0:s["d"].shape[0], 0:s["d"].shape[1]]
    r = np.hypot(xx - s["xc"], yy - s["yc"])
    p = epsf(xx - s["xc"], yy - s["yc"])
    ok = ~s["bad"] & (r >= 3) & (r <= EPSF_HALF)
    bg = np.median(s["d"][~s["bad"] & (r > 30)])
    A = np.sum((s["d"][ok] - bg) * p[ok]) / np.sum(p[ok] ** 2)
    f = s["d"].copy()
    f[s["bad"]] = A * p[s["bad"]] + bg
    f[~np.isfinite(f)] = bg
    return f, A, bg


def resample(s, filled, xc_new, yc_new, shape):
    """Value of the star stamp, re-centred so that the star falls at (xc_new, yc_new) on a grid of `shape`."""
    yy, xx = np.mgrid[0:shape[0], 0:shape[1]].astype(float)
    sx = xx - xc_new + s["xc"]; sy = yy - yc_new + s["yc"]
    v = ndimage.map_coordinates(filled, [sy, sx], order=3, mode="nearest")
    b = ndimage.map_coordinates(s["bad"].astype(float), [sy, sx], order=1, mode="constant", cval=1.0) > 0
    b = ndimage.binary_dilation(b, iterations=1)
    return v, b


def radius_grid(shape, xc, yc):
    yy, xx = np.mgrid[0:shape[0], 0:shape[1]]
    return np.hypot(xx - xc, yy - yc)


def align_shift(s, others):
    """Shift (pixels) that best matches star s to the median of the other, aligned stars (r 3-15 px)."""
    shape = s["d"].shape
    def chi(p):
        xc, yc = s["xc"] + p[0], s["yc"] + p[1]
        arr = []
        for o in others:
            v, b = resample(o, o["filled"], xc, yc, shape)
            v = (v - o["bg"]) / o["amp"]; v[b] = np.nan
            arr.append(v)
        T = np.nanmedian(arr, axis=0)
        r = radius_grid(shape, xc, yc)
        m = (r >= 3) & (r <= 15) & ~s["bad"] & np.isfinite(T)
        A = np.vstack([T[m], np.ones(m.sum())]).T
        coef, *_ = np.linalg.lstsq(A, s["d"][m], rcond=None)
        return np.sum((s["d"][m] - A @ coef) ** 2)
    r = optimize.minimize(chi, [0.0, 0.0], method="Nelder-Mead",
                          options={"xatol": 0.005, "fatol": 1e-6, "maxiter": 80})
    return r.x


def refine_centres(stars, epsf, n_iter=3):
    """Leave-one-out alignment: shift each star to best match the median of the others."""
    for s in stars:
        s["filled"], s["amp"], s["bg"] = fill_core(s, epsf)
    for _ in range(n_iter):
        shifts = []
        for k, s in enumerate(stars):
            others = [o for j, o in enumerate(stars) if j != k]
            shifts.append(align_shift(s, others))
        shifts = np.array(shifts)
        shifts -= np.median(shifts, axis=0)   # the absolute zero point is degenerate
        for s, sh in zip(stars, shifts):
            s["xc"] += sh[0]; s["yc"] += sh[1]
            s["filled"], s["amp"], s["bg"] = fill_core(s, epsf)
        if np.max(np.abs(shifts)) < 0.01:
            break
    return stars


# ------------------------------------------------------------------ subtraction

def aligned_refs(s, refs):
    shape = s["d"].shape
    V, B = [], []
    for o in refs:
        v, b = resample(o, o["filled"], s["xc"], s["yc"], shape)
        V.append((v - o["bg"]) / o["amp"]); B.append(b)
    return np.array(V), np.array(B)


def subtract(data, bad, xc, yc, V, B):
    """Least-squares combination of gap-filled references plus constant over FIT_RMIN..FIT_RMAX."""
    shape = data.shape
    r = radius_grid(shape, xc, yc)
    med = np.nanmedian(np.where(B, np.nan, V), axis=0)
    Vf = np.where(B, med[None], V)
    anyb = B.all(axis=0) | ~np.isfinite(med)
    m = (r >= FIT_RMIN) & (r <= FIT_RMAX) & ~bad & ~anyb
    A = np.vstack([Vf[:, m], np.ones(m.sum())]).T
    coef, *_ = np.linalg.lstsq(A, data[m], rcond=None)
    model = np.tensordot(coef[:-1], Vf, axes=1) + coef[-1]
    res = data - model
    res[bad | anyb] = np.nan
    return res, model


def snr_map(res, xc, yc, kernel):
    r = radius_grid(res.shape, xc, yc)
    valid = np.isfinite(res)
    # radial robust sigma per pixel (1-pixel annuli)
    sig = np.full(res.shape, np.nan)
    ri = np.floor(r).astype(int)
    for k in range(ri.max() + 1):
        m = (ri == k) & valid
        if m.sum() >= 8:
            v = res[m]
            sig[ri == k] = 1.4826 * np.median(np.abs(v - np.median(v)))
    sig = np.where(np.isfinite(sig) & (sig > 0), sig, np.nanmax(sig))
    w = np.where(valid, 1 / sig ** 2, 0.0)
    rz = np.where(valid, res, 0.0)
    num = ndimage.correlate(rz * w, kernel, mode="constant")
    den = ndimage.correlate(w, kernel ** 2, mode="constant")
    full = ndimage.correlate(np.ones_like(w) / sig ** 2, kernel ** 2, mode="constant")
    cover = den / np.maximum(full, 1e-30)
    with np.errstate(invalid="ignore", divide="ignore"):
        flux = num / den
        s0 = flux * np.sqrt(den)
    s0[cover < 0.6] = np.nan
    snr = np.full(res.shape, np.nan)
    for k in range(0, int(r.max()) + 1, 2):
        m = (r >= k) & (r < k + 2) & np.isfinite(s0)
        if m.sum() >= 10:
            v = s0[m]
            snr[m] = (v - np.median(v)) / (1.4826 * np.median(np.abs(v - np.median(v))))
    return snr, flux


def kernel_from(epsf):
    yy, xx = np.mgrid[-3:4, -3:4]
    k = epsf(xx.astype(float), yy.astype(float))
    return k / np.sqrt(np.sum(k ** 2))


def kernel_norm(epsf):
    """c such that a matched-filter amplitude a corresponds to companion flux a / c."""
    yy, xx = np.mgrid[-3:4, -3:4]
    return float(np.sqrt(np.sum(epsf(xx.astype(float), yy.astype(float)) ** 2)))


def find_peaks(snr, flux, s, J, scale, c, F_star, rmin_pix, rmax_pix):
    """Local maxima with S/N >= THRESHOLD; offsets in pixels and arcsec (east, north)."""
    r = radius_grid(snr.shape, s["xc"], s["yc"])
    z = np.nan_to_num(snr, nan=-np.inf)
    mx = ndimage.maximum_filter(z, size=5)
    pk = (z == mx) & (z >= THRESHOLD) & (r >= rmin_pix) & (r <= rmax_pix)
    out = []
    for py, px in zip(*np.where(pk)):
        dxy = np.array([px - s["xc"], py - s["yc"]])
        en = J @ dxy
        f = flux[py, px] / c
        out.append({"dx": float(dxy[0]), "dy": float(dxy[1]), "east": float(en[0]), "north": float(en[1]),
                    "sep_arcsec": float(r[py, px] * scale),
                    "pa_deg": float(math.degrees(math.atan2(en[0], en[1])) % 360),
                    "snr": float(snr[py, px]),
                    "dmag_F146": float(-2.5 * math.log10(f / F_star)) if f > 0 else None})
    return out


# ---------------------------------------------------------------------- per exposure

def select_refs(e, g, gx, gy, G_t, exclude_idx, dmax=1.0):
    G = g["phot_g_mean_mag"]
    from scipy.spatial import cKDTree
    tree = cKDTree(np.c_[gx, gy])
    idx = []
    for i in np.where((np.abs(G - G_t) <= dmax) & (gx > HALF + 60) & (gx < 4088 - HALF - 60)
                      & (gy > HALF + 60) & (gy < 4088 - HALF - 60))[0]:
        if i == exclude_idx:
            continue
        if not (np.nan_to_num(g["ruwe"][i], nan=9) < 1.4):
            continue
        if np.nan_to_num(g["ipd_frac_multi_peak"][i], nan=99) > 2:
            continue
        nb = [j for j in tree.query_ball_point([gx[i], gy[i]], 45) if j != i and G[j] < 19.0]
        if nb:
            continue
        idx.append(i)
    return idx


def l1_saturation(e, s, data_dir):
    """Number of unsaturated resultants per pixel in the target stamp, from the L1 ramp."""
    import roman_datamodels as rdm
    sat_ref = rdm.open(os.path.join(data_dir, "roman_wfi_saturation_0068.asdf"))
    u = rdm.open(e["uncal_path"])
    h, w = s["d"].shape
    y0, x0 = s["y0"], s["x0"]
    ramp = np.asarray(u.data[:, y0 + 4:y0 + 4 + h, x0 + 4:x0 + 4 + w], dtype=float)  # 4 reference pixels
    sat = np.asarray(sat_ref.data[y0 + 4:y0 + 4 + h, x0 + 4:x0 + 4 + w], dtype=float)
    ngood = (ramp < sat[None]).sum(axis=0)
    r = radius_grid(s["d"].shape, s["xc"], s["yc"])
    prof = []
    for k in range(0, 8):
        m = (r >= k) & (r < k + 1)
        prof.append({"r_pix": [k, k + 1], "min_good_resultants": int(ngood[m].min()),
                     "median_good_resultants": float(np.median(ngood[m])),
                     "frac_DO_NOT_USE": round(float(((s["dq"][m] & DO_NOT_USE) > 0).mean()), 3),
                     "frac_SATURATED_flag": round(float(((s["dq"][m] & SATURATED) > 0).mean()), 3),
                     "frac_JUMP_DET_flag": round(float(((s["dq"][m] & JUMP_DET) > 0).mean()), 3)})
    return ngood, prof, int(ramp.shape[0])


def photometric_flux(e, g, used, G_t, BPRP_t):
    """Target flux in the r<=8 pixel system from a G, BP-RP relation of unsaturated stars."""
    rows = []
    for i, x, y, f in used:
        bprp = g["phot_bp_mean_mag"][i] - g["phot_rp_mean_mag"][i]
        if np.isfinite(bprp):
            rows.append((g["phot_g_mean_mag"][i], bprp, -2.5 * np.log10(f)))
    a = np.array(rows)
    y = a[:, 2] - a[:, 0]
    X = np.vstack([np.ones(len(a)), a[:, 1]]).T
    keep = np.ones(len(a), bool)
    for _ in range(5):
        coef, *_ = np.linalg.lstsq(X[keep], y[keep], rcond=None)
        rr = y - X @ coef
        s = 1.4826 * np.median(np.abs(rr[keep] - np.median(rr[keep])))
        keep = np.abs(rr) < 3 * s
    m_t = G_t + coef[0] + coef[1] * BPRP_t
    return 10 ** (-0.4 * m_t), {"m_inst_minus_G": [round(float(coef[0]), 4), round(float(coef[1]), 4)],
                                "robust_scatter_mag": round(float(s), 4), "n": int(keep.sum()),
                                "bp_rp_range": [round(float(a[:, 1].min()), 2), round(float(a[:, 1].max()), 2)]}


def detect_max(snr, xc, yc, rmin_pix, rmax_pix, exclude_pts=()):
    r = radius_grid(snr.shape, xc, yc)
    m = (r >= rmin_pix) & (r <= rmax_pix) & np.isfinite(snr)
    yy, xx = np.mgrid[0:snr.shape[0], 0:snr.shape[1]]
    for (px, py) in exclude_pts:
        m &= np.hypot(xx - px, yy - py) > 4
    if not m.any():
        return None
    k = np.nanargmax(np.where(m, snr, -np.inf))
    py, px = np.unravel_index(k, snr.shape)
    return float(snr[py, px]), float(px), float(py), float(r[py, px])


def analyse_exposure(e, g, gra, gdec, gerr, data_dir, quick=False):
    out = {"file": e["name"], "meta": e["meta"], "mjd_mid": e["mjd_mid"], "year_mid": round(e["year_mid"], 5)}
    gx, gy = pix(e["wcs"], gra, gdec)
    ti = int(np.where(g["source_id"] == TARGET_GAIA)[0][0])
    xt, yt = gx[ti], gy[ti]
    ra_b, dec_b = e["wcs"](xt, yt)
    out["target_pixel_wcs"] = [round(float(xt), 3), round(float(yt), 3)]
    out["wcs_roundtrip_mas"] = round(float(math.hypot((float(ra_b) - gra[ti]) * math.cos(math.radians(gdec[ti])),
                                                      float(dec_b) - gdec[ti]) * 3.6e6), 4)
    J = jacobian(e["wcs"], xt, yt)
    scale = math.sqrt(abs(np.linalg.det(J)))
    out["pixel_scale_arcsec"] = round(scale, 5)
    out["jacobian_EN_per_xy_arcsec"] = np.round(J, 6).tolist()

    ast, ast_rows = astrometry(e, g, gra, gdec, gerr)
    near = np.hypot(ast_rows[:, 4] - xt, ast_rows[:, 5] - yt) < 600
    ast["within_66arcsec_of_target"] = {
        "n": int(near.sum()),
        "median_east_mas": round(float(np.median(ast_rows[near, 1])), 2),
        "median_north_mas": round(float(np.median(ast_rows[near, 2])), 2),
        "robust_rms_east_mas": round(float(1.4826 * np.median(np.abs(ast_rows[near, 1] - np.median(ast_rows[near, 1])))), 2),
        "robust_rms_north_mas": round(float(1.4826 * np.median(np.abs(ast_rows[near, 2] - np.median(ast_rows[near, 2])))), 2)}
    out["astrometry_vs_gaia"] = ast
    out["_ast_rows"] = ast_rows

    epsf, used, einfo = build_epsf(e, g, gx, gy)
    out["companion_psf"] = einfo
    kernel = kernel_from(epsf)

    G = g["phot_g_mean_mag"]
    ref_idx = select_refs(e, g, gx, gy, G[ti], ti)
    stars = []
    for i in [ti] + ref_idx:
        s = stamp(e, gx[i], gy[i])
        if s is None:
            continue
        s["gaia_index"] = i
        s["xc_wcs"], s["yc_wcs"] = s["xc"], s["yc"]
        stars.append(s)
    stars = refine_centres(stars, epsf)
    tgt = stars[0]; refs = stars[1:]
    out["n_reference_stars"] = len(refs)
    out["reference_G_range"] = [round(float(min(G[r["gaia_index"]] for r in refs)), 3),
                                round(float(max(G[r["gaia_index"]] for r in refs)), 3)]
    out["target_centre_refinement_pix"] = [round(tgt["xc"] - tgt["xc_wcs"], 4), round(tgt["yc"] - tgt["yc_wcs"], 4)]
    ref_shifts = np.array([[r["xc"] - r["xc_wcs"], r["yc"] - r["yc_wcs"]] for r in refs])
    out["reference_centre_refinement_rms_pix"] = np.round(np.sqrt(np.mean(ref_shifts ** 2, axis=0)), 4).tolist()

    # target flux, two ways
    F_phot, pinfo = photometric_flux(e, g, used, G[ti], G[ti] - 0 if False else
                                     g["phot_bp_mean_mag"][ti] - g["phot_rp_mean_mag"][ti])
    F_wing = tgt["amp"]
    out["target_flux"] = {"photometric_relation_DN_s": round(float(F_phot), 1), "relation": pinfo,
                          "psf_wing_fit_DN_s": round(float(F_wing), 1),
                          "difference_mag": round(float(-2.5 * np.log10(F_wing / F_phot)), 3),
                          "adopted": "photometric_relation",
                          "note": "flux system: companion-PSF flux within r<=8 pixels. The wing fit uses pixels at 3-8 pixels, outside the DO_NOT_USE core."}
    F_t = F_phot

    # saturation, from L1 and DQ
    ngood, prof, nres = l1_saturation(e, tgt, data_dir)
    out["saturation_profile"] = {"n_resultants": nres, "rings": prof,
                                 "note": "good resultants = L1 resultants below the WFI05 saturation reference (roman_wfi_saturation_0068). Pipeline marks pixels with <2 good resultants DO_NOT_USE."}
    out["_ngood"] = ngood

    # subtraction and detection on the target
    V, B = aligned_refs(tgt, refs)
    res, model = subtract(tgt["d"], tgt["bad"], tgt["xc"], tgt["yc"], V, B)
    snr, flux = snr_map(res, tgt["xc"], tgt["yc"], kernel)
    rmin_pix = 0.2 / scale; rmax_pix = 4.0 / scale
    gaia_in = []
    for j in np.where(np.hypot(gx - xt, gy - yt) < (HALF + 2))[0]:
        if j != ti:
            gaia_in.append((gx[j] - tgt["x0"], gy[j] - tgt["y0"], int(g["source_id"][j]), float(G[j]),
                            float(np.hypot(gx[j] - xt, gy[j] - yt) * scale)))
    det = detect_max(snr, tgt["xc"], tgt["yc"], rmin_pix, rmax_pix)
    out["target_search"] = {"search_annulus_arcsec": [0.2, 4.0], "threshold_snr": THRESHOLD,
                            "max_snr": round(det[0], 2), "max_at_sep_arcsec": round(det[3] * scale, 3),
                            "max_at_pixel": [round(det[1] + tgt["x0"], 1), round(det[2] + tgt["y0"], 1)],
                            "gaia_sources_in_stamp": [{"source_id": s[2], "G": round(s[3], 3), "sep_arcsec": round(s[4], 3)} for s in gaia_in],
                            "n_pixels_above_threshold": int(np.nansum(snr[(radius_grid(snr.shape, tgt['xc'], tgt['yc']) >= rmin_pix) & (radius_grid(snr.shape, tgt['xc'], tgt['yc']) <= rmax_pix)] >= THRESHOLD))}
    out["_target"] = {"stamp": tgt, "res": res, "snr": snr, "model": model}
    cnorm = kernel_norm(epsf)
    out["_target_peaks"] = find_peaks(snr, flux, tgt, J, scale, cnorm, F_t, rmin_pix, rmax_pix)

    # null test on comparison stars (leave-one-out)
    null = []
    # comparison stars: the references (leave-one-out) plus stars 1.0-1.5 mag from the target in G
    extra = [i for i in select_refs(e, g, gx, gy, G[ti], ti, dmax=1.5)
             if i not in ref_idx]
    pool = list(refs)
    for i in extra:
        s = stamp(e, gx[i], gy[i])
        if s is None:
            continue
        s["gaia_index"] = i; s["xc_wcs"], s["yc_wcs"] = s["xc"], s["yc"]
        s["filled"], s["amp"], s["bg"] = fill_core(s, epsf)
        sh = align_shift(s, refs)
        s["xc"] += sh[0]; s["yc"] += sh[1]
        s["filled"], s["amp"], s["bg"] = fill_core(s, epsf)
        pool.append(s)
    F_ref = {}
    for s in pool:
        i = s["gaia_index"]
        bprp = g["phot_bp_mean_mag"][i] - g["phot_rp_mean_mag"][i]
        F_ref[i] = photometric_flux(e, g, used, G[i], bprp)[0]
    for k, s in enumerate(pool):
        others = [o for o in refs if o is not s]
        Vk, Bk = aligned_refs(s, others)
        rk, _ = subtract(s["d"], s["bad"], s["xc"], s["yc"], Vk, Bk)
        sk, fk = snr_map(rk, s["xc"], s["yc"], kernel)
        i = s["gaia_index"]
        known = [(gx[j] - s["x0"], gy[j] - s["y0"]) for j in np.where(np.hypot(gx - gx[i], gy - gy[i]) < HALF + 2)[0] if j != i]
        d_all = detect_max(sk, s["xc"], s["yc"], rmin_pix, rmax_pix)
        d_unk = detect_max(sk, s["xc"], s["yc"], rmin_pix, rmax_pix, exclude_pts=known)
        null.append({"source_id": int(g["source_id"][i]), "G": round(float(G[i]), 3),
                     "detector_xy": [round(float(gx[i]), 1), round(float(gy[i]), 1)],
                     "max_snr_any": round(d_all[0], 2), "max_snr_excluding_gaia": round(d_unk[0], 2),
                     "sep_arcsec_of_max": round(d_unk[3] * scale, 3), "n_gaia_in_stamp": len(known),
                     "_snr": sk, "_stamp": s,
                     "_peaks": find_peaks(sk, fk, s, J, scale, cnorm, F_ref[i], rmin_pix, rmax_pix),
                     "_gaia_en": [(J @ np.array([px - s["xc"], py - s["yc"]])).tolist() for px, py in known]})
    out["_null"] = null

    # injection-recovery on the target
    rng = np.random.default_rng(RNG_SEED)   # same position angles in both exposures
    pa0 = rng.uniform(0, 360 / N_PA)
    Jinv = np.linalg.inv(J)
    dm_grid = DMAG_GRID if not quick else DMAG_GRID[::4]
    yy, xx = np.mgrid[0:tgt["d"].shape[0], 0:tgt["d"].shape[1]].astype(float)
    inj = {}
    for sep in SEPARATIONS:
        for ip in range(N_PA):
            pa = pa0 + ip * 360 / N_PA            # east of north
            dE, dN = sep * math.sin(math.radians(pa)), sep * math.cos(math.radians(pa))
            dxy = Jinv @ np.array([dE, dN])
            cx, cy = tgt["xc"] + dxy[0], tgt["yc"] + dxy[1]
            P = epsf(xx - cx, yy - cy)
            vals = []
            for dm in dm_grid:
                f = F_t * 10 ** (-0.4 * dm)
                d2 = tgt["d"] + f * P
                r2, _ = subtract(d2, tgt["bad"], tgt["xc"], tgt["yc"], V, B)
                s2, _ = snr_map(r2, tgt["xc"], tgt["yc"], kernel)
                m = np.hypot(xx - cx, yy - cy) <= 1.0
                v = np.nanmax(np.where(m, s2, np.nan)) if np.isfinite(s2[m]).any() else np.nan
                vals.append(float(v) if np.isfinite(v) else float("nan"))
                # fainter injections only lower the S/N: stop once two steps are below 1
                if len(vals) >= 2 and np.nan_to_num(vals[-1], nan=-9) < 1 and np.nan_to_num(vals[-2], nan=-9) < 1:
                    vals += [vals[-1]] * (len(dm_grid) - len(vals))
                    break
            inj[(sep, ip)] = {"pa_deg": pa, "dE": dE, "dN": dN, "snr": vals}
    out["_inj"] = inj
    out["_dm_grid"] = dm_grid
    out["_F_t"] = F_t
    out["_epsf"] = epsf
    out["_J"] = J
    out["_gxy"] = (gx, gy)
    return out


def limit_curve(snr_by_pa, dm_grid, frac):
    """Faintest delta-mag at which >= frac of position angles are recovered, scanning from bright."""
    arr = np.array(snr_by_pa)  # (n_pa, n_dm)
    rec = np.nan_to_num(arr, nan=-np.inf) >= THRESHOLD
    rate = rec.mean(axis=0)
    ok = np.where(rate >= frac)[0]
    if len(ok) == 0:
        return None
    # require all brighter grid points to satisfy the criterion too (monotone limit)
    last = -1
    for k in range(len(dm_grid)):
        if rate[k] >= frac:
            last = k
        else:
            break
    return float(dm_grid[last]) if last >= 0 else None


# ------------------------------------------------------------------------ figures

def figures(results, combined_curves, out_dir):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    os.makedirs(out_dir, exist_ok=True)
    paths = []
    # cutout + residual + snr for both exposures
    fig, axes = plt.subplots(len(results), 3, figsize=(9.6, 3.3 * len(results)), dpi=110)
    for row, res in enumerate(results):
        T = res["_target"]; s = T["stamp"]; J = res["_J"]; scale = res["pixel_scale_arcsec"]
        h = s["d"].shape[0]
        ext = [-0.5, h - 0.5, -0.5, h - 0.5]
        d = np.where(s["bad"], np.nan, s["d"])
        bg = np.nanmedian(d[radius_grid(d.shape, s["xc"], s["yc"]) > 30])
        ax = axes[row, 0]
        ax.imshow(np.arcsinh((d - bg) / 5.0), origin="lower", cmap="gray", extent=ext)
        ax.set_title(f"Exposure {res['meta']['start_time'][:19]}Z\nF146, {res['meta']['exposure_time_s']:.1f} s (asinh)", fontsize=8)
        ax2 = axes[row, 1]
        rr = T["res"]
        lim = np.nanpercentile(np.abs(rr[radius_grid(rr.shape, s["xc"], s["yc"]) > 6]), 99)
        ax2.imshow(rr, origin="lower", cmap="RdBu_r", vmin=-lim, vmax=lim, extent=ext)
        ax2.set_title("After reference-star subtraction\n(grey = DO_NOT_USE core)", fontsize=8)
        ax3 = axes[row, 2]
        im = ax3.imshow(T["snr"], origin="lower", cmap="viridis", vmin=-5, vmax=5, extent=ext)
        ax3.set_title(f"Matched-filter S/N (max {res['target_search']['max_snr']:.1f})", fontsize=8)
        plt.colorbar(im, ax=ax3, fraction=0.046, pad=0.02)
        for a in (ax, ax2, ax3):
            a.set_facecolor("0.6")
            a.set_xticks([]); a.set_yticks([])
            # scale bar 1 arcsec
            x0, y0 = 6, 6
            a.plot([x0, x0 + 1.0 / scale], [y0, y0], color="w", lw=2)
            a.text(x0 + 0.5 / scale, y0 + 2, '1"', color="w", ha="center", fontsize=7)
            # north / east arrows from the WCS Jacobian
            Jinv = np.linalg.inv(J)
            for vec, lab in (([0, 1.0], "N"), ([1.0, 0], "E")):
                dxy = Jinv @ np.array(vec)
                cx, cy = h - 12, 12
                a.annotate("", xy=(cx + dxy[0] / np.hypot(*dxy) * 9, cy + dxy[1] / np.hypot(*dxy) * 9),
                           xytext=(cx, cy), arrowprops=dict(arrowstyle="->", color="w", lw=1))
                a.text(cx + dxy[0] / np.hypot(*dxy) * 11, cy + dxy[1] / np.hypot(*dxy) * 11, lab,
                       color="w", fontsize=7, ha="center", va="center")
            circ = plt.Circle((s["xc"], s["yc"]), 1.5 / scale, fill=False, color="orange", lw=0.6, ls="--")
            a.add_patch(circ)
    fig.suptitle('KIC 7300182 in Roman WFI05 commissioning exposures (dashed circle: 1.5")', fontsize=9)
    fig.tight_layout()
    p = os.path.join(out_dir, "kic7300182-roman-cutout.png")
    fig.savefig(p); plt.close(fig); paths.append(p)

    # contrast curve
    fig, ax = plt.subplots(figsize=(6.4, 4.0), dpi=110)
    for lab, curve, st in combined_curves:
        xs = [c["sep_arcsec"] for c in curve if c["dmag_90"] is not None]
        ys = [c["dmag_90"] for c in curve if c["dmag_90"] is not None]
        ax.plot(xs, ys, st, label=lab, ms=4)
    ax.axhline(DKP_MAX, color="k", lw=0.8, ls=":")
    ax.text(0.35, DKP_MAX - 0.12, "faintest blend that can make the 276 ppm dip with a 50%%-deep eclipse (dKp %.2f)" % DKP_MAX,
            ha="left", va="bottom", fontsize=7)
    ax.axvspan(0, 0.33, color="0.85", zorder=0)
    ax.text(0.03, 3.4, "saturated\ncore", fontsize=7, va="top")
    ax.set_xlim(0, 4.05); ax.set_ylim(10.3, 3.0)
    ax.set_xlabel("Separation from KIC 7300182 (arcsec)")
    ax.set_ylabel("Companion contrast excluded, F146 (mag)")
    ax.set_title("Injected companions recovered at all %d position angles (S/N >= %.0f)" % (N_PA, THRESHOLD), fontsize=9)
    ax.legend(fontsize=7, loc="upper right")
    ax.grid(alpha=0.3)
    fig.tight_layout()
    p = os.path.join(out_dir, "kic7300182-roman-contrast.png")
    fig.savefig(p); plt.close(fig); paths.append(p)
    return paths


# ------------------------------------------------------------------------ KOIs

def koi_coverage(data_dir):
    from astropy.table import Table
    t = Table.read(os.path.join(data_dir, "mast_program1087_l2.ecsv"))
    polys = []
    for s in t["s_region"]:
        v = np.array([float(p) for p in str(s).replace("POLYGON", "").replace("ICRS", "").split()]).reshape(-1, 2)
        polys.append(v)
    rows = list(csv.DictReader(open(os.path.join(data_dir, "koi_cumulative.csv"))))
    from matplotlib.path import Path
    paths = [Path(np.c_[(p[:, 0] - 0) , p[:, 1]]) for p in polys]
    bbox = np.array([[p[:, 0].min(), p[:, 0].max(), p[:, 1].min(), p[:, 1].max()] for p in polys])
    inside = []
    for r in rows:
        ra, dec = float(r["ra"]), float(r["dec"])
        cand = np.where((bbox[:, 0] <= ra) & (bbox[:, 1] >= ra) & (bbox[:, 2] <= dec) & (bbox[:, 3] >= dec))[0]
        n = sum(1 for k in cand if paths[k].contains_point((ra, dec)))
        if n:
            inside.append((r, n))
    from collections import Counter
    disp = Counter(r["koi_disposition"] for r, _ in inside)
    cand = sorted([(r, n) for r, n in inside if r["koi_disposition"] == "CANDIDATE"],
                  key=lambda x: -float(x[0]["koi_score"] or 0))
    return {"n_l2_footprints": len(polys), "n_koi_total": len(rows), "n_koi_covered": len(inside),
            "covered_by_disposition": dict(disp),
            "n_kepler_targets_covered": len({r["kepid"] for r, _ in inside}),
            "candidates": [{"kepoi_name": r["kepoi_name"], "kepid": int(r["kepid"]),
                            "koi_score": float(r["koi_score"]) if r["koi_score"] else None,
                            "kepmag": float(r["koi_kepmag"]) if r["koi_kepmag"] else None,
                            "period_days": float(r["koi_period"]), "depth_ppm": float(r["koi_depth"]) if r["koi_depth"] else None,
                            "n_exposures": n} for r, n in cand],
            "method": "point-in-polygon of KOI cumulative-table positions in the MAST s_region of every program 1087 L2 detector exposure (planar test in RA/Dec; footprints are 0.13 degree so the error is negligible except at polygon edges)."}


# ------------------------------------------------------------------------ main

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default=DATA)
    ap.add_argument("--quick", action="store_true", help="coarser injection grid (for testing)")
    ap.add_argument("--recompute", action="store_true", help="ignore the local cache of per-exposure results")
    args = ap.parse_args()
    manifest = json.load(open(os.path.join(args.data, "manifest.json")))
    for f in manifest["files"]:
        p = os.path.join(args.data, f["file"])
        if not os.path.exists(p) or sha256(p) != f["sha256"]:
            sys.exit(f"missing or changed input: {p}")
    g = load_gaia(os.path.join(args.data, "gaia_dr3_wfi05.csv"))
    exps = [load_exposure(args.data, x) for x in EXPOSURES] if (args.recompute or not os.path.exists(
        os.path.join(args.data, "analysis-cache-%s.pkl" % ("quick" if args.quick else "full")))) else []
    import pickle
    cache = os.path.join(args.data, "analysis-cache-%s.pkl" % ("quick" if args.quick else "full"))
    if os.path.exists(cache) and not args.recompute:
        results = pickle.load(open(cache, "rb"))
    else:
        results = []
        for e in exps:
            gra, gdec, gerr = propagate(g, e["year_mid"])
            print("analysing", e["name"], flush=True)
            r = analyse_exposure(e, g, gra, gdec, gerr, args.data, quick=args.quick)
            r.pop("_epsf", None)
            results.append(r)
            del e["img"], e["err"], e["dq"]
        pickle.dump(results, open(cache, "wb"))

    dm = results[0]["_dm_grid"]
    # Detection rule used everywhere: S/N >= THRESHOLD in BOTH exposures at the same sky offset.
    curves = {"exp1": [], "exp2": [], "both": []}
    for sep in SEPARATIONS:
        s1 = np.array([results[0]["_inj"][(sep, ip)]["snr"] for ip in range(N_PA)])
        s2 = np.array([results[1]["_inj"][(sep, ip)]["snr"] for ip in range(N_PA)])
        both = np.minimum(np.nan_to_num(s1, nan=-np.inf), np.nan_to_num(s2, nan=-np.inf))
        for key, arr in (("exp1", s1), ("exp2", s2), ("both", both)):
            curves[key].append({"sep_arcsec": sep, "dmag_50": limit_curve(arr, dm, 0.5),
                                "dmag_90": limit_curve(arr, dm, 0.9)})

    MATCH = 0.15  # arcsec

    def cross_match(p1, p2, other_snr_1, other_snr_2):
        """Pair peaks across exposures by sky offset. other_snr_k(east, north) gives the highest S/N
        within 1.5 pixels of that offset in exposure k (nan if masked or outside the stamp).
        A peak without a partner is confirmed if the other map still reaches the threshold there
        (e.g. the partner peak merged or fell outside the search annulus), spurious if the other
        map is below 3 there, marginal in between, unverifiable if nan."""
        conf, sp1, sp2, marg, unver = [], [], [], [], []
        used2 = set()
        def entry(a, b, d, snr_b):
            return {"sep_arcsec": round(a["sep_arcsec"], 3), "pa_deg": round(a["pa_deg"], 1),
                    "east_north_arcsec": [round(a["east"], 3), round(a["north"], 3)] if b is None else
                    [round((a["east"] + b["east"]) / 2, 3), round((a["north"] + b["north"]) / 2, 3)],
                    "offset_between_exposures_arcsec": None if d is None else round(d, 3),
                    "snr": [round(a["snr"], 1), round(snr_b, 1)],
                    "dmag_F146": [None if a["dmag_F146"] is None else round(a["dmag_F146"], 2),
                                  None if b is None or b["dmag_F146"] is None else round(b["dmag_F146"], 2)]}
        for a in p1:
            d = [math.hypot(a["east"] - b["east"], a["north"] - b["north"]) for b in p2]
            j = int(np.argmin(d)) if d else -1
            if j >= 0 and d[j] <= MATCH:
                used2.add(j); conf.append(entry(a, p2[j], d[j], p2[j]["snr"])); continue
            o = other_snr_2(a["east"], a["north"])
            if not np.isfinite(o):
                unver.append(entry(a, None, None, float("nan")))
            elif o >= THRESHOLD:
                conf.append(entry(a, None, None, o))
            elif o < 3:
                sp1.append(entry(a, None, None, o))
            else:
                marg.append(entry(a, None, None, o))
        for j, b in enumerate(p2):
            if j in used2:
                continue
            o = other_snr_1(b["east"], b["north"])
            if not np.isfinite(o):
                unver.append(entry(b, None, None, float("nan")))
            elif o >= THRESHOLD:
                if not any(math.hypot(b["east"] - c["east_north_arcsec"][0], b["north"] - c["east_north_arcsec"][1]) <= MATCH for c in conf):
                    e_ = entry(b, None, None, o); e_["snr"] = e_["snr"][::-1]; e_["dmag_F146"] = e_["dmag_F146"][::-1]
                    conf.append(e_)
            elif o < 3:
                sp2.append(entry(b, None, None, o))
            else:
                marg.append(entry(b, None, None, o))
        return conf, sp1, sp2, marg, unver

    def measurable(snr, stamp, J):
        yy, xx = np.mgrid[0:snr.shape[0], 0:snr.shape[1]]
        def f(east, north):
            dxy = np.linalg.solve(J, np.array([east, north]))
            x, y = stamp["xc"] + dxy[0], stamp["yc"] + dxy[1]
            m = np.hypot(xx - x, yy - y) <= 1.5
            if not m.any() or not np.isfinite(snr[m]).any():
                return float("nan")
            return float(np.nanmax(snr[m]))
        return f

    J1, J2 = results[0]["_J"], results[1]["_J"]
    T1, T2 = results[0]["_target"], results[1]["_target"]
    conf, o1, o2, marg, unv = cross_match(results[0]["_target_peaks"], results[1]["_target_peaks"],
                                          measurable(T1["snr"], T1["stamp"], J1), measurable(T2["snr"], T2["stamp"], J2))
    # artefact test: does a peak appear at the same offset around comparison stars?
    all_null_peaks = [(n["source_id"], p) for res in results for n in res["_null"] for p in n["_peaks"]]
    for c in conf:
        e0, n0 = c["east_north_arcsec"]
        c["comparison_stars_with_peak_within_0.15arcsec_of_same_offset"] = len(
            {sid for sid, p in all_null_peaks if math.hypot(p["east"] - e0, p["north"] - n0) <= MATCH})
    def ramp_check(c):
        """DQ bits and L1 up-the-ramp increments of a 3x3 box at the source, minus a box 4 px away
        at nearly the same distance from the star (removes most of the halo). A cosmic ray or
        jump would appear as one large step; a steady source as similar increments."""
        import roman_datamodels as rdm
        out_ = []
        for res in results:
            J = res["_J"]; st = res["_target"]["stamp"]
            dxy = np.linalg.solve(J, np.array(c["east_north_arcsec"]))
            x = st["x0"] + st["xc"] + dxy[0]; y = st["y0"] + st["yc"] + dxy[1]
            xi, yi = int(round(x)), int(round(y))
            m = rdm.open(os.path.join(args.data, res["file"] + "_cal.asdf"))
            dqbits = int(np.bitwise_or.reduce(np.asarray(m.dq[yi - 1:yi + 2, xi - 1:xi + 2]).ravel()))
            u = rdm.open(os.path.join(args.data, res["file"] + "_uncal.asdf"))
            src = np.asarray(u.data[:, yi + 3:yi + 6, xi + 3:xi + 6], float).sum(axis=(1, 2))
            # comparison box: rotate the offset by about 4 px along the circle around the star
            r_ = math.hypot(*dxy); ang = math.atan2(dxy[1], dxy[0]) + 4.0 / max(r_, 1)
            xb = int(round(st["x0"] + st["xc"] + r_ * math.cos(ang))); yb = int(round(st["y0"] + st["yc"] + r_ * math.sin(ang)))
            bg = np.asarray(u.data[:, yb + 3:yb + 6, xb + 3:xb + 6], float).sum(axis=(1, 2))
            inc = np.diff(src - bg)
            out_.append({"exposure": res["file"], "pixel": [round(x, 1), round(y, 1)], "dq_or_3x3": dqbits,
                         "ramp_increments_DN": [round(float(v), 0) for v in inc],
                         "max_over_median_increment": round(float(np.max(inc) / np.median(inc)), 2) if np.median(inc) > 0 else None})
        return out_
    for c in conf:
        c["l1_l2_check"] = ramp_check(c)

    def short(p):
        return {"sep_arcsec": round(p["sep_arcsec"], 3), "pa_deg": round(p["pa_deg"], 1), "snr": round(p["snr"], 1),
                "dmag_F146": None if p["dmag_F146"] is None else round(p["dmag_F146"], 2)}
    target_sources = {"rule": "S/N >= %.0f in both exposures within %.2f arcsec at the same sky offset" % (THRESHOLD, MATCH),
                      "confirmed": sorted(conf, key=lambda c: c["sep_arcsec"]),
                      "spurious_single_exposure": {"exp1": o1, "exp2": o2},
                      "marginal_other_exposure_snr_3_to_5": marg,
                      "not_verifiable_in_other_exposure": unv,
                      "pipeline_catalogue_check": "L2 and L3 pipeline catalogues (L4 parquet) list no source within 4 arcsec of the target besides the target itself; two catalogue sources lie at 4.0-4.2 arcsec (kron AB 23.2-23.6). The pipeline segmentation does not separate faint neighbours inside the bright star's halo."}

    # null test: comparison stars present in both exposures
    n1 = {n["source_id"]: n for n in results[0]["_null"]}
    n2 = {n["source_id"]: n for n in results[1]["_null"]}
    comb_null = []
    for sid in sorted(set(n1) & set(n2)):
        a, b = n1[sid], n2[sid]
        c_, x1, x2, mg, uv = cross_match(a["_peaks"], b["_peaks"], measurable(a["_snr"], a["_stamp"], J1),
                                         measurable(b["_snr"], b["_stamp"], J2))
        gaia_en = a["_gaia_en"]
        def is_gaia(cc):
            return any(math.hypot(cc["east_north_arcsec"][0] - ge[0], cc["east_north_arcsec"][1] - ge[1]) < 0.3 for ge in gaia_en)
        comb_null.append({"source_id": sid, "G": a["G"],
                          "n_confirmed": len(c_), "n_confirmed_gaia": sum(is_gaia(cc) for cc in c_),
                          "n_spurious_single_exposure": len(x1) + len(x2), "n_marginal": len(mg),
                          "confirmed_dmag": [cc["dmag_F146"] for cc in c_],
                          "confirmed_sep": [cc["sep_arcsec"] for cc in c_]})
    def rate(vals):
        v = np.array(vals); return {"n_stars": int(len(v)), "n_with": int((v > 0).sum()),
                                    "fraction": round(float((v > 0).mean()), 3) if len(v) else None}
    null_summary = {
        "threshold": THRESHOLD,
        "comparison_stars_in_both_exposures": len(comb_null),
        "spurious_single_exposure_peak": rate([c["n_spurious_single_exposure"] for c in comb_null]),
        "mean_spurious_single_exposure_peaks_per_star": round(float(np.mean([c["n_spurious_single_exposure"] for c in comb_null])), 2) if comb_null else None,
        "confirmed_source_any": rate([c["n_confirmed"] for c in comb_null]),
        "confirmed_source_not_in_gaia": rate([c["n_confirmed"] - c["n_confirmed_gaia"] for c in comb_null]),
        "mean_confirmed_sources_per_star": round(float(np.mean([c["n_confirmed"] for c in comb_null])), 2) if comb_null else None,
        "expected_chance_coincidences_per_star": (lambda ms: None if ms is None else round(
            (ms / 2) ** 2 * MATCH ** 2 / (4.0 ** 2 - 0.2 ** 2), 4))(
            float(np.mean([c["n_spurious_single_exposure"] for c in comb_null])) if comb_null else None),
        "stars": comb_null,
        "per_exposure": {k: {"n_stars": len(res["_null"]),
                             "fraction_with_any_peak": round(float(np.mean([len(n["_peaks"]) > 0 for n in res["_null"]])), 3),
                             "stars": [{kk: vv for kk, vv in n.items() if not kk.startswith("_")} for n in res["_null"]]}
                         for k, res in zip(("exp1", "exp2"), results)},
        "interpretation": "A single-exposure peak that is measurable but absent in the other exposure is counted as spurious (cosmic ray, residual, noise). Confirmed peaks around comparison stars are mostly real faint field stars: Roman reaches far below Gaia here, so a confirmed source near the target is not by itself a bound companion."}
    t_comb = target_sources

    # parameter-space fraction: separations 0-1.5", delta Kp 0-DKP_MAX
    # colour translation: field stars' (G - m_F146) spread, G as a Kepler-band proxy
    curve = curves["both"]
    def dm_at(sep):
        pts = [(c["sep_arcsec"], c["dmag_90"] if c["dmag_90"] is not None else 0.0) for c in curve]
        xs, ys = zip(*pts)
        if sep < xs[0]:
            return 0.0
        return float(np.interp(sep, xs, ys))
    def excluded_fraction(shift, rmax=1.5, weight="area"):
        rs = np.linspace(0.0, rmax, 301)[1:]
        w = rs if weight == "area" else np.ones_like(rs)
        lim_kp = np.array([max(0.0, min(DKP_MAX, dm_at(r) + shift)) if r >= SEPARATIONS[0] else 0.0 for r in rs])
        return float(np.sum(w * lim_kp / DKP_MAX) / np.sum(w))
    # colour spread from the photometric relation inputs
    rel = results[0]["target_flux"]["relation"]
    target_bprp = float(g["phot_bp_mean_mag"][g["source_id"] == TARGET_GAIA][0] - g["phot_rp_mean_mag"][g["source_id"] == TARGET_GAIA][0])
    slope = rel["m_inst_minus_G"][1]
    # delta(G) - delta(F146) = -slope * (BPRP_comp - BPRP_target); field BP-RP range from Gaia stars with G 18-21
    Gm = g["phot_g_mean_mag"]; bprp = g["phot_bp_mean_mag"] - g["phot_rp_mean_mag"]
    sel = (Gm > 18) & (Gm < 21) & np.isfinite(bprp)
    q = np.percentile(bprp[sel], [5, 50, 95])
    shifts = [-slope * (qq - target_bprp) for qq in q]
    frac = {"separation_range_arcsec": [0, 1.5], "dKp_range": [0, round(DKP_MAX, 3)],
            "assumption": "dKp = dF146 + shift, shift = -(slope of m_F146-G vs BP-RP) x (BP-RP_companion - BP-RP_target); G used as Kepler-band proxy",
            "target_bp_rp": round(target_bprp, 3), "field_bp_rp_5_50_95pct_G18to21": np.round(q, 3).tolist(),
            "shift_mag_5_50_95": np.round(shifts, 3).tolist(), "results": []}
    for lab, sh in (("same colour as target", 0.0), ("bluest 5% of field", shifts[0]),
                    ("median field colour", shifts[1]), ("reddest 5% of field", shifts[2])):
        frac["results"].append({"case": lab, "shift_mag": round(float(sh), 3),
                                "excluded_fraction_area_weighted": round(excluded_fraction(sh, weight="area"), 3),
                                "excluded_fraction_uniform_in_separation": round(excluded_fraction(sh, weight="uniform"), 3)})
    # chance alignment, inferred from the comparison stars: confirmed sources per star in 0.2-4"
    mc = null_summary["mean_confirmed_sources_per_star"] or 0.0
    chance = {"mean_confirmed_sources_per_comparison_star_0.2_4arcsec": mc,
              "implied_density_per_arcsec2": round(mc / (math.pi * (4.0 ** 2 - 0.2 ** 2)), 4),
              "expected_within_1.5arcsec": round(mc * (1.5 ** 2 - 0.2 ** 2) / (4.0 ** 2 - 0.2 ** 2), 3),
              "note": "inferred; counts only sources above each comparison star's own detection limit, so it is a lower limit on faint field stars"}
    out = {
        "title": "Roman commissioning images of KIC 7300182 (K07833.01)",
        "generated": "2026-12-20",
        "status": "Our new check on public commissioning data flagged by STScI as pipeline-test quality. Not peer reviewed.",
        "target": {"kic": 7300182, "koi": "K07833.01", "gaia_dr3": TARGET_GAIA, "kepmag": TARGET_KP,
                   "gaia_G": round(float(Gm[g["source_id"] == TARGET_GAIA][0]), 3), "bp_rp": round(target_bprp, 3)},
        "coverage": {"footprints_checked": manifest["footprints"], "mast_query": manifest["mast_query"],
                     "result": "Covered by two dithered F146 exposures on detector WFI05 (visit 0108702036001001010, program 1087 'CAR-916.4: Kepler mega tile', 2026-11-03) and one L3 skycell coadd (298p42x59y65). No other filter or epoch covers it."},
        "inputs": manifest["files"],
        "parameters": {"stamp_half_width_pix": HALF, "fit_radii_pix": [FIT_RMIN, FIT_RMAX],
                       "separations_arcsec": SEPARATIONS, "n_position_angles": N_PA,
                       "dmag_grid": [float(DMAG_GRID[0]), float(DMAG_GRID[-1]), 0.25 if not args.quick else 1.0],
                       "threshold_snr": THRESHOLD, "seed": RNG_SEED, "dKp_max_50pct_eclipse": round(DKP_MAX, 3),
                       "dip_ppm": DIP_PPM},
        "exposures": [], "contrast_curves": curves, "null_test": null_summary,
        "prior_work": PRIOR_WORK,
        "target_sources_within_4arcsec": t_comb, "parameter_space": frac, "chance_alignment": chance,
        "dKp_note": "A 50%%-deep eclipse diluted to the measured 276 ppm needs a blend no fainter than dKp = %.2f; with the archive depth 549.3 ppm it would be %.2f." % (DKP_MAX, DKP_MAX_ARCHIVE_DEPTH),
    }
    for res in results:
        out["exposures"].append({k: v for k, v in res.items() if not k.startswith("_")})
    out["koi_coverage_program1087"] = koi_coverage(args.data)
    figs = figures(results, [("exposure 1", curves["exp1"], "o--"), ("exposure 2", curves["exp2"], "s--"),
                             ("both exposures (detection rule)", curves["both"], "k^-")], OUT_FIG)
    out["figures"] = [os.path.relpath(p, ROOT) for p in figs]
    out["limitations"] = [
        "Commissioning data flagged by STScI as pipeline-test quality; reference files (flat, dark, linearity, ePSF) are still changing. calibration_software_version and CRDS context are recorded per exposure.",
        "Only one filter (F146, about 0.93-2.0 micron) and one visit; the two exposures are 28.5 s each and dithered on the same detector, so a real companion should appear in both but shared optical artefacts at a fixed offset from the star (e.g. diffraction pattern) are not removed by the dither.",
        "The target is saturated: pixels with fewer than two unsaturated L1 resultants are DO_NOT_USE, which removes the inner ~0.25-0.3 arcsec. No constraint is claimed inside 0.3 arcsec.",
        "Contrast is defined in F146. Translation to the Kepler band uses G as a proxy and a measured colour term; a background eclipsing binary much redder or bluer than the field distribution shifts the limit.",
        "Detection threshold and recovery are empirical (robust-scatter-normalised matched filter); injected companions use an empirical PSF from fainter stars, not the CRDS ePSF reference.",
        "Absence of a companion in this image does not validate the planet; it removes part of the blend parameter space only.",
    ]
    os.makedirs(os.path.dirname(OUT_JSON), exist_ok=True)
    with open(OUT_JSON, "w") as f:
        json.dump(out, f, indent=1, default=lambda o: o.tolist() if hasattr(o, "tolist") else str(o))
    print("wrote", OUT_JSON)
    print(json.dumps({"target_sources": t_comb, "curves_both": curves["both"],
                      "null": {k: v for k, v in null_summary.items() if k not in ("stars", "per_exposure")},
                      "frac": frac["results"], "chance": chance}, indent=1, default=str))


if __name__ == "__main__":
    main()
