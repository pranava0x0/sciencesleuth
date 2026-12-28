"""Since 1961, has Reagan National Airport gained 90°F days and 75°F nights faster than four nearby stations?

Builds docs/data/dc-heat-record.json, two chart SVGs and docs/dc-heat-record.html from the
compact inputs kept in data/evidence/dc-heat-record/.

    python3 scripts/dc_heat_record.py            # rebuild outputs from the frozen inputs
    python3 scripts/dc_heat_record.py --freeze   # rebuild the frozen inputs from the raw downloads first

--freeze reads the newest dated folder written by scripts/dc_heat_record_fetch.py under
data/raw/new/dc-heat-record/ (set SLEUTH_RAW to read another checkout's data/raw/new, or
HEAT_RUN=YYYY-MM-DD to pick a folder). The default run reads only data/evidence/dc-heat-record/.
Python standard library only.

Design, fixed before any count was computed (see DESIGN below and the page's method section):
  * Stations: GHCN-Daily USW00013743 (Reagan National, the official Washington record) against
    USW00093738 (Dulles), USW00093721 (BWI), USW00013734 (Martinsburg) and USC00180700 (Beltsville).
  * Years 1961-2025. A day counts for a comparison only if every station in it has a daily high and
    low with no NOAA quality flag. A station-year enters only if at least 330 such shared days fall in
    the year and at least 138 of the 153 May-September days.
  * Counts: days with a high at or above 90°F and 95°F; nights with a low at or above 75°F and 70°F.
    90°F days and 75°F nights are the main measures; 95°F and 70°F are reported beside them.
  * Statistic: D(y) = National count minus the reference count (for the main comparison, minus the
    average of the four references, counted on days all five report). Theil-Sen slope of D against
    year, in days per decade, with a 95% interval from a moving-block bootstrap (5-year blocks,
    2,000 resamples, fixed seed). Null: slope zero. "Faster" means the interval lies above zero.
  * Sensitivity: each reference alone; 2014 and 2015 removed (the reported sensor fault); and a
    slope computed only within periods between documented station-history breaks (HOMR).

Added after the results were seen (see interval_checks): the main comparison's 95% interval by three
other standard methods, because the planned interval for 75°F nights only just includes zero.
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
import sys
from datetime import date, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAWBASE = Path(os.environ.get('SLEUTH_RAW', ROOT / 'data/raw/new')) / 'dc-heat-record'
EVID = ROOT / 'data/evidence/dc-heat-record'
DOCS = ROOT / 'docs'
SLUG = 'dc-heat-record'
TITLE = 'Since 1961, has Reagan National Airport gained 90°F days and 75°F nights faster than nearby stations?'

FIRST, LAST = 1961, 2025
MIN_DAYS, MIN_MAYSEP = 330, 138          # of 365/366 days, and of the 153 May-September days
MEASURES = {                              # key: (element, threshold °F, label)
    'hot90': ('tmax', 90, 'days at or above 90°F'),
    'night75': ('tmin', 75, 'nights at or above 75°F'),
    'hot95': ('tmax', 95, 'days at or above 95°F'),
    'night70': ('tmin', 70, 'nights at or above 70°F'),
}
MAIN = ('hot90', 'night75')
BLOCK, RESAMPLES, SEED = 5, 2000, 20261222
FAULT_YEARS = (2014, 2015)               # reported fault: January 2014 to the sensor swap in August 2015
FAULT_MONTHS = ((2014, 1), (2015, 7))    # months inside the reported window used for the step check
STEP_BASE = (2010, 2019)                 # comparison years for the step check (window and Aug 2015 left out)

NATIONAL = 'USW00013743'
STATIONS = {
    'USW00013743': ('Reagan National', 'Washington Reagan National Airport, VA'),
    'USW00093738': ('Dulles', 'Washington Dulles International Airport, VA'),
    'USW00093721': ('BWI', 'Baltimore-Washington International Airport, MD'),
    'USW00013734': ('Martinsburg', 'Martinsburg Eastern West Virginia Regional Airport, WV'),
    'USC00180700': ('Beltsville', 'Beltsville, MD (cooperative observer, US Department of Agriculture research farm)'),
}
REFS = [s for s in STATIONS if s != NATIONAL]
HOMR_IDS = {'USW00013743': '20027254', 'USW00093738': '20027277', 'USW00093721': '20009551',
            'USW00013734': '10013117', 'USC00180700': '20009538'}

# Station-history breaks inside 1961-2025, from the HOMR records saved by the fetch step and frozen
# in data/evidence/dc-heat-record/homr.json. Rule, fixed before counting: a HOMR relocation entry,
# a coordinate change of more than half a mile that lasted over a year, a change of temperature
# observation time, or a change of temperature instrument type (other than the relabelling of the
# same ASOS sensor). The year containing a break is left out of the within-period slope.
BREAKS = {
    'USW00013743': [(1998, '1998-02-01', 'HOMR relocation 0.2 mi W; automated station (ASOS) commissioned')],
    'USW00093738': [(1962, '1962-11-17', 'HOMR coordinates move about 1.1 mi north as the airport opens'),
                    (1963, '1963-03-01', 'HOMR temperature observation time changes from 16:30 to midnight'),
                    (1992, '1992-01-01', 'HOMR temperature instrument changes from max-min thermometers to a hygrothermometer'),
                    (1996, '1996-05-01', 'HOMR relocation 1 mi SSW; ASOS commissioned')],
    'USW00093721': [(1996, '1996-04-01', 'HOMR relocation 0.9 mi SW; ASOS commissioned')],
    'USW00013734': [(1999, '1999-08-13', 'HOMR temperature instrument changes from max-min thermometers to a hygrothermometer'),
                    (2000, '2000-11-29', 'HOMR relocation 0.6 mi NE; ASOS commissioned')],
    'USC00180700': [(1963, '1963-09-11', 'HOMR coordinates move about 1.5 mi'),
                    (1969, '1969-10-21', 'HOMR coordinates move about 2.7 mi west'),
                    (1972, '1972-04-01', 'HOMR coordinates move back about 2.7 mi east'),
                    (1995, '1995-04-01', 'HOMR relocation 2 mi W after a one-year gap in the record'),
                    (2001, '2001-10-20', 'HOMR coordinates move about 2.5 mi west (may record the 1995 move)'),
                    (2022, '2022-03-11', 'HOMR temperature instrument changes from max-min thermometers to an electronic (Nimbus) sensor')],
}

URLS = {
    'ncei': 'https://www.ncei.noaa.gov/access/services/data/v1',
    'ncei_doc': 'https://www.ncei.noaa.gov/support/access-data-service-api-user-documentation',
    'homr': 'https://www.ncei.noaa.gov/access/homr/',
    'nws_history': 'https://www.weather.gov/media/ilx/History/washdc_wb.pdf',
    'nps': 'https://www.nps.gov/articles/weather-data-analysis-for-the-national-mall-and-memorial-park.htm',
    'klinger': 'https://mason.gmu.edu/~bklinger/Weather/dchotdays.html',
    'cwg2013': 'https://www.washingtonpost.com/news/capital-weather-gang/wp/2013/11/21/inside-washington-d-c-s-urban-heat-island-effect/',
    'cato': 'https://www.cato.org/blog/too-hot-washington-climate-mystery',
    'dcist': 'https://dcist.com/story/12/08/17/resolved-ronald-reagan-is-ruining-d/',
    'blog2015': 'https://wideworldofweather.blogspot.com/2015/08/where-has-triple-digit-heat-gone.html',
    'wapo2015': 'https://www.washingtonpost.com/news/capital-weather-gang/wp/2015/08/05/is-washington-d-c-s-official-temperature-station-reading-way-too-hot/',
}


def _stable(o, nd):
    if isinstance(o, float):
        return round(o, nd)
    if isinstance(o, dict):
        return {k: _stable(v, nd) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_stable(v, nd) for v in o]
    return o


def e(s):
    return html.escape(str(s), quote=False)


# ---------------------------------------------------------------- freeze

def run_folder():
    if os.environ.get('HEAT_RUN'):
        return RAWBASE / os.environ['HEAT_RUN']
    runs = sorted(p for p in RAWBASE.iterdir() if p.is_dir() and (p / 'manifest.json').exists())
    if not runs:
        sys.exit(f'no raw downloads in {RAWBASE}; run scripts/dc_heat_record_fetch.py first')
    return runs[-1]


def qflag(attr):
    """GHCN-Daily attributes are 'MFLAG,QFLAG,SFLAG[,TIME]'; the second field is the quality flag."""
    parts = (attr or '').split(',')
    return parts[1].strip() if len(parts) > 1 else ''


def read_raw(path):
    """Yield (date, tmax, tmin, tmax_qflag, tmin_qflag) from a daily-summaries CSV."""
    for r in csv.DictReader(io.StringIO(path.read_text(encoding='utf-8'))):
        yield r['DATE'], r['TMAX'].strip(), r['TMIN'].strip(), qflag(r.get('TMAX_ATTRIBUTES')), qflag(r.get('TMIN_ATTRIBUTES'))


def units_check(run, sid):
    """Compare the units=standard and units=metric responses for 2020-2025 day by day."""
    std = {d: (x, n) for d, x, n, _, _ in read_raw(run / f'{sid}_2020-2025_standard.csv')}
    met = {d: (x, n) for d, x, n, _, _ in read_raw(run / f'{sid}_2020-2025_metric.csv')}
    n, worst = 0, 0.0
    for d, (x, m) in met.items():
        for a, b in zip(std.get(d, ('', '')), (x, m)):
            if a and b:
                n += 1
                worst = max(worst, abs(float(a) - (float(b) * 9 / 5 + 32)))
    return {'values_compared': n, 'max_abs_diff_F': round(worst, 3)}


def homr_extract(run, sid):
    st = json.loads((run / f'homr_{sid}.json').read_text())['stationCollection']['stations'][0]
    loc = st.get('location', {})
    span = lambda x: [x.get('date', {}).get('beginDate', '')[:10], x.get('date', {}).get('endDate', '')[:10]]
    return {
        'ncdc_id': st['ncdcStnId'], 'name': st['header']['preferredName'], 'period_of_record': st['header']['por'],
        'relocations': [[r['date'][:10], r['relocation']] for r in st.get('relocations', [])],
        'coordinates': [span(p) + [p['latitude_dec'], p['longitude_dec']] for p in loc.get('latLonPairs', [])],
        'temperature': [span(x) + [x.get('observationTime'), (x.get('equipment') or {}).get('equipment')]
                        for x in st.get('elements', []) if x.get('element') == 'TEMP'],
        'platforms': [[p['platform']] + span(p) for p in st.get('platforms', [])],
    }


def freeze():
    run = run_folder()
    man = json.loads((run / 'manifest.json').read_text())
    for name, m in man.items():  # the saved bytes are the ones the manifest describes
        if hashlib.sha256((run / name).read_bytes()).hexdigest() != m['sha256']:
            sys.exit(f'{name}: checksum differs from manifest')
    EVID.mkdir(parents=True, exist_ok=True)
    flags = {}
    for sid in STATIONS:
        rows, nflag = {}, 0
        for name in sorted(n for n in man if n.startswith(sid) and n.endswith('_standard.csv')):
            for d, x, n, qx, qn in read_raw(run / name):
                if not FIRST <= int(d[:4]) <= LAST:
                    continue
                nflag += bool(x and qx) + bool(n and qn)
                rows[d] = (x if not qx else '', n if not qn else '')
        flags[sid] = nflag
        text = 'date,tmax,tmin\n' + ''.join(f'{d},{x},{n}\n' for d, (x, n) in sorted(rows.items()))
        buf = io.BytesIO()
        with gzip.GzipFile(filename='', mode='wb', fileobj=buf, mtime=0) as g:
            g.write(text.encode())
        (EVID / f'{sid}.csv.gz').write_bytes(buf.getvalue())
    meta = {
        'retrieved': run.name,
        'flagged_values_removed': flags,
        'units_check': {sid: units_check(run, sid) for sid in STATIONS},
        'manifest': {k: {x: v[x] for x in ('url', 'what', 'retrieved', 'sha256', 'bytes')} for k, v in sorted(man.items())},
    }
    (EVID / 'meta.json').write_text(json.dumps(meta, indent=1, sort_keys=True) + '\n')
    (EVID / 'homr.json').write_text(json.dumps({sid: homr_extract(run, sid) for sid in STATIONS}, indent=1, sort_keys=True) + '\n')


# ---------------------------------------------------------------- counting

def load_station(sid):
    """{date: (tmax, tmin)} for days with both values present (flagged values were blanked at freeze)."""
    out = {}
    with gzip.open(EVID / f'{sid}.csv.gz', 'rt') as f:
        for r in csv.DictReader(f):
            if r['tmax'] and r['tmin']:
                out[r['date']] = (float(r['tmax']), float(r['tmin']))
    return out


def is_maysep(d):
    return '05' <= d[5:7] <= '09'


def year_counts(series, stations, year):
    """Counts for one year on days every listed station reports.

    Returns None when the year fails the completeness rule, else
    {'days': n, 'maysep': n, 'counts': {sid: {measure: count}}}."""
    days = [d for d in series[stations[0]] if d.startswith(f'{year}-') and all(d in series[s] for s in stations[1:])]
    maysep = sum(map(is_maysep, days))
    if len(days) < MIN_DAYS or maysep < MIN_MAYSEP:
        return None
    counts = {}
    for s in stations:
        c = {}
        for k, (el, thr, _) in MEASURES.items():
            i = 0 if el == 'tmax' else 1
            c[k] = sum(1 for d in days if series[s][d][i] >= thr)
        counts[s] = c
    return {'days': len(days), 'maysep': maysep, 'counts': counts}


def differences(series, refs):
    """{year: {measure: National minus the mean of the references}} for complete years, and the counts."""
    stations = [NATIONAL] + list(refs)
    out, detail = {}, {}
    for y in range(FIRST, LAST + 1):
        yc = year_counts(series, stations, y)
        if yc is None:
            continue
        detail[y] = yc
        out[y] = {k: yc['counts'][NATIONAL][k] - sum(yc['counts'][r][k] for r in refs) / len(refs) for k in MEASURES}
    return out, detail


# ---------------------------------------------------------------- statistics

def median(v):
    v = sorted(v)
    n = len(v)
    return v[n // 2] if n % 2 else (v[n // 2 - 1] + v[n // 2]) / 2


def segment_of(year, breaks):
    """Index of the period between breaks; None for a break year itself."""
    if year in breaks:
        return None
    return sum(1 for b in breaks if b < year)


def theil_sen(xs, ys, breaks=None):
    """Median of pairwise slopes; with breaks, only pairs inside the same period count."""
    seg = [segment_of(x, breaks) if breaks else 0 for x in xs]
    n = len(xs)
    s = [(ys[j] - ys[i]) / (xs[j] - xs[i]) for i in range(n) for j in range(i + 1, n)
         if xs[j] != xs[i] and seg[i] is not None and seg[i] == seg[j]]
    return median(s) if s else float('nan')


def block_bootstrap(xs, ys, breaks=None, block=BLOCK, reps=RESAMPLES, seed=SEED):
    """Moving-block bootstrap of the Theil-Sen slope over consecutive available years."""
    rng = random.Random(seed)
    n = len(xs)
    nb = math.ceil(n / block)
    out = []
    for _ in range(reps):
        idx = []
        for _ in range(nb):
            st = rng.randrange(n - block + 1)
            idx.extend(range(st, st + block))
        idx = idx[:n]
        idx.sort(key=lambda i: xs[i])
        v = theil_sen([xs[i] for i in idx], [ys[i] for i in idx], breaks)
        if not math.isnan(v):
            out.append(v)
    out.sort()
    q = lambda p: out[min(len(out) - 1, max(0, int(round(p * (len(out) - 1)))))]
    return {'ci95': [q(0.025), q(0.975)], 'share_at_or_below_zero': sum(v <= 0 for v in out) / len(out), 'resamples': len(out)}


def residual_bootstrap(xs, ys, block=BLOCK, reps=RESAMPLES, seed=SEED):
    """95% interval of the Theil-Sen slope: keep every year, resample circular blocks of residuals about the trend."""
    rng, n = random.Random(seed), len(xs)
    b = theil_sen(xs, ys)
    a = median([y - b * x for x, y in zip(xs, ys)])
    res = [y - a - b * x for x, y in zip(xs, ys)]
    centre = sum(res) / n
    out = []
    for _ in range(reps):
        draw = []
        while len(draw) < n:
            st = rng.randrange(n)
            draw.extend(res[(st + i) % n] - centre for i in range(block))
        out.append(theil_sen(xs, [a + b * x + e_ for x, e_ in zip(xs, draw)]))
    out.sort()
    return b, [out[int(round(p * (reps - 1)))] for p in (0.025, 0.975)]


def ols_newey_west(xs, ys, lags=BLOCK):
    """Least-squares slope with a Newey-West (Bartlett) standard error; interval is slope ± 1.96 standard errors."""
    n = len(xs)
    mx, my = sum(xs) / n, sum(ys) / n
    sxx = sum((x - mx) ** 2 for x in xs)
    b = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sxx
    u = [(x - mx) * (y - my - b * (x - mx)) for x, y in zip(xs, ys)]
    s = sum(v * v for v in u)
    for k in range(1, lags + 1):
        s += 2 * (1 - k / (lags + 1)) * sum(u[i] * u[i - k] for i in range(k, n))
    se = math.sqrt(s) / sxx
    return b, [b - 1.96 * se, b + 1.96 * se]


def interval_checks(diff, measure):
    """Post hoc: does the main comparison's reading depend on how the 95% interval is computed?"""
    years = sorted(diff)
    ys = [diff[y][measure] for y in years]
    b = theil_sen(years, ys)
    rows = [('pairs_block_3', 'Planned method with 3-year blocks', b, block_bootstrap(years, ys, block=3)['ci95']),
            ('residual_block_5', 'Resampling 5-year blocks of residuals about the trend', *residual_bootstrap(years, ys)),
            ('ols_newey_west', 'Least-squares trend, standard error adjusted for autocorrelation', *ols_newey_west(years, ys))]
    return [{'method': m, 'label': l, 'per_decade': v * 10, 'ci95_per_decade': [c[0] * 10, c[1] * 10]} for m, l, v, c in rows]


