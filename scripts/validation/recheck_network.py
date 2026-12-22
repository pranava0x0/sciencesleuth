"""Independent recount of published figures from freshly downloaded original data.

    python3 scripts/validation/recheck_network.py [oxygen tides tidal tcrb v630 vanished gaia422 trials]

Shares no code with the page scripts, so a bug in one is unlikely to be repeated in the other.
Needs open network access and NumPy, SciPy and Astropy (requirements-kepler.txt). Writes one JSON
per check to $OUT (default ./validation-out). Nothing is written to the published site.
"""
import base64
import csv
import gzip
import io
import json
import math
import os
import re
import sys
import time
import urllib.parse
import urllib.request
import warnings
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np

warnings.simplefilter('ignore')
ROOT = Path(__file__).resolve().parents[2]
OUT = Path(os.environ.get('OUT', 'validation-out'))
UA = {'User-Agent': 'Mozilla/5.0 (science-sleuth reproducible check)'}


def get(url, body=None, tries=5, timeout=240):
    head = dict(UA)
    if isinstance(body, dict):
        body = json.dumps(body).encode()
        head |= {'Content-Type': 'application/json', 'Accept': 'application/json'}
    for k in range(tries):
        try:
            return urllib.request.urlopen(urllib.request.Request(url, data=body, headers=head), timeout=timeout).read()
        except Exception:
            if k == tries - 1:
                raise
            time.sleep(3 * (k + 1))


def pool(fn, items, n=5):
    with ThreadPoolExecutor(n) as t:
        return list(t.map(fn, items))


# ---------- Riverdale oxygen ----------
def iv(site, start, end):
    u = 'https://waterservices.usgs.gov/nwis/iv/?' + urllib.parse.urlencode(
        dict(format='json', sites=site, parameterCd='00300', startDT=start, endDT=end, siteStatus='all'))
    out = []
    for s in json.loads(get(u))['value']['timeSeries']:
        for v in s['values']:
            for x in v['value']:
                q = [str(c) for c in x['qualifiers']]
                val = float(x['value'])
                if val > -100 and 'A' in q and not {'e', 'Eqp', 'Mnt', '***'} & set(q):
                    out.append((datetime.fromisoformat(x['dateTime']).astimezone(ZoneInfo('America/New_York')), val))
    return out


def day_stats(rows):
    byh = defaultdict(list)
    for t, v in rows:
        byh[(t.date(), t.hour)].append(v)
    days = defaultdict(dict)
    per_hour = np.median([len(v) for v in byh.values()])
    for (d, h), v in byh.items():
        if len(v) >= 0.75 * per_hour:
            days[d][h] = float(np.median(v))
    out = {}
    for d, h in days.items():
        if len(h) == 24:
            low = [h[i] < 5 for i in range(24)]
            out[d] = dict(low=any(low[i] and low[i + 1] for i in range(23)), noon=h[12], eleven=min(h[10], h[11]), least=min(h.values()))
    return out


def oxygen():
    years = pool(lambda y: (y, day_stats([r for r in iv('01649500', f'{y}-06-01', f'{y}-09-30') if 6 <= r[0].month <= 9])), range(2008, 2026), 4)
    res = {y: dict(days=len(d), low=sum(x['low'] for x in d.values()), missed_noon=sum(x['low'] and x['noon'] >= 5 for x in d.values()),
                   missed_10=sum(x['low'] and x['eleven'] >= 5 for x in d.values())) for y, d in years}
    late = [res[y] for y in range(2017, 2026)]
    early = [res[y] for y in range(2008, 2017)]
    tot = lambda s: {k: sum(r[k] for r in s) for k in s[0]}
    boat = day_stats([r for r in iv('01651812', '2023-04-01', '2025-12-31')])
    jjas = {d: v for d, v in boat.items() if d.year == 2023 and 6 <= d.month <= 9}
    return dict(years=res, early=tot(early), late=tot(late), boat_first=str(min(boat)), boat_last=str(max(boat)),
                boat_summer_days=len(jjas), boat_summer_low=sum(v['low'] for v in jjas.values()))


