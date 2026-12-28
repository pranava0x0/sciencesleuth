"""Have high-tide flood days in Washington, DC multiplied?

Builds docs/data/dc-tide-floods.json, two chart SVGs and docs/dc-tide-floods.html from compact
inputs kept in data/evidence/dc-tide-floods/.

    python3 scripts/dc_tide_floods.py            # rebuild outputs from the frozen inputs
    python3 scripts/dc_tide_floods.py --freeze   # rebuild the frozen inputs from local raw downloads first

--freeze needs the files saved by scripts/dc_tide_floods_fetch.py (set SLEUTH_RAW to read them from
another checkout). A flood day here means one day with at least one hourly water level above the
station's minor-flood threshold. The river classification is a rule on one stream gauge; it does not
model storms. Python standard library only.
"""
import gzip
import html
import json
import math
import os
import random
import sys
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW = Path(os.environ.get('SLEUTH_RAW', ROOT / 'data/raw/new')) / 'tides'
EVID = ROOT / 'data/evidence/dc-tide-floods'
DOCS = ROOT / 'docs'

FT = 0.3048
STATIONS = {'8594900': 'Washington, DC', '8574680': 'Baltimore, MD', '8575512': 'Annapolis, MD'}
DC, BAL, ANN = '8594900', '8574680', '8575512'
MD_URL = 'https://api.tidesandcurrents.noaa.gov/mdapi/prod/webapi/stations/{}/floodlevels.json'
DATA_URL = 'https://api.tidesandcurrents.noaa.gov/api/prod/datagetter'
DATUMS_URL = 'https://api.tidesandcurrents.noaa.gov/mdapi/prod/webapi/stations/8594900/datums.json?units=english'
NWPS_URL = 'https://api.water.noaa.gov/nwps/v1/gauges/WASD2'
NWS_2025_URL = 'https://www.weather.gov/marfc/NewFloodStages2025'
TREND_URL = 'https://tidesandcurrents.noaa.gov/sltrends/sltrends_station.shtml?id={}'
HTF_URL = 'https://api.tidesandcurrents.noaa.gov/dpapi/prod/webapi/htf/htf_annual.json?station={}&units=metric&datum=MHHW'
USGS_URL = 'https://waterservices.usgs.gov/nwis/dv/?format=json&sites=01646500&parameterCd=00060'
USGS_PAGE = 'https://waterdata.usgs.gov/monitoring-location/01646500/'
STATION_PAGE = 'https://tidesandcurrents.noaa.gov/stationhome.html?id={}'

MIN_HOURS = 20          # hours of 24 needed for a day to count as observed
MIN_COVER = 0.90        # share of days observed for a year to count as a full year
RIVER_PCT = 95          # primary high-flow percentile
REF_YEAR = 1936.0       # middle of 1931-1940, the "1930s sea level"
EARLY = (1931, 1960)
LATE = (1996, 2025)
RECENT = (2016, 2025)
FIRST_YEAR = 1931       # analysis starts when the Washington hourly record is continuous



def _stable(o, nd):
    """Round floats so results files match across platforms (float sums differ in the last digit)."""
    if isinstance(o, float):
        return round(o, nd)
    if isinstance(o, dict):
        return {k: _stable(v, nd) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_stable(v, nd) for v in o]
    return o

def e(s):
    return html.escape(str(s), quote=True)


# ---------------------------------------------------------------- freeze

def freeze():
    EVID.mkdir(parents=True, exist_ok=True)
    meta = {'stations': {}}
    for st in STATIONS:
        fl = json.loads((RAW / f'floodlevels-{st}.json').read_text())
        dt = json.loads((RAW / f'datums-{st}.json').read_text())
        md = json.loads((RAW / f'meta-{st}.json').read_text())['stations'][0]
        htf = json.loads((RAW / f'htf-annual-{st}.json').read_text())['AnnualFloodCount']
        tr = next(r for r in json.loads((RAW / 'sealvltrends.json').read_text())['SeaLvlTrends'] if r['stationId'] == st)
        datums = {d['name']: d['value'] for d in dt['datums']}
        meta['stations'][st] = {
            'name': STATIONS[st], 'established': md['details']['established'][:10],
            'flood_levels_ft_above_station_datum': {k: fl[k] for k in ('nos_minor', 'nos_moderate', 'nos_major', 'nws_minor', 'nws_moderate', 'nws_major')},
            'datum_epoch': dt['epoch'], 'datum_units': dt['units'], 'datum_m': {k: datums[k] for k in ('STND', 'MHHW', 'MSL', 'MLLW')},
            'noaa_trend_in_per_decade': tr['trend'], 'noaa_trend_error_in_per_decade': tr['trendError'],
            'noaa_trend_start': tr['startDate'], 'noaa_trend_end': tr['endDate'],
            'noaa_htf': [{'year': r['year'], 'minor': r['minCount'], 'moderate': r['modCount'], 'major': r['majCount'], 'missing_days': r['nanCount'], 'complete_pct': r['percent_completeness']} for r in htf if r['year'] <= 2025],
        }
        # monthly means (metres above station datum); keep months NOAA did not infer
        months = []
        for r in json.loads((RAW / f'monthly-{st}.json').read_text())['data']:
            if r['MSL'] != '' and r['inferred'] == '0' and int(r['year']) <= 2025:
                months.append([int(r['year']), int(r['month']), round(float(r['MSL']) * 1000)])
        (EVID / f'monthly-{st}.json').write_text(json.dumps({'unit': 'mm above station datum', 'rows': months}) + '\n')
        # daily maximum of hourly water level, by year, index = day of year - 1
        years = {}
        for y in range(1900, 2026):
            p = RAW / f'hourly-{st}-{y}.json'
            if not p.exists():
                continue
            rows = json.loads(p.read_text()).get('data', [])
            n = 367
            mx, clean, cnt = [-1] * n, [-1] * n, [0] * n
            any_ = False
            for r in rows:
                if r['v'] == '':
                    continue
                any_ = True
                d = date(int(r['t'][:4]), int(r['t'][5:7]), int(r['t'][8:10])).timetuple().tm_yday - 1
                v = round(float(r['v']) * 1000)
                cnt[d] += 1
                mx[d] = max(mx[d], v)
                if r['f'] == '0,0':
                    clean[d] = max(clean[d], v)
            if any_:
                nd = 366 if y % 4 == 0 and (y % 100 or y % 400 == 0) else 365
                years[str(y)] = {'max': mx[:nd], 'clean': clean[:nd], 'n': cnt[:nd]}
        write_gz(EVID / f'daily-{st}.json.gz', {'unit': 'mm above station datum; max = highest hourly value of the day, clean = highest among values with flags 0,0; n = hourly values present; time zone local standard time', 'years': years})
    # Little Falls daily mean discharge, cubic feet per second, -1 = missing
    vals = {}
    for p in sorted(RAW.glob('usgs-01646500-*.json')):
        ts = json.loads(p.read_text())['value']['timeSeries']
        for v in ts[0]['values'][0]['value']:
            x = float(v['value'])
            if x >= 0:
                vals[date.fromisoformat(v['dateTime'][:10])] = round(x)
    d0, d1 = min(vals), max(vals)
    seq, d = [], d0
    while d <= d1:
        seq.append(vals.get(d, -1))
        d += timedelta(1)
    write_gz(EVID / 'little-falls-discharge.json.gz', {'site': '01646500 Potomac River near Washington DC Little Falls Pump Station', 'unit': 'cubic feet per second, daily mean; -1 = missing', 'start': d0.isoformat(), 'cfs': seq})
    (EVID / 'meta.json').write_text(json.dumps(meta, indent=1) + '\n')
    total = sum(p.stat().st_size for p in EVID.iterdir())
    print(f'froze {len(list(EVID.iterdir()))} files, {total / 1e6:.2f} MB')


