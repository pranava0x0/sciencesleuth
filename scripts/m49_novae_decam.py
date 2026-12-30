"""Measure two sky positions on public Dark Energy Camera (DECam) images (needs NumPy, SciPy and Astropy).

Usage: run in a folder holding the two inputs: python3 m49_novae_decam.py [candidate1|candidate2]
- decam/<name>.fits: the files listed under "decam_inputs" in docs/data/m49-novae.json
- ps1.csv: Pan-STARRS1 DR2 mean catalogue from MAST, centre 187.47 +7.955, radius 0.2 degrees, 8 or more detections
Brightness is calibrated to Pan-STARRS1 stars. Fluxes are total fluxes in nJy after removing a 25-pixel running
median (galaxy light). They are not difference fluxes.
"""
import csv
import glob
import sys
import warnings

import numpy as np
from astropy.io import fits
from astropy.wcs import WCS
from scipy.ndimage import gaussian_filter, median_filter

TARGET = {"candidate1": (187.534980, 7.927382), "candidate2": (187.403375, 7.980051)}
COLS = ("raMean", "decMean", "gMeanPSFMag", "rMeanPSFMag", "rMeanKronMag")
HALF = 260                                                   # half-width of the working cut-out, pixels


def kernel(dx, dy, sigma, h):
    y, x = np.mgrid[-h:h + 1, -h:h + 1]
    k = np.exp(-((x - dx) ** 2 + (y - dy) ** 2) / 2 / sigma**2)
    return k / k.sum()


def psf_flux(img, x, y, sigma, h):
    a, b = int(round(x)), int(round(y))
    k = kernel(x - a, y - b, sigma, h)
    return (img[b - h:b + h + 1, a - h:a + h + 1] * k).sum() / (k**2).sum()


def calibrate(stars, data, wcs, col, sigma, h):
    """Zero point from 11-pixel apertures on PS1 stars, and PSF-to-aperture ratio from the same stars."""
    x, y = wcs.all_world2pix(stars[:, 0], stars[:, 1], 0)
    ok = ((x > 25) & (x < data.shape[1] - 25) & (y > 25) & (y < data.shape[0] - 25)
          & (stars[:, col] > 17) & (stars[:, col] < 20.5))
    yy, xx = np.mgrid[-20:21, -20:21]
    r, zp, ratio = np.hypot(xx, yy), [], []
    for a, b, m in zip(x[ok], y[ok], stars[ok, col]):
        i, j = int(round(a)), int(round(b))
        c = data[j - 20:j + 21, i - 20:i + 21]
        c = c - np.median(c[(r > 13) & (r < 19)])
        ap = c[r < 11].sum()
        zp.append(m + 2.5 * np.log10(ap) if ap > 0 else np.nan)
        ratio.append(psf_flux(c, 20 + a - i, 20 + b - j, sigma, h) / ap)
    zp, ratio = np.array(zp), np.array(ratio)
    z = np.nanmedian(zp)
    return z, np.median(ratio[abs(zp - z) < 0.15])


def measure(stars, path, name):
    col = 2 if path.split("/")[-1][0] == "g" else 3
    hdus = fits.open(path)
    for hdu in hdus[1:]:
        data, wcs = hdu.data.astype(float), WCS(hdu.header)
        x, y = map(float, wcs.all_world2pix(*TARGET[name], 0))
        if not (15 < x < data.shape[1] - 15 and 15 < y < data.shape[0] - 15):
            continue
        sigma = float(hdu.header["FWHM"]) / 2.355
        h = int(3 * sigma) + 2
        zp, ratio = calibrate(stars, data, wcs, col, sigma, h)
        x0, y0 = max(0, int(x) - HALF), max(0, int(y) - HALF)
        sub = data[y0:int(y) + HALF, x0:int(x) + HALF]
        clean = sub - median_filter(sub, 25)
        tx, ty, rng, blank = x - x0, y - y0, np.random.default_rng(3), []
        while len(blank) < 500:                              # noise: the same fit at 500 random places
            a, b = rng.uniform(h + 2, clean.shape[1] - h - 3), rng.uniform(h + 2, clean.shape[0] - h - 3)
            if np.hypot(a - tx, b - ty) > 10:
                blank.append(psf_flux(clean, a, b, sigma, h))
        mid = np.median(blank)
        noise = 1.4826 * np.median(abs(np.array(blank) - mid))
        rec = []
        for _ in range(60):                                  # flux lost to the median filter: 60 added stars
            a, b = rng.uniform(40, clean.shape[1] - 41), rng.uniform(40, clean.shape[0] - 41)
            i, j, amp = int(round(a)), int(round(b)), 20 * noise
            box = sub[j - 40:j + 41, i - 40:i + 41].copy()
            before = psf_flux(box - median_filter(box, 25), 40 + a - i, 40 + b - j, sigma, h)
            box[40 - h:41 + h, 40 - h:41 + h] += amp * kernel(a - i, b - j, sigma, h)
            rec.append((psf_flux(box - median_filter(box, 25), 40 + a - i, 40 + b - j, sigma, h) - before) / amp)
        scale = 10 ** (0.4 * (31.4 - zp)) / ratio / np.median(rec)
        steps = np.arange(-4, 4.1, 0.5)
        peak = max((psf_flux(clean, tx + i, ty + j, sigma, h), i, j) for i in steps for j in steps)
        smooth = gaussian_filter(clean, sigma)
        m = np.median(smooth)
        snmap = (smooth - m) / (1.4826 * np.median(abs(smooth - m)))
        return dict(flux=(psf_flux(clean, tx, ty, sigma, h) - mid) * scale, err=noise * scale, mjd=hdus[0].header.get("MJD-OBS"),
                    offset=np.hypot(peak[1], peak[2]) * 0.263, snmap=snmap, wcs=wcs, corner=(x0, y0))
    raise ValueError(f"{name} is not on {path}")