# ---------- Tide gauge ----------
def tides():
    out = {}
    for sid, ft in (('8594900', 9.49), ('8574680', 7.47), ('8575512', 7.65)):
        def yr(y):
            u = 'https://api.tidesandcurrents.noaa.gov/api/prod/datagetter?' + urllib.parse.urlencode(dict(
                product='hourly_height', application='science_sleuth', begin_date=f'{y}0101', end_date=f'{y}1231', datum='STND',
                station=sid, time_zone='lst', units='metric', format='json'))
            j = json.loads(get(u))
            return y, [(d['t'], float(d['v'])) for d in j.get('data', []) if d['v']]
        res = {}
        for y, rows in pool(yr, range(1931, 2026), 5):
            by = defaultdict(list)
            for t, v in rows:
                by[t[:10]].append(v)
            n = sum(len(v) >= 20 for v in by.values())
            leap = 366 if y % 4 == 0 else 365
            m = lambda cut: sum(max(v) > cut for v in by.values())
            res[y] = dict(obs=n, full=n >= .9 * leap, flood=m(ft * .3048), flood_detrended=sum(max(v) - .00354 * (y - 1936) > ft * .3048 for v in by.values()),
                          mean=round(float(np.mean([v for _, v in rows])), 4) if rows else None)
        avg = lambda a, b, k='flood': round(float(np.mean([r[k] for y, r in res.items() if a <= y <= b and r['full']])), 2)
        ys = [y for y in res if res[y]['full']]
        out[sid] = dict(r1931_60=avg(1931, 1960), r1996_2025=avg(1996, 2025), r2016_25=avg(2016, 2025), detrended_2016_25=avg(2016, 2025, 'flood_detrended'),
                        n2016_25=sum(res[y]['flood'] for y in range(2016, 2026)), full_years=len(ys), partial={y: [res[y]['obs'], res[y]['flood']] for y in res if not res[y]['full']},
                        trend_mm=round(1000 * float(np.polyfit(ys, [res[y]['mean'] for y in ys], 1)[0]), 2), by_year={y: res[y]['flood'] for y in res})
    out['levels'] = json.loads(get('https://api.tidesandcurrents.noaa.gov/mdapi/prod/webapi/stations/8594900/floodlevels.json'))
    return out


# ---------- Tidal Anacostia grabs ----------
def tidal():
    u = 'https://www.waterqualitydata.us/data/Result/search?' + urllib.parse.urlencode(dict(
        bBox='-77.06,38.84,-76.90,38.96', characteristicName='Dissolved oxygen (DO)', startDateLo='01-01-2000', mimeType='csv', dataProfile='narrowResult', zip='no'))
    rows = list(csv.DictReader(io.StringIO(get(u, timeout=600).decode('utf-8', 'replace'))))
    ana = {'ANA' + s for s in ('01', '05', '08', '11', '14', '19', '21', '24', '29', '30')}
    pot = {'PMS21', 'PMS29'}
    got = defaultdict(list)
    unparsed = no_depth = 0
    for r in rows:
        st = r['MonitoringLocationIdentifier'].split('-')[-1].upper()
        g = 'ana' if st in ana else 'pot' if st in pot else None
        try:
            # DOEE leaves the depth columns blank and puts the depth in metres last in the activity ID:
            # DOEE-ANA14_120604_0.1. An ID with no depth is counted as a surface reading.
            tail = [t for t in r['ActivityIdentifier'].split('_') if t][2:]
            v, dep, unit = float(r['ResultMeasureValue']), float(tail[0]) if tail else 0.0, (r['ResultMeasure/MeasureUnitCode'] or '').lower()
        except ValueError:
            unparsed += bool(g) and r['OrganizationIdentifier'] == 'DOEE'
            continue
        if r['OrganizationIdentifier'] != 'DOEE':  # CBP_WQX repeats many of the same samples
            continue
        y, m = int(r['ActivityStartDate'][:4]), int(r['ActivityStartDate'][5:7])
        if g and 6 <= m <= 9 and y <= 2025 and dep <= 0.5 and unit.startswith('mg/l'):
            got[(g, y, st, r['ActivityStartDate'])].append(v)
            no_depth += not tail
    c = defaultdict(lambda: [0, 0])
    for (g, y, _, _), v in got.items():
        c[(g, y)][0] += min(v) < 5
        c[(g, y)][1] += 1
    share = lambda g, a, b: round(float(np.mean([x[0] / x[1] for (gg, y), x in c.items() if gg == g and a <= y <= b and x[1] >= (25 if g == 'ana' else 1)])), 3)
    return dict(rows=len(rows), unparsed=unparsed, surface_rows_without_depth=no_depth, columns_with_depth=[k for k in rows[0] if 'Depth' in k][:6], counts={f'{g}{y}': x for (g, y), x in sorted(c.items())},
                ana=[share('ana', *p) for p in ((2000, 2017), (2018, 2023), (2024, 2025))], pot=[share('pot', *p) for p in ((2000, 2017), (2018, 2023), (2024, 2025))])


