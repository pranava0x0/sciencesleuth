#!/usr/bin/env python3
"""Do "vanished star" candidates from 1950s sky-survey plates show up on independent Harvard plates?

Builds docs/data/vanished-stars.json, two chart SVGs and docs/vanished-stars.html from the
compact inputs kept in data/evidence/vanished-stars/.

    python3 scripts/vanished_stars.py            # rebuild outputs from the frozen inputs (standard library only)
    python3 scripts/vanished_stars.py --freeze   # rebuild the frozen inputs from the raw downloads first

--freeze needs the raw downloads made by scripts/vanished_stars_fetch.py (folder
$SLEUTH_RAW/vanished-stars, default data/raw/new/vanished-stars in the repository)
and numpy + astropy (used only to read FITS images and their coordinate systems; the project's
.venv-kepler has them). The default rebuild uses the standard library only.

Candidate lists are published by others (Villarroel et al. 2020, 2021; Solano et al. 2024). Nothing here says
what the objects are. A photographic-plate image is not a calibrated brightness measurement.
"""
import base64
import csv
import html
import json
import math
import os
import re
import struct
import sys
import zlib
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW = Path(os.environ.get('SLEUTH_RAW', ROOT / 'data/raw/new')) / 'vanished-stars'
EVID = ROOT / 'data/evidence/vanished-stars'
DOCS = ROOT / 'docs'

# ---- analysis settings (every one is stated on the page)
GAIA_RADIUS = 60.0       # arcsec, fetched; matching radii below are applied by the script
MATCH_RADIUS = 5.0       # arcsec, "present in the modern catalog" at the plate position
PM_MATCH = 3.0           # arcsec, tolerance for a proper-motion-corrected match
PS1_RADIUS = 10.0
DASCH_CAT_RADIUS = 30.0
WINDOW_YEARS = 3.0       # DASCH plates within this many years of the sky-survey plate
MIN_EDGE_CM = 1.0        # DASCH: target at least this far from the plate edge
DEEP_MARGIN = 0.5        # DASCH plate counts as deep enough if its limit is this many mag fainter than the candidate
MAX_PLATES = 3           # cutouts kept per candidate (deepest first)
STAMP_HALF = 35.0        # arcsec, half-width of frozen image stamps
FIND_RADIUS = 6.0        # arcsec, search for a source around the published position
Z_FOUND = 5.0            # smoothed peak this many sigma above the stamp background
CONTROL_EXCLUDE = 15.0   # arcsec, control positions stay this far from the candidate
CAL_HALF_RANGE = 1.5     # mag, Gaia stars this close in G to the candidate calibrate the test
N_2020 = 10
MJD_YEAR = 365.25

NINE_DATE = '1950-04-12'
TRIPLE_DATE = '1952-07-19'
# Plate logs give the local evening date, a day behind Universal Time, except between these dates (58 plates
# tested; data/evidence/vanished-stars/plate-dates.json). Harvard dates are already Universal Time.
UT_LOG = ('1953-02-14', '1954-01-05')


def ut_date(logged):
    """Universal Time date of a Palomar plate from its logged date."""
    if UT_LOG[0] <= logged <= UT_LOG[1]:
        return logged
    return (date.fromisoformat(logged) + timedelta(days=1)).isoformat()

LITERATURE = [
    dict(key='V2020', cite='Villarroel et al. 2020, Astronomical Journal 159, 8', url='https://arxiv.org/abs/1911.05068',
         use='about 100 single-plate candidates (Table of coordinates)'),
    dict(key='V2021', cite='Villarroel et al. 2021, Scientific Reports 11, 12794', url='https://arxiv.org/abs/2106.11780',
         use='nine simultaneous transients on a 12 April 1950 red plate (coordinates of six in Table 1)'),
    dict(key='S2024', cite='Solano, Marcy, Villarroel et al., "A bright triple transient that vanished within 50 minutes" (arXiv 2023)',
         url='https://arxiv.org/abs/2310.09035', use='three sources on a 19 July 1952 red plate (Table of positions)'),
    dict(key='H2024', cite='Hambly and Blair 2024, RAS Techniques and Instruments 3, 73', url='https://arxiv.org/abs/2402.00497',
         use='counter-argument: the apparent transients are likely artefacts of the emulsion or its copying'),
    dict(key='S2022', cite='Solano, Villarroel and Rodrigo 2022, MNRAS 515, 1380', url='https://arxiv.org/abs/2206.00907',
         use='5,399-source list of vanishing objects in POSS-I red images (checked: none of the nine are in it)'),
]


# ------------------------------------------------------------------ shared helpers (also used by the fetch script)


def _stable(o, nd):
    """Round floats so the results file matches across platforms."""
    if isinstance(o, float):
        return round(o, nd)
    if isinstance(o, dict):
        return {k: _stable(v, nd) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_stable(v, nd) for v in o]
    return o

def fits_header(path):
    """Header cards of a FITS file as a dict (standard library only)."""
    out = {}
    with open(path, 'rb') as f:
        while True:
            block = f.read(2880)
            if not block:
                break
            done = False
            for i in range(0, 2880, 80):
                card = block[i:i + 80].decode('ascii', 'replace')
                key = card[:8].strip()
                if key == 'END':
                    done = True
                    break
                if card[8:10] != '= ':
                    continue
                v = card[10:].strip()
                if v.startswith("'"):
                    end = v.find("'", 1)
                    out[key] = v[1:end].strip()
                else:
                    out[key] = v.split('/')[0].strip()
            if done:
                break
    return out


def sexa(h, m, s, sign=1):
    return sign * (abs(float(h)) + float(m) / 60 + float(s) / 3600)


def build_candidates(raw, with_dates=True):
    """The tested set: six of the nine 1950 transients, the three 1952 sources, ten brightest of the 2020 list."""
    out = []
    tex = (raw / 'arxiv/2106.11780/x/ScientificReports_clean.tex').read_text(errors='replace')
    for m in re.finditer(r'^(\d)(\*?) & ([\d.]+)\*? & ([\d.]+) & ([\d.]+|-) & ', tex, re.M):
        n, star, ra, dec, mag = m.groups()
        out.append(dict(id='1950-T%s' % n, group='1950', label='1950 transient %s' % n, ra=float(ra), dec=float(dec),
                        mag=None if mag == '-' else float(mag),
                        mag_note='no published magnitude' if mag == '-' else 'POSS-I red magnitude, Villarroel et al. 2021 Table 1',
                        poss_date=NINE_DATE, plate='XE325 (red), XO325 (blue)'))
    t3 = (raw / 'arxiv/2310.09035/x/tripletransient.tex').read_text(errors='replace')
    seg = t3[t3.index('Position and photometry'):]
    for m in re.finditer(r'Cand\. (\d) &\s*([\d:.]+) &\s*([+\-\d:.]+) &\s*([\d.]+) &', seg):
        n, ra, dec, mag = m.groups()
        a = [float(x) for x in ra.split(':')]
        d = dec.split(':')
        sg = -1 if d[0].startswith('-') else 1
        out.append(dict(id='1952-C%s' % n, group='1952', label='1952 source %s' % n, ra=round(sexa(*a) * 15, 7),
                        dec=round(sexa(d[0].lstrip('+-'), d[1], d[2], sg), 7), mag=float(mag),
                        mag_note='SuperCOSMOS-calibrated red magnitude, Solano et al. Table (SExtractor column)',
                        poss_date=TRIPLE_DATE, plate='E533 (red), O533 (blue)'))
    rows = parse_2020(raw)
    rows.sort(key=lambda r: (r['mag'], r['ra']))
    for i, r in enumerate(rows[:N_2020], 1):
        c = dict(id='2020-%02d' % i, group='2020', label='2020 list, no. %d' % i, ra=r['ra'], dec=r['dec'], mag=r['mag'],
                 mag_note='USNO-B red magnitude listed by Villarroel et al. 2020', poss_date=None, plate='')
        if with_dates:
            hd = fits_header(raw / 'dss' / ('%s-red.fits' % c['id']))
            c['poss_date'] = hd['DATE-OBS'][:10]
            c['plate'] = '%s %s (red)' % (hd.get('REGION', ''), hd.get('PLTLABEL', ''))
        out.append(c)
    for c in out:
        c['mag_used'] = c['mag']
    # one of the nine has no published magnitude: test it as the brightest of the group (most favorable case)
    known = [c['mag'] for c in out if c['group'] == '1950' and c['mag'] is not None]
    for c in out:
        if c['mag_used'] is None:
            c['mag_used'] = min(known)
    return out