def trend(diff, measure, drop=(), breaks=None):
    years = [y for y in sorted(diff) if y not in drop]
    ys = [diff[y][measure] for y in years]
    b = theil_sen(years, ys, breaks)
    bs = block_bootstrap(years, ys, breaks)
    lo, hi = bs['ci95']
    verdict = 'faster' if lo > 0 else ('slower' if hi < 0 else 'no clear difference')
    return {'per_decade': b * 10, 'ci95_per_decade': [lo * 10, hi * 10], 'share_resamples_at_or_below_zero': bs['share_at_or_below_zero'],
            'years': len(years), 'first': years[0], 'last': years[-1], 'verdict': verdict}


def step_check(series, ref):
    """Mean monthly National-minus-reference anomaly inside the reported fault window."""
    month_diff = {}
    for d, (x, n) in series[NATIONAL].items():
        y, m = int(d[:4]), int(d[5:7])
        if STEP_BASE[0] <= y <= STEP_BASE[1] and d in series[ref]:
            rx, rn = series[ref][d]
            month_diff.setdefault((y, m), []).append((x - rx, n - rn))
    month_diff = {k: v for k, v in month_diff.items() if len(v) >= 20}
    inside = lambda k: FAULT_MONTHS[0] <= k <= FAULT_MONTHS[1]
    out = {}
    for i, el in enumerate(('tmax', 'tmin')):
        mm = {k: sum(t[i] for t in v) / len(v) for k, v in month_diff.items()}
        base = [k for k in mm if not inside(k) and k != (2015, 8)]
        clim = {m: sum(mm[k] for k in base if k[1] == m) / max(1, sum(1 for k in base if k[1] == m)) for m in range(1, 13)}
        an = {k: mm[k] - clim[k[1]] for k in mm}
        win = [an[k] for k in mm if inside(k)]
        rest = [an[k] for k in base]
        mu = sum(rest) / len(rest)
        sd = math.sqrt(sum((v - mu) ** 2 for v in rest) / (len(rest) - 1))
        out[el] = {'window_mean_F': sum(win) / len(win), 'window_months': len(win), 'other_months': len(rest), 'other_months_sd_F': sd,
                   'standard_errors': (sum(win) / len(win)) / (sd / math.sqrt(len(win)))}
    return out