# ---------- Harvard plates ----------
DASCH = 'https://api.starglass.cfa.harvard.edu/public/dasch/dr7/'


def dtable(ep, body):
    return list(csv.DictReader(json.loads(get(DASCH + ep, body))))


def lightcurve(ra, dec, radius=20):
    cat = dtable('querycat', dict(refcat='apass', ra_deg=ra, dec_deg=dec, radius_arcsec=radius))
    cat.sort(key=lambda r: math.hypot((float(r['ra_deg']) - ra) * math.cos(math.radians(dec)), float(r['dec_deg']) - dec))
    c = cat[0]
    return c, dtable('lightcurve', dict(refcat='apass', ref_number=int(c['ref_number']), gsc_bin_index=int(c['gsc_bin_index'])))


def tcrb():
    c, lc = lightcurve(239.87567, 25.92017)
    det = [r for r in lc if r['magcal_magdep']]
    series = defaultdict(int)
    # A looser cut than the page's: no quality-flag list, only DASCH's own error estimate and narrow-field plates.
    wide = {'ac', 'ca', 'am', 'ax', 'ay', 'ir', 'ka', 'kb', 'kc', 'kd', 'ke', 'kf', 'kg', 'kh', 'dnb', 'dnr', 'dny', 'dsb', 'dsr', 'dsy', 'fa', 'na', 'ma2', 'meteor'}
    out = {}
    for name, a, b in (('base', 2430722, 2431404), ('dip', 2431518, 2431858)):
        rows = [r for r in det if a <= float(r['date_jd']) <= b]
        for r in rows:
            series[(name, r['series'])] += 1
        for lab, sel in (('all', rows), ('narrow', [r for r in rows if r['series'] not in wide]), ('narrow_err', [r for r in rows if r['series'] not in wide and float(r['magcal_local_rms'] or 9) < .4])):
            m = [float(r['magcal_magdep']) for r in sel]
            out[f'{name}_{lab}'] = dict(n=len(m), mean=round(float(np.mean(m)), 3), median=round(float(np.median(m)), 3), sem=round(float(np.std(m, ddof=1) / len(m) ** .5), 3)) if len(m) > 1 else dict(n=len(m))
    out['series'] = {f'{a}/{b}': n for (a, b), n in sorted(series.items())}
    out['star'] = c['ref_text']
    out['dip_rows_narrow'] = [[r['series'] + r['plate_number'], round(float(r['date_jd']), 1), r['magcal_magdep'][:6], r['magcal_local_rms'][:5]] for r in det if 2431518 <= float(r['date_jd']) <= 2431858 and r['series'] not in wide]
    return out


def v630():
    c, lc = lightcurve(357.2163264, 51.4608792)
    det = [[r['series'] + r['plate_number'].zfill(5), round(float(r['date_jd']), 3), r['magcal_magdep'][:6], r['magcal_local_rms'][:5], (r['limiting_mag_local'] or '')[:5], r['aflags']] for r in lc if r['magcal_magdep']]
    win = [[r['series'] + r['plate_number'].zfill(5), round(float(r['date_jd']), 2), (r['magcal_magdep'] or '')[:5], (r['limiting_mag_local'] or '')[:5]] for r in lc if 2445200 < float(r['date_jd']) < 2445450]
    deep = [float(r['limiting_mag_local']) for r in lc if r['limiting_mag_local']]
    return dict(star=c['ref_text'], rows=len(lc), detections=det[:80], n_det=len(det), window=win, plates_deeper_than_14p3=sum(x > 14.3 for x in deep))


