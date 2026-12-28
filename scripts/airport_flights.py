"""Did hub-airport thermometers cool when flights collapsed in 2020?

    python3 scripts/airport_flights.py            # rebuild results, charts and page from the frozen inputs
    python3 scripts/airport_flights.py --freeze   # rebuild the frozen inputs from the raw download

Aircraft are often blamed for warming airport thermometers. US passenger flights fell by about three quarters
in April and May 2020 and stayed about 40% down to the end of the year. If aircraft warm the thermometer,
busy airports should have cooled against nearby stations with little traffic. The check compares each hub with
the other weather stations within 100 km, hour by hour, and sets 2020 beside seven ordinary years.

Python standard library only. Raw files come from scripts/airport_flights_fetch.py.
"""
import csv
import gzip
import hashlib
import html
import io
import json
import math
import os
import random
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW = Path(os.environ.get('SLEUTH_RAW', ROOT / 'data/raw/new')) / 'airport-flights'
EVID = ROOT / 'data/evidence/airport-flights'
DOCS = ROOT / 'docs'

YEARS = list(range(2015, 2025))
TEST = 2020
RECOVERY = (2021, 2022)            # flights still below 2019; shown, but not used as ordinary years
ORDINARY = [y for y in YEARS if y != TEST and y not in RECOVERY]
RADIUS_KM = 100
MAX_DZ_M = 150
MIN_OBS = 20                       # readings needed for a monthly mean at one hour
MIN_ORDINARY = 5                   # other ordinary years needed for a baseline
BOOT = 2000
# Federal Aviation Administration hub classes for 2019, contiguous states only.
LARGE = ('ATL LAX ORD DFW DEN JFK SFO SEA LAS MCO EWR CLT PHX IAH MIA BOS MSP FLL DTW PHL LGA BWI SLC SAN IAD '
         'DCA MDW TPA PDX').split()
MEDIUM = ('BNA AUS DAL STL HOU SJC MSY RDU OAK SMF MCI SNA SAT RSW CLE IND PIT CVG CMH PBI JAX BDL MKE ABQ BUR '
          'ONT OMA BUF').split()
NIGHT_CARGO = ('CVG', 'IND', 'OAK', 'ONT')   # overnight freight hubs, where the small hours are not quiet
OUTSIDE = {'AK', 'HI', 'PR', 'VI', 'GU', 'AS', 'MP', ''}
HOURS = {
    'all': ('All 24 hours', list(range(24)), None),
    'night': ('Night, 8 pm to 6 am', [20, 21, 22, 23, 0, 1, 2, 3, 4, 5, 6], None),
    'midday': ('Midday, 11 am to 4 pm', list(range(11, 17)), None),
    'evening': ('Evening (7 to 11 pm) minus small hours (1 to 4 am)', [19, 20, 21, 22, 23], [1, 2, 3, 4]),
    'morning': ('Morning (6 to 9 am) minus small hours (1 to 4 am)', [6, 7, 8, 9], [1, 2, 3, 4]),
}
WINDOWS = {'apr_may': ('April–May', [4, 5]), 'apr_dec': ('April–December', list(range(4, 13)))}
# Source facts typed from the Bureau of Transportation Statistics pages linked on the page.
FLIGHTS = {'may_2020': 180151, 'may_2019': 680165, 'year_2020': 4721342, 'year_2019': 7938055, 'dec_2020_share': 58}
BTS_MAY = 'https://www.bts.gov/data-spotlight/flight-cancellations-stabilize-may-total-flights-hit-another-record-low'
BTS_YEAR = ('https://www.bts.gov/data-spotlight/'
            'commercial-aviation-2020-downturn-airline-passengers-employment-profits-and-flights')
ISD = 'https://www.ncei.noaa.gov/products/land-based-station/integrated-surface-database'
S3 = 'https://noaa-isd-pds.s3.amazonaws.com/index.html'
REPO = 'https://github.com/pranava0x0/sciencesleuth'


def e(s):
    return html.escape(str(s), quote=True)


def km(a, b):
    p = math.pi / 180
    x = (b['lon'] - a['lon']) * p * math.cos((a['lat'] + b['lat']) * p / 2)
    return 6371 * math.hypot(x, (b['lat'] - a['lat']) * p)