def night_warming(series, years):
    """Did National's summer nights warm faster than the references'? Added after the counts were read.

    Counts above a fixed threshold grow faster wherever nights already sit close to it, so the
    average June-August low is compared directly on days all five stations report. The last block moves
    each of National's 1961-1990 nights up by the references' average summer warming and recounts the
    nights at or above 75°F; readings are whole degrees, so a fractional shift is a weighted
    average of the two nearest whole-degree shifts."""
    stations = [NATIONAL] + REFS
    shared = {y: [d for d in series[NATIONAL] if d.startswith(f'{y}-') and all(d in series[s] for s in REFS)] for y in years}
    low = {s: [sum(series[s][d][1] for d in shared[y] if d[5:7] in ('06', '07', '08')) / sum(d[5:7] in ('06', '07', '08') for d in shared[y])
               for y in years] for s in stations}
    ref = [sum(low[s][i] for s in REFS) / len(REFS) for i in range(len(years))]
    gap = [a - b for a, b in zip(low[NATIONAL], ref)]
    def t(ys):
        b, c = residual_bootstrap(years, ys)
        return {'per_decade_F': b * 10, 'ci95_per_decade_F': [c[0] * 10, c[1] * 10]}
    early, late = [i for i, y in enumerate(years) if y <= 1990], [i for i, y in enumerate(years) if y >= 1996]
    shift = lambda ys: sum(ys[i] for i in late) / len(late) - sum(ys[i] for i in early) / len(early)
    w = shift(ref)
    n = math.floor(w)
    count = lambda k: sum(series[NATIONAL][d][1] + k >= 75 for i in early for d in shared[years[i]]) / len(early)
    return {'months': 'June-August', 'years': len(years), 'national': t(low[NATIONAL]), 'references': t(ref), 'gap': t(gap), 'mean_gap_F': sum(gap) / len(gap),
            'warming_1961_1990_to_1996_2025_F': {'national': shift(low[NATIONAL]), 'references': w},
            'national_nights75_per_year': {'1961-1990': count(0), 'if_warmed_like_references': (1 - (w - n)) * count(n) + (w - n) * count(n + 1),
                                           '1996-2025': sum(series[NATIONAL][d][1] >= 75 for i in late for d in shared[years[i]]) / len(late)}}