# ---------- Palomar and Harvard cutouts ----------
def aperture(img, x, y, r=3, inner=8, outer=14):
    yy, xx = np.mgrid[:img.shape[0], :img.shape[1]]
    d = np.hypot(xx - x, yy - y)
    ring = img[(d > inner) & (d < outer)]
    bg = np.median(ring)
    sd = 1.4826 * np.median(abs(ring - bg))
    k = d <= r
    return float((img[k] - bg).sum()), float(sd * math.sqrt(k.sum()))


def vanished():
    from astropy.io import fits
    from astropy.wcs import WCS
    cands = json.loads((ROOT / 'data/evidence/vanished-stars/candidates.json').read_text())
    pages = json.loads((ROOT / 'docs/data/vanished-stars.json').read_text())

    def stamp(c, band):
        q = urllib.parse.urlencode(dict(v='poss1_' + band, r='%.6f' % c['ra'], d='%.6f' % c['dec'], e='J2000', h=4, w=4, f='fits', c='none', fov='NONE', v3=''))
        b = get('https://archive.stsci.edu/cgi-bin/dss_search?' + q)
        if not b.startswith(b'SIMPLE'):
            return None
        h = fits.open(io.BytesIO(b))[0]
        img, w = h.data.astype(float), WCS(h.header)
        px = float(np.mean(np.abs(np.diag(w.pixel_scale_matrix)))) * 3600 or 1.7
        x, y = (float(v) for v in w.world_to_pixel_values(c['ra'], c['dec']))
        best = max((aperture(img, x + i, y + j) for i in range(-3, 4) for j in range(-3, 4)), key=lambda t: t[0] / t[1])
        rng = np.random.default_rng(1)
        blank = []
        for _ in range(300):
            a, b2 = rng.uniform(16, img.shape[1] - 16), rng.uniform(16, img.shape[0] - 16)
            blank.append(max((aperture(img, a + i, b2 + j) for i in (-3, 0, 3) for j in (-3, 0, 3)), key=lambda t: t[0] / t[1]))
        s = np.array([b0 / b1 for b0, b1 in blank])
        return dict(snr=round(best[0] / best[1], 1), blank_p95=round(float(np.quantile(s, .95)), 1), date=h.header.get('DATE-OBS'), plate=h.header.get('PLATEID') or h.header.get('REGION'), px=round(px, 2))
    red = pool(lambda c: stamp(c, 'red'), cands, 3)
    blue = pool(lambda c: stamp(c, 'blue'), cands, 3)
    return dict(rows=[dict(id=c['id'], red=r, blue=b) for c, r, b in zip(cands, red, blue)], page_keys=list(pages)[:20])


# ---------- K00422.01 in Gaia DR4 ----------
def gaia422():
    sid = '2127468417506568192'
    tap = lambda q: list(csv.DictReader(io.StringIO(get('https://gea.esac.esa.int/tap-server/tap/sync', urllib.parse.urlencode(dict(REQUEST='doQuery', LANG='ADQL', FORMAT='csv', QUERY=q)).encode(), tries=10).decode())))
    out = {}
    for name, q in dict(
            source=f'SELECT * FROM gaiadr4.gaia_source WHERE source_id={sid}',
            ap_xp=f'SELECT * FROM gaiadr4.ap_xp WHERE source_id={sid}',
            ap_rvs=f'SELECT * FROM gaiadr4.ap_rvs WHERE source_id={sid}',
            near="SELECT source_id,ra,dec,phot_g_mean_mag,parallax,ruwe FROM gaiadr4.gaia_source WHERE 1=CONTAINS(POINT('ICRS',ra,dec),CIRCLE('ICRS',290.389906,45.665367,0.0055))").items():
        try:
            r = tap(q)
            out[name] = r if name == 'near' else [{k: v for k, v in x.items() if v not in ('', 'null') and re.search(r'radial|rv_|teff|logg|radius|mass|lum|mh_|ag_|azero|parallax|phot_g_mean_mag|bp_rp|ruwe|vbroad|nss|age|astrometric_(excess|matched|sigma)|ipd', k)} for x in r]
        except Exception as e:
            out[name] = str(e)[:200]
    body = get(f'https://gea.esac.esa.int/data-server/data?ID=Gaia+DR4+{sid}&RETRIEVAL_TYPE=EPOCH_ASTROMETRY&FORMAT=csv', tries=8, timeout=400).decode()
    A = lambda s: [x for x in s.strip().strip('()').split(',') if x != '']
    ccd = []
    for i, r in enumerate(csv.DictReader(io.StringIO(body))):
        for t, th, w, e, u in zip(A(r['obs_time_tcb']), A(r['scan_pos_angle']), A(r['centroid_pos_al']), A(r['centroid_pos_error_al']), A(r['used_by_agis_al'])):
            try:
                if u.strip().lower() == 'true':
                    ccd.append((i, float(t) / 86400e9, math.radians(float(th)), float(r['parallax_factor_al']), float(w), float(e)))
            except ValueError:
                pass
    out['ccd_rows'] = [[a, round(b, 5), round(c, 6), round(d, 6), round(e, 5), round(f, 5)] for a, b, c, d, e, f in ccd]
    return out