def write_gz(path, obj):
    with open(path, 'wb') as raw, gzip.GzipFile(filename='', mode='wb', fileobj=raw, mtime=0, compresslevel=9) as g:
        g.write(json.dumps(obj, separators=(',', ':')).encode())


def read_gz(path):
    with gzip.open(path, 'rb') as g:
        return json.loads(g.read().decode())


# ---------------------------------------------------------------- analysis

def is_leap(y):
    return y % 4 == 0 and (y % 100 != 0 or y % 400 == 0)


def decimal_year(y, i):
    """Decimal year at the middle of day index i (0-based) of year y."""
    return y + (i + 0.5) / (366 if is_leap(y) else 365)


def percentile(sorted_vals, p):
    """Linear-interpolation percentile of a sorted list."""
    k = (len(sorted_vals) - 1) * p / 100
    lo = math.floor(k)
    hi = min(lo + 1, len(sorted_vals) - 1)
    return sorted_vals[lo] + (sorted_vals[hi] - sorted_vals[lo]) * (k - lo)


def sea_level_trend(rows):
    """Linear trend of monthly mean sea level with the seasonal cycle removed.

    rows: [year, month, mm]. Each calendar month is demeaned (equivalent to fitting twelve monthly
    intercepts), then the slope is fit on decimal year. The standard error is inflated for lag-1
    autocorrelation of the residuals: se * sqrt((1 + r) / (1 - r)).
    """
    t = [y + (m - 0.5) / 12 for y, m, _ in rows]
    v = [x for _, _, x in rows]
    by = {}
    for (y, m, _), ti, vi in zip(rows, t, v):
        by.setdefault(m, []).append((ti, vi))
    tm = {m: sum(a for a, _ in l) / len(l) for m, l in by.items()}
    vm = {m: sum(b for _, b in l) / len(l) for m, l in by.items()}
    tt = [ti - tm[r[1]] for r, ti in zip(rows, t)]
    vv = [vi - vm[r[1]] for r, vi in zip(rows, v)]
    sxx = sum(a * a for a in tt)
    slope = sum(a * b for a, b in zip(tt, vv)) / sxx
    res = [b - slope * a for a, b in zip(tt, vv)]
    n = len(rows)
    s2 = sum(r * r for r in res) / (n - 13)
    se = math.sqrt(s2 / sxx)
    pairs = [(res[i], res[i + 1]) for i in range(n - 1) if (rows[i + 1][0] * 12 + rows[i + 1][1]) - (rows[i][0] * 12 + rows[i][1]) == 1]
    r1 = sum(a * b for a, b in pairs) / sum(a * a for a, _ in pairs)
    se_adj = se * math.sqrt((1 + r1) / (1 - r1))
    return {'mm_per_year': slope, 'se_mm_per_year': se_adj, 'ci95_mm_per_year': 1.96 * se_adj, 'lag1_autocorr': r1,
            'months': n, 'first': f'{rows[0][0]}-{rows[0][1]:02d}', 'last': f'{rows[-1][0]}-{rows[-1][1]:02d}'}


def mann_kendall(xs):
    """Mann-Kendall trend test (no tie correction beyond variance formula for ties in counts)."""
    n = len(xs)
    s = sum((xs[j] > xs[i]) - (xs[j] < xs[i]) for i in range(n) for j in range(i + 1, n))
    counts = {}
    for x in xs:
        counts[x] = counts.get(x, 0) + 1
    var = (n * (n - 1) * (2 * n + 5) - sum(c * (c - 1) * (2 * c + 5) for c in counts.values())) / 18
    z = (s - (s > 0) + (s < 0)) / math.sqrt(var) if s else 0.0
    p = math.erfc(abs(z) / math.sqrt(2))
    return {'s': s, 'z': z, 'p_two_sided': p, 'tau': s / (n * (n - 1) / 2)}


def permutation_p(a, b, reps=20000, seed=20261220):
    """One-sided permutation p-value that mean(b) - mean(a) is this large by chance."""
    obs = sum(b) / len(b) - sum(a) / len(a)
    pool = a + b
    rng = random.Random(seed)
    hit = 0
    for _ in range(reps):
        rng.shuffle(pool)
        if sum(pool[len(a):]) / len(b) - sum(pool[:len(a)]) / len(a) >= obs:
            hit += 1
    return (hit + 1) / (reps + 1)


