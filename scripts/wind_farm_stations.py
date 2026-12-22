"""Did nights get warmer at ordinary weather stations after wind turbines were built nearby?

    python3 scripts/wind_farm_stations.py            # rebuild results, charts and page from the frozen inputs
    python3 scripts/wind_farm_stations.py --fetch    # download the daily station files (to $SLEUTH_RAW)
    python3 scripts/wind_farm_stations.py --freeze   # rebuild the frozen monthly means from the download

Satellites show the ground under wind farms running warmer at night. This check asks whether the standard
thermometer, about 1.5 to 2 m above ground at long-running stations, shows the same after turbines arrive
within 5 km. Each station is compared with its neighbours for six years before and six years after.

Python standard library only. Turbine positions come from the USGS turbine database; the matching was run
in a browser (scripts/wind_farm_stations_match.js) and its output is frozen in turbine-matches.csv.
"""
import csv
import gzip
import hashlib
import html
import io
import json
import math
import os
import statistics as S
import sys
import time
import urllib.request
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW = Path(os.environ.get('SLEUTH_RAW', ROOT / 'data/raw/new')) / 'wind-farm-stations'
EVID = ROOT / 'data/evidence/wind-farm-stations'
DOCS = ROOT / 'docs'
BUCKET = 'https://noaa-ghcn-pds.s3.amazonaws.com/'

MIN_TURBINES = 5          # within 5 km, 500 kW or larger, for a station to count as near a wind farm
BEFORE = AFTER = 6        # years compared on each side; the arrival year itself is skipped
EVENT_YEARS = (2001, 2021)
CTRL_KM = (10, 100)
MAX_DZ_M = 150
CTRL_SPAN = (2005, 2018)  # a neighbour needs minimum temperatures from 2005 or earlier to 2018 or later
MIN_DAYS = 20             # days needed for a monthly mean
MIN_YEARS = 3             # years needed on each side for a calendar month to count
MIN_MONTHS = 10           # calendar months needed for a pair
MIN_PAIRS = 3             # neighbours needed for a station
FIRST_YEAR = 1995
ELEMENTS = ('TMIN', 'TMAX')
SEASONS = {'year': list(range(1, 13)), 'summer': [6, 7, 8], 'winter': [12, 1, 2]}
USWTDB = 'https://energy.usgs.gov/uswtdb/'
REVIEW = 'https://wes.copernicus.org/preprints/wes-2026-118/wes-2026-118.pdf'
ZHOU = 'https://www.nature.com/articles/nclimate1505'
LIU = 'https://doi.org/10.1007/s00376-021-0290-0'
SMITH = 'https://iopscience.iop.org/article/10.1088/1748-9326/8/3/034006'
REPO = 'https://github.com/pranava0x0/sciencesleuth'


def e(s):
    return html.escape(str(s), quote=True)


def km(a, b):
    p = math.pi / 180
    x = (b[1] - a[1]) * p * math.cos((a[0] + b[0]) * p / 2)
    return 6371 * math.hypot(x, (b[0] - a[0]) * p)


def read_matches():
    out = defaultdict(list)
    for r in csv.DictReader(open(EVID / 'turbine-matches.csv')):
        out[r['station']].append((int(r['turbine_year']), int(r['turbines_within_2km']), int(r['turbines_within_5km']),
                                  float(r['nearest_km'])))
    return {k: sorted(v) for k, v in out.items()}


def arrival_year(ev):
    """First year in which the running count of turbines within 5 km reaches the minimum."""
    c = 0
    for y, _, n5, _ in ev:
        c += n5
        if c >= MIN_TURBINES:
            return y
    return None


# ---------- fetch and freeze ----------

def get(url, tries=6):
    for k in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'science-sleuth-research/1.0'}),
                                        timeout=180) as r:
                return r.read()
        except Exception:
            time.sleep(2 + 3 * k)
    raise RuntimeError('failed: ' + url)


def save(name, url):
    p = RAW / name
    if not (p.exists() and p.stat().st_size > 0):
        p.write_bytes(get(url))