# ---------- ClinicalTrials.gov ----------
def trials():
    raw = Path(os.environ.get('SLEUTH_RAW', '')) / 'trial-stats' / 'analyses.jsonl.gz'
    out = {}
    if raw.exists():
        zc = {90: 1.644854, 95: 1.959964, 99: 2.575829}
        n = defaultdict(set)
        k = defaultdict(int)
        seen = set()
        f = lambda x: float(str(x)) if re.fullmatch(r'-?\d*\.?\d+', str(x or '')) else None
        for line in gzip.open(raw, 'rt'):
            a = json.loads(line)
            key = (a.get('nct'), a.get('oi'), a.get('ai'))
            if key in seen:
                continue
            seen.add(key)
            k['all'] += 1
            lo, hi, est, pc, p = f(a.get('ciLowerLimit')), f(a.get('ciUpperLimit')), f(a.get('paramValue')), f(a.get('ciPctValue')), f(a.get('pValue'))
            pt = str(a.get('paramType'))
            if p is not None and p > 1:
                k['p>1'] += 1
                n['p>1'].add(a['nct'])
            if pt in ('Odds Ratio (OR)', 'Risk Ratio (RR)', 'Hazard Ratio (HR)') and any(v is not None and v < 0 for v in (lo, hi, est)):
                k['negratio'] += 1
                n['negratio'].add(a['nct'])
            if None in (lo, hi) or lo >= hi or pc not in zc or a.get('ciNumSides') != 'TWO_SIDED':
                continue
            if p is not None and 0 <= p <= 1 and pt in ('Odds Ratio (OR)', 'Risk Ratio (RR)', 'Hazard Ratio (HR)', 'Mean Difference (Final Values)', 'Mean Difference (Net)') and str(a.get('nonInferiorityType') or 'SUPERIORITY').startswith('SUPERIORITY') and len(a.get('groupIds') or []) == 2:
                nul = 1.0 if 'Ratio' in pt else 0.0
                al = round(1 - pc / 100, 2)
                if p != al:
                    k['cmp'] += 1
                    k['agree'] += (p < al) == (not lo <= nul <= hi)
            ms = a.get('meas') or []
            if len(ms) == 2 and 'ean difference' in pt.lower() and str(a.get('odisp')).lower() == 'standard deviation':
                v = [(f(m.get('v')), f(m.get('sd')), f(m.get('n'))) for m in ms]
                if any(x is None for q in v for x in q) or min(q[2] for q in v) < 30 or min(q[1] for q in v) <= 0:
                    continue
                se = (hi - lo) / 2 / zc[pc]
                diff = v[0][0] - v[1][0]
                e = est if est is not None else (lo + hi) / 2
                same = min(abs(e - diff), abs(e + diff)) < (hi - lo) / 2
                r1, r2 = se / math.sqrt(sum(q[1] ** 2 / q[2] for q in v)), se / math.sqrt(sum(q[1] ** 2 for q in v))
                k['sd_tested'] += 1
                n['sd_tested'].add(a['nct'])
                if r1 >= 3 and .6 <= r2 <= 1.5:
                    lab = 'se_as_sd' if same else 'unit_mismatch'
                    k[lab] += 1
                    n[lab].add(a['nct'])
        out['recount'] = dict(k)
        out['recount_trials'] = {a: len(b) for a, b in n.items()}
        out['unit_mismatch_ids'] = sorted(n['unit_mismatch'])
        out['se_as_sd_ids'] = sorted(n['se_as_sd'])
    # Live records for the page's own examples
    ids = ['NCT01379664', 'NCT01700192', 'NCT03495102', 'NCT02058147', 'NCT00676143', 'NCT02187471', 'NCT02146430', 'NCT02187159', 'NCT03734237', 'NCT01205776', 'NCT00308737', 'NCT03530098', 'NCT03034915', 'NCT03982368']

    def live(i):
        j = json.loads(get(f'https://clinicaltrials.gov/api/v2/studies/{i}?fields=OutcomeMeasuresModule'))
        r = []
        for o in j['resultsSection']['outcomeMeasuresModule']['outcomeMeasures']:
            for a in o.get('analyses', []):
                if any(str(a.get(x, '')).startswith('-') for x in ('paramValue', 'ciLowerLimit')) or i == 'NCT03982368':
                    r.append([o['title'][:50], o.get('dispersionType'), o.get('unitOfMeasure'), a.get('paramType'), a.get('paramValue'), a.get('ciLowerLimit'), a.get('ciUpperLimit'), a.get('pValue')])
        return i, r[:3]
    out['live'] = dict(pool(live, ids, 4))
    return out