def sample(m, ra, dec):
    x, y = m["wcs"].all_world2pix(ra, dec, 0)
    i, j = np.round(x - m["corner"][0]).astype(int), np.round(y - m["corner"][1]).astype(int)
    ny, nx = m["snmap"].shape
    ok = (i > 12) & (j > 12) & (i < nx - 12) & (j < ny - 12)
    return np.where(ok, m["snmap"][np.clip(j, 0, ny - 1), np.clip(i, 0, nx - 1)], np.nan)


def chance(ps1, g, r, later, name, n=100000):
    """Share of random positions within 1 arcmin at least as bright as the target in BOTH 27 Feb images.
    'blank' keeps only positions no brighter than the target in the deeper 12 Mar g image and over 2 arcsec from
    PS1 sources, which removes most steady stars and clusters. 'negative' counts equally deep dips: pure noise."""
    ra0, dec0 = TARGET[name]
    here = np.array([ra0]), np.array([dec0])
    vg, vr, vl = (sample(m, *here)[0] for m in (g, r, later))
    rng = np.random.default_rng(5)
    ra, dec = ra0 + rng.uniform(-60, 60, n) / 3600, dec0 + rng.uniform(-60, 60, n) / 3600
    near = ps1[(abs(ps1[:, 0] - ra0) < 0.02) & (abs(ps1[:, 1] - dec0) < 0.02)]
    sep = np.min([np.hypot(ra - a, dec - d) for a, d in near[:, :2]], axis=0) * 3600
    sg, sr, sl = (sample(m, ra, dec) for m in (g, r, later))
    good = (np.hypot(ra - ra0, dec - dec0) * 3600 > 3) & np.isfinite(sg) & np.isfinite(sr) & np.isfinite(sl)
    for label, k in (("all", good), ("blank", good & (sep > 2) & (sl <= max(vl, 0)))):
        a, b = sg[k] >= vg, sr[k] >= vr
        neg = (sg[k] <= -vg) & (sr[k] <= -vr)
        print(f"{name} {label} n={k.sum()}: S/N g {vg:.1f} r {vr:.1f}; g {a.mean():.5f} r {b.mean():.5f} "
              f"both {(a & b).mean():.6f} negative both {neg.mean():.6f}")


if __name__ == "__main__":
    warnings.filterwarnings("ignore")
    with open("ps1.csv", newline="") as f:
        ps1 = np.array([[float(r[c]) for c in COLS] for r in csv.DictReader(f)])
    stars = ps1[(abs(ps1[:, 3] - ps1[:, 4]) < 0.08) & (ps1[:, 2] > 15) & (ps1[:, 3] > 15)]
    for name in sys.argv[1:] or TARGET:
        keep = {}
        for path in sorted(glob.glob("decam/*.fits")):
            m = measure(stars, path, name)
            label = path.split("/")[-1][:-5]
            keep[label[:12]] = m
            print(f"{name} {label} mjd {m['mjd']} flux {m['flux']:.0f} +- {m['err']:.0f} S/N {m['flux']/m['err']:.1f} "
                  f"peak offset {m['offset']:.2f} arcsec", flush=True)
        chance(ps1, keep["g_2026-02-27"], keep["r_2026-02-27"], keep["g_2026-03-12"], name)