def choose_stations():
    meta, inv = {}, {}
    for line in open(RAW / 'ghcnd-stations.txt'):
        if line[:3] in ('USC', 'USW'):
            meta[line[:11]] = (float(line[12:20]), float(line[21:30]), float(line[31:37]), line[38:40], line[41:71].strip())
    for line in open(RAW / 'ghcnd-inventory.txt'):
        if line[:3] in ('USC', 'USW') and line[31:35] == 'TMIN':
            inv[line[:11]] = (int(line[36:40]), int(line[41:45]))
    near = read_matches()
    ctrl = {}
    for t in sorted(near):
        ctrl[t] = sorted(s for s, (f, last) in inv.items() if s not in near and s in meta and f <= CTRL_SPAN[0]
                         and last >= CTRL_SPAN[1] and CTRL_KM[0] < km(meta[t], meta[s]) < CTRL_KM[1]
                         and abs(meta[s][2] - meta[t][2]) < MAX_DZ_M)
    return meta, near, ctrl


def fetch():
    (RAW / 'st').mkdir(parents=True, exist_ok=True)
    save('ghcnd-stations.txt', BUCKET + 'ghcnd-stations.txt')
    save('ghcnd-inventory.txt', BUCKET + 'ghcnd-inventory.txt')
    _, near, ctrl = choose_stations()
    ids = sorted(set(near) | {c for v in ctrl.values() for c in v})
    with ThreadPoolExecutor(24) as ex:
        list(ex.map(lambda s: save(f'st/{s}.csv.gz', f'{BUCKET}csv.gz/by_station/{s}.csv.gz'), ids))
    print(f'{len(near)} stations near turbines, {len(ids)} stations in all')


def freeze():
    meta, near, ctrl = choose_stations()
    ids = sorted(set(near) | {c for v in ctrl.values() for c in v})
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator='\n')
    w.writerow(['station', 'year', 'month', 'tmin_c', 'tmax_c', 'obs_hour'])
    for s in ids:
        acc, hours = defaultdict(lambda: [0, 0]), defaultdict(Counter)
        with gzip.open(RAW / f'st/{s}.csv.gz', 'rt') as f:
            for r in csv.reader(f):
                if r[2] not in ELEMENTS or r[5] or r[1] < str(FIRST_YEAR):
                    continue
                y, m = int(r[1][:4]), int(r[1][4:6])
                a = acc[(r[2], y, m)]
                a[0] += int(r[3])
                a[1] += 1
                if r[2] == 'TMIN':
                    hours[y][r[7][:2] if len(r) > 7 and r[7] else ''] += 1
        for y, m in sorted({k[1:] for k in acc}):
            v = [f'{acc[(el, y, m)][0] / acc[(el, y, m)][1] / 10:.2f}' if acc[(el, y, m)][1] >= MIN_DAYS else '' for el in ELEMENTS]
            if any(v):
                w.writerow([s, y, m] + v + [hours[y].most_common(1)[0][0] if hours[y] else ''])
    raw = buf.getvalue().encode()
    with open(EVID / 'monthly-means.csv.gz', 'wb') as f:
        with gzip.GzipFile(fileobj=f, mode='wb', mtime=0, filename='') as g:
            g.write(raw)
    with open(EVID / 'stations.csv', 'w', newline='') as f:
        w = csv.writer(f, lineterminator='\n')
        w.writerow(['station', 'name', 'state', 'lat', 'lon', 'elev_m', 'role', 'neighbour_of'])
        for s in ids:
            la, lo, el, stt, name = meta[s]
            w.writerow([s, name, stt, la, lo, el, 'near_turbines' if s in near else 'neighbour',
                        '' if s in near else ' '.join(t for t in sorted(ctrl) if s in ctrl[t])])
    man = dict(what='Monthly means of daily minimum and maximum temperature (C) and the usual hour of observation, '
                    'from NOAA Global Historical Climatology Network daily station files.',
               source=BUCKET + 'index.html', turbines=USWTDB, stations=len(ids), near_turbines=len(near),
               first_year=FIRST_YEAR, min_days=MIN_DAYS, sha256=hashlib.sha256(raw).hexdigest(),
               retrieved=os.environ.get('SLEUTH_DATE', '2026-12-22'))
    (EVID / 'manifest.json').write_text(json.dumps(man, indent=1, sort_keys=True) + '\n')
    print(f'froze {len(ids)} stations')


# ---------- analysis ----------

