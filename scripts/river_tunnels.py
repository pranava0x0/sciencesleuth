"""Did low-oxygen days in the Anacostia River fall after DC Water's sewer tunnels opened?

Builds docs/data/river-tunnels.json, two chart SVGs and docs/river-tunnels.html from the
compact inputs kept in data/evidence/river-tunnels/.

    python3 scripts/river_tunnels.py            # rebuild outputs from the frozen inputs
    python3 scripts/river_tunnels.py --freeze   # rebuild the frozen inputs from raw downloads first

--freeze reads the files saved by scripts/river_tunnels_fetch.py (set SLEUTH_RAW to the folder
that holds river-tunnels/). Follow-up to docs/river-oxygen.html, which counted low-oxygen days at
the Northeast Branch gauge and did not test the tunnels. Python standard library only.
"""
import csv
import hashlib
import html
import json
import math
import os
import random
import re
import statistics
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW = Path(os.environ.get('SLEUTH_RAW', ROOT / 'data/raw/new')) / 'river-tunnels'
EVID = ROOT / 'data/evidence/river-tunnels'
DOCS = ROOT / 'docs'

ART_DATE, NEBT_DATE = '2018-03-28', '2023-09-15'
ART_URL = 'https://www.dcwater.com/whats-going-on/news/dc-water-delivers-cleaner-anacostia-river-opening-first-leg-massive-tunnel'
NEBT_URL = 'https://www.dcwater.com/projects/northeast-boundary-tunnel-project-0'
PRT_URL = 'https://www.dcwater.com/projects/potomac-river-tunnel-project'
USGS_RIVERDALE = 'https://waterdata.usgs.gov/monitoring-location/USGS-01649500/'
USGS_BOATRAMP = 'https://waterdata.usgs.gov/monitoring-location/USGS-01651812/'
USGS_BUZZARD = 'https://waterdata.usgs.gov/monitoring-location/USGS-01651827/'
WQP_URL = 'https://www.waterqualitydata.us/'
COMAR = 'https://dsd.maryland.gov/regulations/Pages/26.08.02.03-3.aspx'
NOAA_URL = 'https://www.ncei.noaa.gov/access/services/data/v1?dataset=daily-summaries&stations=USW00013743'
CRITERION = 5.0
SUMMER = (6, 7, 8, 9)
ANACOSTIA = ['ANA01', 'ANA05', 'ANA08', 'ANA11', 'ANA14', 'ANA19', 'ANA21', 'ANA24', 'ANA29', 'ANA30']
POTOMAC = ['PMS21', 'PMS29']
MIN_READINGS = {'anacostia': 25, 'potomac': 6}
MIN_DAYS = 90
PRE_END = 2017
SEED = 20261221
T975 = {1: 12.706, 2: 4.303, 3: 3.182, 4: 2.776, 5: 2.571, 6: 2.447, 7: 2.365, 8: 2.306, 9: 2.262, 10: 2.228,
        11: 2.201, 12: 2.179, 13: 2.160, 14: 2.145, 15: 2.131, 16: 2.120, 17: 2.110, 18: 2.101, 19: 2.093, 20: 2.086}


def e(s):
    return html.escape(str(s))


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


# ------------------------------------------------------------ freeze

def usgs_series(path):
    j = json.loads(Path(path).read_text())
    ts = j['value']['timeSeries']
    assert len(ts) == 1, path
    nodata = float(ts[0]['variable']['noDataValue'])
    out = []
    for v in ts[0]['values'][0]['value']:
        x = float(v['value'])
        if x != nodata:
            out.append((v['dateTime'], x, tuple(v['qualifiers'])))
    return out


def day_table(readings, first, last):
    """Daily oxygen summary from approved 15-minute (or finer) readings.

    A reading counts when it is approved and carries no other qualifier. An hour counts when it holds at
    least 75 percent of the readings the sensor normally gives in an hour that year. Each day: the number of
    hours present, the lowest single reading, and whether two hours in a row had medians below 5 mg/L
    (the earlier page's low-oxygen day).
    """
    usable = [(t, x) for t, x, q in readings if q == ('A',) and first <= t[:10] <= last and int(t[5:7]) in range(4, 11)]
    byhour = defaultdict(list)
    for t, x in usable:
        byhour[(t[:10], int(t[11:13]))].append(x)
    counts = Counter(len(v) for k, v in byhour.items() if int(k[0][5:7]) in SUMMER)
    expected = max(counts.items(), key=lambda kv: (kv[1], kv[0]))[0]
    need = math.ceil(.75 * expected)
    med = {k: statistics.median(v) for k, v in byhour.items() if len(v) >= need}
    morning = defaultdict(list)
    for t, x in usable:
        if t[11:13] in ('10', '11'):
            morning[t[:10]].append(x)
    days = defaultdict(lambda: {'hours': 0, 'min': None, 'low2': 0, 'am': None})
    for d, v in morning.items():
        if len(v) >= 2 * need:
            days[d]['am'] = statistics.median(v)
    for (d, h), v in byhour.items():
        r = days[d]
        r['min'] = min(v) if r['min'] is None else min(r['min'], min(v))
    for (d, h), m in med.items():
        days[d]['hours'] += 1
        if m < CRITERION and med.get((d, h + 1), 99) < CRITERION:
            days[d]['low2'] = 1
    return days, expected, need