# ---------------------------------------------------------------- analysis

def analyze():
    meta = json.loads((EVID / 'meta.json').read_text())
    homr = json.loads((EVID / 'homr.json').read_text())
    series = {s: load_station(s) for s in STATIONS}
    comps = {'all': REFS}
    comps.update({r: [r] for r in REFS})
    results, yearly, coverage = {}, {}, {}
    for key, refs in comps.items():
        diff, detail = differences(series, refs)
        if key == 'all':
            checks = {k: interval_checks(diff, k) for k in MAIN}
        brk = sorted({b[0] for s in [NATIONAL] + refs for b in BREAKS[s]})
        res = {}
        for k in MEASURES:
            res[k] = {'all_years': trend(diff, k),
                      'without_2014_2015': trend(diff, k, drop=FAULT_YEARS),
                      'within_break_periods': trend(diff, k, breaks=brk)}
        results[key] = res
        coverage[key] = {'years_used': len(diff), 'years_missing': [y for y in range(FIRST, LAST + 1) if y not in diff], 'break_years': brk}
        yearly[key] = [{'year': y, 'shared_days': detail[y]['days'], 'national': detail[y]['counts'][NATIONAL],
                        'references': {r: detail[y]['counts'][r] for r in refs}, 'difference': diff[y]} for y in sorted(diff)]
    # Plain decade averages of the main comparison, for the reader.
    rows = yearly['all']
    periods = {}
    for (y0, y1) in ((1961, 1990), (1996, 2025)):
        sel = [r for r in rows if y0 <= r['year'] <= y1]
        periods[f'{y0}-{y1}'] = {'years': len(sel), **{k: {'national': sum(r['national'][k] for r in sel) / len(sel),
                                                          'references': sum(sum(r['references'][s][k] for s in REFS) / len(REFS) for r in sel) / len(sel),
                                                          'each': {s: sum((r['national'] if s == NATIONAL else r['references'][s])[k] for r in sel) / len(sel) for s in STATIONS}}
                                                      for k in MEASURES}}
    valid_days = {s: {'days_with_high_and_low': sum(1 for d in series[s] if FIRST <= int(d[:4]) <= LAST)} for s in STATIONS}
    return {
        'title': TITLE, 'retrieved': meta['retrieved'],
        'design': {'years': [FIRST, LAST], 'min_shared_days': MIN_DAYS, 'min_may_sep_days': MIN_MAYSEP,
                   'measures': {k: {'element': v[0], 'threshold_F': v[1], 'label': v[2]} for k, v in MEASURES.items()}, 'main': list(MAIN),
                   'block_years': BLOCK, 'resamples': RESAMPLES, 'seed': SEED, 'fault_years_dropped': list(FAULT_YEARS),
                   'breaks': {s: [{'year': b[0], 'date': b[1], 'what': b[2]} for b in v] for s, v in BREAKS.items()}},
        'stations': {s: {'short': v[0], 'name': v[1], 'homr_id': HOMR_IDS[s]} for s, v in STATIONS.items()},
        'units_check': meta['units_check'], 'flagged_values_removed': meta['flagged_values_removed'], 'valid_days': valid_days,
        'results': results, 'interval_checks_added_after_results': checks, 'coverage': coverage, 'periods': periods,
        'night_warming_added_after_results': night_warming(series, [r['year'] for r in rows]),
        'step_check': {r: step_check(series, r) for r in REFS},
        'yearly': yearly, 'homr': homr, 'manifest': meta['manifest'],
    }


# ---------------------------------------------------------------- chart

def fmt(v, nd=1):
    """Signed number with a true minus sign; -0.0 prints as 0.0."""
    v = round(v, nd)
    if v == 0:
        return f'{0:.{nd}f}'
    return f'{v:+.{nd}f}'.replace('-', '−')


def whole(v):
    """Round half up for counts shown to the reader (12.5 nights -> 13)."""
    return str(math.floor(v + 0.5))