def parse_2020(raw):
    tex = (raw / 'arxiv/1911.05068/x/agnsn.tex').read_text(errors='replace')
    tab = tex[tex.index('label{GiantTable}'):tex.index('label{ExtraBeautiful}')]
    pat = re.compile(r'\$(\d+)\^\{\\rm h\}(\d+)\^\{\\rm m\}(\d+)\.\\!\^\{\\rm s\}(\d+)\$&'
                     r'\$([+-])(\d+)\^\{\\rm o\}(\d+)\^\{\\prime\}(\d+)\.\\!\^\{\\prime\\prime\}(\d+)\$&([\d.]+)')
    rows = []
    for m in pat.finditer(tab):
        h, mi, s, sf, sg, d, dm, ds, dsf, mag = m.groups()
        rows.append(dict(ra=round(sexa(h, mi, '%s.%s' % (s, sf)) * 15, 6),
                         dec=round(sexa(d, dm, '%s.%s' % (ds, dsf), -1 if sg == '-' else 1), 6), mag=float(mag)))
    return rows


def days(iso):
    y, m, d = (int(x) for x in iso[:10].split('-'))
    return date(y, m, d).toordinal()


def plate_id(e):
    return '%s%05d' % (e['series'], e['platenum'])


def read_exposures(path):
    rows = list(csv.DictReader(json.loads(Path(path).read_text())))

    def f(x):
        return float(x) if x not in ('', None) else None
    out = []
    for r in rows:
        la, lt = f(r['limMagApass']), f(r['limMagAtlas'])
        have = [v for v in (la, lt) if v is not None]
        out.append(dict(series=r['series'], platenum=int(r['platenum']), solnum=int(r['solnum']), date=r['expdate'][:10],
                        exptime=f(r['exptime']), edge=f(r['edgedist']), lim_apass=la, lim_atlas=lt,
                        lim=min(have) if have else None))
    return out


def in_window(e, c):
    return bool(e['date']) and abs(days(e['date']) - days(c['poss_date'])) <= WINDOW_YEARS * MJD_YEAR


def usable(e, c):
    return in_window(e, c) and e['lim'] is not None and e['edge'] is not None and e['edge'] >= MIN_EDGE_CM


def deep_enough(e, c):
    return e['lim'] >= c['mag_used'] + DEEP_MARGIN


def pick_plates(exps, c):
    """Up to MAX_PLATES calibrated plates in the window that are deep enough, deepest first."""
    ok = [e for e in exps if usable(e, c) and deep_enough(e, c)]
    ok.sort(key=lambda e: (-e['lim'], abs(days(e['date']) - days(c['poss_date'])), plate_id(e), e['solnum']))
    seen, out = set(), []
    for e in ok:
        k = (plate_id(e), e['solnum'])
        if k not in seen:
            seen.add(k)
            out.append(e)
    return out[:MAX_PLATES]


# ------------------------------------------------------------------ freeze (needs numpy + astropy)

def wj(path, obj):
    Path(path).write_text(json.dumps(obj, separators=(',', ':'), sort_keys=True) + '\n')


def rj(path):
    return json.loads(Path(path).read_text())


def encode_stamp(arr):
    import numpy as np
    flat = np.clip(np.rint(arr), 0, 65535).astype('<u2').tobytes()
    return base64.b64encode(zlib.compress(flat, 9)).decode()


def make_stamp(data, wcs, ra, dec):
    """Crop STAMP_HALF arcsec around the position; keep the local pixel geometry for the standard-library rebuild."""
    import numpy as np
    d = 10.0 / 3600
    cd = math.cos(math.radians(dec))
    pts = np.array([[ra, dec], [ra + d / cd, dec], [ra, dec + d]])
    px = wcs.all_world2pix(pts, 0)
    x0, y0 = float(px[0, 0]), float(px[0, 1])
    m = [[(px[1, 0] - x0) / 10, (px[2, 0] - x0) / 10], [(px[1, 1] - y0) / 10, (px[2, 1] - y0) / 10]]
    det = abs(m[0][0] * m[1][1] - m[0][1] * m[1][0])
    scale = 1 / math.sqrt(det)
    hp = int(round(STAMP_HALF / scale))
    xc, yc = int(round(x0)), int(round(y0))
    arr = np.asarray(data, dtype=float)
    fill = float(np.nanmedian(arr))
    pad = np.full((2 * hp + 1, 2 * hp + 1), fill)
    ys, xs = slice(yc - hp, yc + hp + 1), slice(xc - hp, xc + hp + 1)
    sub = arr[max(ys.start, 0):max(ys.stop, 0), max(xs.start, 0):max(xs.stop, 0)]
    oy, ox = max(0, -(yc - hp)), max(0, -(xc - hp))
    pad[oy:oy + sub.shape[0], ox:ox + sub.shape[1]] = sub
    pad = np.where(np.isfinite(pad), pad, fill)
    return dict(n=2 * hp + 1, scale=round(scale, 4), m=[[round(v, 6) for v in r] for r in m],
                sx=round(x0 - xc, 3), sy=round(y0 - yc, 3), data=encode_stamp(pad), inside=bool(sub.size == pad.size))


def freeze():
    import warnings
    warnings.filterwarnings('ignore')
    from astropy.io import fits
    from astropy.wcs import WCS
    EVID.mkdir(parents=True, exist_ok=True)
    cands = build_candidates(RAW, True)
    wj(EVID / 'candidates.json', cands)
    wj(EVID / 'list-2020.json', parse_2020(RAW))
    gaia, ps1, expo, dcat, dss, dstamps = {}, {}, {}, {}, {}, {}
    for c in cands:
        cid = c['id']
        gaia[cid] = [[r['source_id'], round(float(r['ra']), 7), round(float(r['dec']), 7),
                      round(float(r['phot_g_mean_mag']), 3) if r['phot_g_mean_mag'] else None,
                      round(float(r['pmra']), 3) if r['pmra'] else None, round(float(r['pmdec']), 3) if r['pmdec'] else None]
                     for r in csv.DictReader((RAW / 'gaia' / (cid + '.csv')).read_text().splitlines())]
        rows = []
        for r in csv.DictReader((RAW / 'ps1' / (cid + '.csv')).read_text().splitlines()):
            def g(k):
                v = float(r[k])
                return None if v <= -900 else round(v, 3)
            rows.append([r['objID'], round(float(r['raMean']), 7), round(float(r['decMean']), 7), int(float(r['nDetections'])),
                         int(float(r['nr'])), g('gMeanPSFMag'), g('rMeanPSFMag'), g('iMeanPSFMag')])
        ps1[cid] = rows
        exps = read_exposures(RAW / 'dasch' / (cid + '-exps.json'))
        win = [e for e in exps if in_window(e, c)]
        expo[cid] = dict(total=len(exps), window_all=len(win),
                         rows=[[e['series'], e['platenum'], e['solnum'], e['date'], e['exptime'], e['edge'], e['lim_apass'], e['lim_atlas']]
                               for e in win if e['lim'] is not None])
        dcat[cid] = {}
        for ref in ('apass', 'atlas'):
            rr = list(csv.DictReader(rj(RAW / 'dasch' / ('%s-cat-%s.json' % (cid, ref)))))
            dcat[cid][ref] = [[r['ref_text'], float(r['ra_deg']), float(r['dec_deg']), float(r['stdmag']) if r['stdmag'] else None,
                               float(r['pm_ra_masyr']) if r['pm_ra_masyr'] else None, float(r['pm_dec_masyr']) if r['pm_dec_masyr'] else None]
                              for r in rr]
        dss[cid] = {}
        for band in ('red', 'blue'):
            path = RAW / 'dss' / ('%s-%s.fits' % (cid, band))
            if not path.exists():
                dss[cid][band] = None  # no POSS-I plate of this colour covers the position in the DSS
                continue
            hd = fits_header(path)
            with fits.open(path) as h:
                st = make_stamp(h[0].data, WCS(h[0].header), c['ra'], c['dec'])
            st.update(date=hd.get('DATE-OBS', ''), exposure=float(hd.get('EXPOSURE', 'nan')), plateid=hd.get('PLATEID', ''),
                      region=hd.get('REGION', ''), label=hd.get('PLTLABEL', ''), survey=hd.get('SURVEY', ''),
                      emulsion=hd.get('EMULSION', ''), filt=hd.get('FILTER', ''))
            dss[cid][band] = st
        dstamps[cid] = []
        for e in pick_plates(read_exposures(RAW / 'dasch' / (cid + '-exps.json')), c):
            path = RAW / 'dasch' / ('%s-%s-s%d.fits.gz' % (cid, plate_id(e), e['solnum']))
            with fits.open(path) as h:
                st = make_stamp(h[0].data, WCS(h[0].header), c['ra'], c['dec'])
            st.update(plate=plate_id(e), solnum=e['solnum'], date=e['date'], exptime=e['exptime'], edge=e['edge'],
                      lim_apass=e['lim_apass'], lim_atlas=e['lim_atlas'])
            dstamps[cid].append(st)
    wj(EVID / 'gaia.json', gaia)
    wj(EVID / 'ps1.json', ps1)
    wj(EVID / 'dasch-exposures.json', expo)
    wj(EVID / 'dasch-catalog.json', dcat)
    wj(EVID / 'stamps-dss.json', dss)
    wj(EVID / 'stamps-dasch.json', dstamps)
    wj(EVID / 'sources.json', dict(
        retrieved='2026-12-20', literature=LITERATURE,
        services=dict(gaia='https://gea.esac.esa.int/tap-server/tap (gaiadr3.gaia_source, cone %g arcsec)' % GAIA_RADIUS,
                      ps1='https://catalogs.mast.stsci.edu/api/v0.1/panstarrs/dr2/mean (cone %g arcsec)' % PS1_RADIUS,
                      dss='https://archive.stsci.edu/cgi-bin/dss_search (poss1_red, poss1_blue, 3 x 3 arcmin FITS)',
                      dasch='https://api.starglass.cfa.harvard.edu/public/dasch/dr7/ (queryexps, querycat, cutout)',
                      plate_dates_1950='Villarroel et al. 2021 Supplementary Table 1 (XE325 and XO325, 1950-04-12)',
                      plate_dates_1952='Solano et al. arXiv 2310.09035 (POSS-I red 1952-07-19 08:52 UT, blue immediately after)')))
    total = sum(p.stat().st_size for p in EVID.iterdir())
    print('frozen', len(cands), 'candidates;', total, 'bytes')