# ---------- Deeper look at the two possible discoveries ----------
def v630_deep():
    """Plates from other telescopes near December 1982, and how often faint field stars are falsely detected."""
    from astropy.io import fits
    from astropy.wcs import WCS
    ra, dec = 357.2163264, 51.4608792
    out = dict(dss={})
    (OUT / 'v630-dss').mkdir(parents=True, exist_ok=True)
    for v in ('quickv', 'poss1_red', 'poss1_blue', 'poss2ukstu_red', 'poss2ukstu_blue', 'poss2ukstu_ir'):
        q = urllib.parse.urlencode(dict(v=v, r=ra, d=dec, e='J2000', h=6, w=6, f='fits', c='none', fov='NONE', v3=''))
        b = get('https://archive.stsci.edu/cgi-bin/dss_search?' + q)
        if not b.startswith(b'SIMPLE'):
            out['dss'][v] = b[:200].decode('utf-8', 'replace')
            continue
        (OUT / 'v630-dss' / f'{v}.fits.gz').write_bytes(gzip.compress(b))
        h = fits.open(io.BytesIO(b))[0]
        x, y = (float(k) for k in WCS(h.header).world_to_pixel_values(ra, dec))
        out['dss'][v] = dict(date=h.header.get('DATE-OBS'), plate=h.header.get('PLATEID'), survey=h.header.get('SURVEY'), emulsion=h.header.get('EMULSION'), snr=aperture(h.data.astype(float), x, y))
    try:
        exps = dtable('queryexps', dict(ra_deg=ra, dec_deg=dec))
        out['exposures_1982_83'] = [{k: r.get(k) for k in ('series', 'platenum', 'expdate', 'exptime', 'limMagApass', 'wcssource', 'scannum')} for r in exps if '1982-09' <= (r.get('expdate') or '') <= '1983-04']
        out['n_exposures'] = len(exps)
    except Exception as e:
        out['exposures_1982_83'] = str(e)[:200]
    try:
        cat = dtable('querycat', dict(refcat='apass', ra_deg=ra, dec_deg=dec, radius_arcsec=1500))
        out['catalogue_columns'] = list(cat[0])
        mag = next(k for k in ('stdmag', 'B', 'mag', 'std_mag') if k in cat[0])
        faint = [r for r in cat if r[mag] and 15.8 <= float(r[mag]) <= 17.5]
        faint = faint[::max(1, len(faint) // 150)][:150]

        def false_hits(r):
            lc = dtable('lightcurve', dict(refcat='apass', ref_number=int(r['ref_number']), gsc_bin_index=int(r['gsc_bin_index'])))
            hit = {x['series'] + x['plate_number'].zfill(5): float(x['magcal_magdep']) for x in lc if x['magcal_magdep'] and x['series'] == 'dnb'}
            n = sum(x['series'] == 'dnb' for x in lc)
            return [r[mag], n, len(hit), {k: hit[k] for k in ('dnb03315', 'dnb03329', 'dnb03343', 'dnb03344', 'dnb03373', 'dnb03400') if k in hit}]
        out['faint_stars'] = [x for x in pool(false_hits, faint, 4)]
    except Exception as e:
        out['faint_stars'] = f'{type(e).__name__}: {e}'[:300]
    try:
        q = f"SELECT TOP 400 p.archive_id, x.plate_id, x.ut_start, x.exptime, p.telescope FROM applause_dr4.exposure x JOIN applause_dr4.plate p ON p.plate_id=x.plate_id JOIN applause_dr4.solution s ON s.plate_id=x.plate_id WHERE (s.ra_icrs >= {ra - 8} OR s.ra_icrs <= {ra + 8 - 360}) AND s.dec_icrs BETWEEN {dec - 5} AND {dec + 5} AND x.ut_start BETWEEN '1982-09-01' AND '1983-04-01'"
        out['applause'] = get('https://www.plate-archive.org/tap/sync', urllib.parse.urlencode(dict(REQUEST='doQuery', LANG='ADQL', FORMAT='csv', QUERY=q)).encode(), tries=2).decode()[:4000]
    except Exception as e:
        out['applause'] = str(e)[:300]
    return out


def k422_archives():
    """Star size and archive spectra for K00422.01 (KIC 9214713), and Gaia DR4 rows for the site's other Kepler stars."""
    out = {}

    def viz(src):
        u = 'https://vizier.cfa.harvard.edu/viz-bin/asu-tsv?' + urllib.parse.urlencode({'-source': src, '-c': '290.38990 +45.66537', '-c.rs': '3', '-out.all': '', '-out.max': '5'})
        return '\n'.join(x for x in get(u, tries=3).decode('utf-8', 'replace').splitlines() if x and not x.startswith('#'))[:20000]
    for k in ('J/AJ/159/280/table2', 'J/AJ/159/280/table1', 'J/ApJS/229/30', 'J/ApJ/866/99/table1', 'V/164/dr5', 'V/156/dr7slrs', 'III/286/catalog', 'III/284', 'I/355/paramp', 'I/355/paramsup', 'I/352/gedr3dis'):
        try:
            out[k] = viz(k)
        except Exception as e:
            out[k] = 'ERR ' + str(e)[:150]
    try:
        q = "SELECT koaid,instrume,date_obs,targname,ra,dec,progpi FROM koa_hires WHERE CONTAINS(POINT('ICRS',ra,dec),CIRCLE('ICRS',290.3899,45.66537,0.01))=1"
        out['koa_hires'] = get('https://koa.ipac.caltech.edu/TAP/sync?' + urllib.parse.urlencode(dict(query=q, format='csv')), tries=2).decode()[:1500]
    except Exception as e:
        out['koa_hires'] = str(e)[:200]
    ids = {}
    for n, (r, d) in dict(K07833=(296.78555, 42.880291), K02770=(290.25385, 48.360821), K03508=(0, 0)).items():
        if r:
            q = f"SELECT source_id,phot_g_mean_mag,ruwe,ipd_frac_multi_peak,radial_velocity FROM gaiadr4.gaia_source WHERE 1=CONTAINS(POINT('ICRS',ra,dec),CIRCLE('ICRS',{r},{d},0.0016667))"
            try:
                ids[n] = get('https://gea.esac.esa.int/tap-server/tap/sync', urllib.parse.urlencode(dict(REQUEST='doQuery', LANG='ADQL', FORMAT='csv', QUERY=q)).encode(), tries=8).decode()
            except Exception as e:
                ids[n] = str(e)[:200]
    out['gaia_dr4'] = ids
    return out


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    names = sys.argv[1:] or ['oxygen', 'tides', 'tidal', 'tcrb', 'v630', 'vanished', 'gaia422', 'trials', 'v630_deep', 'k422_archives']

    def one(n):
        t = time.time()
        try:
            r = globals()[n]()
        except Exception as e:
            r = dict(error=f'{type(e).__name__}: {e}'[:400])
        (OUT / f'{n}.json').write_text(json.dumps(r, default=str))
        print(n, 'ERROR ' + r['error'] if 'error' in r else 'ok', round(time.time() - t), 's', flush=True)
    pool(one, names, len(names))


if __name__ == '__main__':
    main()