def load():
    M, OBS, ctrl, meta = defaultdict(dict), defaultdict(dict), defaultdict(list), {}
    with gzip.open(EVID / 'monthly-means.csv.gz', 'rt') as f:
        rd = csv.reader(f)
        next(rd)
        for s, y, m, tn, tx, hr in rd:
            y, m = int(y), int(m)
            if tn:
                M[s][('TMIN', y, m)] = float(tn)
            if tx:
                M[s][('TMAX', y, m)] = float(tx)
            if hr:
                OBS[s][y] = int(hr)
    for r in csv.DictReader(open(EVID / 'stations.csv')):
        meta[r['station']] = r
        for t in r['neighbour_of'].split():
            ctrl[t].append(r['station'])
    return M, OBS, ctrl, meta


def obs_class(h):
    return 'morning' if 3 <= h <= 11 else 'midnight' if h in (0, 23, 24) else 'afternoon'


def obs_changed(OBS, s, years):
    """True if the station's usual reading time moved between morning, afternoon and midnight in these years."""
    return len({obs_class(OBS[s][y]) for y in years if y in OBS[s]}) > 1


def pair_effect(M, a, b, el, Y, months, before=BEFORE, after=AFTER):
    """After-minus-before change in (a minus b), averaged over calendar months."""
    eff = []
    for m in months:
        d = lambda y: M[a][(el, y, m)] - M[b][(el, y, m)] if (el, y, m) in M[a] and (el, y, m) in M[b] else None
        vb = [v for v in (d(y) for y in range(Y - before, Y)) if v is not None]
        va = [v for v in (d(y) for y in range(Y + 1, Y + 1 + after)) if v is not None]
        if len(vb) >= MIN_YEARS and len(va) >= MIN_YEARS:
            eff.append(S.mean(va) - S.mean(vb))
    need = MIN_MONTHS if len(months) == 12 else len(months)
    return S.mean(eff) if len(eff) >= need else None


def station_effect(M, OBS, t, cs, el, Y, months, drop_changed=True, before=BEFORE, after=AFTER):
    years = list(range(Y - before, Y)) + list(range(Y + 1, Y + 1 + after))
    if drop_changed and obs_changed(OBS, t, years):
        return None
    v = [x for x in (pair_effect(M, t, c, el, Y, months, before, after) for c in cs
                     if not (drop_changed and obs_changed(OBS, c, years))) if x is not None]
    return (S.median(v), len(v)) if len(v) >= MIN_PAIRS else None


def group(vals):
    n = len(vals)
    se = S.stdev(vals) / n ** 0.5 if n > 1 else None
    m = S.mean(vals)
    return dict(n=n, mean=m, median=S.median(vals), se=se, low=m - 2 * se if se else None, high=m + 2 * se if se else None)