# ------------------------------------------------------------------ analysis (standard library only)

def year_frac(iso):
    y = int(iso[:4])
    return y + (days(iso) - date(y, 1, 1).toordinal()) / MJD_YEAR


def median(xs):
    s = sorted(xs)
    k = len(s)
    return s[k // 2] if k % 2 else (s[k // 2 - 1] + s[k // 2]) / 2


def decode_stamp(st):
    n = st['n']
    vals = struct.unpack('<%dH' % (n * n), zlib.decompress(base64.b64decode(st['data'])))
    return [list(vals[i * n:(i + 1) * n]) for i in range(n)]


def smooth3(rows):
    n = len(rows)
    out = []
    for y in range(1, n - 1):
        out.append([(rows[y - 1][x - 1] + rows[y - 1][x] + rows[y - 1][x + 1] + rows[y][x - 1] + rows[y][x] + rows[y][x + 1]
                     + rows[y + 1][x - 1] + rows[y + 1][x] + rows[y + 1][x + 1]) / 9.0 for x in range(1, n - 1)])
    return out


def peak_in_disc(sm, cx, cy, r):
    m = len(sm)
    best, bx, by = None, cx, cy
    for y in range(max(0, int(math.floor(cy - r))), min(m, int(math.ceil(cy + r)) + 1)):
        for x in range(max(0, int(math.floor(cx - r))), min(m, int(math.ceil(cx + r)) + 1)):
            if (x - cx) ** 2 + (y - cy) ** 2 <= r * r and (best is None or sm[y][x] > best):
                best, bx, by = sm[y][x], x, y
    return best, bx, by


def background(sm):
    flat = [v for r in sm for v in r]
    bg = median(flat)
    sig = 1.4826 * median([abs(v - bg) for v in flat])
    return bg, max(sig, 1e-9)


def measure(st):
    """Is there a source within FIND_RADIUS of the published position, and how often does a random spot pass?"""
    rows = decode_stamp(st)
    sm = smooth3(rows)
    bg, sig = background(sm)
    hp = st['n'] // 2
    cx, cy = hp + st['sx'] - 1, hp + st['sy'] - 1
    r = FIND_RADIUS / st['scale']
    peak, px, py = peak_in_disc(sm, cx, cy, r)
    m = len(sm)
    lo, hi = int(math.ceil(r)), m - int(math.ceil(r))
    ex = CONTROL_EXCLUDE / st['scale']
    ctl = []
    for y in range(lo, hi, 2):
        for x in range(lo, hi, 2):
            if math.hypot(x - cx, y - cy) >= ex:
                p, _, _ = peak_in_disc(sm, x, y, r)
                ctl.append((p - bg) / sig)
    z = (peak - bg) / sig
    return dict(z=round(z, 2), found=bool(z >= Z_FOUND), offset=round(math.hypot(px - cx, py - cy) * st['scale'], 1),
                chance=round(sum(1 for v in ctl if v >= Z_FOUND) / len(ctl), 3) if ctl else None, n_control=len(ctl),
                cx=cx, cy=cy, sm=sm, bg=bg, sig=sig)


def sky_offsets(ra, dec, ra0, dec0):
    return (ra - ra0) * math.cos(math.radians(dec0)) * 3600, (dec - dec0) * 3600


def calibrate(st, c, gaia_rows, meas):
    """Gaia stars of similar G in the same stamp, moved to the plate date, measured the same way."""
    t = year_frac(c['poss_date']) - 2016.0
    hp = st['n'] // 2
    m = len(meas['sm'])
    rcal = 3.0 / st['scale']
    k = n = 0
    mm = st['m']
    for sid, ra, dec, g, pmra, pmdec in gaia_rows:
        if g is None or abs(g - c['mag_used']) > CAL_HALF_RANGE or pmra is None:
            continue
        xi, eta = sky_offsets(ra, dec, c['ra'], c['dec'])
        xi += pmra * t / 1000
        eta += pmdec * t / 1000
        if math.hypot(xi, eta) < 8.0:
            continue
        x = meas['cx'] + mm[0][0] * xi + mm[0][1] * eta
        y = meas['cy'] + mm[1][0] * xi + mm[1][1] * eta
        if x < rcal + 1 or y < rcal + 1 or x > m - 2 - rcal or y > m - 2 - rcal:
            continue
        p, _, _ = peak_in_disc(meas['sm'], x, y, rcal)
        n += 1
        k += 1 if (p - meas['bg']) / meas['sig'] >= Z_FOUND else 0
    return dict(n=n, k=k)


def gaia_check(c, rows):
    t = year_frac(c['poss_date']) - 2016.0
    static, moved = [], []
    for sid, ra, dec, g, pmra, pmdec in rows:
        xi, eta = sky_offsets(ra, dec, c['ra'], c['dec'])
        sep = math.hypot(xi, eta)
        pm = math.hypot(pmra, pmdec) if pmra is not None else None
        if sep <= MATCH_RADIUS:
            static.append(dict(id=sid, sep=round(sep, 2), g=g, pm=None if pm is None else round(pm, 1)))
        if pmra is not None:
            sep2 = math.hypot(xi + pmra * t / 1000, eta + pmdec * t / 1000)
            if sep2 <= PM_MATCH:
                moved.append(dict(id=sid, sep_then=round(sep2, 2), sep_now=round(sep, 2), g=g, pm=round(pm, 1)))
    moved.sort(key=lambda r: r['sep_then'])
    return dict(n_60=len(rows), static=static, moved=moved, chance_moved=round(len(rows) * (PM_MATCH / GAIA_RADIUS) ** 2, 3))


def ps1_check(c, rows):
    near = []
    for oid, ra, dec, nd, nr, g, r, i in rows:
        sep = math.hypot(*sky_offsets(ra, dec, c['ra'], c['dec']))
        if sep <= MATCH_RADIUS:
            near.append(dict(id=oid, sep=round(sep, 2), n_det=nd, r=r, g=g, i=i))
    near.sort(key=lambda r: r['sep'])
    return dict(n_5=len(near), near=near, credible=[r for r in near if r['n_det'] >= 3])


def dasch_catalog_check(c, cat):
    t = year_frac(c['poss_date']) - 2000.0
    out = {}
    for ref, rows in cat.items():
        static, moved = [], []
        for name, ra, dec, mag, pmra, pmdec in rows:
            xi, eta = sky_offsets(ra, dec, c['ra'], c['dec'])
            sep = math.hypot(xi, eta)
            if sep <= MATCH_RADIUS:
                static.append(dict(name=name, sep=round(sep, 2), mag=mag))
            if pmra is not None:
                sep2 = math.hypot(xi + pmra * t / 1000, eta + (pmdec or 0) * t / 1000)
                if sep2 <= PM_MATCH:
                    moved.append(dict(name=name, sep_then=round(sep2, 2), mag=mag))
        out[ref] = dict(n_30=len(rows), static=static, moved=moved)
    return out


def analyse_one(c, ev):
    cid = c['id']
    gaia_rows = ev['gaia'][cid]
    res = dict(id=cid, group=c['group'], label=c['label'], ra=c['ra'], dec=c['dec'], mag=c['mag'], mag_used=c['mag_used'],
               mag_note=c['mag_note'], poss_date=c['poss_date'], plate=c['plate'])
    res['gaia'] = gaia_check(c, gaia_rows)
    res['ps1'] = ps1_check(c, ev['ps1'][cid])
    # sky-survey plates
    for band in ('red', 'blue'):
        st = ev['dss'][cid][band]
        if st is None:
            res[band] = dict(available=False, found=None)
            continue
        mm = measure(st)
        cal = calibrate(st, c, gaia_rows, mm)
        dt = (days(st['date']) - days(c['poss_date'])) if st['date'] else None
        res[band] = dict(available=True, date=st['date'], label=st['label'], region=st['region'], survey=st['survey'], emulsion=st['emulsion'],
                         exposure=st['exposure'], scale=st['scale'], z=mm['z'], found=mm['found'], offset=mm['offset'],
                         chance=mm['chance'], cal_n=cal['n'], cal_k=cal['k'], days_from_red=dt)
    rd, bl = ev['dss'][cid]['red'], ev['dss'][cid]['blue']
    def hm(t):
        # the sky-survey headers store some times as decimal hours (for example 08:90); those are not minutes
        hh, mi = int(t[11:13]), int(t[14:16])
        return None if mi > 59 or hh > 23 else hh * 60 + mi
    mins = None
    if bl and rd['date'] and bl['date'] and rd['date'][:10] == bl['date'][:10]:
        a, b = hm(rd['date']), hm(bl['date'])
        mins = b - a if a is not None and b is not None else None
    same = bool(bl and rd['date'] and bl['date'] and rd['date'][:10] == bl['date'][:10])
    res['blue']['minutes_after_red'] = mins
    res['blue']['same_night'] = same
    # Harvard plates
    exps = read_exposures_rows(ev['dasch_exps'][cid])
    win = [e for e in exps if in_window(e, c)]
    use = [e for e in exps if usable(e, c)]
    deep = [e for e in use if deep_enough(e, c)]
    deep0 = [e for e in use if e['lim'] >= c['mag_used']]
    same = [plate_id(e) for e in win if e['date'] == ut_date(c['poss_date'])]
    res['dasch'] = dict(same_night_plates=same, same_night_deep=[plate_id(e) for e in deep if e['date'] == ut_date(c['poss_date'])], total_exposures=ev['dasch_exps_meta'][cid]['total'], window_all=ev['dasch_exps_meta'][cid]['window_all'],
                        window_calibrated=len(win), usable=len(use), deep_enough=len(deep), reach_candidate=len(deep0),
                        max_limit=max([e['lim'] for e in use]) if use else None,
                        max_limit_date=sorted(use, key=lambda e: (-e['lim'], e['date']))[0]['date'] if use else None)
    plates = []
    for st in ev['dasch_stamps'][cid]:
        mm = measure(st)
        cal = calibrate(st, c, gaia_rows, mm)
        lims = [v for v in (st['lim_apass'], st['lim_atlas']) if v is not None]
        plates.append(dict(plate=st['plate'], date=st['date'], exptime=st['exptime'], edge=st['edge'], limit=min(lims),
                           scale=st['scale'], z=mm['z'], found=mm['found'], offset=mm['offset'], chance=mm['chance'],
                           cal_n=cal['n'], cal_k=cal['k']))
    res['dasch']['plates'] = plates
    kfound = sum(1 for p in plates if p['found'])
    res['dasch']['status'] = ('untestable' if not plates else 'not_seen' if kfound == 0 else 'seen_all' if kfound == len(plates) else 'seen_some')
    res['dasch']['n_found'] = kfound
    res['dasch_catalog'] = dasch_catalog_check(c, ev['dasch_cat'][cid])
    # modern-catalog verdict
    g = res['gaia']
    res['catalog_status'] = ('present' if g['static'] else 'moved' if g['moved'] else 'absent')
    return res


def read_exposures_rows(rows):
    out = []
    for series, num, sol, d, ex, edge, la, lt in rows:
        have = [v for v in (la, lt) if v is not None]
        out.append(dict(series=series, platenum=num, solnum=sol, date=d, exptime=ex, edge=edge, lim_apass=la, lim_atlas=lt,
                        lim=min(have) if have else None))
    return out


def load_evidence():
    ev = dict(cands=json.loads((EVID / 'candidates.json').read_text()))
    for k, f in (('gaia', 'gaia'), ('ps1', 'ps1'), ('dss', 'stamps-dss'), ('dasch_stamps', 'stamps-dasch'),
                 ('dasch_cat', 'dasch-catalog'), ('list2020', 'list-2020'), ('sources', 'sources')):
        ev[k] = json.loads((EVID / (f + '.json')).read_text())
    ex = json.loads((EVID / 'dasch-exposures.json').read_text())
    ev['dasch_exps'] = {k: v['rows'] for k, v in ex.items()}
    ev['dasch_exps_meta'] = {k: dict(total=v['total'], window_all=v['window_all']) for k, v in ex.items()}
    return ev


# ------------------------------------------------------------------ results, charts, page

def sha256(path):
    import hashlib
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def fmt(x, nd=1):
    return '%.*f' % (nd, x)


def results(ev):
    res = [analyse_one(c, ev) for c in ev['cands']]
    n = len(res)
    avail_blue = [r for r in res if r['blue']['available']]
    tested = [r for r in res if r['dasch']['status'] != 'untestable']
    s = dict(
        n=n, n_1950=sum(r['group'] == '1950' for r in res), n_1952=sum(r['group'] == '1952' for r in res),
        n_2020=sum(r['group'] == '2020' for r in res),
        red_found=sum(1 for r in res if r['red']['found']),
        red_not_found=[r['id'] for r in res if not r['red']['found']],
        blue_available=len(avail_blue), blue_found=sum(1 for r in avail_blue if r['blue']['found']),
        blue_same_date=sum(1 for r in avail_blue if r['blue']['same_night']),
        blue_max_z=max(r['blue']['z'] for r in avail_blue),
        blue_missing=[r['id'] for r in res if not r['blue']['available']],
        gaia_static=sum(1 for r in res if r['gaia']['static']), gaia_moved=sum(1 for r in res if not r['gaia']['static'] and r['gaia']['moved']),
        gaia_absent=sum(1 for r in res if r['catalog_status'] == 'absent'),
        ps1_any=sum(1 for r in res if r['ps1']['n_5']), ps1_credible=sum(1 for r in res if r['ps1']['credible']),
        dasch_cat_hits=sum(1 for r in res for ref in r['dasch_catalog'].values() if ref['static'] or ref['moved']),
        harvard_tested=[r['id'] for r in tested], harvard_untestable=sum(1 for r in res if r['dasch']['status'] == 'untestable'),
        harvard_seen=[r['id'] for r in res if r['dasch']['n_found']],
        harvard_plates_measured=sum(len(r['dasch']['plates']) for r in res),
        harvard_plates_found=sum(r['dasch']['n_found'] for r in res),
        reach_only=[r['id'] for r in res if r['dasch']['status'] == 'untestable' and r['dasch']['reach_candidate']],
        window_exposures=sum(r['dasch']['window_calibrated'] for r in res),
        deepest_gap=None)
    gaps = [(r['dasch']['max_limit'] - r['mag_used'], r['id']) for r in res]
    s['best_margin'] = max(gaps)
    s['worst_margin'] = min(gaps)
    s['cal_red'] = [sum(r['red']['cal_k'] for r in res), sum(r['red']['cal_n'] for r in res)]
    s['cal_blue'] = [sum(r['blue']['cal_k'] for r in avail_blue), sum(r['blue']['cal_n'] for r in avail_blue)]
    s['cal_harvard'] = [sum(p['cal_k'] for r in res for p in r['dasch']['plates']), sum(p['cal_n'] for r in res for p in r['dasch']['plates'])]
    return res, s


# ---- charts

C_INK, C_GREY, C_GREEN, C_RUST, C_BG, C_LINE = '#202822', '#5b625d', '#275441', '#a3472a', '#fafbf9', '#d4d7d2'
SHAPES = {'1950': 'square', '1952': 'triangle', '2020': 'circle'}
GROUP_NAME = {'1950': '12 April 1950 plate', '1952': '19 July 1952 plate', '2020': '2020 list'}


def marker(shape, x, y, filled, r=5.5, title=''):
    fill = C_GREEN if filled else C_BG
    st = 'fill="%s" stroke="%s" stroke-width="1.6"' % (fill, C_GREEN)
    t = '<title>%s</title>' % html.escape(title) if title else ''
    if shape == 'square':
        return '<rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" %s>%s</rect>' % (x - r, y - r, 2 * r, 2 * r, st, t)
    if shape == 'triangle':
        return '<path d="M%.1f %.1fL%.1f %.1fL%.1f %.1fZ" %s>%s</path>' % (x, y - r - 1, x + r + 1, y + r, x - r - 1, y + r, st, t)
    return '<circle cx="%.1f" cy="%.1f" r="%.1f" %s>%s</circle>' % (x, y, r, st, t)


def chart(res, s, wide):
    w, h = (720, 420) if wide else (420, 470)
    left, right, top, bottom = (58, 20, 70, 120) if wide else (46, 14, 96, 152)
    x0, x1, y0, y1 = 13.0, 19.5, 13.0, 18.0
    px = lambda v: left + (v - x0) / (x1 - x0) * (w - left - right)
    py = lambda v: top + (h - top - bottom) * (1 - (v - y0) / (y1 - y0))
    g = []
    for v in range(13, 19):
        g.append('<path d="M%d %.1fH%d" stroke="%s"/><text x="%d" y="%.1f" text-anchor="end" font-size="12">%d</text>' % (left, py(v), w - right, C_LINE, left - 6, py(v) + 4, v))
    for v in range(14, 20, 1 if wide else 2):
        g.append('<text x="%.1f" y="%d" text-anchor="middle" font-size="12">%d</text>' % (px(v), h - bottom + 18, v))
    # reach line and margin line
    g.append('<path d="M%.1f %.1fL%.1f %.1f" stroke="%s" stroke-dasharray="4 3"/>' % (px(x0), py(x0), px(y1), py(y1), C_RUST))
    g.append('<path d="M%.1f %.1fL%.1f %.1f" stroke="%s"/>' % (px(x0), py(x0 + DEEP_MARGIN), px(y1 - DEEP_MARGIN), py(y1), C_GREEN))
    if wide:
        g.append('<text x="%.1f" y="%.1f" font-size="12" fill="%s">above the green line (limit 0.5 mag deeper): testable</text>' % (px(13.15), py(17.6), C_GREEN))
        g.append('<text x="%.1f" y="%.1f" font-size="12" fill="%s" text-anchor="end">below the dashed line: too shallow</text>' % (px(19.4), py(13.55), C_RUST))
    else:
        g.append('<text x="%.1f" y="%.1f" font-size="11" fill="%s">above green line: testable</text>' % (px(13.1), py(17.7), C_GREEN))
        g.append('<text x="%.1f" y="%.1f" font-size="11" fill="%s" text-anchor="end">below dashed: too shallow</text>' % (px(19.4), py(13.4), C_RUST))
    pts = []
    for r in res:
        d = r['dasch']
        if d['max_limit'] is None:
            continue
        tested = d['status'] != 'untestable'
        t = '%s: red magnitude %.2f, deepest Harvard plate %.1f%s' % (r['label'], r['mag_used'], d['max_limit'],
                                                                      ('; not seen on %d deep plates' % len(d['plates'])) if tested and not d['n_found'] else '')
        pts.append(marker(SHAPES[r['group']], px(r['mag_used']), py(d['max_limit']), tested, 5.5 if wide else 5, t))
    ly = h - bottom + 62
    lg = []
    items = [('square', '12 April 1950 (6 of 9)'), ('triangle', '19 July 1952 (3)'), ('circle', '2020 list (10 brightest)')]
    if wide:
        xs = [left, left + 190, left + 330]
        for (sh, tx), xx in zip(items, xs):
            lg.append(marker(sh, xx + 6, ly - 4, False, 5) + '<text x="%d" y="%d" font-size="12">%s</text>' % (xx + 18, ly, tx))
        lg.append(marker('circle', left + 6, ly + 22, True, 5) + '<text x="%d" y="%d" font-size="12">filled: a deep-enough Harvard plate exists (source seen on none)</text>' % (left + 18, ly + 26))
        lg.append('<text x="%d" y="%d" font-size="12" fill="%s">Open: none deep enough. Dashed line: plate limit equals candidate magnitude.</text>' % (left, ly + 46, C_GREY))
    else:
        for i, (sh, tx) in enumerate(items):
            lg.append(marker(sh, left + 6, ly - 4 + i * 18, False, 5) + '<text x="%d" y="%d" font-size="12">%s</text>' % (left + 18, ly + i * 18, tx))
        lg.append(marker('circle', left + 6, ly + 54 - 4, True, 5) + '<text x="%d" y="%d" font-size="12">filled: deep-enough plate exists</text>' % (left + 18, ly + 54))
        lg.append('<text x="%d" y="%d" font-size="12" fill="%s">open: none within 3 years is deep enough</text>' % (left + 18, ly + 72, C_GREY))
    t1 = 'Can Harvard plates test these candidates?'
    t2 = 'Deepest plate within 3 years of the sky-survey plate, against candidate brightness'
    if not wide:
        t2 = 'Deepest Harvard plate within 3 years'
    desc = ('Scatter of the deepest Harvard plate limiting magnitude within three years against the candidate red magnitude for %d candidates. '
            '%d lie above the line where a plate is deep enough to test; %d lie below it.' % (s['n'], len(s['harvard_tested']), s['n'] - len(s['harvard_tested'])))
    return ('<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="0 0 %d %d" role="img" aria-labelledby="t d">\n'
            '<title id="t">%s</title>\n<desc id="d">%s</desc>\n<rect width="%d" height="%d" fill="%s"/>\n'
            '<g font-family="Arial, sans-serif" fill="%s">\n<text x="%d" y="28" font-size="%d">%s</text>\n'
            '<text x="%d" y="48" font-size="13" fill="%s">%s</text>\n%s\n%s\n'
            '<text x="%.1f" y="%d" text-anchor="middle" font-size="13">Candidate brightness on the red plate (magnitude)</text>\n'
            '<text transform="translate(14 %.1f) rotate(-90)" text-anchor="middle" font-size="13">Deepest Harvard plate limit (magnitude)</text>\n'
            '%s\n</g>\n</svg>\n') % (w, h, w, h, html.escape(t1), html.escape(desc), w, h, C_BG, C_INK, left, 19 if wide else 16,
                                     html.escape(t1), left, C_GREY, html.escape(t2), ''.join(g), ''.join(pts),
                                     (left + w - right) / 2, h - bottom + 36, (top + h - bottom) / 2, ''.join(lg))


# ---- small images (standard-library PNG)

def png_gray(rows):
    h, w = len(rows), len(rows[0])
    raw = b''.join(b'\x00' + bytes(r) for r in rows)

    def chunk(tag, data):
        c = struct.pack('>I', len(data)) + tag + data
        return c + struct.pack('>I', zlib.crc32(tag + data) & 0xffffffff)
    return (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 0, 0, 0, 0))
            + chunk(b'IDAT', zlib.compress(raw, 9)) + chunk(b'IEND', b''))


