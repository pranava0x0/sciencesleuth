"""Find and download public Roman commissioning files that cover KIC 7300182.

Run with the isolated environment:
    .venv-roman/bin/python scripts/roman_fetch.py [--dest DIR] [--no-download]

Steps
1. MAST Roman mission search (astroquery MastMissions, mission='roman') for every
   dataset whose footprint overlaps a 0.05 degree circle around the target, all
   programs. Results are frozen to <dest>/mast_footprints.ecsv.
2. Each returned s_region polygon is tested for containment of the target
   position (spherical point-in-polygon via gnomonic projection).
3. The L2 calibrated exposures, their WCS files, L4 catalogues and the L3 coadd
   skycell that contain the target are downloaded anonymously from the STScI
   public S3 bucket. SHA-256 and byte size are recorded in
   <dest>/manifest.json. Files already present with the recorded hash are kept.

Downloads default to the ignored data/raw/roman directory.
"""
import argparse
import hashlib
import json
import os
import sys
import urllib.error
import urllib.request
import warnings

import numpy as np

TARGET = {"name": "KIC 7300182 / K07833.01", "gaia_dr3": 2077210462561453952,
          "ra_deg": 296.78555, "dec_deg": 42.880291}
S3 = "https://stpubdata.s3.amazonaws.com/"
DEFAULT_DEST = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "raw", "roman")


def parse_polygon(s_region):
    parts = s_region.replace("POLYGON", "").replace("ICRS", "").split()
    v = np.array([float(p) for p in parts]).reshape(-1, 2)
    return v


def contains(poly, ra, dec):
    """Point-in-polygon on the tangent plane centred at (ra, dec)."""
    ra0, dec0 = np.radians(ra), np.radians(dec)
    a, d = np.radians(poly[:, 0]), np.radians(poly[:, 1])
    cosc = np.sin(dec0) * np.sin(d) + np.cos(dec0) * np.cos(d) * np.cos(a - ra0)
    x = np.cos(d) * np.sin(a - ra0) / cosc
    y = (np.cos(dec0) * np.sin(d) - np.sin(dec0) * np.cos(d) * np.cos(a - ra0)) / cosc
    inside = False
    n = len(x)
    for i in range(n):
        j = (i - 1) % n
        if ((y[i] > 0) != (y[j] > 0)) and (0 < (x[j] - x[i]) * (0 - y[i]) / (y[j] - y[i]) + x[i]):
            inside = not inside
    # distance from the point to the nearest polygon edge, arcsec (signed by inside)
    dmin = np.inf
    for i in range(n):
        j = (i + 1) % n
        p, q = np.array([x[i], y[i]]), np.array([x[j], y[j]])
        t = np.clip(np.dot(-p, q - p) / np.dot(q - p, q - p), 0, 1)
        dmin = min(dmin, np.hypot(*(p + t * (q - p))))
    return inside, float(np.degrees(dmin) * 3600)


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def download(key, dest):
    url = S3 + key
    path = os.path.join(dest, os.path.basename(key))
    if not os.path.exists(path):
        tmp = path + ".part"
        with urllib.request.urlopen(url) as r, open(tmp, "wb") as f:
            while True:
                b = r.read(1 << 22)
                if not b:
                    break
                f.write(b)
        os.replace(tmp, path)
    return {"url": url, "file": os.path.basename(key), "bytes": os.path.getsize(path),
            "sha256": sha256(path)}


MAST_RETRIEVE = "https://mast.stsci.edu/search/roman/api/v0.1/retrieve_product?product_name="
GAIA_TAP = "https://gea.esac.esa.int/tap-server/tap/sync"
GAIA_ADQL = ("select source_id,ra,dec,ra_error,dec_error,pmra,pmdec,pmra_error,pmdec_error,parallax,"
             "phot_g_mean_mag,phot_bp_mean_mag,phot_rp_mean_mag,ruwe,astrometric_params_solved,"
             "ipd_frac_multi_peak,ipd_gof_harmonic_amplitude,phot_bp_rp_excess_factor\n"
             "from gaiadr3.gaia_source where 1=CONTAINS(POINT('ICRS',ra,dec),"
             "CIRCLE('ICRS',296.772,42.907,0.2))")


def download_mast(product, dest):
    import urllib.parse
    url = MAST_RETRIEVE + urllib.parse.quote(product, safe="")
    path = os.path.join(dest, os.path.basename(product))
    if not os.path.exists(path):
        # MAST answers with a 307 to a presigned S3 URL written as "host:443". urllib would
        # send that port in the Host header and break the signature, so follow it by hand.
        class _NoRedirect(urllib.request.HTTPRedirectHandler):
            def redirect_request(self, *a, **k):
                return None
        try:
            urllib.request.build_opener(_NoRedirect).open(
                urllib.request.Request(url, headers={"User-Agent": "sciencesleuth-fetch/1.0"}))
            raise RuntimeError("expected a redirect from MAST")
        except urllib.error.HTTPError as e:
            if e.code not in (301, 302, 303, 307, 308):
                raise
            loc = e.headers["Location"].replace(".amazonaws.com:443/", ".amazonaws.com/")
        with urllib.request.urlopen(loc) as r, open(path + ".part", "wb") as f:
            while True:
                b = r.read(1 << 22)
                if not b:
                    break
                f.write(b)
        os.replace(path + ".part", path)
    return {"url": url, "file": os.path.basename(product), "bytes": os.path.getsize(path),
            "sha256": sha256(path)}