def analyze():
    M, OBS, ctrl, meta = load()
    near = read_matches()
    rows, counts = [], Counter()
    for t in sorted(near):
        Y = arrival_year(near[t])
        counts['matched'] += 1
        if Y is None or not EVENT_YEARS[0] <= Y <= EVENT_YEARS[1]:
            counts['arrival_year_out_of_range'] += 1
            continue
        years = list(range(Y - BEFORE, Y)) + list(range(Y + 1, Y + 1 + AFTER))
        if obs_changed(OBS, t, years):
            counts['reading_time_changed'] += 1
        # Turbines added at any time in the years compared count towards the station's distance group.
        built = [x for x in near[t] if x[0] <= Y + AFTER]
        r = dict(station=t, name=meta[t]['name'], state=meta[t]['state'], arrival_year=Y, within_2km=sum(x[1] for x in built),
                 within_5km=sum(x[2] for x in built), nearest_km=min(x[3] for x in built))
        for el in ELEMENTS:
            for sk, months in SEASONS.items():
                se = station_effect(M, OBS, t, ctrl[t], el, Y, months)
                r[f'{el}.{sk}'] = se[0] if se else None
            se = station_effect(M, OBS, t, ctrl[t], el, Y, SEASONS['year'])
            r[f'{el}.neighbours'] = se[1] if se else 0
            se = station_effect(M, OBS, t, ctrl[t], el, Y, SEASONS['year'], drop_changed=False)
            r[f'{el}.keep_changed'] = se[0] if se else None
            se = station_effect(M, OBS, t, ctrl[t], el, Y, SEASONS['year'], before=4, after=4)
            r[f'{el}.four_years'] = se[0] if se else None
        rows.append(r)
    ok = [r for r in rows if r['TMIN.year'] is not None and r['TMAX.year'] is not None]
    counts['used'] = len(ok)
    counts['too_little_data'] = len(rows) - len(ok) - counts['reading_time_changed']
    # Placebo: each neighbour treated as if turbines had arrived in the same year, against the other neighbours.
    placebo = {el: [] for el in ELEMENTS}
    for r in ok:
        cs = ctrl[r['station']]
        for c in cs:
            for el in ELEMENTS:
                se = station_effect(M, OBS, c, [x for x in cs if x != c], el, r['arrival_year'], SEASONS['year'])
                if se:
                    placebo[el].append(se[0])
    groups = {'within_2km': lambda r: r['within_2km'] >= 1, 'three_within_2km': lambda r: r['within_2km'] >= 3,
              'only_2_to_5km': lambda r: r['within_2km'] == 0, 'all': lambda r: True}
    res = {}
    for gk, f in groups.items():
        g = [r for r in ok if f(r)]
        res[gk] = {}
        for el in ELEMENTS:
            for key in list(SEASONS) + ['keep_changed', 'four_years']:
                src = g if key in SEASONS else [r for r in rows if f(r)]
                vals = [r[f'{el}.{key}'] for r in src if r[f'{el}.{key}'] is not None]
                if len(vals) > 1:
                    res[gk][f'{el}.{key}'] = group(vals)
    pl = {el: dict(n=len(v), mean=S.mean(v), median=S.median(v), sd=S.stdev(v)) for el, v in placebo.items()}
    for gk in res:
        for el in ELEMENTS:
            g = res[gk][f'{el}.year']
            g['placebo_se'] = pl[el]['sd'] / g['n'] ** 0.5
            g['z'] = g['mean'] / g['placebo_se']
            g['upper_limit'] = g['mean'] + 2 * max(g['se'], g['placebo_se'])
    return dict(design=dict(min_turbines=MIN_TURBINES, turbine_kw=500, radius_km=5, years_before=BEFORE, years_after=AFTER,
                            event_years=list(EVENT_YEARS), neighbour_km=list(CTRL_KM), max_height_difference_m=MAX_DZ_M,
                            min_days=MIN_DAYS, min_years=MIN_YEARS, min_pairs=MIN_PAIRS, turbines_in_database=77839),
                counts=dict(counts, neighbours=len({c for r in ok for c in ctrl[r['station']]})),
                groups=res, placebo=pl, stations=[r for r in sorted(ok, key=lambda r: r['nearest_km'])])


# ---------- chart ----------

def chart(d, wide):
    W, H = (760, 400) if wide else (360, 340)
    L, R, T, B = (56, 16, 48, 58) if wide else (44, 10, 54, 56)
    lim, sd = 1.0, d['placebo']['TMIN']['sd']
    X = lambda k: L + (W - L - R) * k / 5
    Y = lambda v: T + (H - T - B) * (lim - max(-lim, min(lim, v))) / (2 * lim)
    fs = 13 if wide else 11
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" role="img" font-family="system-ui,sans-serif" font-size="{fs}">',
         f'<rect width="{W}" height="{H}" fill="#fff"/>',
         f'<text x="{L}" y="18" font-weight="600" fill="#1c1c1c">{"Change in night-time lows after turbines arrived, by distance" if wide else "Change in night lows after turbines"}</text>',
         f'<text x="{L}" y="36" fill="#555">°C against neighbours; each dot is one station</text>',
         f'<rect x="{L}" y="{Y(2 * sd):.1f}" width="{W - L - R}" height="{Y(-2 * sd) - Y(2 * sd):.1f}" fill="#eef1f4"/>']
    for v in (-1, -0.5, 0, 0.5, 1):
        o.append(f'<line x1="{L}" x2="{W - R}" y1="{Y(v):.1f}" y2="{Y(v):.1f}" stroke="{"#888" if v == 0 else "#dcdcdc"}"/>')
        o.append(f'<text x="{L - 6}" y="{Y(v) + 4:.1f}" text-anchor="end" fill="#555">{("%+.1f" % v) if v else "0"}</text>')
    for k in range(6):
        o.append(f'<text x="{X(k):.1f}" y="{H - B + 18}" text-anchor="middle" fill="#555">{k}</text>')
    o.append(f'<text x="{(L + W - R) / 2:.1f}" y="{H - B + 36}" text-anchor="middle" fill="#555">Nearest turbine, km</text>')
    for r in d['stations']:
        c = '#b3401f' if r['within_2km'] >= 1 else '#3b6ea5'
        o.append(f'<circle cx="{X(r["nearest_km"]):.1f}" cy="{Y(r["TMIN.year"]):.1f}" r="{5 if wide else 4}" fill="{c}" fill-opacity="0.8"/>')
    ly, x = H - 8, L
    for c, lab in (('#b3401f', 'turbine within 2 km'), ('#3b6ea5', '2 to 5 km'), ('#eef1f4', 'usual scatter')):
        o.append(f'<rect x="{x}" y="{ly - 10}" width="12" height="12" fill="{c}" stroke="#bbb" stroke-width="0.5"/>')
        o.append(f'<text x="{x + 17}" y="{ly}" fill="#333">{lab}</text>')
        x += 17 + (7.2 if wide else 6.2) * len(lab) + 14
    o.append('</svg>')
    return '\n'.join(o) + '\n'