def load_river():
    j = read_gz(EVID / 'little-falls-discharge.json.gz')
    return date.fromisoformat(j['start']), j['cfs']


def station_analysis(st, meta, river=None, level='nos_minor'):
    m = meta['stations'][st]
    thr_ft = m['flood_levels_ft_above_station_datum'][level]
    thr_mm = thr_ft * FT * 1000
    daily = read_gz(EVID / f'daily-{st}.json.gz')['years']
    monthly = json.loads((EVID / f'monthly-{st}.json').read_text())['rows']
    trend = sea_level_trend(monthly)
    slope = trend['mm_per_year']
    mhhw_mm = m['datum_m']['MHHW'] * 1000
    out = {'station': st, 'name': m['name'], 'threshold_ft': thr_ft, 'threshold_m': round(thr_mm / 1000, 3),
           'threshold_above_mhhw_m': round((thr_mm - mhhw_mm) / 1000, 3), 'trend': trend, 'years': []}
    if river:
        r0, cfs = river
        ordered = sorted(v for v in cfs if v >= 0)
        cuts = {p: percentile(ordered, p) for p in (90, 95, 99)}
        out['river_cuts_cfs'] = cuts
    for ys in sorted(daily, key=int):
        y = int(ys)
        yd = daily[ys]
        nd = len(yd['max'])
        observed = sum(1 for k in yd['n'] if k >= MIN_HOURS)
        any_obs = sum(1 for k in yd['n'] if k > 0)
        row = {'year': y, 'days': nd, 'observed_days': observed, 'days_with_any_data': any_obs, 'coverage': observed / nd,
               'full_year': observed / nd >= MIN_COVER, 'flood_days': 0, 'flood_days_clean': 0, 'flood_days_1930s_level': 0,
               'river': {p: 0 for p in (90, 95, 99)}, 'river_1930s_level': {p: 0 for p in (90, 95, 99)}, 'flood_dates': []}
        for i in range(nd):
            mx = yd['max'][i]
            if mx < 0:
                continue
            adj = mx - slope * (decimal_year(y, i) - REF_YEAR)
            f, f0 = mx > thr_mm, adj > thr_mm
            row['flood_days'] += f
            row['flood_days_clean'] += yd['clean'][i] > thr_mm
            row['flood_days_1930s_level'] += f0
            if river and (f or f0):
                d = date(y, 1, 1) + timedelta(i)
                k = (d - r0).days
                q = [cfs[j] for j in (k - 1, k) if 0 <= j < len(cfs) and cfs[j] >= 0]
                qmax = max(q) if q else None
                for p in (90, 95, 99):
                    hi = qmax is not None and qmax >= cuts[p]
                    row['river'][p] += f and hi
                    row['river_1930s_level'][p] += f0 and hi
                if f:
                    row['flood_dates'].append([d.isoformat(), mx, qmax if qmax is not None else -1])
        out['years'].append(row)
    return out


def summarize(sa, river=True):
    ys = [r for r in sa['years'] if r['year'] >= FIRST_YEAR]
    full = [r for r in ys if r['full_year']]
    def span(a, b, key=lambda r: r['flood_days']):
        rs = [r for r in full if a <= r['year'] <= b]
        return rs, (sum(key(r) for r in rs) / len(rs) if rs else None)
    e_rs, e_mean = span(*EARLY)
    l_rs, l_mean = span(*LATE)
    r_rs, r_mean = span(*RECENT)
    s = {
        'early': {'years': [EARLY[0], EARLY[1]], 'full_years': len(e_rs), 'flood_days': sum(r['flood_days'] for r in e_rs), 'mean': e_mean},
        'late': {'years': [LATE[0], LATE[1]], 'full_years': len(l_rs), 'flood_days': sum(r['flood_days'] for r in l_rs), 'mean': l_mean},
        'recent': {'years': [RECENT[0], RECENT[1]], 'full_years': len(r_rs), 'flood_days': sum(r['flood_days'] for r in r_rs), 'mean': r_mean,
                   'flood_days_1930s_level': sum(r['flood_days_1930s_level'] for r in r_rs)},
        'full_years': len(full), 'years_total': len(ys), 'poor_years': [r['year'] for r in ys if not r['full_year']],
        'ratio_late_to_early': l_mean / e_mean if e_mean else None,
        'ratio_recent_to_early': r_mean / e_mean if e_mean else None,
        'flood_days_all_years': sum(r['flood_days'] for r in ys),
        'flagged_values_only': sum(r['flood_days'] - r['flood_days_clean'] for r in ys),
    }
    s['mk_all'] = mann_kendall([r['flood_days'] for r in full])
    s['perm_p_late_vs_early'] = permutation_p([r['flood_days'] for r in e_rs], [r['flood_days'] for r in l_rs])
    cf = [r['flood_days_1930s_level'] for r in full]
    s['counterfactual_mk'] = mann_kendall(cf)
    s['counterfactual_late_mean'] = sum(r['flood_days_1930s_level'] for r in l_rs) / len(l_rs)
    s['counterfactual_early_mean'] = sum(r['flood_days_1930s_level'] for r in e_rs) / len(e_rs)
    if river:
        s['river'] = {}
        for p in (90, 95, 99):
            nr = lambda rs: [r['flood_days'] - r['river'][p] for r in rs]
            s['river'][p] = {
                'early_river': sum(r['river'][p] for r in e_rs), 'late_river': sum(r['river'][p] for r in l_rs), 'recent_river': sum(r['river'][p] for r in r_rs),
                'early_nonriver_mean': sum(nr(e_rs)) / len(e_rs), 'late_nonriver_mean': sum(nr(l_rs)) / len(l_rs), 'recent_nonriver_mean': sum(nr(r_rs)) / len(r_rs),
                'mk_nonriver': mann_kendall(nr(full)),
                'perm_p_nonriver_late_vs_early': permutation_p(nr(e_rs), nr(l_rs)),
                'recent_river_at_1930s_level': sum(r['river_1930s_level'][p] for r in r_rs),
            }
    return s


