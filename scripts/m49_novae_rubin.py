"""Nightly average light curves of two Rubin alert objects near the galaxy M49 (needs NumPy and Astropy).

Usage: run in an empty folder: python3 m49_novae_rubin.py
Input: ALeRCE's public light-curve JSON for each object, downloaded on first use. Fluxes are difference-image
fluxes in nJy. Forced photometry is used where it exists for a visit, otherwise the alert's own flux.
"""
import json
import os
import urllib.request

import numpy as np
from astropy.time import Time

OBJECTS = {"candidate1": 170028529068540016, "candidate2": 170046108480307262}
URL = "https://api-lsst.alerce.online/lightcurve_api/lightcurve?survey_id=lsst&oid={}"
BAND = {0: "u", 1: "g", 2: "r", 3: "i", 4: "z", 5: "y", 6: "u"}


def load(oid):
    path = f"alerce_{oid}.json"
    if not os.path.exists(path):
        req = urllib.request.Request(URL.format(oid), headers={"User-Agent": "python-urllib"})
        with urllib.request.urlopen(req, timeout=90) as r, open(path, "wb") as f:
            f.write(r.read())
    with open(path) as f:
        return json.load(f)


def nightly(d):
    visits = {x["visit"]: x for x in d["detections"]}
    visits.update({x["visit"]: x for x in d["forced_photometry"]})
    groups = {}
    for x in visits.values():
        groups.setdefault((int(x["mjd"]), BAND[x["band"]]), []).append((x["mjd"], x["psfFlux"], x["psfFluxErr"]))
    rows = []
    for (night, band), v in sorted(groups.items()):
        t, f, e = np.array(v).T
        ok = abs(f - np.median(f)) < 5 * e          # drops visits more than 5 sigma from the median
        t, f, e = t[ok], f[ok], e[ok]
        w = 1 / e**2
        flux, err = (f * w).sum() / w.sum(), w.sum() ** -0.5
        rows.append(dict(band=band, utc=Time(t.mean(), format="mjd", scale="tai").utc.isot[:16], mjd_tai=round(t.mean(), 4),
                         flux=round(flux), err=round(err), mag=round(31.4 - 2.5 * np.log10(flux), 3),
                         mag_err=round(1.0857 * err / flux, 3), n=int(ok.sum()), dropped=int((~ok).sum())))
    return rows


def fade(rows, band, first_night):
    """Weighted straight-line fit of magnitude against time, from first_night on."""
    r = [x for x in rows if x["band"] == band and x["mjd_tai"] >= first_night]
    t, m, e = (np.array([x[k] for x in r]) for k in ("mjd_tai", "mag", "mag_err"))
    A = np.c_[np.ones(len(t)), t - t.mean()] / e[:, None]
    cov = np.linalg.inv(A.T @ A)
    return (cov @ A.T @ (m / e))[1], cov[1, 1] ** 0.5


def scatter(d):
    ra, dec, er, ed = (np.array([x[k] for x in d["detections"]]) for k in ("ra", "dec", "raErr", "decErr"))
    ra0, dec0 = np.average(ra, weights=er**-2), np.average(dec, weights=ed**-2)
    dx, dy = (ra - ra0) * np.cos(np.radians(dec0)) * 3600, (dec - dec0) * 3600
    return ra0, dec0, dx.std(), dy.std(), np.median(er) * 3600, np.median(ed) * 3600, len(ra)


if __name__ == "__main__":
    out = {}
    for (name, oid), start in zip(OBJECTS.items(), (61091, 61096)):
        d = load(oid)
        out[name] = nightly(d)
        print(name, "g fade %.3f +- %.3f mag/day" % fade(out[name], "g", start))
        print(name, "centre %.6f %.6f scatter RA %.3f Dec %.3f, median error %.3f %.3f arcsec, %d alerts" % scatter(d))
    print(json.dumps(out, separators=(",", ":")))