def freeze():
    EVID.mkdir(parents=True, exist_ok=True)
    # 1. Riverdale (non-tidal Northeast Branch) daily oxygen summaries, June-September 2008-2025
    rows, cadence = [], []
    for y in range(2008, 2026):
        days, exp, need = day_table(usgs_series(RAW / f'iv-01649500-00300-{y}.json'), f'{y}-06-01', f'{y}-09-30')
        for d in sorted(days):
            if int(d[5:7]) in SUMMER:
                r = days[d]
                rows.append([d, r['hours'], f"{r['min']:.2f}", r['low2'], '' if r['am'] is None else f"{r['am']:.2f}"])
        cadence.append(dict(year=y, readings_per_hour=exp, needed=need))
    write_csv(EVID / 'riverdale-days.csv', ['date', 'hours', 'min_reading_mg_l', 'low_2h', 'median_10_to_12_mg_l'], rows)
    # 2. The one continuous oxygen monitor in the tidal Anacostia
    readings = usgs_series(RAW / 'iv-01651812-00300.json')
    quals = Counter(q for _, _, q in readings)
    days, exp, need = day_table(readings, '2023-04-01', '2025-12-31')
    write_csv(EVID / 'tidal-boat-ramp-days.csv', ['date', 'hours', 'min_reading_mg_l', 'low_2h', 'median_10_to_12_mg_l'],
              [[d, days[d]['hours'], f"{days[d]['min']:.2f}", days[d]['low2'], '' if days[d]['am'] is None else f"{days[d]['am']:.2f}"] for d in sorted(days)])
    # 3. Weather and flow, June-September 2000-2025
    def dv(name):
        j = json.loads((RAW / name).read_text())
        ts = j['value']['timeSeries']
        assert len(ts) == 1
        return {v['dateTime'][:10]: float(v['value']) for v in ts[0]['values'][0]['value'] if float(v['value']) > -999}
    ne, wt = dv('dv-01649500-00060.json'), dv('dv-01649500-00010.json')
    noaa = {r['DATE']: r for r in json.loads((RAW / 'noaa-dca-daily-2000-2025.json').read_text())}
    rows = []
    for d in sorted(set(ne) | set(wt) | set(noaa)):
        if int(d[5:7]) in SUMMER and '2000' <= d[:4] <= '2025':
            n = noaa.get(d, {})
            rows.append([d, ne.get(d, ''), wt.get(d, ''), n.get('TMAX', ''), n.get('TMIN', ''), n.get('PRCP', '')])
    write_csv(EVID / 'weather-days.csv', ['date', 'ne_branch_cfs', 'ne_water_c', 'dca_tmax_c', 'dca_tmin_c', 'dca_prcp_mm'], rows)
    # 4. Discrete oxygen readings, tidal Anacostia and tidal Potomac (DOEE through the Water Quality Portal)
    sd = defaultdict(lambda: {'surf': [], 'all': []})
    stats = Counter()
    times = []
    for r in csv.DictReader(open(RAW / 'wqp-tidal-do.csv', newline='')):
        if r['OrganizationIdentifier'] != 'DOEE' or not r['ResultMeasureValue']:
            continue
        st = r['MonitoringLocationIdentifier'].replace('DOEE-', '')
        group = 'anacostia' if st in ANACOSTIA else 'potomac' if st in POTOMAC else None
        if not group:
            continue
        stats['doee_rows_selected_stations'] += 1
        d = r['ActivityStartDate']
        if int(d[5:7]) not in SUMMER:
            continue
        m = re.match(r'^[A-Z0-9-]+\s*_\d{6}(?:_+([\d.]+))?', r['ActivityIdentifier'])
        if not m:
            stats['no_depth_in_id'] += 1
            continue
        depth = 0.0 if m.group(1) is None else float(m.group(1))
        x = float(r['ResultMeasureValue'])
        if depth <= .5 and r['ActivityStartTime/Time']:
            times.append(int(r['ActivityStartTime/Time'][:2]) + int(r['ActivityStartTime/Time'][3:5]) / 60)
        k = (group, st, d)
        sd[k]['all'].append(x)
        if depth <= .5:
            sd[k]['surf'].append(x)
    rows = [[g, st, d, f"{min(v['surf']):.2f}", f"{min(v['all']):.2f}"] for (g, st, d), v in sorted(sd.items()) if v['surf']]
    write_csv(EVID / 'grab-oxygen.csv', ['group', 'station', 'date', 'surface_min_mg_l', 'any_depth_min_mg_l'], rows)
    # 5. Source facts that are not tables
    cat = {}
    for s in ('01651827', '01651812'):
        lines = [l.split('\t') for l in (RAW / f'site-catalog-{s}.rdb').read_text().splitlines() if l and not l.startswith('#')]
        h, body = lines[0], [x for x in lines[2:] if len(x) == len(lines[0])]
        ix = {k: i for i, k in enumerate(h)}
        cat[s] = dict(name=body[0][ix['station_nm']], oxygen_series=sorted({(x[ix['data_type_cd']], x[ix['begin_date']], x[ix['end_date']]) for x in body if x[ix['parm_cd']] == '00300'}),
                      parameters=sorted({x[ix['parm_cd']] for x in body if x[ix['parm_cd']] and x[ix['data_type_cd']] in ('uv', 'dv', 'iv')}))
    def text(name):
        t = (RAW / name).read_text(errors='ignore')
        t = re.sub(r'(?s)<(script|style).*?</\1>', '', t)
        return html.unescape(re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', t)))
    art, nebt, prt = text('dcwater-art-opening-2018.html'), text('dcwater-nebt-project.html'), text('dcwater-potomac-tunnel-project.html')
    def sent(t, key):
        m = re.search(r'[^.]*' + re.escape(key) + r'[^.]*\.', t)
        assert m, key
        return m.group(0).strip()
    quotes = dict(
        art_date=re.search(r'delivers a cleaner Anacostia River by opening first leg of massive tunnel system (March 28, 2018)', art).group(1),
        art_commissioned=re.search(r'Today, the District of Columbia Water and Sewer Authority \(DC Water\) commissioned its 7-mile-long tunnel segment[^.]*\.', art).group(0),
        art_80=sent(art, 'Combined with the new 225'),
        art_next=sent(art, 'complete tunnel system will capture 98 percent'),
        nebt_operation=sent(nebt, 'was placed in operation on'),
        nebt_98=sent(nebt, '98% reduction'),
        prt_2030=sent(prt, 'completed in 2030'))
    (EVID / 'sources.json').write_text(json.dumps(dict(
        quotes=quotes, catalog=cat,
        dcwater_page_sha256=dict(art=sha(RAW / 'dcwater-art-opening-2018.html'), nebt=sha(RAW / 'dcwater-nebt-project.html'), prt=sha(RAW / 'dcwater-potomac-tunnel-project.html')),
        tidal_continuous=dict(site='01651812', qualifier_counts={'/'.join(k): v for k, v in sorted(quals.items())}, readings=len(readings),
                              first=readings[0][0], last=readings[-1][0], readings_per_hour=exp, needed_per_hour=need),
        riverdale_cadence=cadence, grab_stats=dict(stats, median_start_hour=round(statistics.median(times), 2), earliest_start_hour=round(min(times), 2), latest_start_hour=round(max(times), 2)),
        raw_sha256={p.name: sha(p) for p in sorted(RAW.glob('*')) if p.is_file() and p.name != 'manifest.json'}), indent=1) + '\n')


def write_csv(path, head, rows):
    with open(path, 'w', newline='') as f:
        w = csv.writer(f, lineterminator='\n')
        w.writerow(head)
        w.writerows(rows)


def read_csv(path):
    return list(csv.DictReader(open(path, newline='')))


# ------------------------------------------------------------ analysis

def ols(rows, ys):
    """Least squares with an intercept. Returns coefficients, inverse of X'X, residual variance, df, R squared."""
    X = [[1.0] + list(r) for r in rows]
    p = len(X[0])
    A = [[sum(x[i] * x[j] for x in X) for j in range(p)] for i in range(p)]
    b = [sum(x[i] * y for x, y in zip(X, ys)) for i in range(p)]
    M = [A[i][:] + [1.0 if i == j else 0.0 for j in range(p)] for i in range(p)]
    for c in range(p):
        piv = max(range(c, p), key=lambda r: abs(M[r][c]))
        M[c], M[piv] = M[piv], M[c]
        d = M[c][c]
        M[c] = [v / d for v in M[c]]
        for r in range(p):
            if r != c:
                f = M[r][c]
                M[r] = [v - f * w for v, w in zip(M[r], M[c])]
    inv = [row[p:] for row in M]
    beta = [sum(inv[i][j] * b[j] for j in range(p)) for i in range(p)]
    fit = [sum(bb * xx for bb, xx in zip(beta, x)) for x in X]
    sse = sum((y - f) ** 2 for y, f in zip(ys, fit))
    my = sum(ys) / len(ys)
    sst = sum((y - my) ** 2 for y in ys)
    df = len(ys) - p
    return dict(beta=beta, inv=inv, s2=sse / df, df=df, r2=1 - sse / sst if sst else 0.0, n=len(ys))


def predict(m, x):
    v = [1.0] + list(x)
    mean = sum(b * a for b, a in zip(m['beta'], v))
    q = sum(v[i] * m['inv'][i][j] * v[j] for i in range(len(v)) for j in range(len(v)))
    half = T975.get(m['df'], 1.96) * math.sqrt(m['s2'] * (1 + q))
    return mean, half


def mean(v):
    v = list(v)
    return sum(v) / len(v) if v else None


def r4(x):
    return None if x is None else round(x, 4)


def load():
    riv = defaultdict(lambda: dict(eligible=0, low2=0, low_instant=0, days=0))
    for r in read_csv(EVID / 'riverdale-days.csv'):
        y = int(r['date'][:4])
        c = riv[y]
        c['days'] += 1
        if int(r['hours']) == 24:
            c['eligible'] += 1
            c['low2'] += int(r['low_2h'])
            c['low_instant'] += float(r['min_reading_mg_l']) < CRITERION
    grab = defaultdict(lambda: dict(n=0, low=0, dates=set(), stations=set(), low_any=0, any_n=0))
    for r in read_csv(EVID / 'grab-oxygen.csv'):
        c = grab[(r['group'], int(r['date'][:4]))]
        c['n'] += 1
        c['low'] += float(r['surface_min_mg_l']) < CRITERION
        c['low_any'] += float(r['any_depth_min_mg_l']) < CRITERION
        c['dates'].add(r['date'])
        c['stations'].add(r['station'])
    wx = defaultdict(lambda: defaultdict(list))
    for r in read_csv(EVID / 'weather-days.csv'):
        y = int(r['date'][:4])
        for k, v in r.items():
            if k != 'date' and v != '':
                wx[y][k].append(float(v))
        if r['dca_tmax_c'] != '' and r['dca_tmin_c'] != '':
            wx[y]['dca_tmean_c'].append((float(r['dca_tmax_c']) + float(r['dca_tmin_c'])) / 2)
    weather = {}
    for y, a in wx.items():
        w = {}
        if len(a['ne_water_c']) >= 100:
            w['water_c'] = mean(a['ne_water_c'])
        if len(a['ne_branch_cfs']) >= 100:
            w['ln_ne'] = math.log(mean(a['ne_branch_cfs']))
            w['ne_cfs'] = mean(a['ne_branch_cfs'])
        if len(a['dca_tmean_c']) >= 100:
            w['air_c'] = mean(a['dca_tmean_c'])
        if len(a['dca_prcp_mm']) >= 100:
            w['rain_mm'] = sum(a['dca_prcp_mm'])
        weather[y] = w
    tidal = [r for r in read_csv(EVID / 'tidal-boat-ramp-days.csv')]
    return riv, grab, weather, tidal


def build_series(riv, grab):
    s = {}
    for g in ('anacostia', 'potomac'):
        s[g] = {y: dict(n=c['n'], low=c['low'], visits=len(c['dates']), stations=len(c['stations']), value=c['low'] / c['n'],
                        covered=c['n'] >= MIN_READINGS[g]) for (gg, y), c in grab.items() if gg == g}
    s['riverdale'] = {y: dict(n=c['eligible'], low=c['low2'], value=c['low2'] / c['eligible'] if c['eligible'] else None,
                              instant=c['low_instant'], covered=c['eligible'] >= MIN_DAYS) for y, c in riv.items()}
    return s


def fit_series(series, weather, kind, tkey, fkey, label):
    """Fit on covered summers through 2017, then compare predicted with observed for covered later summers."""
    ok = lambda y: weather.get(y, {}).get(tkey) is not None and weather.get(y, {}).get(fkey) is not None
    pre = sorted(y for y, v in series.items() if y <= PRE_END and v['covered'] and ok(y))
    m = ols([[weather[y][tkey], weather[y][fkey]] for y in pre], [series[y]['value'] for y in pre])
    rows = []
    for y in sorted(series):
        v = series[y]
        if y > PRE_END and v['covered'] and ok(y):
            p, h = predict(m, [weather[y][tkey], weather[y][fkey]])
            rows.append(dict(year=y, observed=r4(v['value']), predicted=r4(p), low=r4(max(0.0, p - h)), high=r4(min(1.0, p + h)), residual=r4(v['value'] - p),
                             outside=bool(v['value'] < p - h or v['value'] > p + h)))
    return dict(label=label, kind=kind, predictors=[tkey, fkey], fit_years=pre, n_fit=len(pre), r2=r4(m['r2']), residual_sd=r4(math.sqrt(m['s2'])),
                coefficients=[r4(b) for b in m['beta']], rows=rows, _m=m)


def period(rows, a, b):
    return [r for r in rows if a <= r['year'] <= b]


def analyze():
    riv, grab, weather, tidal = load()
    series = build_series(riv, grab)
    periods = dict(before=(2000, PRE_END), art=(2018, 2023), nebt=(2024, 2025))
    out = dict(title='Did low-oxygen days in the Anacostia River fall after DC Water’s sewer tunnels opened?')
    out['tunnels'] = dict(
        anacostia_river_tunnel=dict(opened=ART_DATE, url=ART_URL, note=None),
        northeast_boundary_tunnel=dict(opened=NEBT_DATE, url=NEBT_URL, note=None),
        potomac_river_tunnel=dict(completion='2030', url=PRT_URL))
    src = json.loads((EVID / 'sources.json').read_text())
    out['tunnels']['quotes'] = src['quotes']
    # yearly table
    yearly = []
    for y in range(2000, 2026):
        row = dict(year=y, weather={k: r4(v) for k, v in sorted(weather.get(y, {}).items())})
        for g in ('anacostia', 'potomac'):
            v = series[g].get(y)
            row[g] = None if v is None else dict(readings=v['n'], low=v['low'], visits=v['visits'], stations=v['stations'], share=r4(v['value']), covered=v['covered'])
        v = series['riverdale'].get(y)
        row['riverdale'] = None if v is None else dict(complete_days=v['n'], low_2h_days=v['low'], low_instant_days=v['instant'],
                                                         share_2h=r4(v['value']), covered=v['covered'])
        yearly.append(row)
    out['yearly'] = yearly
    # models
    models = {}
    models['anacostia'] = fit_series(series['anacostia'], weather, 'anacostia', 'water_c', 'ln_ne', 'water temperature and flow')
    models['anacostia_air'] = fit_series(series['anacostia'], weather, 'anacostia', 'air_c', 'rain_mm', 'air temperature and rainfall')
    models['riverdale'] = fit_series(series['riverdale'], weather, 'riverdale', 'water_c', 'ln_ne', 'riverdale')
    # period summaries (equal weight per covered summer)
    summ = {}
    for g in ('anacostia', 'potomac', 'riverdale'):
        d = {}
        for name, (a, b) in periods.items():
            ys = [y for y in range(a, b + 1) if y in series[g] and series[g][y]['covered']]
            d[name] = dict(years=ys, mean_share=r4(mean(series[g][y]['value'] for y in ys)))
        if g == 'potomac':
            summ[g] = d
            continue
        for name in ('art', 'nebt'):
            rr = period(models[g]['rows'], *periods[name])
            d[name]['mean_predicted'] = r4(mean(r['predicted'] for r in rr))
            d[name]['mean_residual'] = r4(mean(r['residual'] for r in rr))
            d[name]['years_outside_interval'] = [r['year'] for r in rr if r['outside']]
        summ[g] = d
    out['periods'] = summ
    # before-and-after against the control: mean of yearly (Anacostia minus Potomac) differences, bootstrap by year
    both = {y for y in series['anacostia'] if series['anacostia'][y]['covered'] and y in series['potomac'] and series['potomac'][y]['covered']}
    diff = {y: series['anacostia'][y]['value'] - series['potomac'][y]['value'] for y in both}
    rng = random.Random(SEED)
    did = {}
    pre_y = sorted(y for y in diff if y <= PRE_END)
    for name in ('art', 'nebt'):
        post_y = sorted(y for y in diff if periods[name][0] <= y <= periods[name][1])
        est = mean(diff[y] for y in post_y) - mean(diff[y] for y in pre_y)
        boots = sorted(mean(diff[rng.choice(post_y)] for _ in post_y) - mean(diff[rng.choice(pre_y)] for _ in pre_y) for _ in range(10000))
        did[name] = dict(pre_years=pre_y, post_years=post_y, pre_mean_gap=r4(mean(diff[y] for y in pre_y)), post_mean_gap=r4(mean(diff[y] for y in post_y)),
                         change_in_gap=r4(est), boot95=[r4(boots[249]), r4(boots[9749])], boot_reps=10000, seed=SEED)
    out['control_comparison'] = did
    # pre-2018 trend in the Anacostia share, the check on whether a fall was already under way
    ys = [y for y in pre_y]
    mt = ols([[y - 2000] for y in ys], [series['anacostia'][y]['value'] for y in ys])
    se = math.sqrt(mt['s2'] * mt['inv'][1][1])
    out['pre_trend'] = dict(years=ys, slope_per_year=r4(mt['beta'][1]), se=r4(se), df=mt['df'])
    out['models'] = {k: {kk: vv for kk, vv in v.items() if kk != '_m'} for k, v in models.items()}
    # tidal continuous monitor
    days = [dict(date=r['date'], hours=int(r['hours']), min=float(r['min_reading_mg_l']), low2=int(r['low_2h']),
                 am=float(r['median_10_to_12_mg_l']) if r['median_10_to_12_mg_l'] else None) for r in tidal]
    sm = [d for d in days if d['date'][5:7] in ('06', '07', '08', '09')]
    complete = [d for d in sm if d['hours'] == 24]
    pre_n = [d for d in complete if d['date'] < NEBT_DATE]
    post_n = [d for d in days if d['date'] >= NEBT_DATE and d['hours'] == 24]
    out['tidal_continuous'] = dict(
        site='USGS 01651812 Anacostia River at Anacostia Park boat ramp, DC', record_first=days[0]['date'], record_last=days[-1]['date'],
        days_with_any_reading=len(days), summer_days_possible=122, summer_days_with_any_reading=len(sm), summer_complete_days=len(complete),
        summer_low_2h_days=sum(d['low2'] for d in complete), summer_low_instant_days=sum(d['min'] < CRITERION for d in complete),
        complete_days_before_nebt=len(pre_n), low_2h_before_nebt=sum(d['low2'] for d in pre_n), low_instant_before_nebt=sum(d['min'] < CRITERION for d in pre_n),
        complete_days_after_nebt=len(post_n), low_2h_after_nebt=sum(d['low2'] for d in post_n), low_instant_after_nebt=sum(d['min'] < CRITERION for d in post_n),
        morning_low_days=sum(1 for d in complete if d['am'] is not None and d['am'] < CRITERION),
        morning_days=sum(1 for d in complete if d['am'] is not None),
        any_data_after_2023=any(d['date'] > '2023-12-31' for d in days),
        monthly=[dict(month=m, complete_days=sum(1 for d in days if d['date'][:7] == m and d['hours'] == 24),
                      low_2h=sum(d['low2'] for d in days if d['date'][:7] == m and d['hours'] == 24),
                      low_instant=sum(d['min'] < CRITERION for d in days if d['date'][:7] == m and d['hours'] == 24))
                 for m in sorted({d['date'][:7] for d in days})],
        qualifiers=src['tidal_continuous']['qualifier_counts'])
    out['catalog'] = src['catalog']
    out['sampling'] = src['grab_stats']
    out['definitions'] = dict(
        low_day_continuous='A day with 24 hourly medians in which two hours in a row had a median below 5 mg/L (the definition on the earlier river-oxygen page).',
        low_reading_grab='A summer (June-September) surface reading, from 0 to 0.5 m depth, below 5 mg/L. One value per station and day: the lowest surface reading that day.',
        criterion_mg_l=CRITERION, summer_months=list(SUMMER), min_readings=MIN_READINGS, min_days=MIN_DAYS, pre_end=PRE_END,
        anacostia_stations=ANACOSTIA, potomac_stations=POTOMAC)
    out['inputs'] = {p.name: sha(p) for p in sorted(EVID.glob('*')) if p.is_file()}
    out['retrieved'] = '2026-12-20'
    return out


# ------------------------------------------------------------ chart

GREEN, GREY, RUST, INK, MUTE = '#275441', '#7a817c', '#a3472a', '#202822', '#5b625d'


def decimal_year(date):
    y, m, d = map(int, date.split('-'))
    return y + ((m - 1) * 30.4 + d) / 365.0


def chart(d, wide):
    w, h = (720, 420) if wide else (420, 470)
    left, right, top, bottom = (50, 78, 76, 86) if wide else (42, 74, 96, 100)
    y0, y1 = 2000, 2025
    ymax = .8
    X = lambda yr: left + (yr - y0 + .5) / (y1 - y0 + 1) * (w - left - right)
    Y = lambda v: top + (h - top - bottom) * (1 - v / ymax)
    yearly = {r['year']: r for r in d['yearly']}
    parts = []
    for v in (0, .2, .4, .6, .8):
        parts.append(f'<path d="M{left} {Y(v):.1f}H{w - right}" stroke="#d4d7d2"/><text x="{left - 6}" y="{Y(v) + 4:.1f}" text-anchor="end" font-size="12">{round(v * 100)}%</text>')
    for yr in ((2000, 2005, 2010, 2015, 2020, 2025) if wide else (2000, 2010, 2020, 2025)):
        parts.append(f'<text x="{X(yr):.1f}" y="{h - bottom + 18}" text-anchor="middle" font-size="12">{yr}</text>')
    xa = left + (decimal_year(ART_DATE) - y0) / (y1 - y0 + 1) * (w - left - right)
    xn = left + (decimal_year(NEBT_DATE) - y0) / (y1 - y0 + 1) * (w - left - right)
    for xx in (xa, xn):
        parts.append(f'<path d="M{xx:.1f} {top - 6}V{h - bottom}" stroke="{RUST}" stroke-dasharray="4 3"/>')
    parts.append(f'<text x="{xa - 4:.1f}" y="{top - 10}" text-anchor="end" font-size="12" fill="{RUST}">Mar 2018</text>')
    parts.append(f'<text x="{xn + 4:.1f}" y="{top - 10}" text-anchor="start" font-size="12" fill="{RUST}">Sep 2023</text>')
    def line(key, color, r):
        pts = [(yr, yearly[yr][key]) for yr in range(y0, y1 + 1) if yearly[yr][key] and yearly[yr][key]['covered']]
        segs = []
        for (a, va), (b, vb) in zip(pts, pts[1:]):
            if b == a + 1:
                segs.append(f'<path d="M{X(a):.1f} {Y(va["share"]):.1f}L{X(b):.1f} {Y(vb["share"]):.1f}" stroke="{color}" stroke-width="2" fill="none"/>')
        dots = ''.join(f'<circle cx="{X(yr):.1f}" cy="{Y(v["share"]):.1f}" r="{r}" fill="{color}"><title>{yr}: {v["low"]} of {v["readings"]} summer readings below 5 mg/L ({v["share"] * 100:.0f}%)</title></circle>' for yr, v in pts)
        return ''.join(segs) + dots, pts
    pot, ppts = line('potomac', GREY, 3.2)
    ana, apts = line('anacostia', GREEN, 3.8)
    parts.append(pot)
    parts.append(ana)
    for r in d['models']['anacostia']['rows']:
        parts.append(f'<circle cx="{X(r["year"]):.1f}" cy="{Y(r["predicted"]):.1f}" r="3.8" fill="#fafbf9" stroke="{GREEN}" stroke-width="1.6"><title>{r["year"]}: expected {r["predicted"] * 100:.0f}% from that summer’s water temperature and river flow (95% range for one summer {r["low"] * 100:.0f}% to {r["high"] * 100:.0f}%); observed {r["observed"] * 100:.0f}%</title></circle>')
    la, lp = apts[-1], ppts[-1]
    ya, yp = Y(la[1]['share']), Y(lp[1]['share'])
    if abs(ya - yp) < 14:
        if ya < yp:
            ya, yp = ya - 6, yp + 8
        else:
            ya, yp = ya + 8, yp - 6
    parts.append(f'<text x="{X(2025) + 8:.1f}" y="{ya + 4:.1f}" font-size="{13 if wide else 12}" font-weight="bold" fill="{GREEN}">Anacostia</text>')
    parts.append(f'<text x="{X(2025) + 8:.1f}" y="{yp + 4:.1f}" font-size="{13 if wide else 12}" font-weight="bold" fill="{GREY}">Potomac</text>')
    t1 = 'Summer surface readings below 5 mg/L'
    t2 = 'Share of readings each June–September, tidal Anacostia and Potomac'
    if wide:
        heads = f'<text x="{left}" y="26" font-size="19">{t1}</text><text x="{left}" y="46" font-size="13" fill="{MUTE}">{t2}</text>'
        foot = ''.join(f'<text x="{left}" y="{h - 44 + 16 * i}" font-size="12" fill="{MUTE}">{t}</text>' for i, t in enumerate((
            'Filled dots: observed. Open circles: expected from that summer’s water temperature and river flow.',
            'Dashed lines: tunnel openings. No dot: too few readings (2013, 2020).',
            'Source: DC Department of Energy and Environment, via the Water Quality Portal.')))
    else:
        heads = (f'<text x="{left}" y="26" font-size="17">{t1}</text><text x="{left}" y="45" font-size="13" fill="{MUTE}">Share of readings each June–September,</text>'
                 f'<text x="{left}" y="62" font-size="13" fill="{MUTE}">tidal Anacostia and Potomac</text>')
        foot = ''.join(f'<text x="{left}" y="{h - 66 + 16 * i}" font-size="12" fill="{MUTE}">{t}</text>' for i, t in enumerate((
            'Filled dots: observed. Open circles: expected from', 'water temperature and river flow. Dashed lines:', 'tunnel openings. No dot: too few readings (2013, 2020).',
            'Source: DC Department of Energy and Environment.')))
    desc = (f'Line chart of the share of summer surface oxygen readings below 5 mg/L in the tidal Anacostia and tidal Potomac, 2000 to 2025, with dashed lines at the March 2018 and September 2023 tunnel openings. '
            f'Anacostia: {d["periods"]["anacostia"]["before"]["mean_share"] * 100:.0f}% on average before 2018, {d["periods"]["anacostia"]["art"]["mean_share"] * 100:.0f}% in 2018 to 2023, {d["periods"]["anacostia"]["nebt"]["mean_share"] * 100:.0f}% in 2024 and 2025.')
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-labelledby="t d">
<title id="t">{t1}</title>
<desc id="d">{desc}</desc>
<rect width="{w}" height="{h}" fill="#fafbf9"/>
<g font-family="Arial, sans-serif" fill="{INK}">
{heads}
{''.join(parts)}
{foot}
</g></svg>
'''


# ------------------------------------------------------------ page

HEAD = ('<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{title} — Science Sleuth</title>'
        '<meta name="description" content="{desc}"><link rel="stylesheet" href="style.css?v=7"><link rel="stylesheet" href="case.css"><style>.case>figure{{max-width:720px}}</style>'
        '<link rel="stylesheet" href="navigation.css?v=1"></head><body><header class="site-header"><h1><a href="./">Science Sleuth</a></h1><details class="site-menu"><summary>Menu</summary>'
        '<nav aria-label="Main menu"><a href="./">All investigations</a><a href="dc-review.html">DC spending</a><a href="./?category=science">Space & environment</a>'
        '<a href="shredded.html">Document reconstruction</a><a href="ppp.html">Pandemic business loans</a><a href="federal.html">Federal contracts</a>'
        '<a href="dc-archive.html">Search DC records</a></nav></details></header><main class="case">')
FOOT = '</main><footer><a href="./">Science Sleuth</a><span>Data checked {checked}</span></footer><script src="navigation.js?v=1"></script></body></html>\n'


def pct(x, places=0):
    return f'{x * 100:.{places}f}%'


def long_date(s):
    y, m, d = map(int, s.split('-'))
    return f'{d} {["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"][m - 1]} {y}'


def table(head, body):
    return '<div class="connection"><table><thead><tr>' + ''.join(f'<th>{c}</th>' for c in head) + '</tr></thead><tbody>' + ''.join('<tr>' + ''.join(f'<td>{c}</td>' for c in row) + '</tr>' for row in body) + '</tbody></table></div>'


def span(ys):
    return f'{ys[0]}–{ys[-1]}'


def page(d):
    P, M, C = d['periods'], d['models'], d['control_comparison']
    A, Po, R = P['anacostia'], P['potomac'], P['riverdale']
    t, rows, sm = d['tidal_continuous'], M['anacostia']['rows'], d['sampling']
    assert not any(r['outside'] for r in rows)
    pre, art, nebt = A['before']['mean_share'], A['art']['mean_share'], A['nebt']['mean_share']
    assert art >= pre and nebt >= pre, 'The page text says the share did not fall; the data changed, so rewrite the findings.'
    above = sum(1 for r in rows if r['residual'] > 0)
    first_cov = A['before']['years'][0]
    yearly = {r['year']: r for r in d['yearly']}
    missing = [y for y in range(2000, 2026) if not yearly[y]['anacostia'] or not yearly[y]['anacostia']['covered']]
    q = d['tunnels']['quotes']
    pt = d['pre_trend']
    air = M['anacostia_air']
    air_art = mean(r['residual'] for r in air['rows'] if r['year'] <= 2023)
    air_nebt = mean(r['residual'] for r in air['rows'] if r['year'] >= 2024)
    c_art, c_nebt = C['art'], C['nebt']
    rr = {r['year']: r for r in M['riverdale']['rows']}
    riv_out = [y for y, r in rr.items() if r['outside']]
    cat = d['catalog']
    n_pre_visits = [yearly[y]['anacostia']['visits'] for y in A['before']['years'] if yearly[y]['anacostia']['visits']]
    n_post_visits = [yearly[y]['anacostia']['visits'] for y in A['art']['years'] + A['nebt']['years']]
    summary = table(['Years', 'Tidal Anacostia', 'Expected from weather', 'Tidal Potomac'], [
        [f'{first_cov}–2017', pct(pre), '—', pct(Po['before']['mean_share'])],
        ['2018–2023', pct(art), pct(A['art']['mean_predicted']), pct(Po['art']['mean_share'])],
        ['2024–2025', pct(nebt), pct(A['nebt']['mean_predicted']), pct(Po['nebt']['mean_share'])]])
    yr_rows = []
    for y in range(2000, 2026):
        a, p, r = yearly[y]['anacostia'], yearly[y]['potomac'], yearly[y]['riverdale']
        yr_rows.append([str(y),
                        f'{a["low"]} of {a["readings"]}' + ('' if a['covered'] else ' (too few)') if a else 'none',
                        f'{p["low"]} of {p["readings"]}' if p else 'none',
                        f'{r["low_2h_days"]} of {r["complete_days"]}' if r else 'not used',
                        f'{yearly[y]["weather"]["water_c"]:.1f}' if 'water_c' in yearly[y]['weather'] else '—'])
    yearly_table = table(['Summer', 'Tidal Anacostia readings below 5', 'Tidal Potomac readings below 5', 'Upstream gauge low days', 'Upstream water °C'], yr_rows)
    model_rows = [[str(r['year']), pct(r['observed']), pct(r['predicted']), f'{pct(r["low"])} to {pct(r["high"])}'] for r in rows]
    model_table = table(['Summer', 'Observed', 'Expected from weather', '95% range for one summer'], model_rows)
    ctl = table(['Years', 'Low days (2-hour test)', 'Expected from weather'], [
        [f'{R["before"]["years"][0]}–2017', pct(R['before']['mean_share'], 1), '—'],
        ['2018–2023', pct(R['art']['mean_share'], 1), pct(R['art']['mean_predicted'], 1)],
        ['2024–2025', pct(R['nebt']['mean_share'], 1), pct(R['nebt']['mean_predicted'], 1)]])
    months = {m['month']: m for m in t['monthly']}
    mon_rows = [[m['month'], m['complete_days'], m['low_2h'], m['low_instant']] for m in t['monthly']]
    cont = table(['Month, 2023', 'Complete days', 'Two hours below 5', 'Any reading below 5'], mon_rows)
    desc = 'Did low-oxygen days in the Anacostia River fall after DC Water’s sewer tunnels opened? Summer oxygen readings, 2000–2025, with the Potomac and an upstream gauge as controls.'
    body = f'''<p class="category">Environment · River monitoring</p><h2>{e(d['title'])}</h2>
<p>No fall shows up in the public data we found. Dissolved oxygen is the oxygen in the water that fish breathe; Maryland’s general standard is at least 5 mg/L (milligrams per liter); we use that line as a common yardstick, and DC’s own criteria for this river differ. In DC’s own summer readings from the tidal Anacostia, the average summer had {pct(pre)} of readings below 5 mg/L before the first tunnel opened in 2018, {pct(art)} in 2018–2023 and {pct(nebt)} in 2024–2025, after the second. The tidal Potomac, which these tunnels do not serve, stayed near {pct(Po['before']['mean_share'])}. No continuous tidal oxygen record exists before 2023, so a day-by-day test is not possible.</p>
<figure><picture><source media="(max-width:600px)" srcset="assets/river-tunnels-mobile.svg"><img src="assets/river-tunnels.svg" alt="Line chart, 2000 to 2025. The share of summer surface oxygen readings below 5 mg/L in the tidal Anacostia ranges from {pct(min(r['anacostia']['share'] for r in d['yearly'] if r['anacostia'] and r['anacostia']['covered']))} to {pct(max(r['anacostia']['share'] for r in d['yearly'] if r['anacostia'] and r['anacostia']['covered']))} and does not fall after the tunnel openings in March 2018 and September 2023. The tidal Potomac stays near zero."></picture><figcaption>Each dot is one summer (June–September); open circles show what that summer’s weather predicts. <a href="data/river-tunnels.json">Counts</a> from the DC Department of Energy and Environment’s <a href="{WQP_URL}">monitoring results</a>.</figcaption></figure>
<p><strong>Earlier work.</strong> The Anacostia Watershed Society <a href="https://www.anacostiaws.org/why-is-dissolved-oxygen-declining-in-the-anacostia-river/">reported in July 2020</a> that oxygen in the river kept declining after the first tunnel opened. It suggested old organic matter on the river bottom and more grass clippings and leaves as causes. We add later summers, the second tunnel, a Potomac comparison and a weather check. Our <a href="river-oxygen.html">earlier check</a> counted low-oxygen days at one gauge upstream. Here we compare readings before and after each tunnel opened. DC Water’s tunnels store <a href="https://www.dcwater.com/cleanrivers">combined sewer overflows</a>, the mix of sewage and rainwater that spills into the river when heavy rain overfills old sewers, and send it to treatment. The Anacostia River Tunnel was <a href="{ART_URL}">commissioned on {long_date(ART_DATE)}</a>; DC Water said that, with a new treatment plant, it would cut overflows to the Anacostia by more than 80 percent. The Northeast Boundary Tunnel was <a href="{NEBT_URL}">placed in operation on {long_date(NEBT_DATE)}</a>; DC Water says the finished system cuts overflow volume by 98 percent in an average rainfall year. We ask whether low oxygen changed after each date. The starting assumption is that nothing changed beyond what summer weather and the Potomac control explain.</p>
{summary}
<p>The weather model explains almost none of the year-to-year variation, so it cannot settle whether weather accounts for the higher share. A model fitted to {M['anacostia']['n_fit']} summers before 2018, using water temperature and river flow, expected {pct(A['art']['mean_predicted'])} in 2018–2023 and {pct(A['nebt']['mean_predicted'])} in 2024–2025. Observed values were above that expectation in {above} of the {len(rows)} later summers, but every one sits inside the wide range that weather alone allows. Compared with the Potomac, the gap between the two rivers widened by {c_art['change_in_gap'] * 100:.0f} points after 2018 (95% range {c_art['boot95'][0] * 100:.0f} to {c_art['boot95'][1] * 100:.0f}). The share had also been rising before 2018, by about {pt['slope_per_year'] * 100:.1f} points a year (give or take {pt['se'] * 100:.1f}). We read this as no sign of a fall, not as proof that the river got worse.</p>
<p><strong>What this does not show.</strong> It does not show the tunnels failed. They are built to keep sewage overflows out of the river, and this check tests only oxygen. Oxygen also depends on algae, heat, tides and the mud on the river bottom. The readings are single daytime samples taken at about {round(sm['median_start_hour'])} a.m., so they miss the overnight lows; the <a href="river-oxygen.html">earlier page</a> found that noon checks missed most low days. DOEE sampled about {mean(n_pre_visits):.0f} days each summer before 2017 and about {mean(n_post_visits):.0f} after, so the later years are better covered. Only {len(A['nebt']['years'])} summers follow the second tunnel. We cannot say what oxygen would have been without the tunnels.</p>
<details><summary>The one continuous monitor, 2023 only</summary><p>The U.S. Geological Survey (USGS) has one continuous oxygen sensor in the tidal Anacostia: <a href="{USGS_BOATRAMP}">site 01651812 at the Anacostia Park boat ramp</a>. Its record runs from {long_date(t['record_first'])} to {long_date(t['record_last'])}, so it ends three weeks after the second tunnel opened and has nothing from before 2018. The USGS tidal gauge near Buzzard Point (<a href="{USGS_BUZZARD}">01651827</a>, records from 2019) does not record oxygen. In June–September 2023, {t['summer_low_2h_days']} of {t['summer_complete_days']} days with a full record had two hours in a row below 5 mg/L. Split at the opening, the counts are {t['low_2h_before_nebt']} of {t['complete_days_before_nebt']} before 15 September and {t['low_2h_after_nebt']} of {t['complete_days_after_nebt']} from 15 September to 5 October; the second group runs five days past September, so the two do not add up to the summer total. Twenty days is too few to say anything about the tunnel.</p>{cont}<p class="small">Complete days have 24 hours with enough readings. A late-morning check (10:00–11:59 median) would have flagged {t['morning_low_days']} of {t['morning_days']} of those June–September days.</p></details>
<details><summary>The upstream gauge: low days also changed where the tunnels do not reach</summary><p>The Northeast Branch gauge at Riverdale, the site on the earlier page, lies upstream of the sewer outfalls these tunnels serve. Using the earlier page’s test (two hours in a row below 5 mg/L), its share of low days rose after 2018, in {len(riv_out)} summers ({', '.join(map(str, riv_out))}) beyond what temperature and flow predict. Large year-to-year swings occur without any tunnel change, which is one reason a short after-period cannot settle the question.</p>{ctl}</details>
<details><summary>Observed and expected, summer by summer</summary><p>Expected values come from a straight-line model of the share of low readings on summer water temperature and river flow, fitted to {', '.join(map(str, M['anacostia']['fit_years']))}. It explains little (R² {M['anacostia']['r2']:.2f}), so its range is wide. Replacing water temperature and flow with air temperature and rainfall at Reagan National Airport (fitted to {air['n_fit']} summers) gives the same answer: observed minus expected averages {air_art * 100:+.0f} points in 2018–2023 and {air_nebt * 100:+.0f} in 2024–2025.</p>{model_table}</details>
<details><summary>All years and coverage</summary>{yearly_table}<p class="small">“Readings” are surface readings, one per station and day, at 10 Anacostia stations and 2 Potomac stations. Years with fewer than {d['definitions']['min_readings']['anacostia']} Anacostia readings ({', '.join(map(str, missing))}) are left out. 2020 has no readings at either river; 2013 has too few at the Anacostia. “Upstream gauge low days” counts days with two hours in a row below 5 mg/L, out of days with a full record.</p></details>
<details><summary>Method, limits and sources</summary>
<p>This page was drafted with an AI assistant (Claude). Every figure on it is computed by the reproduction script from the frozen inputs, not typed by hand.</p>
<p><strong>Readings.</strong> DOEE (the District’s Department of Energy and Environment) takes oxygen readings on field visits to fixed stations; we used results the Water Quality Portal serves for 10 tidal Anacostia stations (ANA01, 05, 08, 11, 14, 19, 21, 24, 29 and 30) and 2 tidal Potomac stations (PMS21, PMS29), June–September 2000–2025. The “surface” reading is the lowest result at 0.5 m depth or less on that station and day. A low reading is below 5 mg/L, the level in <a href="{COMAR}">COMAR 26.08.02.03-3</a>. This is a descriptive count, not a compliance finding.</p>
<p><strong>Controls.</strong> The tidal Potomac still receives combined sewer overflows; DC Water’s <a href="{PRT_URL}">Potomac River Tunnel</a> is due in 2030, so no tunnel acted on it in these years. The upstream gauge is <a href="{USGS_RIVERDALE}">USGS 01649500</a>. Its low-day test, hourly medians and approval rules match the earlier page, and the counts reconcile: {sum(yearly[y]['riverdale']['low_2h_days'] for y in range(2008, 2017))} low days in 2008–2016 and {sum(yearly[y]['riverdale']['low_2h_days'] for y in range(2017, 2026))} in 2017–2025, as on that page. Complete-day totals differ because that page also required temperature and flow records.</p>
<p><strong>Adjustment.</strong> Straight-line least squares on summers through 2017 with at least {d['definitions']['min_readings']['anacostia']} readings (upstream: {d['definitions']['min_days']} complete days). Predictors: mean June–September water temperature and the log of mean flow at the Riverdale gauge (USGS daily values). Ranges are 95% prediction ranges using the t distribution. Before-and-after gaps compare the Anacostia and Potomac yearly shares; ranges come from resampling whole summers {c_art['boot_reps']:,} times with seed {c_art['seed']}. Rainfall and air temperature are from <a href="{NOAA_URL}">NOAA’s Reagan National Airport station</a>.</p>
<p><strong>Limits.</strong> The tidal readings are a mid-morning snapshot on {min(n_pre_visits)} to {max(n_post_visits)} days a summer, not daily minimums. The number of sampling days a summer roughly doubled from 2017. The Potomac control sits near zero, so it shows little about weather. The regression has few years and weak fit. A river that was already changing before 2018 cannot be separated cleanly from a tunnel effect. We found no openly downloadable continuous DOEE monitoring data.</p>
<p class="small">Tunnel dates and capture claims: DC Water’s <a href="{ART_URL}">28 March 2018 release</a> and <a href="{NEBT_URL}">Northeast Boundary Tunnel project page</a>, read {long_date(d['retrieved'])}. Code and frozen inputs: <a href="https://github.com/pranava0x0/sciencesleuth/blob/main/scripts/river_tunnels.py">scripts/river_tunnels.py</a>, <a href="data/river-tunnels.json">results</a>.</p></details>
<p><a href="./">← All investigations</a></p>
'''
    return HEAD.format(title=e(d['title']), desc=e(desc)) + body + FOOT.format(checked=long_date(d['retrieved']))


def main():
    if '--freeze' in sys.argv:
        freeze()
    d = analyze()
    (DOCS / 'data/river-tunnels.json').write_text(json.dumps(d, indent=1, ensure_ascii=False, allow_nan=False) + '\n')
    (DOCS / 'assets/river-tunnels.svg').write_text(chart(d, True))
    (DOCS / 'assets/river-tunnels-mobile.svg').write_text(chart(d, False))
    (DOCS / 'river-tunnels.html').write_text(page(d))
    a = d['periods']['anacostia']
    print('tidal Anacostia share below 5 mg/L:', a['before']['mean_share'], a['art']['mean_share'], a['nebt']['mean_share'])


if __name__ == '__main__':
    main()