def stamp_image(st, label, x, y, size, caption, extra=''):
    """SVG fragment: stretched stamp, north up and east left, with a ring around the published position."""
    rows = decode_stamp(st)
    flat = [v for r in rows for v in r]
    bg = median(flat)
    sig = max(1.4826 * median([abs(v - bg) for v in flat]), 1e-9)
    lo, hi = bg - 2 * sig, bg + 10 * sig
    n = st['n']
    img = [[max(0, min(255, int((v - lo) / (hi - lo) * 255))) for v in r] for r in rows]
    flipy, flipx = st['m'][1][1] > 0, st['m'][0][0] > 0
    if flipy:
        img = img[::-1]
    if flipx:
        img = [r[::-1] for r in img]
    cxp, cyp = n // 2 + st['sx'] + 0.5, n // 2 + st['sy'] + 0.5
    if flipy:
        cyp = n - cyp
    if flipx:
        cxp = n - cxp
    k = size / n
    ring = 9.0 / st['scale'] * k
    uri = base64.b64encode(png_gray(img)).decode()
    return ('<image x="%d" y="%d" width="%d" height="%d" href="data:image/png;base64,%s" style="image-rendering:pixelated"/>'
            '<circle cx="%.1f" cy="%.1f" r="%.1f" fill="none" stroke="%s" stroke-width="1.5"/>'
            '<text x="%d" y="%d" font-size="11" fill="%s">%s</text>%s') % (x, y, size, size, uri, x + cxp * k, y + cyp * k, ring, C_RUST,
                                                                             x, y - 6, C_INK, html.escape(caption), extra)