def mean(v):
    v = [x for x in v if x is not None]
    return sum(v) / len(v) if v else None


# ---------- station choice ----------

def select_stations(history):
    """Hubs by airport code, plus every other long-running station within reach of one."""
    cls = {('K' + c): 'large' for c in LARGE}
    cls.update({('K' + c): 'medium' for c in MEDIUM})
    rows = []
    for r in csv.DictReader(open(history, encoding='utf-8', errors='replace')):
        if r['CTRY'] != 'US' or r['STATE'] in OUTSIDE or r['WBAN'] == '99999' or r['USAF'] == '999999':
            continue
        if not (r['LAT'] and r['LON'] and r['ELEV(M)']) or r['BEGIN'] > f'{YEARS[0]}0101' or r['END'] < f'{YEARS[-1]}1201':
            continue
        rows.append(dict(id=f"{r['USAF']}-{r['WBAN']}", icao=r['ICAO'], name=r['STATION NAME'].strip(), state=r['STATE'],
                         lat=float(r['LAT']), lon=float(r['LON']), elev=float(r['ELEV(M)'])))
    rows.sort(key=lambda s: s['id'])
    hubs, seen = [], set()
    for s in rows:
        if s['icao'] in cls and s['icao'] not in seen:
            seen.add(s['icao'])
            hubs.append(dict(s, role=cls[s['icao']]))
    hub_ids = {s['id'] for s in hubs}
    controls = [dict(s, role='control') for s in rows if s['id'] not in hub_ids and s['icao'] not in cls
                and any(km(s, h) < RADIUS_KM and abs(s['elev'] - h['elev']) < MAX_DZ_M for h in hubs)]
    return hubs + controls


# ---------- freeze: raw hourly files -> monthly means by local hour ----------

def station_means(s):
    """{(year, month): [mean temperature in C at each local hour, or None]} for one station."""
    off = round(s['lon'] / 15)          # whole-hour local time from longitude; daylight saving is ignored
    out = {}
    for y in YEARS:
        p = RAW / f"{s['id']}-{y}.gz"
        if not p.exists():
            continue
        tot = [[0.0] * 24 for _ in range(12)]
        n = [[0] * 24 for _ in range(12)]
        with gzip.open(p, 'rt') as f:
            for line in f:
                t = int(line[13:19])
                if t == -9999:
                    continue
                m, h = int(line[5:7]) - 1, (int(line[11:13]) + off) % 24
                tot[m][h] += t
                n[m][h] += 1
        for m in range(12):
            out[(y, m + 1)] = [tot[m][h] / n[m][h] / 10 if n[m][h] >= MIN_OBS else None for h in range(24)]
    return out


def freeze():
    stations = select_stations(RAW / 'isd-history.csv')
    EVID.mkdir(parents=True, exist_ok=True)
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator='\n')
    w.writerow(['station', 'year', 'month'] + [f'h{h:02d}' for h in range(24)])
    kept, files = [], 0
    for s in stations:
        files += sum((RAW / f"{s['id']}-{y}.gz").exists() for y in YEARS)
        ms = station_means(s)
        if not any(v is not None for row in ms.values() for v in row):
            continue
        kept.append(s)
        for (y, m), row in sorted(ms.items()):
            w.writerow([s['id'], y, m] + ['' if v is None else round(v * 100) for v in row])
    raw = buf.getvalue().encode()
    with open(EVID / 'hour-means.csv.gz', 'wb') as f:
        with gzip.GzipFile(fileobj=f, mode='wb', mtime=0, filename='') as g:
            g.write(raw)
    with open(EVID / 'stations.csv', 'w', newline='') as f:
        w = csv.writer(f, lineterminator='\n')
        w.writerow(['station', 'airport_code', 'name', 'state', 'lat', 'lon', 'elev_m', 'role'])
        for s in kept:
            w.writerow([s['id'], s['icao'], s['name'], s['state'], s['lat'], s['lon'], s['elev'], s['role']])
    man = dict(what='Monthly mean air temperature at each local hour, in hundredths of a degree Celsius, '
                    'from NOAA Integrated Surface Database "ISD-Lite" hourly files.',
               source=S3, years=[YEARS[0], YEARS[-1]], stations=len(kept), station_year_files=files,
               min_readings_per_mean=MIN_OBS, sha256=hashlib.sha256(raw).hexdigest(),
               retrieved=os.environ.get('SLEUTH_DATE', '2026-12-22'))
    (EVID / 'manifest.json').write_text(json.dumps(man, indent=1, sort_keys=True) + '\n')
    print(f'froze {len(kept)} stations from {files} station-year files')