def noaa_comparison(sa, meta):
    noaa = {r['year']: r for r in meta['stations'][sa['station']]['noaa_htf']}
    rows = []
    for r in sa['years']:
        n = noaa.get(r['year'])
        if r['year'] < FIRST_YEAR or not r['full_year'] or not n or n['minor'] is None or (n['complete_pct'] or 0) < 100 * MIN_COVER:
            continue
        rows.append({'year': r['year'], 'ours': r['flood_days'], 'noaa': n['minor']})
    diffs = [abs(x['ours'] - x['noaa']) for x in rows]
    return {'years_compared': len(rows), 'ours_total': sum(x['ours'] for x in rows), 'noaa_total': sum(x['noaa'] for x in rows),
            'mean_abs_diff': sum(diffs) / len(diffs), 'years_identical': sum(1 for x in diffs if x == 0),
            'years_differing_by_2_or_more': [x for x in rows if abs(x['ours'] - x['noaa']) >= 2],
            'ours_late': sum(x['ours'] for x in rows if LATE[0] <= x['year'] <= LATE[1]),
            'noaa_late': sum(x['noaa'] for x in rows if LATE[0] <= x['year'] <= LATE[1])}


def decades(sa, river=True):
    out = []
    for a in range(1930, 2030, 10):
        rs = [r for r in sa['years'] if a <= r['year'] <= a + 9 and r['full_year'] and r['year'] >= FIRST_YEAR]
        if not rs:
            continue
        n = len(rs)
        out.append({'decade': a, 'full_years': n, 'flood_days': sum(r['flood_days'] for r in rs),
                    'per_year': sum(r['flood_days'] for r in rs) / n,
                    'river_per_year': sum(r['river'][RIVER_PCT] for r in rs) / n if river else None,
                    'at_1930s_level_per_year': sum(r['flood_days_1930s_level'] for r in rs) / n})
    return out


def analyze():
    meta = json.loads((EVID / 'meta.json').read_text())
    river = load_river()
    r0, cfs = river
    good = [v for v in cfs if v >= 0]
    sa = {st: station_analysis(st, meta, river if st == DC else None) for st in STATIONS}
    sm = {st: summarize(sa[st], st == DC) for st in STATIONS}
    dc = sa[DC]
    alt = station_analysis(DC, meta, None, level='nws_minor')
    alt_s = summarize(alt, False)
    mm = meta['stations']
    d = {
        'title': 'Have high-tide flood days in Washington, DC multiplied?',
        'definitions': {
            'flood_day': 'a local-standard-time day with at least one hourly water level above the station\'s NOAA minor-flood level (nos_minor)',
            'observed_day': f'a day with at least {MIN_HOURS} of 24 hourly values',
            'full_year': f'a year with observed days on at least {MIN_COVER:.0%} of its days; other years are listed and left out of every average and test',
            'river_day': f'a flood day when the Little Falls daily mean flow on that day or the day before was at or above the {RIVER_PCT}th percentile of all daily flows from {r0.isoformat()} to 2025',
            'counterfactual': f'each daily maximum lowered by (station sea-level trend) x (decimal year - {REF_YEAR:.0f}), i.e. sea level held at its 1931-1940 middle',
        },
        'periods': {'early': list(EARLY), 'late': list(LATE), 'recent': list(RECENT), 'first_year': FIRST_YEAR},
        'sources': {
            'floodlevels': {st: MD_URL.format(st) for st in STATIONS},
            'hourly_height': DATA_URL + '?product=hourly_height&datum=STND&units=metric&time_zone=lst&format=json&station=<id>&begin_date=<year>0101&end_date=<year>1231',
            'monthly_mean': DATA_URL + '?product=monthly_mean&datum=STND&units=metric&time_zone=lst&format=json&station=<id>',
            'sea_level_trends': 'https://api.tidesandcurrents.noaa.gov/dpapi/prod/webapi/product/sealvltrends.json',
            'htf_annual': {st: HTF_URL.format(st) for st in STATIONS},
            'usgs_daily_values': USGS_URL + '&startDT=<start>&endDT=<end>',
        },
        'stations': {},
        'river': {
            'site': '01646500 Potomac River near Washington DC Little Falls Pump Station', 'first_day': r0.isoformat(), 'days_with_flow': len(good),
            'days_missing': len(cfs) - len(good), 'percentile_cuts_cfs': {str(k): round(v) for k, v in dc['river_cuts_cfs'].items()},
            'primary_percentile': RIVER_PCT,
        },
        'nws_threshold_check': {'threshold_ft': alt['threshold_ft'], 'early_mean': alt_s['early']['mean'], 'late_mean': alt_s['late']['mean'],
                                'recent_mean': alt_s['recent']['mean'], 'ratio_late_to_early': alt_s['ratio_late_to_early']},
        'decades_dc': decades(dc),
        'noaa_comparison': {st: noaa_comparison(sa[st], meta) for st in STATIONS},
    }
    for st in STATIONS:
        a, m = sa[st], mm[st]
        d['stations'][st] = {
            'name': m['name'], 'noaa_flood_levels_ft': m['flood_levels_ft_above_station_datum'], 'threshold_ft': a['threshold_ft'],
            'threshold_m_above_station_datum': a['threshold_m'], 'mhhw_m_above_station_datum': m['datum_m']['MHHW'],
            'threshold_above_mhhw_m': a['threshold_above_mhhw_m'], 'datum_epoch': m['datum_epoch'],
            'sea_level_trend_computed': a['trend'],
            'sea_level_trend_noaa_mm_per_year': round(m['noaa_trend_in_per_decade'] * 25.4 / 10, 2),
            'sea_level_trend_noaa_error_mm_per_year': round(m['noaa_trend_error_in_per_decade'] * 25.4 / 10, 2),
            'sea_level_trend_noaa_span': [m['noaa_trend_start'], m['noaa_trend_end']],
            'summary': sm[st],
            'years': [{k: v for k, v in r.items() if k not in ('flood_dates',)} for r in a['years'] if r['year'] >= FIRST_YEAR],
        }
    d['stations'][DC]['flood_dates'] = [[x[0], x[1] / 1000, x[2]] for r in dc['years'] for x in r['flood_dates']]
    d['stations'][DC]['flood_dates_columns'] = ['date (local standard time)', 'highest hourly level, metres above station datum', 'highest Little Falls flow that day or the day before, cfs (-1 = missing)']
    return json.loads(json.dumps(d))