def rng(v, nd=1):
    return f'{fmt(v[0], nd)} to {fmt(v[1], nd)}'


def panel(d, k, x0, y0, w, h, small):
    rows = d['yearly']['all']
    xs = [r['year'] for r in rows]
    ys = [r['difference'][k] for r in rows]
    lo = min(0, math.floor(min(ys) / 5) * 5)
    hi = math.ceil(max(ys) / 5) * 5
    left, right, top, bottom = (34, 6, 30, 24) if small else (40, 10, 34, 26)
    sx = lambda v: x0 + left + (v - FIRST) / (LAST - FIRST) * (w - left - right)
    sy = lambda v: y0 + top + (h - top - bottom) * (1 - (v - lo) / (hi - lo))
    step = 5 if hi - lo <= 25 else 10
    hi = math.ceil(hi / step) * step
    out = []
    lab = MEASURES[k][2]
    tick = 13 if small else 12
    out.append(f'<text x="{x0 + (4 if small else left - 34)}" y="{y0 + 18}" font-size="{14 if small else 15}" font-weight="bold">{lab[0].upper() + lab[1:]}</text>')
    for t in range(math.ceil(lo / step) * step, hi + 1, step):
        out.append(f'<path d="M{x0 + left} {sy(t):.1f}H{x0 + w - right}" stroke="{"#9aa29c" if t == 0 else "#dfe2de"}"/>'
                   f'<text x="{x0 + left - 5}" y="{sy(t) + 4:.1f}" text-anchor="end" font-size="{tick}">{fmt(t, 0) if t else "0"}</text>')
    for t in (1970, 1990, 2010):
        out.append(f'<text x="{sx(t):.1f}" y="{y0 + h - 7}" text-anchor="middle" font-size="{tick}">{t}</text>')
    fx0, fx1 = sx(FAULT_YEARS[0] - 0.5), sx(FAULT_YEARS[1] + 0.5)
    out.append(f'<rect x="{fx0:.1f}" y="{y0 + top}" width="{fx1 - fx0:.1f}" height="{h - top - bottom}" fill="#f1e2d6"/>')
    for x, y in zip(xs, ys):
        out.append(f'<circle cx="{sx(x):.1f}" cy="{sy(y):.1f}" r="{2.2 if small else 3}" fill="#275441"><title>{x}: {fmt(y)} {lab}</title></circle>')
    b = d['results']['all'][k]['all_years']['per_decade'] / 10
    a = median([y - b * x for x, y in zip(xs, ys)])
    out.append(f'<path d="M{sx(FIRST):.1f} {sy(a + b * FIRST):.1f}L{sx(LAST):.1f} {sy(a + b * LAST):.1f}" stroke="#a3472a" stroke-width="2"/>')
    return ''.join(out)


TREND_LABEL = 'trend (median slope of all year pairs)'