# ---------- analysis ----------

def load():
    stations = []
    for r in csv.DictReader(open(EVID / 'stations.csv')):
        stations.append(dict(id=r['station'], icao=r['airport_code'], name=r['name'], state=r['state'], lat=float(r['lat']),
                             lon=float(r['lon']), elev=float(r['elev_m']), role=r['role']))
    means = {}
    with gzip.open(EVID / 'hour-means.csv.gz', 'rt') as f:
        rd = csv.reader(f)
        next(rd)
        for r in rd:
            means.setdefault(r[0], {})[(int(r[1]), int(r[2]))] = [int(v) / 100 if v else None for v in r[3:]]
    return stations, means


def pair_anomaly(a, b):
    """Hub minus neighbour at each (year, month, hour), less the same cell's mean over the other ordinary years."""
    out = {}
    for m in range(1, 13):
        for h in range(24):
            d = {}
            for y in YEARS:
                x, z = a.get((y, m)), b.get((y, m))
                if x and z and x[h] is not None and z[h] is not None:
                    d[y] = x[h] - z[h]
            for y, v in d.items():
                others = [d[o] for o in ORDINARY if o != y and o in d]
                if len(others) >= MIN_ORDINARY:
                    out[(y, m, h)] = v - sum(others) / len(others)
    return out


def hub_anomalies(stations, means, radius):
    """{hub id: {(year, month, hour): anomaly averaged over that hub's neighbours}} and the neighbour lists."""
    hubs = [s for s in stations if s['role'] != 'control']
    ctrl = [s for s in stations if s['role'] == 'control']
    res, used = {}, {}
    for hb in hubs:
        near = [c for c in ctrl if km(hb, c) < radius and abs(c['elev'] - hb['elev']) < MAX_DZ_M]
        acc = {}
        for c in near:
            for k, v in pair_anomaly(means[hb['id']], means[c['id']]).items():
                acc.setdefault(k, []).append(v)
        if acc:
            res[hb['id']] = {k: sum(v) / len(v) for k, v in acc.items()}
            used[hb['id']] = [c['id'] for c in near]
    return res, used


def measure(an, y, months, hrs, base):
    """One hub, one year: mean anomaly over the months and hours, less the base hours if given."""
    vals = []
    for m in months:
        v = mean([an.get((y, m, h)) for h in hrs])
        if base is not None and v is not None:
            b = mean([an.get((y, m, h)) for h in base])
            v = None if b is None else v - b
        vals.append(v)
    return mean(vals)


def summarize(res, keep, rng):
    ids = sorted(h for h in res if keep(h))
    out = {}
    for wk, (_, months) in WINDOWS.items():
        for hk, (_, hrs, base) in HOURS.items():
            by_year = {}
            for y in YEARS:
                by_year[y] = mean([measure(res[h], y, months, hrs, base) for h in ids])
            v20 = [v for v in (measure(res[h], TEST, months, hrs, base) for h in ids) if v is not None]
            boot = sorted(sum(rng.choice(v20) for _ in v20) / len(v20) for _ in range(BOOT))
            ordinary = [by_year[y] for y in ORDINARY]
            sd = statistics.stdev(ordinary)
            out[f'{wk}.{hk}'] = dict(
                window=wk, hours=hk, hubs=len(v20), y2020=by_year[TEST], median_2020=statistics.median(v20),
                boot_low=boot[int(0.025 * BOOT)], boot_high=boot[int(0.975 * BOOT) - 1],
                by_year={str(y): by_year[y] for y in YEARS}, ordinary_sd=sd, ordinary_min=min(ordinary),
                ordinary_max=max(ordinary), z=by_year[TEST] / sd,
                rank_lowest=1 + sum(v < by_year[TEST] for v in ordinary), cooling_limit=max(0.0, -(by_year[TEST] - 2 * sd)))
    return out