# ---------------------------------------------------------------- outputs

GREEN, RUST, GREY, INK, MUTED = '#275441', '#a3472a', '#c9ccc7', '#202822', '#5b625d'


def chart(d, wide):
    ys = d['stations'][DC]['years']
    w, h = (720, 420) if wide else (420, 470)
    left, right, top, bottom = (46, 14, 78, 92) if wide else (40, 12, 70, 128)
    mx = max(r['flood_days'] for r in ys)
    top_tick = (mx // 5 + 1) * 5
    y0, y1 = ys[0]['year'], ys[-1]['year']
    bw = (w - left - right) / (y1 - y0 + 1)
    y = lambda v: top + (h - top - bottom) * (1 - v / top_tick)
    x = lambda yr: left + (yr - y0) * bw
    bars = []
    for r in ys:
        n, rv = r['flood_days'], r['river']['95']
        if n == 0:
            continue
        yr = r['year']
        if r['full_year']:
            bars.append(f'<rect x="{x(yr) + 0.4:.1f}" y="{y(n):.1f}" width="{bw - 0.8:.1f}" height="{y(n - rv) - y(n):.1f}" fill="{RUST}"><title>{yr}: {n} flood days, {rv} with high Potomac flow</title></rect>')
            if n - rv:
                bars.append(f'<rect x="{x(yr) + 0.4:.1f}" y="{y(n - rv):.1f}" width="{bw - 0.8:.1f}" height="{y(0) - y(n - rv):.1f}" fill="{GREEN}"><title>{yr}: {n - rv} tidal or surge flood days</title></rect>')
        else:
            bars.append(f'<rect x="{x(yr) + 0.4:.1f}" y="{y(n):.1f}" width="{bw - 0.8:.1f}" height="{y(0) - y(n):.1f}" fill="{GREY}" stroke="#8b928c" stroke-width="0.6"><title>{yr}: at least {n} flood days; only {r["observed_days"]} of {r["days"]} days observed</title></rect>')
    # line: the same years with sea level held at its 1930s height; broken at poor years
    segs, cur = [], []
    for r in ys:
        if r['full_year']:
            cur.append((x(r['year']) + bw / 2, y(r['flood_days_1930s_level'])))
        elif cur:
            segs.append(cur)
            cur = []
    if cur:
        segs.append(cur)
    line = ''.join('<polyline fill="none" stroke="#111" stroke-width="1.4" points="' + ' '.join(f'{a:.1f},{b:.1f}' for a, b in sg) + '"/>' for sg in segs if len(sg) > 1)
    step = 5 if top_tick <= 30 else 10
    ticks = ''.join(f'<path d="M{left} {y(v):.1f}H{w - right}" stroke="#d4d7d2"/><text x="{left - 6}" y="{y(v) + 4:.1f}" text-anchor="end" font-size="12">{v}</text>' for v in range(0, top_tick + 1, step))
    xt = ''.join(f'<text x="{x(yr) + bw / 2:.1f}" y="{y(0) + 18:.1f}" text-anchor="middle" font-size="12">{yr}</text>' for yr in (1940, 1960, 1980, 2000, 2020))
    peak = max(ys, key=lambda r: r['flood_days'])
    px = x(peak['year']) + bw / 2
    note = (f'<text x="{px - 6:.1f}" y="{y(peak["flood_days"]) + 4:.1f}" text-anchor="end" font-size="13" font-weight="bold">{peak["year"]}: {peak["flood_days"]} days</text>')
    fy = h - bottom + 40
    if wide:
        leg = (f'<rect x="{left}" y="{fy - 9}" width="11" height="11" fill="{GREEN}"/><text x="{left + 16}" y="{fy}" font-size="12">Tidal or surge</text>'
               f'<rect x="{left + 120}" y="{fy - 9}" width="11" height="11" fill="{RUST}"/><text x="{left + 136}" y="{fy}" font-size="12">High Potomac flow (top 5% of days)</text>'
               f'<rect x="{left + 342}" y="{fy - 9}" width="11" height="11" fill="{GREY}" stroke="#8b928c" stroke-width="0.6"/><text x="{left + 358}" y="{fy}" font-size="12">Under 90% of days observed</text>'
               f'<path d="M{left} {fy + 20}h11" stroke="#111" stroke-width="1.4"/><text x="{left + 16}" y="{fy + 24}" font-size="12">Same years with sea level held at its 1930s height</text>')
    else:
        leg = (f'<rect x="{left}" y="{fy - 9}" width="11" height="11" fill="{GREEN}"/><text x="{left + 16}" y="{fy}" font-size="12">Tidal or surge</text>'
               f'<rect x="{left + 130}" y="{fy - 9}" width="11" height="11" fill="{RUST}"/><text x="{left + 146}" y="{fy}" font-size="12">High Potomac flow</text>'
               f'<rect x="{left}" y="{fy + 12}" width="11" height="11" fill="{GREY}" stroke="#8b928c" stroke-width="0.6"/><text x="{left + 16}" y="{fy + 21}" font-size="12">Under 90% of days observed</text>'
               f'<path d="M{left} {fy + 38}h11" stroke="#111" stroke-width="1.4"/><text x="{left + 16}" y="{fy + 42}" font-size="12">Same years, sea level at its 1930s height</text>')
    t1 = 'Days a year above the minor-flood level, Washington, DC' if wide else 'Days a year above the minor-flood level'
    t2 = f'Hourly water levels, NOAA gauge 8594900, {y0}–{y1}' if wide else f'Washington, DC gauge 8594900, hourly, {y0}–{y1}'
    s = d['stations'][DC]['summary']
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-labelledby="t d">
<title id="t">{t1}</title>
<desc id="d">Bar chart of flood days per year from {y0} to {y1}. Years before 1960 have 0 to 4. Years from 2016 to 2025 average {s['recent']['mean']:.1f}. A black line shows the same years with sea level held at its 1930s height; it stays near 1 or below.</desc>
<rect width="{w}" height="{h}" fill="#fafbf9"/>
<g font-family="Arial, sans-serif" fill="{INK}">
<text x="{left}" y="28" font-size="{19 if wide else 17}">{t1}</text>
<text x="{left}" y="48" font-size="13" fill="{MUTED}">{t2}</text>
{ticks}
{''.join(bars)}
{line}
{note}
{xt}
{leg}
</g></svg>
'''


def table(head, body):
    return '<div class="connection"><table><thead><tr>' + ''.join(f'<th>{e(c)}</th>' for c in head) + '</tr></thead><tbody>' + ''.join('<tr>' + ''.join(f'<td>{c}</td>' for c in row) + '</tr>' for row in body) + '</tbody></table></div>'


def f1(x):
    return f'{x:.1f}'


def long_month(iso):
    t = date.fromisoformat(iso)
    return f'{t.strftime("%B")} {t.year}'


def mdy(s):
    m, _, y = s.split('/')
    return date(int(y), int(m), 1).strftime('%B %Y')


def pfmt(p):
    return 'under 0.001' if p < 0.001 else f'{p:.3f}'


def page(d):
    dc = d['stations'][DC]
    s = dc['summary']
    r95 = s['river']['95']
    r90, r99 = s['river']['90'], s['river']['99']
    tr = dc['sea_level_trend_computed']
    bal, ann = d['stations'][BAL], d['stations'][ANN]
    nc = d['noaa_comparison'][DC]
    em, lm, rm = s['early']['mean'], s['late']['mean'], s['recent']['mean']
    n_recent, cf_recent = s['recent']['flood_days'], s['recent']['flood_days_1930s_level']
    thr_ft, thr_m = dc['threshold_ft'], dc['threshold_m_above_station_datum']
    above_ft = dc['threshold_above_mhhw_m'] / FT
    since = tr['mm_per_year'] * (2025.5 - REF_YEAR) / 1000
    cuts = d['river']['percentile_cuts_cfs']
    poor = [r for r in dc['years'] if not r['full_year']]
    last_year = dc['years'][-1]['year']

    dec_rows = [[f'{x["decade"]}s ({x["full_years"]} yrs)', f1(x['per_year']), f1(x['river_per_year']), f1(x['at_1930s_level_per_year'])] for x in d['decades_dc']]
    decade_table = table(['Decade (full years)', 'Flood days a year', 'Of these, high Potomac flow', 'At 1930s sea level'], dec_rows)

    def ctl(st):
        t = d['stations'][st]['summary']
        return [e(d['stations'][st]['name']), f1(t['early']['mean']), f1(t['recent']['mean']), f1(t['recent']['flood_days_1930s_level'] / t['recent']['full_years'])]
    ctl_table = table(['Gauge', '1931–60', '2016–25', '2016–25 at 1930s sea level'], [ctl(DC), ctl(BAL), ctl(ANN)])
    ctl_rows = ''.join(
        f'<li>{e(d["stations"][st]["name"])} (station {st}): NOAA minor level {d["stations"][st]["threshold_ft"]} ft above station datum, {d["stations"][st]["threshold_above_mhhw_m"]:.2f} m above mean higher high water; sea-level trend {d["stations"][st]["sea_level_trend_computed"]["mm_per_year"]:.2f} mm a year from monthly means, NOAA publishes {d["stations"][st]["sea_level_trend_noaa_mm_per_year"]:.2f}; {d["stations"][st]["summary"]["full_years"]} full years of {d["stations"][st]["summary"]["years_total"]}.</li>'
        for st in (DC, BAL, ANN))
    gap_table = table(['Year', 'Days observed', 'Flood days seen'], [[r['year'], f'{r["observed_days"]} of {r["days"]}', r['flood_days']] for r in poor])
    nr = nc['years_differing_by_2_or_more']
    diff_table = table(['Year', 'Our count', 'NOAA count'], [[x['year'], x['ours'], x['noaa']] for x in nr])
    ratio_r = s['ratio_recent_to_early']
    head = '''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{title} — Science Sleuth</title><meta name="description" content="Days a year above NOAA's minor-flood level at the Washington, DC tide gauge, 1931–2025, with data gaps, Potomac river floods and sea-level rise separated."><link rel="stylesheet" href="style.css?v=7"><link rel="stylesheet" href="case.css"><style>.case>figure{{max-width:720px}}</style><link rel="stylesheet" href="navigation.css?v=1"></head><body><header class="site-header"><h1><a href="./">Science Sleuth</a></h1><details class="site-menu"><summary>Menu</summary><nav aria-label="Main menu"><a href="./">All investigations</a><a href="dc-review.html">DC spending</a><a href="./?category=science">Space &amp; environment</a><a href="shredded.html">Document reconstruction</a><a href="ppp.html">Pandemic business loans</a><a href="federal.html">Federal contracts</a><a href="dc-archive.html">Search DC records</a></nav></details></header><main class="case"><p class="category">Environment · Tide gauge</p>
'''.format(title=e(d['title']))
    body = f'''<h2>{e(d['title'])}</h2>
<p>Yes. The Washington tide gauge logged {f1(em)} days a year above NOAA’s minor-flood level in 1931–1960, {f1(lm)} a year in 1996–2025 and {f1(rm)} a year in 2016–2025, about {ratio_r:.0f} times the early rate. Gaps in the record do not explain this, and neither do Potomac River floods: with high-river days set aside, the yearly count still rose from {f1(r95['early_nonriver_mean'])} to {f1(r95['recent_nonriver_mean'])}. With sea level held at its 1930s height, {cf_recent} of the {n_recent} flood days in 2016–2025 would remain. The minor-flood level is the water height at which low streets and parking lots start to flood.</p>
<figure><picture><source media="(max-width: 600px)" srcset="assets/dc-tide-floods-mobile.svg"><img src="assets/dc-tide-floods.svg" alt="Bar chart of flood days a year at the Washington tide gauge, 1931 to 2025. Most years before 1990 have 0 to 4 days. The count reaches {max(r['flood_days'] for r in dc['years'])} in 2018 and averages {f1(rm)} from 2016 to 2025. A line for sea level held at its 1930s height stays near 1 day or below."></picture><figcaption>One bar per year. Rust shows flood days when the Potomac was also running high. Grey years are missing too many readings to compare. <a href="data/dc-tide-floods.json">Counts</a> from NOAA’s <a href="{DATA_URL}">hourly water levels</a>; the level is from NOAA’s <a href="{MD_URL.format(DC)}">flood-level list</a> for station {DC}.</figcaption></figure>
<p><strong>Earlier work.</strong> The rise and its main cause were already known. NOAA publishes yearly high-tide flood counts and a sea-level trend for this gauge, and a <a href="https://www.wusa9.com/article/tech/science/climate-science/verify-dc-is-flooding-more-often/65-77603f17-9c15-4b10-8852-63a99ba8116f">WUSA9 report</a> using NOAA data said such floods had roughly tripled and quoted a NOAA scientist blaming sea-level rise. Our own count from the hourly record agrees with NOAA’s ({nc['ours_total']} against {nc['noaa_total']} flood days over {nc['years_compared']} years). What we add is three tests of the rise. We counted only years with at least 90% of days observed. We labeled each flood day as river-driven if the Potomac at Little Falls ran in its top {100 - RIVER_PCT}% of daily flows (at least {int(cuts[str(RIVER_PCT)]):,} cubic feet per second) that day or the day before. And we subtracted the gauge’s straight-line sea-level trend, {tr['mm_per_year']:.1f} millimeters a year or about {since:.2f} meters since the 1930s, and recounted. The idea we tested was that flood days have not increased beyond what gaps or river floods explain. The data reject it. Baltimore and Annapolis, with their own NOAA levels, show the same pattern.</p>
<p>Heights here are measured from the gauge’s own zero, called its station datum. The minor level, {thr_ft} feet or {thr_m:.2f} meters above that zero, sits {dc['threshold_above_mhhw_m']:.2f} meters ({above_ft:.1f} feet) above mean higher high water: the average height of the higher of each day’s two high tides, as measured in {dc['datum_epoch']}.</p>
<p><strong>What this does not show.</strong> It does not show why any single day flooded. A storm can raise the sea and the river together, so “river-driven” is a flow rule, not a finding about causes. The sea-level trend is relative to the gauge, so it includes any sinking of the land under it. Counts are for one gauge on the Washington waterfront, not for the whole city, and a flood day here does not measure damage. We have not checked the gauge’s repair or benchmark history.</p>
<details><summary>Decade by decade</summary>{decade_table}<p class="small">Full years only. “High Potomac flow” uses the {RIVER_PCT}th-percentile rule above. The last row covers 2020–2025. Decades with fewer than ten years leave out years with gaps.</p></details>
<details><summary>Baltimore and Annapolis as controls</summary><p>These two Chesapeake Bay gauges have their own NOAA minor levels. They show whether Washington’s rise is local to one gauge. Days a year above the minor level:</p>{ctl_table}<p>Both rose sharply too: Baltimore from {f1(bal['summary']['early']['mean'])} to {f1(bal['summary']['recent']['mean'])} days a year and Annapolis from {f1(ann['summary']['early']['mean'])} to {f1(ann['summary']['recent']['mean'])}. Holding sea level at its 1930s height leaves {bal['summary']['recent']['flood_days_1930s_level']} of {bal['summary']['recent']['flood_days']} flood days in Baltimore and {ann['summary']['recent']['flood_days_1930s_level']} of {ann['summary']['recent']['flood_days']} in Annapolis for 2016–2025. We did not apply the Potomac flow rule to them because the Potomac does not feed those gauges.</p></details>
<details><summary>Data gaps and years left out</summary><p>A day counts as observed with at least {MIN_HOURS} of 24 hourly readings. Years below 90% observed are left out of every average and test. A flood day seen in such a year still counts as real, so the number shown is a minimum.</p>{gap_table}<p class="small">The Washington readings begin in 1924 but there are none for 1927–1930, so the analysis starts in 1931. Only {s['flagged_values_only']} flood day{'s' if s['flagged_values_only'] != 1 else ''} rests on a reading NOAA flagged.</p></details>
<details><summary>Comparison with NOAA’s published counts</summary><p>NOAA publishes a yearly count of days above the minor level for this station. Across {nc['years_compared']} comparable years our total is {nc['ours_total']} and NOAA’s is {nc['noaa_total']}; the counts are identical in {nc['years_identical']} years and differ by {f1(nc['mean_abs_diff'])} days on average. For 1996–2025 we count {nc['ours_late']} days and NOAA {nc['noaa_late']}. Years that differ by 2 or more days:</p>{diff_table}<p class="small">We do not know NOAA’s exact day boundary or data source for each year, so we cannot say why these years differ. Our days use local standard time and hourly readings only.</p></details>
<details><summary>Method, limits and sources</summary>
<p><strong>Water levels.</strong> We downloaded hourly heights for each year from NOAA’s <a href="{DATA_URL}">data API</a>, in meters above station datum, local standard time. A flood day is a day with at least one hourly value above NOAA’s minor level. The Washington level is <code>nos_minor</code> = {thr_ft} in NOAA’s <a href="{MD_URL.format(DC)}">flood-level list</a>; the list gives no unit or datum, so we inferred feet above station datum. That reading reproduces NOAA’s published yearly counts ({nc['ours_total']} days against {nc['noaa_total']}), which supports it. A second check agrees: the list’s three Weather Service levels (9.85, 11.05 and 11.55) minus mean lower low water, 4.55 ft above station datum in NOAA’s <a href="{DATUMS_URL}">datum list</a>, equal the Weather Service’s own flood stages for the gauge, 5.3, 6.5 and 7.0 ft above mean lower low water (<a href="{NWPS_URL}">gauge WASD2</a>). NOAA’s datum list puts mean higher high water at {dc['mhhw_m_above_station_datum']:.3f} m on the same scale. NOAA also lists a separate National Weather Service minor level of {d['nws_threshold_check']['threshold_ft']} ft. That is the stage the Weather Service set from 7 April 2025 (<a href="{NWS_2025_URL}">notice</a>), so applying it to 1931–2025 is a sensitivity check, not the level in use at the time. With that higher level the count rises from {f1(d['nws_threshold_check']['early_mean'])} a year (1931–1960) to {f1(d['nws_threshold_check']['late_mean'])} (1996–2025) and {f1(d['nws_threshold_check']['recent_mean'])} (2016–2025), still a clear rise.</p>
<p><strong>River rule.</strong> Daily mean flow of the Potomac at Little Falls (USGS gauge <a href="{USGS_PAGE}">01646500</a>, parameter 00060) from {long_month(d['river']['first_day'])} to 2025, {d['river']['days_with_flow']:,} days. A flood day is river-driven when flow that day or the day before was at or above the {RIVER_PCT}th percentile ({int(cuts[str(RIVER_PCT)]):,} cubic feet per second). At the 90th percentile ({int(cuts['90']):,}) the yearly rate with high-river days set aside goes from {f1(r90['early_nonriver_mean'])} to {f1(r90['recent_nonriver_mean'])}; at the 99th ({int(cuts['99']):,}) from {f1(r99['early_nonriver_mean'])} to {f1(r99['recent_nonriver_mean'])}. Of the {n_recent} flood days in 2016–2025, {r95['recent_river']} had high flow and {n_recent - r95['recent_river']} did not.</p>
<p><strong>Sea level.</strong> The trend is a straight line through monthly mean sea level with the seasonal cycle removed, {tr['months']:,} months from {tr['first']} to {tr['last']}: {tr['mm_per_year']:.2f} mm a year, plus or minus {tr['ci95_mm_per_year']:.2f} (95% range, adjusted for month-to-month correlation). NOAA publishes {dc['sea_level_trend_noaa_mm_per_year']:.2f} mm a year for {mdy(dc['sea_level_trend_noaa_span'][0])} to {mdy(dc['sea_level_trend_noaa_span'][1])} (<a href="{TREND_URL.format(DC)}">NOAA sea-level trends</a>). For the recount, each day’s highest reading is lowered by the trend times the years since {REF_YEAR:.0f}, the middle of 1931–1940. Sea level at this gauge did not rise at a perfectly steady rate, so a straight line is an approximation and the {cf_recent} remaining days could be too many or too few.</p>
<p><strong>Tests.</strong> Comparing 1931–1960 ({s['early']['full_years']} full years) with 1996–2025 ({s['late']['full_years']} full years), the difference in yearly counts is not likely by chance (shuffle test, which swaps the years between the two periods 20,000 times, p {pfmt(s['perm_p_late_vs_early'])}). A Mann–Kendall test, which asks whether counts rise or fall steadily over the years, gives p {pfmt(s['mk_all']['p_two_sided'])} on all {s['full_years']} full years; p {pfmt(r95['mk_nonriver']['p_two_sided'])} with high-river days set aside; and p {pfmt(s['counterfactual_mk']['p_two_sided'])} on the counts with sea level held at its 1930s height, so no trend remains there. These tests treat years as independent.</p>
<ul>{ctl_rows}</ul>
<p>Limits: hourly readings can miss a short peak that NOAA’s finer readings catch; one gauge stands for the whole waterfront; storms can raise sea and river together; the sea-level trend is linear; we did not examine gauge moves, dredging or changes in the channel.</p>
<p>This page was drafted with an AI assistant (Claude). Every figure on it is computed by the reproduction script from the frozen inputs, not typed by hand.</p>
<p><a href="data/dc-tide-floods.json">Results file</a> · <a href="https://github.com/pranava0x0/sciencesleuth/tree/main/data/evidence/dc-tide-floods">Frozen inputs</a> · <a href="https://github.com/pranava0x0/sciencesleuth/blob/main/scripts/dc_tide_floods.py">Reproduction code</a> · <a href="https://github.com/pranava0x0/sciencesleuth/blob/main/scripts/dc_tide_floods_fetch.py">Download code</a></p></details>
<p><a href="./">← All investigations</a></p>
</main><footer><a href="./">Science Sleuth</a><span>Data through {last_year}</span></footer><script src="navigation.js?v=1"></script></body></html>
'''
    return head + body


def main():
    if '--freeze' in sys.argv:
        freeze()
    d = analyze()
    (DOCS / 'data').mkdir(exist_ok=True)
    (DOCS / 'assets').mkdir(exist_ok=True)
    (DOCS / 'data/dc-tide-floods.json').write_text(json.dumps(_stable(d, 10), indent=1, ensure_ascii=False) + '\n')
    (DOCS / 'assets/dc-tide-floods.svg').write_text(chart(d, True))
    (DOCS / 'assets/dc-tide-floods-mobile.svg').write_text(chart(d, False))
    (DOCS / 'dc-tide-floods.html').write_text(page(d))
    s = d['stations'][DC]['summary']
    print(f"DC flood days/yr: {s['early']['mean']:.2f} (1931-60), {s['late']['mean']:.2f} (1996-2025), {s['recent']['mean']:.2f} (2016-25); at 1930s level 2016-25: {s['recent']['flood_days_1930s_level']} of {s['recent']['flood_days']}")


if __name__ == '__main__':
    main()