def chart(d, wide):
    """Wide chart for screens over 600px; the phone chart is 280 units wide so its
    text renders at full size (12px or more) in the 280px column of a 320px phone."""
    r = d['results']['all']
    none_clear = all(r[k]['all_years']['verdict'] == 'no clear difference' for k in MAIN)
    verdict = "Neither planned 95% range excludes zero." if none_clear else "At least one planned 95% range excludes zero."
    t1 = 'Reagan National minus the average of four nearby stations'
    muted = 'fill="#5b625d"'
    if wide:
        w, h = 720, 360
        p1, p2 = panel(d, 'hot90', 0, 56, 360, 270, False), panel(d, 'night75', 360, 56, 360, 270, False)
        title = (f'<text x="6" y="24" font-size="17">{t1}</text>'
                 f'<text x="6" y="44" font-size="12" {muted}>Counted each year on days all five stations report, 1961–2025. {verdict}</text>')
        ly = h - 12
        legend = (f'<circle cx="12" cy="{ly - 4}" r="3" fill="#275441"/><text x="20" y="{ly}" font-size="12" {muted}>one year</text>'
                  f'<path d="M84 {ly - 4}h18" stroke="#a3472a" stroke-width="2"/><text x="106" y="{ly}" font-size="12" {muted}>{TREND_LABEL}</text>'
                  f'<rect x="318" y="{ly - 10}" width="12" height="10" fill="#f1e2d6"/><text x="334" y="{ly}" font-size="12" {muted}>reported sensor fault, 2014–15</text>')
    else:
        w, h = 280, 560
        p1, p2 = panel(d, 'hot90', 0, 84, 280, 200, True), panel(d, 'night75', 0, 290, 280, 200, True)
        title = (f'<text x="4" y="18" font-size="14">Reagan National minus the average</text>'
                 f'<text x="4" y="36" font-size="14">of four nearby stations</text>'
                 f'<text x="4" y="56" font-size="12" {muted}>Each year, on days all five report</text>'
                 f'<text x="4" y="74" font-size="12" {muted}>{verdict}</text>')
        legend = (f'<circle cx="10" cy="508" r="3" fill="#275441"/><text x="20" y="512" font-size="12" {muted}>one year</text>'
                  f'<path d="M3 528h14" stroke="#a3472a" stroke-width="2"/><text x="20" y="532" font-size="12" {muted}>{TREND_LABEL}</text>'
                  f'<rect x="4" y="542" width="12" height="10" fill="#f1e2d6"/><text x="20" y="552" font-size="12" {muted}>reported 2014–15 fault</text>')
    desc = (f"Two panels. Each dot is one year's count at Reagan National minus the average count at Dulles, BWI, Martinsburg and Beltsville. "
            f"For 90°F days the trend is {fmt(r['hot90']['all_years']['per_decade'])} days per decade; for 75°F nights {fmt(r['night75']['all_years']['per_decade'])} nights per decade. "
            + verdict)
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-labelledby="t d">
<title id="t">{t1}, 1961–2025</title>
<desc id="d">{desc}</desc>
<rect width="{w}" height="{h}" fill="#fafbf9"/>
<g font-family="Arial, sans-serif" fill="#202822">
{title}
{p1}
{p2}
{legend}
</g></svg>
'''


# ---------------------------------------------------------------- page

def table(head, body):
    return '<div class="connection"><table><thead><tr>' + ''.join(f'<th>{e(c)}</th>' for c in head) + '</tr></thead><tbody>' + ''.join('<tr>' + ''.join(f'<td>{c}</td>' for c in row) + '</tr>' for row in body) + '</tbody></table></div>'


def cell(t):
    s = f"{fmt(t['per_decade'])} ({rng(t['ci95_per_decade'])})"
    return f'<strong>{s}</strong>' if t['verdict'] != 'no clear difference' else s


def long_date(s):
    t = datetime.strptime(s, '%Y-%m-%d')
    return f'{t.day} {t.strftime("%B %Y")}'


def page(d):
    R, C, P, S = d['results'], d['coverage'], d['periods'], d['step_check']
    st = d['stations']
    short = lambda s: st[s]['short']
    m90, m75 = R['all']['hot90']['all_years'], R['all']['night75']['all_years']
    faster = [(key, k) for key in R for k in MAIN if R[key][k]['all_years']['verdict'] == 'faster']
    slower = [(key, k) for key in R for k in MAIN if R[key][k]['all_years']['verdict'] == 'slower']
    main_clear = [k for k in MAIN if R['all'][k]['all_years']['verdict'] != 'no clear difference']
    lead = 'Not clearly.' if not main_clear else ('Yes.' if all(R['all'][k]['all_years']['verdict'] == 'faster' for k in MAIN) else 'Partly.')
    checks = d['interval_checks_added_after_results']
    alt_excl = lambda k: all(c['ci95_per_decade'][0] > 0 for c in checks[k])
    night_split = not main_clear and alt_excl('night75') and not alt_excl('hot90')
    if night_split:
        lead = 'Not for 90°F days. Its lead in 75°F nights probably grew, though the test we planned does not settle it, and not because its nights warmed faster.'
    W = d['night_warming_added_after_results']
    wn, wr, wg, wc = W['national'], W['references'], W['gap'], W['national_nights75_per_year']
    assert wg['ci95_per_decade_F'][0] < 0 < wg['ci95_per_decade_F'][1]      # the wording below says the nights did not warm measurably faster
    warm_line = (f" Average summer lows rose {wn['per_decade_F']:.1f}°F a decade at National and {wr['per_decade_F']:.1f}°F at the other four, so National’s nights did not warm measurably faster. "
                 'They started much closer to 75°F, so similar warming pushes more of them over that line.')
    what = lambda k: 'days at or above 90°F' if k == 'hot90' else 'nights at or above 75°F'
    p0, p1 = P['1961-1990'], P['1996-2025']
    pair_line = ''
    single = [(key, k) for key, k in faster if key != 'all']
    if single:
        def why(key, k):
            ref0, ref1 = p0[k]['each'][key], p1[k]['each'][key]
            nat0, nat1 = p0[k]['each'][NATIONAL], p1[k]['each'][NATIONAL]
            moved = 'lost' if ref1 < ref0 else 'gained'
            return (f" {short(key)} itself {moved} such days, from {whole(ref0)} a year in 1961–1990 to {whole(ref1)} in 1996–2025, "
                    f"while National went from {whole(nat0)} to {whole(nat1)}.")
        pair_line = ' Against single stations, only ' + ' and '.join(
            f"{short(key)} shows National gaining {what(k)} faster ({fmt(R[key][k]['all_years']['per_decade'])} a decade, 95% range {rng(R[key][k]['all_years']['ci95_per_decade'])})" for key, k in single) + '.' + ''.join(why(key, k) for key, k in single)
    night_txt = (f"Both ranges include zero, the second only just. Three other standard ways of computing the range, added after we saw that result, all put the night range above zero (lowest end {fmt(min(c['ci95_per_decade'][0] for c in checks['night75']))}). "
                 "Fitting only between station moves and instrument changes leaves the question open.")
    lead_p = (f"{lead} Counted on the same days at all five stations, the yearly gap between Reagan National and the average of Dulles, BWI, Martinsburg and Beltsville changed by {fmt(m90['per_decade'])} days at or above 90°F per decade "
              f"(95% range {rng(m90['ci95_per_decade'])}). The gap in nights at or above 75°F changed by {fmt(m75['per_decade'])} per decade ({rng(m75['ci95_per_decade'])}). "
              f"{night_txt if night_split else 'Both ranges include zero.' if not main_clear else ''}"
              f"{warm_line}{pair_line} National is much warmer at night throughout: {whole(p1['night75']['national'])} nights a year at or above 75°F in 1996–2025 against an average of {whole(p1['night75']['references'])} at the other four, and {whole(p0['night75']['national'])} against {whole(p0['night75']['references'])} in 1961–1990.")

    def row(key, label):
        return [label, cell(R[key]['hot90']['all_years']), cell(R[key]['night75']['all_years']), str(C[key]['years_used'])]
    main_rows = [row('all', 'Average of all four')] + [row(s, short(s)) for s in REFS]
    sens_rows = []
    for key in ['all'] + REFS:
        for k in MAIN:
            r = R[key][k]
            sens_rows.append([('Average of all four' if key == 'all' else short(key)), what(k), cell(r['all_years']), cell(r['without_2014_2015']), cell(r['within_break_periods'])])
    chk_rows = [['Planned: 5-year blocks of years', cell(m90), cell(m75)]] + [
        [e(a['label']), cell(dict(a, verdict='x' if a['ci95_per_decade'][0] > 0 or a['ci95_per_decade'][1] < 0 else 'no clear difference')),
         cell(dict(b, verdict='x' if b['ci95_per_decade'][0] > 0 or b['ci95_per_decade'][1] < 0 else 'no clear difference'))] for a, b in zip(checks['hot90'], checks['night75'])]
    sec_rows = [[('Average of all four' if key == 'all' else short(key)), cell(R[key]['hot95']['all_years']), cell(R[key]['night70']['all_years'])] for key in ['all'] + REFS]
    step_rows = [[short(s), fmt(S[s]['tmax']['window_mean_F']) + '°F', fmt(S[s]['tmin']['window_mean_F']) + '°F', f"{S[s]['tmax']['other_months_sd_F']:.1f}°F"] for s in REFS]
    drop_shift = max(abs(R[key][k]['without_2014_2015']['per_decade'] - R[key][k]['all_years']['per_decade']) for key in R for k in MAIN)
    brk_clear = [(key, k) for key in R for k in MAIN if R[key][k]['within_break_periods']['verdict'] != 'no clear difference']
    brk_rows = []
    for s in STATIONS:
        for b in d['design']['breaks'][s]:
            brk_rows.append([short(s), long_date(b['date']), e(b['what'])])
    units = d['units_check']
    worst_unit = max(v['max_abs_diff_F'] for v in units.values())
    n_unit = sum(v['values_compared'] for v in units.values())
    flags = d['flagged_values_removed']
    miss = C['all']['years_missing']
    step_big = [s for s in REFS if S[s]['tmax']['window_mean_F'] >= 1]
    checked = long_date(d['retrieved'])
    up = all(p1[k]['each'][s] > p0[k]['each'][s] for k in MAIN for s in STATIONS)
    gained = '; each of the five stations averaged more 90°F days and more 75°F nights in 1996–2025 than in 1961–1990' if up else ''
    head = f'''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{e(d['title'])} — Science Sleuth</title><meta name="description" content="Reagan National Airport against Dulles, BWI, Martinsburg and Beltsville, 1961–2025: {fmt(m90['per_decade'])} 90°F days and {fmt(m75['per_decade'])} 75°F nights per decade relative to the four, by a planned test whose ranges both include zero; other methods put the night range above zero."><link rel="stylesheet" href="style.css?v=7"><link rel="stylesheet" href="case.css"><style>.case>figure{{max-width:720px}}.case .small{{font-size:13px;color:var(--muted)}}</style><link rel="stylesheet" href="navigation.css?v=1"></head><body><header class="site-header"><h1><a href="./">Science Sleuth</a></h1><details class="site-menu"><summary>Menu</summary><nav aria-label="Main menu"><a href="./">All investigations</a><a href="dc-review.html">DC spending</a><a href="./?category=science">Space &amp; environment</a><a href="shredded.html">Document reconstruction</a><a href="ppp.html">Pandemic business loans</a><a href="federal.html">Federal contracts</a><a href="dc-archive.html">Search DC records</a></nav></details></header><main class="case"><p class="category">Environment · Washington heat record</p>