# ---------- page ----------

def sg(v, nd=2):
    return f'{v:+.{nd}f}'.replace('-', '−')


def table(head, body):
    return ('<div class="connection"><table><thead><tr>' + ''.join(f'<th>{h}</th>' for h in head) + '</tr></thead><tbody>'
            + ''.join('<tr>' + ''.join(f'<td>{c}</td>' for c in r) + '</tr>' for r in body) + '</tbody></table></div>')


LABELS = {'within_2km': 'A turbine within 2 km', 'three_within_2km': 'Three or more within 2 km',
          'only_2_to_5km': 'Turbines 2 to 5 km away only', 'all': 'All stations'}


def rows_for(d, key):
    out = []
    for gk, lab in LABELS.items():
        g = d['groups'][gk]
        if f'TMIN.{key}' not in g:
            continue
        n, x = g[f'TMIN.{key}'], g[f'TMAX.{key}']
        out.append([lab, n['n'], sg(n['mean']), f"{sg(n['low'])} to {sg(n['high'])}", sg(x['mean']), f"{sg(x['low'])} to {sg(x['high'])}"])
    return out


def page(d):
    c, g, pl = d['counts'], d['groups'], d['placebo']
    a, n2, far = g['all']['TMIN.year'], g['within_2km']['TMIN.year'], g['only_2_to_5km']['TMIN.year']
    t3, x3 = g['three_within_2km']['TMIN.year'], g['three_within_2km']['TMAX.year']
    if any(abs(g[k][f'{el}.year']['z']) > 2 for k in g for el in ELEMENTS):
        raise SystemExit('A group now differs from zero by more than two standard errors; the page text assumes none does.')
    title = 'Did nights get warmer at weather stations after wind turbines were built nearby?'
    desc = (f"At {a['n']} US weather stations that gained five or more wind turbines within 5 km, night-time lows changed by "
            f"{sg(a['mean'])}°C against neighbouring stations. No warming was detected.")
    head = ['Stations', 'Count', 'Night lows, °C', 'Range (±2 SE)', 'Day highs, °C', 'Range (±2 SE)']
    st_tbl = table(['Station', 'State', 'Turbines arrived', 'Within 2 km', 'Within 5 km', 'Nearest, km', 'Night lows', 'Day highs', 'Neighbours'],
                   [[e(r['name'].title()), r['state'], r['arrival_year'], r['within_2km'], r['within_5km'], f"{r['nearest_km']:.1f}",
                     sg(r['TMIN.year']), sg(r['TMAX.year']), r['TMIN.neighbours']] for r in d['stations']])
    return f'''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{e(title)} — Science Sleuth</title><meta name="description" content="{e(desc)}"><link rel="stylesheet" href="style.css?v=7"><link rel="stylesheet" href="case.css"><style>.case>figure{{max-width:760px}}</style><link rel="stylesheet" href="navigation.css?v=1"></head><body><header class="site-header"><h1><a href="./">Science Sleuth</a></h1><details class="site-menu"><summary>Menu</summary><nav aria-label="Main menu"><a href="./">All investigations</a><a href="dc-review.html">DC spending</a><a href="./?category=science">Space &amp; environment</a><a href="shredded.html">Document reconstruction</a><a href="ppp.html">Pandemic business loans</a><a href="federal.html">Federal contracts</a><a href="dc-archive.html">Search DC records</a></nav></details></header><main class="case"><p class="category">Environment · Wind farms</p>
<h2>{e(title)}</h2>
<p>Not measurably. Satellites show the ground under wind farms running a few tenths of a degree warmer at night, because turbines stir warmer air down to the surface (<a href="{ZHOU}">Zhou and others, 2012</a>). We asked whether ordinary weather stations, which measure air temperature about 1.5 to 2 m above ground, show it. At {a['n']} long-running US stations that gained five or more turbines within 5 km, night-time lows changed by {sg(a['mean'])}°C against neighbouring stations (range {sg(a['low'])} to {sg(a['high'])}). At the {n2['n']} stations with a turbine within 2 km the change was {sg(n2['mean'])}°C ({sg(n2['low'])} to {sg(n2['high'])}).</p>
<figure><picture><source media="(max-width: 600px)" srcset="assets/wind-farm-stations-mobile.svg"><img src="assets/wind-farm-stations.svg" alt="Scatter plot of the change in night-time low temperature at each station against the distance to its nearest wind turbine. The dots scatter evenly around zero at every distance from 0.5 to 5 km, mostly inside the band of usual scatter."></picture><figcaption>The band is two standard deviations of the same calculation run {pl['TMIN']['n']} times on neighbouring stations that are not on the turbine list. <a href="data/wind-farm-stations.json">Every figure</a>; temperatures from NOAA's <a href="https://www.ncei.noaa.gov/products/land-based-station/global-historical-climatology-network-daily">daily station archive</a>; turbines from the <a href="{USWTDB}">US Geological Survey turbine database</a>.</figcaption></figure>
<p><strong>A wider version of an earlier test, with a negative result.</strong> The satellite studies measure the temperature of the ground surface. Field campaigns have put instruments inside single wind farms (<a href="{SMITH}">Smith and others, 2013</a>). One earlier study did use routine weather station records: <a href="{LIU}">Liu and others (2021)</a> compared a station affected by the Shangyi wind farm in northern China with an unaffected one over 1981 to 2018 and reported night-time air warming of up to 0.95°C. We read its abstract, not the full paper. Ours is the same kind of comparison across many US stations; we found no earlier one for the United States, and a <a href="{REVIEW}">2026 review</a> cites none. A search can miss a paper. Our result does not contradict the Shangyi one, because no station here sits inside a large wind farm.</p>
<p>We matched {d['design']['turbines_in_database']:,} turbines to stations with daily minimum temperatures. {c['matched']} stations have five or more turbines of 500 kW or larger within 5 km. For each, the turbines' arrival year is the first year that count reached five; a station's distance group counts every turbine built by the end of its six later years. We compared six years before with six years after, always as the station minus a neighbour {CTRL_KM[0]} to {CTRL_KM[1]} km away, and took the middle value across neighbours. A station was left out if its daily reading time moved between morning, afternoon and midnight, because that alone shifts recorded lows. {c['used']} stations remained.</p>
{table(head, rows_for(d, 'year'))}
<p class="small">Change from the six years before to the six years after, against neighbours. SE is the standard error across stations.</p>
<p>No group differs from zero. The same calculation run {pl['TMIN']['n']} times on neighbouring stations, each treated as if turbines had arrived in its partner's year, gives an average of {sg(pl['TMIN']['mean'])}°C and a station-to-station scatter of {pl['TMIN']['sd']:.2f}°C, so single stations move by a few tenths of a degree for ordinary reasons such as a relocated instrument. Against that scatter the all-station average is {sg(a['z'], 1)} standard errors from zero and the within-2-km average {sg(n2['z'], 1)}.</p>
<p><strong>How large an effect could hide?</strong> Night warming above about {a['upper_limit']:.2f}°C is unlikely at stations within 5 km, and above about {n2['upper_limit']:.2f}°C at stations within 2 km. The second limit is loose, because only {n2['n']} stations sit that close. Satellite studies report 0.3 to 0.7°C at the ground surface inside wind farms, so these stations do not show an air-temperature change of that size. Most of them stand beside a wind farm, not among the turbines. The {t3['n']} stations with three or more turbines within 2 km show the largest change, {sg(t3['mean'])}°C at night ({sg(t3['low'])} to {sg(t3['high'])}), but their day highs rose {sg(x3['mean'])}°C as well. Turbine mixing should warm nights and not days, so we do not read this as a turbine effect; with {t3['n']} stations it stays an open lead.</p>
<p><strong>What this does not show.</strong> It does not contradict the satellite results: ground surface and air at head height can differ, and the warming may fade within a kilometre or two of the turbines. It does not test air temperature in the middle of a large wind farm, where no long-running station was found. Volunteer-read stations are noisy, and the test cannot see an effect under about a tenth of a degree. What it does support is narrower: long-running climate stations near wind farms show no sign of having been biased by them.</p>
<details><summary>Summer and winter separately</summary><p>Satellite studies find the effect strongest on summer nights. Summer lows rose {sg(g['all']['TMIN.summer']['mean'])}°C across all stations ({sg(g['all']['TMIN.summer']['low'])} to {sg(g['all']['TMIN.summer']['high'])}), and summer day highs rose {sg(g['all']['TMAX.summer']['mean'])}°C, about as much. Turbine mixing should warm nights and not days, so this is not the expected pattern, and neither figure is distinguishable from zero.</p><p>June to August.</p>{table(head, rows_for(d, 'summer'))}<p>December to February.</p>{table(head, rows_for(d, 'winter'))}</details>
<details><summary>Other versions of the test</summary><p>Keeping stations whose reading time changed.</p>{table(head, rows_for(d, 'keep_changed'))}<p>Four years before and after in place of six.</p>{table(head, rows_for(d, 'four_years'))}</details>
<details><summary>Each of the {c['used']} stations</summary>{st_tbl}</details>
<details><summary>Method, limits and sources</summary><p>Of {c['matched']} matched stations, {c['arrival_year_out_of_range']} had an arrival year outside {EVENT_YEARS[0]}–{EVENT_YEARS[1]}, {c['reading_time_changed']} changed reading time and {c['too_little_data']} had too little data or fewer than {MIN_PAIRS} usable neighbours. A monthly mean needs {MIN_DAYS} days; a calendar month counts if it has {MIN_YEARS} years on each side; the arrival year is skipped. Neighbours must lie within {MAX_DZ_M} m of the station's height and have records from {CTRL_SPAN[0]} to {CTRL_SPAN[1]}. Neighbours were not screened for turbines of their own beyond the 5 km list; about 1% of stations have any, which would shrink a real effect only slightly.</p><p>Turbine matching ran in a browser against the turbine database's public interface on 22 December 2026, because the build machine cannot reach that site; the script and its output are in the repository. The database gives the year a project came online, not the month, and wind direction was not used, so stations upwind and downwind are mixed.</p><p>This page was drafted with an AI assistant (Claude). Every temperature figure on it is computed by the reproduction script from the frozen inputs, not typed by hand.</p><p><a href="data/wind-farm-stations.json">Results file</a> · <a href="{REPO}/tree/main/data/evidence/wind-farm-stations">Frozen inputs</a> · <a href="{REPO}/blob/main/scripts/wind_farm_stations.py">Reproduction code</a></p></details>
<p><a href="./">← All investigations</a></p>
</main><footer><a href="./">Science Sleuth</a><span>Data checked 22 December 2026</span></footer><script src="navigation.js?v=1"></script></body></html>
'''


def _stable(o, nd=6):
    if isinstance(o, float):
        return round(o, nd)
    if isinstance(o, dict):
        return {k: _stable(v, nd) for k, v in o.items()}
    if isinstance(o, list):
        return [_stable(v, nd) for v in o]
    return o


def main():
    if '--fetch' in sys.argv:
        return fetch()
    if '--freeze' in sys.argv:
        return freeze()
    d = analyze()
    (DOCS / 'data/wind-farm-stations.json').write_text(json.dumps(_stable(d), indent=1, ensure_ascii=False) + '\n')
    (DOCS / 'assets/wind-farm-stations.svg').write_text(chart(d, True))
    (DOCS / 'assets/wind-farm-stations-mobile.svg').write_text(chart(d, False))
    (DOCS / 'wind-farm-stations.html').write_text(page(d))
    for k, g in d['groups'].items():
        print(k, {el: (g[f'{el}.year']['n'], round(g[f'{el}.year']['mean'], 3), round(g[f'{el}.year']['z'], 2)) for el in ELEMENTS})


if __name__ == '__main__':
    main()