def gaia_query(dest):
    """Gaia DR3 sources in a 0.2 degree circle covering both WFI05 exposures."""
    import urllib.parse
    path = os.path.join(dest, "gaia_dr3_wfi05.csv")
    if not os.path.exists(path):
        data = urllib.parse.urlencode({"REQUEST": "doQuery", "LANG": "ADQL", "FORMAT": "csv",
                                       "QUERY": GAIA_ADQL}).encode()
        with urllib.request.urlopen(GAIA_TAP, data, timeout=600) as r:
            open(path, "wb").write(r.read())
    return {"url": GAIA_TAP, "adql": GAIA_ADQL, "file": os.path.basename(path),
            "bytes": os.path.getsize(path), "sha256": sha256(path),
            "note": "Gaia archive responses can change if the archive is reprocessed; the hash identifies the copy used."}


KOI_TAP = ("https://exoplanetarchive.ipac.caltech.edu/TAP/sync?format=csv&query="
           "select+kepoi_name,kepid,koi_disposition,koi_pdisposition,koi_score,koi_kepmag,"
           "koi_period,koi_depth,koi_prad,koi_steff,ra,dec+from+cumulative")


def program_footprints(m, dest, program=1087):
    """All L2 (single exposure, single detector) footprints of one program, one MAST query per detector."""
    from astropy.table import vstack
    path = os.path.join(dest, f"mast_program{program}_l2.ecsv")
    if not os.path.exists(path):
        parts = []
        for k in range(1, 19):
            t = m.query_criteria(program=program, detector=f"WFI{k:02d}", limit=50000)
            keep = [c for c in ("fileSetName", "productLevel", "detector", "optical_element",
                                "exposure_time", "visit_start_time", "ra", "dec", "s_region") if c in t.colnames]
            parts.append(t[keep])
        vstack(parts).write(path, overwrite=True)
    return {"url": "astroquery MastMissions(mission='roman').query_criteria(program=%d, detector=WFI01..WFI18)" % program,
            "file": os.path.basename(path), "bytes": os.path.getsize(path), "sha256": sha256(path)}


def koi_table(dest):
    path = os.path.join(dest, "koi_cumulative.csv")
    if not os.path.exists(path):
        req = urllib.request.Request(KOI_TAP, headers={"User-Agent": "sciencesleuth-fetch/1.0"})
        open(path, "wb").write(urllib.request.urlopen(req, timeout=600).read())
    return {"url": KOI_TAP, "file": os.path.basename(path), "bytes": os.path.getsize(path),
            "sha256": sha256(path)}


def l2_keys(fs):
    prog = fs[1:6].lstrip("0")
    base = f"roman/public/{prog}/"
    return [base + f"L2/{fs}_cal.asdf", base + f"L2/{fs}_wcs.asdf", base + f"L4/{fs}_cat.parquet"]


def l3_keys(fs):
    prog = fs.split("_")[0][1:].lstrip("0")
    base = f"roman/public/{prog}/"
    return [base + f"L3/{fs}_coadd.asdf", base + f"L3/{fs}_asn.json", base + f"L4/{fs}_cat.parquet"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dest", default=DEFAULT_DEST)
    ap.add_argument("--no-download", action="store_true")
    args = ap.parse_args()
    os.makedirs(args.dest, exist_ok=True)
    warnings.simplefilter("ignore")
    from astroquery.mast import MastMissions

    m = MastMissions(mission="roman")
    t = m.query_region(f"{TARGET['ra_deg']} {TARGET['dec_deg']}", radius=0.05, limit=5000)
    t.write(os.path.join(args.dest, "mast_footprints.ecsv"), overwrite=True)
    rows = []
    for r in t:
        poly = parse_polygon(str(r["s_region"]))
        inside, edge = contains(poly, TARGET["ra_deg"], TARGET["dec_deg"])
        rows.append({"fileSetName": str(r["fileSetName"]), "program": str(r["program"]),
                     "productLevel": str(r["productLevel"]), "detector": str(r["detector"]),
                     "filter": str(r["optical_element"]), "exposure_time_s": str(r["exposure_time"]),
                     "visit_start_time": str(r["visit_start_time"]),
                     "contains_target": bool(inside), "edge_distance_arcsec": round(edge, 2)})
    covering = [r for r in rows if r["contains_target"]]
    print(f"{len(rows)} MAST footprints within 0.05 deg; {len(covering)} contain the target")
    for r in rows:
        print(" ", r)
    files = []
    if not args.no_download:
        for r in covering:
            fs = r["fileSetName"]
            keys = l3_keys(fs) if "_p_" in fs else l2_keys(fs)
            for k in keys:
                print("download", k)
                files.append(download(k, args.dest))
        # L1 up-the-ramp files and the saturation reference are on MAST, not on S3.
        for r in covering:
            fs = r["fileSetName"]
            if "_p_" in fs:
                continue
            files.append(download_mast(f"{fs}/{fs}_uncal.asdf", args.dest))
        l2 = [r["fileSetName"] for r in covering if "_p_" not in r["fileSetName"]]
        files.append(download_mast(f"{l2[0]}/roman_wfi_saturation_0068.asdf", args.dest))
        files.append(gaia_query(args.dest))
    if not args.no_download:
        files.append(program_footprints(m, args.dest))
        files.append(koi_table(args.dest))
    manifest = {"target": TARGET, "mast_query": {
        "service": "astroquery.mast.MastMissions(mission='roman').query_region",
        "radius_deg": 0.05, "programs": "all"},
        "footprints": rows, "files": files}
    with open(os.path.join(args.dest, "manifest.json"), "w") as f:
        json.dump(manifest, f, indent=1)
    print("wrote", os.path.join(args.dest, "manifest.json"))


if __name__ == "__main__":
    sys.exit(main())