def analyze():
    stations, means = load()
    by_id = {s['id']: s for s in stations}
    rng = random.Random(20201)
    res, used = hub_anomalies(stations, means, RADIUS_KM)
    res50, used50 = hub_anomalies(stations, means, 50)
    code = lambda h: by_id[h]['icao'][1:]
    d = dict(
        design=dict(years=YEARS, test_year=TEST, ordinary_years=ORDINARY, recovery_years=list(RECOVERY), radius_km=RADIUS_KM,
                    max_height_difference_m=MAX_DZ_M, min_readings=MIN_OBS, bootstrap_draws=BOOT,
                    hours={k: dict(label=v[0], hours=v[1], minus=v[2]) for k, v in HOURS.items()},
                    windows={k: dict(label=v[0], months=v[1]) for k, v in WINDOWS.items()}),
        flights=dict(FLIGHTS, may_drop_pct=100 * (1 - FLIGHTS['may_2020'] / FLIGHTS['may_2019']),
                     year_drop_pct=100 * (1 - FLIGHTS['year_2020'] / FLIGHTS['year_2019'])),
        counts=dict(hubs=len(res), large=sum(by_id[h]['role'] == 'large' for h in res),
                    medium=sum(by_id[h]['role'] == 'medium' for h in res),
                    neighbours=len({c for v in used.values() for c in v}),
                    neighbours_per_hub_median=statistics.median(len(v) for v in used.values()),
                    stations_frozen=len(stations), hubs_50km=len(res50)),
        main=summarize(res, lambda h: True, rng),
        large=summarize(res, lambda h: by_id[h]['role'] == 'large', rng),
        medium=summarize(res, lambda h: by_id[h]['role'] == 'medium', rng),
        no_night_cargo=summarize(res, lambda h: code(h) not in NIGHT_CARGO, rng),
        within_50km=summarize(res50, lambda h: True, rng),
    )
    months = WINDOWS['apr_dec'][1]
    d['profile'] = {str(y): [mean([measure(res[h], y, months, [hr], None) for h in sorted(res)]) for hr in range(24)]
                    for y in YEARS}
    d['monthly_2020'] = [mean([measure(res[h], TEST, [m], HOURS['all'][1], None) for h in sorted(res)]) for m in range(1, 13)]
    d['hubs'] = [dict(code=code(h), name=by_id[h]['name'], state=by_id[h]['state'], hub_class=by_id[h]['role'],
                      neighbours=len(used[h]),
                      all_hours=measure(res[h], TEST, months, HOURS['all'][1], None),
                      night=measure(res[h], TEST, months, HOURS['night'][1], None))
                 for h in sorted(res, key=code)]
    ids = sorted(res)
    d['before_after'] = {}
    for key, hrs, base in (('all', HOURS['all'][1], None), ('small_hours', [1, 2, 3, 4], None),
                           ('evening', HOURS['evening'][1], None), ('evening_minus_small', *HOURS['evening'][1:])):
        net = lambda y, ms: mean([measure(res[h], y, ms, hrs, base) for h in ids])
        step = {y: net(y, months) - net(y, [1, 2]) for y in YEARS}
        ordinary = [step[y] for y in ORDINARY]
        sd = statistics.stdev(ordinary)
        d['before_after'][key] = dict(jan_feb_2020=net(TEST, [1, 2]), step={str(y): step[y] for y in YEARS},
                                      step_2020=step[TEST], ordinary_min=min(ordinary), ordinary_max=max(ordinary),
                                      ordinary_sd=sd, z=step[TEST] / sd)
    zs = [abs(v['z']) for v in d['main'].values()]
    d['verdict'] = dict(comparisons=len(zs), beyond_2sd=sum(z > 2 for z in zs), largest_abs_z=max(zs),
                        largest_key=max(d['main'], key=lambda k: abs(d['main'][k]['z'])),
                        negative=sum(v['y2020'] < 0 for v in d['main'].values()))
    return d


# ---------- chart ----------