'''
    body = f'''<h2>{e(d['title'])}</h2>
<p>{lead_p}</p>
<figure><picture><source media="(max-width: 600px)" srcset="assets/{SLUG}-mobile.svg"><img src="assets/{SLUG}.svg" alt="Two charts of Reagan National Airport's yearly count minus the average of Dulles, BWI, Martinsburg and Beltsville, 1961 to 2025. For 90°F days the trend line is nearly flat ({fmt(m90['per_decade'])} per decade); for 75°F nights it rises {fmt(m75['per_decade'])} per decade, with a planned 95% range that just includes zero."></picture><figcaption>Each dot is one year. Daily highs and lows from <a href="{URLS['ncei']}">NOAA’s daily summaries</a> (GHCN-Daily). Results file: <a href="data/{SLUG}.json">{SLUG}.json</a>.</figcaption></figure>
<p><strong>Earlier work.</strong> Reagan National Airport, on the Potomac shore in Arlington, has been Washington’s official weather station since the 1940s, and forecasters have long said it runs warm. The National Park Service’s <a href="{URLS['nps']}">weather analysis for the National Mall</a> compares it with Dulles and Martinsburg descriptively and attributes its warmth, especially at night, to the urban heat island. Barry Klinger of George Mason University <a href="{URLS['klinger']}">counted National’s hot days and warm nights by decade</a> without comparing other stations. In 2013 the Washington Post’s Capital Weather Gang <a href="{URLS['cwg2013']}">charted lows at National above those at Dulles</a> for 1980–2012 and pointed to the urban heat island. A 2015 <a href="{URLS['cato']}">Cato Institute post</a> noted that National had drifted warmer than Dulles since January 2014. A 2012 <a href="{URLS['dcist']}">DCist article</a> reports a retired National Weather Service climatologist’s case that the site is unrepresentative. We did not find a published trend test of the difference between National and nearby stations, so we set one up: count the same days at each station, take National’s count minus the reference count each year, and test whether that difference has a trend. The definitions, years, completeness rule, statistic and the null (no trend) were fixed before any count was made.</p>
{table(['Compared with', '90°F days, per decade', '75°F nights, per decade', 'Years'], main_rows)}
<p class="small">Trend of National’s yearly count minus the reference count (the median of the slopes between every pair of years), in days per decade, with the 95% range from a 5-year block bootstrap in brackets. Positive means National gained more. Bold where the range excludes zero. Years are those that met the completeness rule.</p>
<p><strong>What this does not show.</strong> A faster rise at one airport would not, by itself, separate urban growth, the river next to the runway, instruments and regional climate; nor does a matching rise mean National is accurate. The references are not untouched countryside: Dulles and BWI sit in suburbs that grew rapidly after 1961, the NPS analysis found Dulles warmed the most of the stations it examined, and Beltsville lies in the Washington–Baltimore corridor. Each of them may be warming for local reasons too, which would hide a National-only change. The check compares trends, not levels, and says nothing about whether the region is warming{gained}.</p>
<h3>Does the warm-night result depend on the method?</h3>
<p>Yes. The planned range for 75°F nights only just includes zero, so we added three other methods. They were chosen after seeing the result, so they are a check on it, not a replacement for the planned test.</p>
{table(['Method, average of all four', '90°F days, per decade', '75°F nights, per decade'], chk_rows)}
<p class="small">Bold where the 95% range excludes zero.</p>
<h3>Did National’s nights warm faster?</h3>
<p>No sign of it. The average June–August low rose {wn['per_decade_F']:.2f}°F per decade at National ({wn['ci95_per_decade_F'][0]:.2f} to {wn['ci95_per_decade_F'][1]:.2f}) and {wr['per_decade_F']:.2f}°F at the other four ({wr['ci95_per_decade_F'][0]:.2f} to {wr['ci95_per_decade_F'][1]:.2f}). The gap between them changed by {fmt(wg['per_decade_F'], 2)}°F per decade ({rng(wg['ci95_per_decade_F'], 2)}). National’s summer nights were on average {W['mean_gap_F']:.1f}°F warmer throughout.</p>
<p>A count of nights above a fixed line grows fastest where nights already sit near it. If National’s 1961–1990 nights had warmed by as much as the other four stations’ did, it would have about {whole(wc['if_warmed_like_references'])} nights a year at or above 75°F in 1996–2025. It had {whole(wc['1996-2025'])}, up from {whole(wc['1961-1990'])}. We added this comparison after seeing the counts.</p>
<h3>Did the reported 2014–2015 sensor fault affect the result?</h3>
<p>Blog and press accounts from August 2015 say National’s temperature sensor read 1.5–2°F too high from about January 2014 until it was replaced on Monday 10 August 2015, and that the readings were not corrected. We could open only <a href="{URLS['blog2015']}">a weather blog quoting the head of the Sterling forecast office</a>; the <a href="{URLS['wapo2015']}">Washington Post Capital Weather Gang article</a> could not be opened, and we found no National Weather Service statement, so the fault is reported, not confirmed. In the data, from January 2014 to July 2015 National’s monthly daily highs ran {fmt(S[REFS[0]]['tmax']['window_mean_F'])}°F warmer relative to Dulles than in the other months of 2010–2019, {fmt(S[REFS[1]]['tmax']['window_mean_F'])}°F relative to BWI, {fmt(S[REFS[3]]['tmax']['window_mean_F'])}°F relative to Beltsville and {fmt(S[REFS[2]]['tmax']['window_mean_F'])}°F relative to Martinsburg. Removing 2014 and 2015 moves no main trend by more than {drop_shift:.1f} days per decade.</p>
<h3>Did station moves and instrument changes affect the result?</h3>
<p>NOAA’s station-history database (HOMR) lists a move or instrument change at every station in the period: the automated stations at the four airports were commissioned with short moves in 1996–2000, and Beltsville, a cooperative observer’s station on the US Department of Agriculture research farm, moved several times and switched to an electronic sensor in 2022. Allowing a separate level between each pair of breaks, and fitting the trend only within those periods, {'leaves no main comparison with a range that excludes zero' if not brk_clear else 'leaves a range that excludes zero only for ' + ', '.join(f'{short(key) if key != "all" else "the four-station average"} ({what(k)})' for key, k in brk_clear)}. The ranges become much wider, because fewer pairs of years remain to compare.</p>
<details><summary>Every comparison and sensitivity check</summary>{table(['Compared with', 'Measure', 'All years', 'Without 2014–15', 'Within break periods'], sens_rows)}<p class="small">Days per decade, with 95% block-bootstrap ranges. Bold where the range excludes zero.</p>
{table(['Compared with', '95°F days', '70°F nights'], sec_rows)}<p class="small">The two other thresholds fixed in advance, all years. Same statistic.</p></details>
<details><summary>The 2014–2015 step check</summary>{table(['National minus', 'Highs', 'Lows', 'Typical month'], step_rows)}<p>Mean monthly difference between National and each reference, January 2014 to July 2015 ({S[REFS[0]]['tmax']['window_months']} months), after subtracting each calendar month’s average difference over the other months of 2010–2019 (August 2015, the month of the swap, left out). “Typical month” is the standard deviation of the other months’ values for highs. Months with fewer than 20 shared days are left out. {'A shift of about 1°F or more appears against ' + (', '.join(short(s) for s in step_big[:-1]) + ' and ' + short(step_big[-1]) if len(step_big) > 1 else short(step_big[0])) + '.' if step_big else ''} The comparison does not explain why Martinsburg shows less of it.</p></details>
<details><summary>Station histories from HOMR</summary>{table(['Station', 'Date', 'Event'], brk_rows)}<p>Breaks were chosen by a rule fixed before counting: a relocation listed by HOMR, a change of coordinates of more than half a mile lasting over a year, a change of temperature observation time, or a change of instrument type other than the relabelling of the same automated sensor. The year containing a break is left out of the within-period trend. The National Weather Service’s <a href="{URLS['nws_history']}">history of its Washington offices</a> says the airport office moved to National Airport in June 1941, and HOMR’s station record says its start date was corrected to 16 June 1941. The Park Service page says the city’s climate record came from the downtown Weather Bureau office at 24th and M Streets NW before 1946 and from National afterwards; HOMR shows that downtown station running until 1 January 1966. That change predates our 1961 start. Beltsville observations are read once a day at 8 am, so a Beltsville “day” ends at 8 am; annual counts are little affected, but its days are offset from the airports’ midnight-to-midnight days. HOMR records retrieved {checked}: <a href="{URLS['homr']}">HOMR</a> station ids {', '.join(f"{short(s)} {st[s]['homr_id']}" for s in STATIONS)}.</p></details>
<details><summary>Method, limits and sources</summary><p>Stations: {', '.join(f"{e(st[s]['name'])} ({s})" for s in STATIONS)}. Daily highs and lows come from NOAA’s Access Data Service, dataset daily-summaries, requested station by station in 20-year pieces with <code>units=standard</code> and quality flags. The service’s <a href="{URLS['ncei_doc']}">documentation</a> offers “metric” or “standard” units but does not name the degree scale, so we also requested 2020–2025 in metric units: all {n_unit:,} values match °F = °C × 9/5 + 32 within {worst_unit:.2f}°F. Values carrying a NOAA quality flag were dropped ({', '.join(f"{short(s)} {flags[s]}" for s in STATIONS)}).</p><p>Design, fixed before counting: years 1961–2025; a day counts only if every station in the comparison has an unflagged high and low; a year enters only with at least {MIN_DAYS} such days and at least {MIN_MAYSEP} of the 153 May–September days. Main measures: days with a high at or above 90°F and nights with a low at or above 75°F; 95°F days and 70°F nights reported beside them. For the four-station average, counts use days all five stations report. Statistic: the Theil-Sen slope (the median of the slopes between every pair of years) of National’s count minus the reference count, against year. Interval: a moving-block bootstrap with {BLOCK}-year blocks and {RESAMPLES:,} resamples (seed {SEED}), which keeps neighbouring years together because the yearly differences are not independent. Null: a slope of zero; a comparison counts as faster only if the whole 95% range lies above zero. Sensitivity checks: each reference alone; 2014 and 2015 removed; and the slope estimated only within periods between station-history breaks.</p><p>Coverage: the five-station comparison uses {C['all']['years_used']} years; {', '.join(map(str, miss))} failed the completeness rule (Dulles has too few days in 1961–1962; Beltsville in {', '.join(str(y) for y in C[REFS[3]]['years_missing'])}). Days with a high and a low, 1961–2025: {', '.join(f"{short(s)} {d['valid_days'][s]['days_with_high_and_low']:,}" for s in STATIONS)}. No missing days were filled.</p><p>Limits: one threshold set, chosen in advance but not the only reasonable one; counts of hot days are lumpy and dominated by a few summers; the step check uses ordinary monthly averages and the 2014–2015 dates come from second-hand reports.</p><p>This page was drafted with an AI assistant (Claude). Every figure on it is computed by the reproduction script from the frozen inputs, not typed by hand.</p><p><a href="data/{SLUG}.json">Results file</a> · <a href="https://github.com/pranava0x0/sciencesleuth/tree/main/data/evidence/{SLUG}">Frozen inputs</a> · <a href="https://github.com/pranava0x0/sciencesleuth/blob/main/scripts/dc_heat_record.py">Reproduction code</a></p></details>
<p><a href="./">← All investigations</a></p>
</main><footer><a href="./">Science Sleuth</a><span>Data checked {checked}</span></footer><script src="navigation.js?v=1"></script></body></html>
'''
    return head + body


def main():
    if '--freeze' in sys.argv:
        freeze()
    d = analyze()
    (DOCS / f'data/{SLUG}.json').write_text(json.dumps(_stable(d, 6), indent=1, ensure_ascii=False) + '\n')
    (DOCS / f'assets/{SLUG}.svg').write_text(chart(d, True))
    (DOCS / f'assets/{SLUG}-mobile.svg').write_text(chart(d, False))
    (DOCS / f'{SLUG}.html').write_text(page(d))
    for key, res in d['results'].items():
        for k in MAIN:
            r = res[k]['all_years']
            print(key, k, f"{r['per_decade']:+.2f} per decade [{r['ci95_per_decade'][0]:+.2f}, {r['ci95_per_decade'][1]:+.2f}] {r['verdict']}")


if __name__ == '__main__':
    main()