def panel_caption(r, ev):
    cid = r['id']
    red, blue = ev['dss'][cid]['red'], ev['dss'][cid]['blue']
    t = '%s, red magnitude %.1f. Red plate %s' % (r['label'][0].upper() + r['label'][1:], r['mag_used'], red['date'][:10])
    t += '; blue plate same night' if r['blue']['same_night'] else ('; blue plate %s' % blue['date'][:10] if blue else '; no blue plate')
    hs = ev['dasch_stamps'][cid]
    if hs:
        p = max(hs, key=lambda q: min(v for v in (q['lim_apass'], q['lim_atlas']) if v is not None))
        t += '; Harvard plate %s, %s, limit %.1f' % (p['plate'], p['date'], min(v for v in (p['lim_apass'], p['lim_atlas']) if v is not None))
    return t


def pair_panel(r, ev):
    cid = r['id']
    size = 104
    parts = []
    red, blue = ev['dss'][cid]['red'], ev['dss'][cid]['blue']
    parts.append(stamp_image(red, 'red', 0, 22, size, 'Palomar red'))
    if blue:
        parts.append(stamp_image(blue, 'blue', size + 8, 22, size, 'Palomar blue'))
    else:
        parts.append('<rect x="%d" y="22" width="%d" height="%d" fill="none" stroke="%s" stroke-dasharray="3 3"/><text x="%d" y="%d" font-size="11">no blue plate</text>' % (size + 8, size, size, C_GREY, size + 16, 22 + size // 2 + 4))
    hs = ev['dasch_stamps'][cid]
    if hs:
        p = max(hs, key=lambda q: min(v for v in (q['lim_apass'], q['lim_atlas']) if v is not None))
        lim = min(v for v in (p['lim_apass'], p['lim_atlas']) if v is not None)
        parts.append(stamp_image(p, 'harvard', 2 * (size + 8), 22, size, 'Harvard', ''))
        sub = 'Harvard plate limit %.1f' % lim
    else:
        parts.append('<rect x="%d" y="22" width="%d" height="%d" fill="none" stroke="%s" stroke-dasharray="3 3"/>'
                     '<text x="%d" y="%d" font-size="11">no deep-enough</text><text x="%d" y="%d" font-size="11">Harvard plate</text>'
                     % (2 * (size + 8), size, size, C_GREY, 2 * (size + 8) + 8, 22 + size // 2 - 2, 2 * (size + 8) + 8, 22 + size // 2 + 12))
    w = 3 * size + 16
    alt = ('%s: stamps of the same sky position on the Palomar red plate, the Palomar blue plate and a Harvard plate. '
           'Source on red: %s. On blue: %s.' % (r['label'], 'yes' if r['red']['found'] else 'no',
                                               'not available' if not blue else ('yes' if r['blue']['found'] else 'no')))
    return ('<svg viewBox="0 0 %d %d" role="img" aria-label="%s" font-family="Arial, sans-serif" style="width:100%%;max-width:%dpx;height:auto">%s</svg>'
            % (w, size + 28, html.escape(alt), 500, ''.join(parts)))

def zs(v):
    return 'z %.1f' % v


def object_row(r):
    red = ('yes (%s)' % zs(r['red']['z'])) if r['red']['found'] else 'not confirmed (%s)' % zs(r['red']['z'])
    b = r['blue']
    blue = 'no blue plate' if not b['available'] else ('yes (%s)' % zs(b['z']) if b['found'] else 'no (%s)' % zs(b['z']))
    g = r['gaia']
    cat = 'Gaia: none within %g″' % MATCH_RADIUS
    if g['static']:
        cat = 'Gaia: %d within %g″' % (len(g['static']), MATCH_RADIUS)
    elif g['moved']:
        cat = 'Gaia: moving star matches'
    pr = r['ps1']
    if pr['n_5']:
        rs = [p['r'] for p in pr['near'] if p['r'] is not None]
        mx = max(p['n_det'] for p in pr['near'])
        cat += '; Pan-STARRS: %d faint entr%s (%s%s)' % (
            pr['n_5'], 'y' if pr['n_5'] == 1 else 'ies', 'no detections counted' if mx == 0 else 'at most %d detection%s' % (mx, '' if mx == 1 else 's'),
            (', brightest r %.1f' % min(rs)) if rs else '')
    else:
        cat += '; Pan-STARRS: none'
    d = r['dasch']
    if d['status'] == 'untestable':
        hv = 'none deep enough (best limit %.1f, needs %.1f)' % (d['max_limit'], r['mag_used'] + DEEP_MARGIN)
    else:
        hv = '%d deep plate%s, limits %s; %s' % (len(d['plates']), '' if len(d['plates']) == 1 else 's',
                                                  ', '.join('%.1f' % p['limit'] for p in d['plates']),
                                                  'source on none (%s)' % ', '.join(zs(p['z']) for p in d['plates']) if not d['n_found']
                                                  else 'source on %d (%s)' % (d['n_found'], ', '.join(zs(p['z']) for p in d['plates'])))
    mag = '%.2f' % r['mag_used'] + ('*' if r['mag'] is None else '')
    return ('<tr><td>%s<br><span class="sm">%.5f, %+.5f</span></td><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td></tr>'
            % (html.escape(r['label']), r['ra'], r['dec'], mag, red, blue, html.escape(cat), html.escape(hv)))


def page(res, s, ev):
    n = s['n']
    by = {r['id']: r for r in res}
    tested = s['harvard_tested']
    n_t = len(tested)
    red_ok = s['red_found']
    nine_n, tri_n, lst_n = s['n_1950'], s['n_1952'], s['n_2020']
    all_exp = sum(ev['dasch_exps_meta'][r['id']]['total'] for r in res)
    t_ids = ', '.join(by[i]['label'] for i in tested)
    hv_seen = len(s['harvard_seen'])
    best = s['best_margin']
    redmiss = ('No clear source is found on the red plate within that radius for %s; %s has no blue plate in the Digitized Sky Survey.' % (', '.join(by[i]['label'] for i in s['red_not_found']) or 'none', ', '.join(by[i]['label'] for i in s['blue_missing']) or 'no object'))
    sn = [(r['label'], r['dasch']['same_night_plates']) for r in res if r['dasch']['same_night_plates']]
    pd = json.loads((ROOT / 'data/evidence/vanished-stars/plate-dates.json').read_text())
    cs = pd['control_summary']
    date_txt = ('Palomar plate dates on this page are as logged. For most plates that is the local evening date, one day behind Universal Time. We compared the hour angle in each plate header with the sky’s rotation at the logged time: the 12 April 1950, 19 July 1952 and 9 June 1950 plates fit the next day to within a minute, so they were exposed on 13 April, 20 July and 10 June in Universal Time. Of %d other plates tested, %d also fit the next day and %d, all logged between February 1953 and January 1954, fit the logged date. The <a href="https://github.com/damianfye/palomar-transients/blob/main/REPORT.md">October 2026 report</a> had already found the same offset. Harvard dates are in Universal Time, so we shift the Palomar dates before matching nights.' % (cs['plates'], cs['fit_next_date'], cs['fit_header_date']))
    same_txt = ('Harvard has calibrated plates with the same Universal Time date for: %s. None is deep enough to show the source. The date shift was tested directly for no. 7 and no. 8 and inferred from the survey pattern for the others.' % '; '.join('%s (%s)' % (a, ', '.join(b)) for a, b in sn)) if sn else 'No calibrated Harvard plate was exposed on the same night as any Palomar plate.'
    assert not any(r['dasch']['same_night_deep'] for r in res)
    o_red = ''
    title = 'Do the vanished stars on 1950s Palomar plates show up on other plates?'
    desc = ('We checked 19 published “vanished star” candidates from 1950s Palomar sky-survey plates against the blue plate of the same night, '
            'modern catalogs and Harvard’s plate archive.')
    # three example panels
    ex = ['1950-T4', '1952-C3', '2020-01']
    panels = ''
    for cid in ex:
        r = by[cid]
        panels += '<p class="pl">%s</p>%s' % (html.escape(panel_caption(r, ev)), pair_panel(r, ev))
    summary_rows = [
        ('Source visible on the red Palomar plate (re-measured)', red_ok, n),
        ('Source visible on the blue plate of the same night', s['blue_found'], s['blue_available']),
        ('Gaia entry at the position (including moving stars)', s['gaia_static'] + s['gaia_moved'], n),
        ('Pan-STARRS entry with 3 or more detections', s['ps1_credible'], n),
        ('Harvard plate within 3 years deep enough to test', n_t, n),
        ('Source visible on those Harvard plates (inconclusive: comparison stars were not recovered)', hv_seen, n_t),
    ]
    tbl = ''.join('<tr><td>%s</td><td>%d</td><td>of %d</td></tr>' % (html.escape(a), b, c) for a, b, c in summary_rows)
    full = ''.join(object_row(r) for r in res)
    lim_rows = ''.join('<tr><td>%s</td><td>%s</td></tr>' % (html.escape(k), html.escape(v)) for k, v in [
        ('Search radius, modern catalogs', '%g arcsec (Gaia and Pan-STARRS); Gaia stars within %d arcsec are also moved to the plate date with their own motion and matched within %g arcsec' % (MATCH_RADIUS, GAIA_RADIUS, PM_MATCH)),
        ('Source test on a plate', 'smoothed peak at least %g robust standard deviations above the stamp background, within %g arcsec of the published position' % (Z_FOUND, FIND_RADIUS)),
        ('Harvard window', 'plates within %g years of the Palomar plate, target at least %g cm from the plate edge' % (WINDOW_YEARS, MIN_EDGE_CM)),
        ('Deep enough', 'Harvard limiting magnitude at least %g fainter than the candidate’s red magnitude' % DEEP_MARGIN),
        ('Plates imaged', 'up to %d per candidate, deepest first' % MAX_PLATES)])
    cal = ('Stars of similar brightness (Gaia G within %g of the candidate) in the same small image were measured the same way: '
           'Palomar red %d of %d, Palomar blue %d of %d, Harvard %d of %d recovered.'
           % (CAL_HALF_RANGE, s['cal_red'][0], s['cal_red'][1], s['cal_blue'][0], s['cal_blue'][1], s['cal_harvard'][0], s['cal_harvard'][1]))
    worst = s['worst_margin']
    html_out = '''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>%(title)s — Science Sleuth</title><meta name="description" content="%(desc)s"><link rel="stylesheet" href="style.css?v=6"><link rel="stylesheet" href="case.css"><link rel="stylesheet" href="navigation.css?v=1"><style>.vs-sum{max-width:780px}.vs-sum td:nth-child(2),.vs-sum td:nth-child(3){white-space:nowrap}.case .pl{font-size:14px;margin:18px 0 4px;max-width:none}.sm{font-size:11px;color:#5b625d}.wide-table{overflow:auto}.wide-table table{min-width:880px;font-size:12px}</style></head><body>
<header class="site-header"><h1><a href="./">Science Sleuth</a></h1><details class="site-menu"><summary>Menu</summary><nav aria-label="Main menu"><a href="./">All investigations</a><a href="dc-review.html">DC spending</a><a href="./?category=science">Space & environment</a><a href="shredded.html">Document reconstruction</a><a href="ppp.html">Pandemic business loans</a><a href="federal.html">Federal contracts</a><a href="dc-archive.html">Search DC records</a></nav></details></header>
<main class="case"><p class="category">Space · Archive check</p><h2>%(title)s</h2>
<p>In the 1950s the Palomar Observatory photographed the northern sky on glass photographic plates, one red and one blue exposure per field. Some researchers list star-like spots that appear on one red plate and on no later image. We re-measured %(n)d of them. %(red_ok)d of %(n)d show up again on the red plate, and none of the %(bavail)d with a blue plate from the same night shows on it. No Gaia star is at any of the positions, even allowing for proper motion. Only %(nt)d had a Harvard plate deep enough to test, and the source is on none of them. That Harvard result is inconclusive, because the comparison stars of similar brightness were not recovered on those plates either (see Limits). The other %(nu)d have no Harvard plate within three years that is deep enough.</p>
<figure><picture><source media="(max-width: 600px)" srcset="assets/vanished-stars-mobile.svg"><img src="assets/vanished-stars.svg" alt="Scatter plot of the deepest Harvard plate limit against candidate brightness. Only %(nt)d of %(n)d points lie above the line where a plate is deep enough to test."></picture><figcaption>Limiting magnitude is the faintest star a plate can record; larger numbers are fainter. Most candidates are fainter than any nearby Harvard plate reaches. <a href="data/vanished-stars.json">Results for each object</a>.</figcaption></figure>
<table class="vs-sum"><thead><tr><th>Test</th><th>Count</th><th>Out of</th></tr></thead><tbody>%(tbl)s</tbody></table>
<figure>%(panels)s<figcaption>The same 70-arcsecond patch of sky on three plates, north up and east left. The rust ring marks the published position. Images are the Digitized Sky Survey scans of the Palomar plates and Harvard’s own scans; contrast is stretched per image and is not a brightness measurement.</figcaption></figure>
<p><strong>Earlier work.</strong> The Vanishing &amp; Appearing Sources during a Century of Observations (VASCO) project published lists of star-like spots on 1950s Palomar plates that are missing from modern surveys: about 100 single-plate candidates (<a href="https://arxiv.org/abs/1911.05068">Villarroel and others, 2020</a>), nine spots on one plate from 12 April 1950 (<a href="https://arxiv.org/abs/2106.11780">2021</a>) and three on a plate from 19 July 1952 (<a href="https://arxiv.org/abs/2310.09035">Solano and others</a>). <a href="https://arxiv.org/abs/2402.00497">Hambly and Blair (2024)</a> argue that such spots are most likely flaws in the photographic emulsion. We did not repeat either argument. We took %(n)d of the published positions (%(n1950)d of the nine, the three from 1952 and the ten brightest of the 2020 list) and asked a narrower question: does any other plate show a source there? The blue Palomar plate of the same night, modern catalogs and Harvard’s plate archive are the other looks. The published papers already used the blue plates for their own objects, so our blue-plate result re-measures their check; for our ten objects from the 2020 list, the Harvard search is the part we add. For the 1950 and 1952 spots, an <a href="https://github.com/damianfye/palomar-transients/blob/main/REPORT.md">October 2026 report by damianfye</a> had already searched Harvard’s archive for plates exposed at the same time, across thousands of candidates, and also found the test inconclusive because those plates are too shallow.</p>
<p><strong>What this does not show.</strong> It does not say what the spots are, or that any is real or a defect. A source missing on a blue plate fits a plate flaw, but also a very red object. The Harvard plates we could test come from other nights, so they cannot catch an event that lasted under an hour; at best they rule out a steady star. The red and blue Palomar plates share a telescope and a scanning process. Our %(n)d objects are the brightest and best-documented, not a sample of the faint majority.</p>
<p>Harvard’s plates are the weak link. For %(nu)d of %(n)d objects no calibrated Harvard plate within three years has a limit half a magnitude fainter than the object. The deepest plate ranges from %(bestm).1f magnitudes deeper than the object (%(bestid)s) to %(worstm).1f shorter (%(worstid)s). The %(nt)d testable cases are %(tids)s. %(calh)s %(same)s</p>
<details><summary>Results for all %(n)d objects</summary><div class="wide-table"><table><thead><tr><th>Object and position (degrees)</th><th>Red mag.</th><th>On red plate</th><th>On blue plate</th><th>Modern catalogs</th><th>Harvard plates</th></tr></thead><tbody>%(full)s</tbody></table></div><p class="sm">* No magnitude is published for 1950 transient 2; it is tested as if 17.4, the brightest of the nine. “z” is the smoothed peak in robust standard deviations of the image background. Positions of three of the nine 1950 transients are not in the paper’s tables and are not tested.</p></details>
<details><summary>How the check works</summary><p>Photographic plates record stars as dark grains. A plate’s limiting magnitude is the faintest star it records; a transient is a source that appears only briefly. “Red” and “blue” are the two emulsions used for the Palomar Observatory Sky Survey (POSS-I).</p><p><strong>Positions.</strong> From the LaTeX sources of the papers: Table 1 of the 2021 paper (six of the nine; positions 1, 7 and 8 appear only in figures), the position table of the triple-transient paper, and the table of about 100 candidates in the 2020 paper (%(n99)d rows read; the %(n2020)d smallest listed red magnitudes are used). Plate dates: 12 April 1950 and 19 July 1952 from the papers; for the 2020 list from the header of the Digitized Sky Survey plate that covers the position, which may not be the plate the authors used. %(date_txt)s</p><p><strong>Modern catalogs.</strong> Gaia Data Release 3 (ESA TAP service, all sources within %(gr)d arcsec) and Pan-STARRS DR2 mean-object table (MAST API, within %(pr)d arcsec). Gaia reaches about magnitude 21 and Pan-STARRS about 23 (the 2021 paper quotes 23.4); neither depth was re-measured here. A source counts as present if Gaia lists one within %(mr)g arcsec, or if a Gaia star moved back to the plate date with its measured motion lands within %(pm)g arcsec. Pan-STARRS entries with fewer than 3 detections are not counted as a counterpart; they are listed in the table.</p><p><strong>Palomar red and blue plates.</strong> 3-arcminute cutouts from the STScI Digitized Sky Survey service (<code>poss1_red</code>, <code>poss1_blue</code>). From each, a 70-arcsecond patch is smoothed over 3 by 3 pixels, and its median and median absolute deviation set the background and noise. A source is “found” when the highest smoothed value within %(fr)g arcsec of the position is at least %(zf)g noise units above background. Random positions in the same patch give a chance rate, kept in the results file. Times in the headers are partly stored as decimal hours, so only the date is compared; all %(bsame)d blue plates are from the same night.</p><p><strong>Harvard plates.</strong> The Digital Access to a Sky Century at Harvard (DASCH) data release 7 web API lists every exposure covering a position, with a limiting magnitude where its calibration worked. We use the shallower of the two published estimates, within %(wy)g years of the Palomar plate, and call a plate deep enough when its limit is %(dm)g magnitudes fainter than the candidate. Up to %(mp)d such plates per candidate, deepest first, are cut out and measured like the Palomar plates. The API also lists reference-catalog stars within %(dc)d arcsec; none matched any candidate (%(dch)d matches). Across the 19 positions it listed %(allexp)s exposures of all years.</p><p>%(cal)s</p><table><tbody>%(limrows)s</tbody></table><p>This page was drafted with an AI assistant (Claude). Every figure on it is computed by the reproduction script from the frozen inputs, not typed by hand.</p><p><a href="data/vanished-stars.json">Results file</a> · <a href="https://github.com/pranava0x0/sciencesleuth/tree/main/data/evidence/vanished-stars">Frozen inputs</a> · <a href="https://github.com/pranava0x0/sciencesleuth/blob/main/scripts/vanished_stars.py">Reproduction code</a> · <a href="https://github.com/pranava0x0/sciencesleuth/blob/main/scripts/vanished_stars_fetch.py">Download code</a> · <a href="https://dasch.cfa.harvard.edu/dr7/">DASCH</a> · <a href="https://archive.stsci.edu/cgi-bin/dss_form">Digitized Sky Survey</a></p></details>
<details><summary>Limits</summary><ul><li>The source test is a simple peak-above-noise rule on scanned images, not photometry. It was not checked by inserting artificial stars. Similar-brightness stars give a partial check: %(cal)s</li><li>Most Harvard plates are blue-sensitive and have coarse images. A red candidate is fainter on them than its red magnitude, so “deep enough” favors the test. Where a Harvard plate was tested, the stars of similar brightness in the same field were mostly not recovered either, so a non-detection there is weak.</li><li>Candidate magnitudes are the authors’ own (USNO catalog or plate-calibrated), with errors of a magnitude or more. One of the nine has none.</li><li>The positions are from the authors’ plates; offsets of a few arcseconds are common. We search %(fr)g arcsec around each. %(redmiss)s</li><li>The Digitized Sky Survey scans are not necessarily the scans or plate copies used in the papers. Hambly and Blair’s point about copy plates is not tested here.</li><li>A faint star below the Gaia and Pan-STARRS limits would not be ruled out. The papers’ own 10-meter telescope images, not used here, go deeper for the nine and the triple.</li></ul></details>
<p><a href="./">← All investigations</a></p>
</main><footer><a href="./">Science Sleuth</a><span>Data retrieved 20 December 2026</span></footer><script src="navigation.js?v=1"></script></body></html>
''' % dict(title=title, desc=desc, n=n, red_ok=red_ok, bavail=s['blue_available'], nt=n_t, nu=n - n_t, tbl=tbl, panels=panels,
           n1950=nine_n, full=full, n99=len(ev['list2020']), n2020=N_2020, gr=int(GAIA_RADIUS), pr=int(PS1_RADIUS), mr=MATCH_RADIUS,
           pm=PM_MATCH, fr=FIND_RADIUS, zf=Z_FOUND, bsame=s['blue_same_date'], wy=WINDOW_YEARS, dm=DEEP_MARGIN, mp=MAX_PLATES,
           dc=int(DASCH_CAT_RADIUS), dch=s['dasch_cat_hits'], allexp='{:,}'.format(all_exp), cal=cal, limrows=lim_rows,
           bestid=by[best[1]]['label'], bestm=best[0], worstid=by[worst[1]]['label'], worstm=-worst[0], tids=t_ids,
           redmiss=redmiss, calh='On those plates, Harvard recovered %d of %d comparison stars of similar brightness.' % tuple(s['cal_harvard']), same=same_txt, date_txt=date_txt)
    return html_out


def build():
    ev = load_evidence()
    res, s = results(ev)
    # the ten brightest of the 2020 list, checked against the full frozen list
    top = sorted(ev['list2020'], key=lambda r: (r['mag'], r['ra']))[:N_2020]
    assert [round(r['ra'], 6) for r in top] == [round(c['ra'], 6) for c in ev['cands'] if c['group'] == '2020']
    out = dict(
        title='Do the vanished stars on 1950s Palomar plates show up on other plates?', retrieved='2026-12-20',
        settings=dict(gaia_fetch_radius_arcsec=GAIA_RADIUS, match_radius_arcsec=MATCH_RADIUS, proper_motion_match_arcsec=PM_MATCH,
                      ps1_radius_arcsec=PS1_RADIUS, dasch_catalog_radius_arcsec=DASCH_CAT_RADIUS, harvard_window_years=WINDOW_YEARS,
                      min_edge_cm=MIN_EDGE_CM, deep_margin_mag=DEEP_MARGIN, max_plates=MAX_PLATES, stamp_half_arcsec=STAMP_HALF,
                      find_radius_arcsec=FIND_RADIUS, z_found=Z_FOUND, control_exclude_arcsec=CONTROL_EXCLUDE,
                      calibration_half_range_mag=CAL_HALF_RANGE),
        literature=LITERATURE, summary=s, list2020_rows=len(ev['list2020']), candidates=res,
        input_sha256={p.name: sha256(p) for p in sorted(EVID.iterdir())})
    (DOCS / 'data').mkdir(exist_ok=True)
    (DOCS / 'assets').mkdir(exist_ok=True)
    (DOCS / 'data/vanished-stars.json').write_text(json.dumps(_stable(out, 10), indent=1, sort_keys=True) + '\n')
    (DOCS / 'assets/vanished-stars.svg').write_text(chart(res, s, True))
    (DOCS / 'assets/vanished-stars-mobile.svg').write_text(chart(res, s, False))
    (DOCS / 'vanished-stars.html').write_text(page(res, s, ev))
    print('built', len(res), 'candidates')



if __name__ == '__main__':
    if '--freeze' in sys.argv:
        freeze()
    if '--debug' not in sys.argv:
        build()
    if '--debug' in sys.argv:
        ev = load_evidence()
        for c in ev['cands']:
            r = analyse_one(c, ev)
            print(c['id'], c['mag_used'], r['catalog_status'], 'G5', len(r['gaia']['static']), 'mv', [(m['sep_then'], m['g'], m['pm']) for m in r['gaia']['moved']][:2], 'ps1', r['ps1']['n_5'], len(r['ps1']['credible']))
            b = r['blue']
            print('   red', r['red']['z'], r['red']['cal_k'], r['red']['cal_n'], r['red']['chance'], 'blue', b.get('z'), b.get('cal_k'), b.get('cal_n'), b['minutes_after_red'], b.get('date'), b.get('days_from_red'))
            d = r['dasch']
            print('   dasch', d['status'], 'win', d['window_calibrated'], 'use', d['usable'], 'deep', d['deep_enough'], 'maxlim', d['max_limit'], [(p['plate'], p['limit'], p['z'], p['cal_k'], p['cal_n'], p['chance']) for p in d['plates']])
            print('   dcat', {k: (len(v['static']), len(v['moved'])) for k, v in r['dasch_catalog'].items()})