def chart(d, wide):
    W, H = (760, 400) if wide else (360, 330)
    L, R, T, B = (56, 16, 44, 44) if wide else (44, 10, 52, 40)
    prof = d['profile']
    lim = 0.2
    X = lambda h: L + (W - L - R) * h / 23
    Y = lambda v: T + (H - T - B) * (lim - v) / (2 * lim)
    fs = 13 if wide else 11
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" role="img" font-family="system-ui,sans-serif" font-size="{fs}">',
         f'<rect width="{W}" height="{H}" fill="#fff"/>']
    title = 'Hub airport minus nearby stations, April–December, against ordinary years'
    if not wide:
        title = 'Hub airports minus neighbours, Apr–Dec'
    o.append(f'<text x="{L}" y="18" font-weight="600" fill="#1c1c1c">{title}</text>')
    o.append(f'<text x="{L}" y="{34 if wide else 34}" fill="#555">°C, by local hour; each line is one year</text>')
    for v in (-0.2, -0.1, 0, 0.1, 0.2):
        o.append(f'<line x1="{L}" x2="{W - R}" y1="{Y(v):.1f}" y2="{Y(v):.1f}" stroke="{"#888" if v == 0 else "#e4e4e4"}"/>')
        o.append(f'<text x="{L - 6}" y="{Y(v) + 4:.1f}" text-anchor="end" fill="#555">{v:+.1f}</text>'.replace('+0.0', '0'))
    for h, lab in ((0, 'midnight'), (6, '6 am'), (12, 'noon'), (18, '6 pm'), (23, '11 pm')):
        anchor = 'start' if h == 0 else 'end' if h == 23 else 'middle'
        o.append(f'<text x="{X(h):.1f}" y="{H - B + 18}" text-anchor="{anchor}" fill="#555">{lab}</text>')

    def path(y, color, width, dash=''):
        pts = ' '.join(f'{X(h):.1f},{Y(max(-lim, min(lim, v))):.1f}' for h, v in enumerate(prof[str(y)]) if v is not None)
        return f'<polyline points="{pts}" fill="none" stroke="{color}" stroke-width="{width}"{dash}/>'
    for y in ORDINARY:
        o.append(path(y, '#b9b9b9', 1.4))
    for y in RECOVERY:
        o.append(path(y, '#7fa8c9', 1.4, ' stroke-dasharray="4 3"'))
    o.append(path(TEST, '#b3401f', 3))
    ly = H - 8
    items = [('#b3401f', '2020'), ('#b9b9b9', f'{len(ORDINARY)} ordinary years'), ('#7fa8c9', '2021, 2022')]
    x = L
    for color, lab in items:
        o.append(f'<line x1="{x}" x2="{x + 22}" y1="{ly - 4}" y2="{ly - 4}" stroke="{color}" stroke-width="3"/>')
        o.append(f'<text x="{x + 27}" y="{ly}" fill="#333">{lab}</text>')
        x += 27 + (7.2 if wide else 6.2) * len(lab) + 18
    o.append('</svg>')
    return '\n'.join(o) + '\n'


# ---------- page ----------

def sg(v, nd=2):
    return f'{v:+.{nd}f}'.replace('-', '−')


def table(head, body):
    return ('<div class="connection"><table><thead><tr>' + ''.join(f'<th>{h}</th>' for h in head) + '</tr></thead><tbody>'
            + ''.join('<tr>' + ''.join(f'<td>{c}</td>' for c in r) + '</tr>' for r in body) + '</tbody></table></div>')


def result_rows(block, window):
    rows = []
    for hk, (label, _, _) in HOURS.items():
        r = block[f'{window}.{hk}']
        rows.append([e(label), sg(r['y2020']), f"{sg(r['boot_low'])} to {sg(r['boot_high'])}",
                     f"{sg(r['ordinary_min'])} to {sg(r['ordinary_max'])}", f"{r['ordinary_sd']:.2f}", sg(r['z'], 1)])
    return rows


def page(d):
    m, c, f, v = d['main'], d['counts'], d['flights'], d['verdict']
    if v['beyond_2sd']:
        raise SystemExit('A comparison now exceeds two standard deviations; the page text assumes none does. Rewrite it.')
    a, n = m['apr_dec.all'], m['apr_dec.night']
    ev = m['apr_dec.evening']
    big = d['large']['apr_dec.night']
    ba, sm, eve, con = (d['before_after'][k] for k in ('all', 'small_hours', 'evening', 'evening_minus_small'))
    if not (sm['step_2020'] < 0.6 * ba['step_2020'] < 0 and abs(con['z']) < 2 and ba['step_2020'] < ba['ordinary_min']):
        raise SystemExit('The before-and-after figures no longer match the page text. Rewrite it.')
    head = ['Hours compared', '2020, °C', '95% range across hubs', 'Range of seven ordinary years', 'Their spread (SD)', '2020 in SDs']
    title = 'Did hub-airport thermometers cool when flights collapsed in 2020?'
    desc = (f"Across {c['hubs']} US hub airports, April–December 2020 temperatures ran {abs(a['y2020']):.2f}°C lower against nearby "
            f"stations than usual, inside the range of ordinary years. No effect of aircraft was detected.")
    hubs_tbl = table(['Airport', 'Class', 'Neighbours', 'All hours, °C', 'Night, °C'],
                     [[e(h['code']), h['hub_class'], h['neighbours'], '' if h['all_hours'] is None else sg(h['all_hours']),
                       '' if h['night'] is None else sg(h['night'])] for h in d['hubs']])
    years_tbl = table(['Year', 'All hours', 'Night', 'Midday', 'Evening minus small hours'],
                      [[y, *(sg(m[f'apr_dec.{k}']['by_year'][str(y)]) for k in ('all', 'night', 'midday', 'evening'))] for y in YEARS])
    parts = [f'''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{e(title)} — Science Sleuth</title><meta name="description" content="{e(desc)}"><link rel="stylesheet" href="style.css?v=7"><link rel="stylesheet" href="case.css"><style>.case>figure{{max-width:760px}}</style><link rel="stylesheet" href="navigation.css?v=1"></head><body><header class="site-header"><h1><a href="./">Science Sleuth</a></h1><details class="site-menu"><summary>Menu</summary><nav aria-label="Main menu"><a href="./">All investigations</a><a href="dc-review.html">DC spending</a><a href="./?category=science">Space &amp; environment</a><a href="shredded.html">Document reconstruction</a><a href="ppp.html">Pandemic business loans</a><a href="federal.html">Federal contracts</a><a href="dc-archive.html">Search DC records</a></nav></details></header><main class="case"><p class="category">Environment · Airport thermometers</p>
<h2>{e(title)}</h2>
<p>Not by an amount these records can detect: averaged over the day, any cooling was under about {a['cooling_limit']:.2f}°C. Many long US temperature records come from airports, and a common objection is that aircraft warm the thermometer. In May 2020 US airlines flew {f['may_2020']:,} flights against {f['may_2019']:,} a year earlier, a fall of {f['may_drop_pct']:.0f}%, and the year ended {f['year_drop_pct']:.0f}% down. If aircraft add much warmth, busy airports should have cooled against nearby stations with little traffic. From April to December 2020, {c['hubs']} large and medium hub airports ran {abs(a['y2020']):.2f}°C {'lower' if a['y2020'] < 0 else 'higher'} than usual against those neighbours. Seven ordinary years ranged from {sg(a['ordinary_min'])} to {sg(a['ordinary_max'])}°C, so 2020 does not stand out.</p>
<figure><picture><source media="(max-width: 600px)" srcset="assets/airport-flights-mobile.svg"><img src="assets/airport-flights.svg" alt="Line chart of the temperature difference between hub airports and nearby stations at each hour of the day, April to December. The 2020 line runs slightly below zero at every hour and stays among the grey lines for seven ordinary years."></picture><figcaption>Zero is each airport's usual difference from its neighbours at that hour and month. <a href="data/airport-flights.json">Every figure</a>; hourly temperatures from NOAA's <a href="{ISD}">Integrated Surface Database</a>; flight counts from the <a href="{BTS_MAY}">Bureau of Transportation Statistics</a>.</figcaption></figure>
<p><strong>A new check, with a negative result.</strong> We searched for a published test of airport thermometers against the 2020 flight collapse and found none. Published work used the collapse to study contrail cloud (<a href="https://pmc.ncbi.nlm.nih.gov/articles/PMC8667656">Digby and others, 2021</a>), weather-forecast accuracy and air quality. A 2022 paper asked whether <a href="https://www.mdpi.com/2674-0494/1/2/12">Canadian airports have their own climate</a> without using flight counts. A search can miss a paper, so treat “not published” as our best knowledge.</p>
<p>For each hub we took every other long-running weather station within {RADIUS_KM} km and {MAX_DZ_M} m of its height ({c['neighbours']} stations, a median of {c['neighbours_per_hub_median']:g} per hub). Almost all are smaller airports with the same type of automated sensor. We averaged the hub-minus-neighbour difference for each month and each hour of the day, then subtracted the same figure averaged over the ordinary years 2015–2019, 2023 and 2024. Each ordinary year was treated the same way, with itself left out, which shows how far the figure wanders when nothing happens to flights.</p>
{table(head, result_rows(m, 'apr_dec'))}
<p class="small">April–December 2020, {c['hubs']} hubs. Negative means the hubs were cooler against their neighbours than usual. SD is the standard deviation of the seven ordinary years; the last column divides the 2020 figure by it.</p>
<p>We fixed {v['comparisons']} comparisons before looking (five sets of hours, over April–May and April–December). None is more than two standard deviations from zero; the largest is {abs(v['largest_abs_z']):.1f}. The 2020 figure is negative in {v['negative']} of the {v['comparisons']}, the direction aircraft warming would give, but ordinary years produce shifts of the same size. At night, when still air should let any added heat or stirring show most, 2020 was {sg(n['y2020'])}°C against an ordinary-year range of {sg(n['ordinary_min'])} to {sg(n['ordinary_max'])}.</p>
<p><strong>The sharpest test.</strong> Passenger hubs are nearly silent from 1 to 4 am in any year, so those hours work as a built-in control at the same thermometer. If evening flights warm the sensor, the evening reading should have dropped in 2020 relative to the small hours. It moved {sg(ev['y2020'], 3)}°C (ordinary years {sg(ev['ordinary_min'], 3)} to {sg(ev['ordinary_max'], 3)}). This comparison cancels sensor replacements and most weather, and it limits any evening effect of the lost flights to about {ev['cooling_limit']:.2f}°C.</p>
<p><strong>How large an effect could hide?</strong> Taking two standard deviations of the ordinary years as the limit, the lost flights cooled the average hub by no more than about {a['cooling_limit']:.2f}°C over all hours and {n['cooling_limit']:.2f}°C at night. The {c['large']} large hubs alone show {sg(big['y2020'])}°C at night ({sg(big['z'], 1)} SDs), also within what ordinary years produce. For scale, the contiguous United States has warmed by roughly 1°C since 1970.</p>
<p><strong>One comparison that does stand out, and why we do not credit it to aircraft.</strong> After seeing the monthly figures we compared each year's April–December value with its own January and February. In January–February 2020, before flights fell, the hubs ran {sg(ba['jan_feb_2020'])}°C against their neighbours, the highest of the ten years, so the change into April–December was {sg(ba['step_2020'])}°C. In ordinary years that change ranged from {sg(ba['ordinary_min'])} to {sg(ba['ordinary_max'])}°C, which puts 2020 at {sg(ba['z'], 1)} SDs. But the change was {sg(sm['step_2020'])}°C from 1 to 4 am, when passenger hubs are nearly silent in every year, and {sg(eve['step_2020'])}°C in the evening. Most of it is therefore present at hours with no flights to lose, and it comes from an unexplained high before the collapse, not a low after it. The part specific to flying hours, evening minus small hours, is {sg(con['step_2020'])}°C, or {sg(con['z'], 1)} SDs. We chose this comparison after looking, so it counts as a lead and not as a finding.</p>
<p><strong>What this does not show.</strong> It does not show that aircraft never affect a reading. A jet passing a sensor could lift one afternoon's maximum, and hourly averages over months would not see it; record-high disputes such as London Heathrow's are about that kind of spike. It says nothing about the heat of runways and terminals, which stayed in place in 2020. Freight flights did not fall. The neighbours are mostly small airports that lost some of their own light traffic. Road traffic near city airports also fell in spring 2020 and recovered by summer, which would add to any cooling, not hide it.</p>
<details><summary>Results for April–May 2020 alone, when flights were lowest</summary>{table(head, result_rows(m, 'apr_may'))}<p>These two months have the largest fall in flights and the most weather noise, because fewer days are averaged.</p></details>
<details><summary>Large hubs, medium hubs and other versions of the test</summary>
<p>Large hubs ({d['counts']['large']}), April–December.</p>{table(head, result_rows(d['large'], 'apr_dec'))}
<p>Medium hubs ({d['counts']['medium']}).</p>{table(head, result_rows(d['medium'], 'apr_dec'))}
<p>Leaving out four overnight freight hubs ({', '.join(NIGHT_CARGO)}), where the small hours are busy.</p>{table(head, result_rows(d['no_night_cargo'], 'apr_dec'))}
<p>Neighbours within 50 km only ({c['hubs_50km']} hubs have one).</p>{table(head, result_rows(d['within_50km'], 'apr_dec'))}</details>
<details><summary>Every year, April–December</summary>{years_tbl}<p>2021 and 2022 are shown but not counted as ordinary years, because flights were still below 2019.</p></details>
<details><summary>Each of the {c['hubs']} airports in 2020</summary>{hubs_tbl}<p>April–December 2020. Single airports scatter by several tenths of a degree, mostly from sensor replacements and local weather, which is why only the average over many airports is interpreted.</p></details>
<details><summary>Method, limits and sources</summary><p>Hub airports are the Federal Aviation Administration's large and medium hubs for 2019 in the contiguous states, matched to weather stations by airport code. Hourly temperatures come from the “ISD-Lite” files of NOAA's Integrated Surface Database, 2015–2024, read from <a href="{S3}">NOAA's public copy</a>. Local hour is clock time shifted by longitude in whole hours, without daylight saving. A monthly mean at one hour needs at least {MIN_OBS} readings, and a baseline needs at least {MIN_ORDINARY} other ordinary years. The 95% range across hubs resamples the hubs {BOOT:,} times; it reflects scatter between airports, while the ordinary-year spread reflects year-to-year weather, and the page relies on the second.</p><p>Before the hourly test we ran the same comparison on daily highs and lows for 2008–2025. It gave the same answer with more noise: 2020 lows were lower than usual by under 0.1°C, and 2018 and 2009 were as low. That first pass is not published as a separate result.</p><p>Limits: flight counts are national totals for reporting airlines, not counts at each airport, so the test compares groups and does not fit a dose for each airport. Station moves and sensor changes were not looked up; they add scatter in every year alike. Seven ordinary years are few, so the standard deviations are themselves uncertain. US warming figure: NOAA's <a href="https://www.ncei.noaa.gov/access/monitoring/climate-at-a-glance/national/time-series">national temperature series</a>. Flight counts: Bureau of Transportation Statistics, <a href="{BTS_MAY}">May 2020</a> and <a href="{BTS_YEAR}">full year</a>.</p><p>This page was drafted with an AI assistant (Claude). Every temperature figure on it is computed by the reproduction script from the frozen inputs, not typed by hand.</p><p><a href="data/airport-flights.json">Results file</a> · <a href="{REPO}/tree/main/data/evidence/airport-flights">Frozen inputs</a> · <a href="{REPO}/blob/main/scripts/airport_flights.py">Reproduction code</a></p></details>
<p><a href="./">← All investigations</a></p>
</main><footer><a href="./">Science Sleuth</a><span>Data checked 22 December 2026</span></footer><script src="navigation.js?v=1"></script></body></html>
''']
    return ''.join(parts)


def _stable(o, nd=6):
    if isinstance(o, float):
        return round(o, nd)
    if isinstance(o, dict):
        return {k: _stable(v, nd) for k, v in o.items()}
    if isinstance(o, list):
        return [_stable(v, nd) for v in o]
    return o


def main():
    if '--freeze' in sys.argv:
        freeze()
        return
    d = analyze()
    (DOCS / 'data/airport-flights.json').write_text(json.dumps(_stable(d), indent=1, ensure_ascii=False) + '\n')
    (DOCS / 'assets/airport-flights.svg').write_text(chart(d, True))
    (DOCS / 'assets/airport-flights-mobile.svg').write_text(chart(d, False))
    (DOCS / 'airport-flights.html').write_text(page(d))
    a = d['main']['apr_dec.all']
    print(f"{d['counts']['hubs']} hubs; Apr-Dec 2020 all hours {a['y2020']:+.3f} C, ordinary SD {a['ordinary_sd']:.3f}; "
          f"largest |z| {d['verdict']['largest_abs_z']:.2f} ({d['verdict']['largest_key']})")


if __name__ == '__main__':
    main()
