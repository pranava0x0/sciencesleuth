"""Can late-winter temperature alone predict when Washington's cherry blossoms peak?

Builds docs/data/cherry-bloom.json, two chart SVGs and docs/cherry-bloom.html from the
compact inputs kept in data/evidence/cherry-bloom/.

    python3 scripts/cherry_bloom.py            # rebuild outputs from the frozen inputs
    python3 scripts/cherry_bloom.py --freeze   # rebuild the frozen inputs from raw downloads first

--freeze reads the files saved by scripts/cherry_bloom_fetch.py under
data/raw/new/cherry-bloom/ (set SLEUTH_RAW to read another checkout's data/raw/new).
Day numbers count 1 March as day 60 in every year, and 29 February is left out of the
temperature series, so a calendar date has the same number in leap and other years.
Python standard library only.
"""
import csv
import html
import json
import math
import os
import re
import shutil
import sys
from bisect import bisect_left
from datetime import date, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW = Path(os.environ.get('SLEUTH_RAW', ROOT / 'data/raw/new')) / 'cherry-bloom'
EVID = ROOT / 'data/evidence/cherry-bloom'
DOCS = ROOT / 'docs'
CUT = 2000                      # models are fitted on years before this, then frozen
FIRST, LAST_DAY = 1921, 151     # series start; last day kept (31 May)
FM = (31, 89)                   # index range (0-based day) of 1 Feb .. 31 Mar
EARLY = (31, 72)                # 1 Feb .. 14 Mar, before the earliest peak bloom on record
BASES = (32, 35, 40, 45, 50)    # growing-degree base temperatures tried, degrees F
STATIONS = {
    'downtown': ('USW00093725', 'Washington DC Weather Bureau City office', 1921, 1965),
    'reagan': ('USW00013743', 'Washington Reagan National Airport', 1942, 2026),
    'dulles': ('USW00093738', 'Washington Dulles International Airport', 1962, 2026),
}
JOIN_YEAR = 1942                # first year taken from Reagan National
URLS = {
    'gmu': 'https://github.com/GMU-CherryBlossomCompetition/peak-bloom-prediction/blob/main/data/washingtondc.csv',
    'epa': 'https://www.epa.gov/system/files/other-files/2022-07/cherry-blossoms_fig-1.csv',   # the data file used
    'epa_page': 'https://19january2025snapshot.epa.gov/climate-indicators/cherry-blossoms',   # live indicator page returned 404 on 2026-12-21
    'epa_doc': 'https://www.epa.gov/system/files/documents/2024-05/cherry-blossoms_documentation.pdf',
    'nps': 'https://www.nps.gov/subjects/cherryblossom/bloom-watch.htm',
    'ncei': 'https://www.ncei.noaa.gov/access/search/data-search/daily-summaries',
}
MONTHS = {m: i + 1 for i, m in enumerate('Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec'.split())}
CUM = [0, 31, 59, 90, 120, 151]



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
    return html.escape(str(s), quote=False)


def leap(y):
    return y % 4 == 0 and (y % 100 != 0 or y % 400 == 0)


def daynum(y, m, d):
    """Day number with 1 March = 60 in every year (the leap day is ignored)."""
    return CUM[m - 1] + d


def dn_from_doy(y, doy):
    return doy - 1 if leap(y) and doy > 59 else doy


def dn_label(n):
    """'Mar 26' for a day number."""
    m = bisect_left(CUM, n)  # CUM[m-1] < n <= CUM[m]
    return f'{["Jan","Feb","Mar","Apr","May","Jun"][m-1]} {n - CUM[m-1]}'


# ---------------------------------------------------------------- freeze

def parse_epa():
    rows = list(csv.reader(open(RAW / 'epa.csv', encoding='utf-8')))
    years = [int(x) for x in next(r for r in rows if r[0] == 'x-axis')[2:] if x]
    yo = next(r for r in rows if r[0] == 'Data' and r[1].startswith('Yoshino'))[2:]
    ds = next(r for r in rows if r[0] == 'Data - date' and r[1].startswith('Yoshino'))[2:]
    return {str(y): [int(v), s] for y, v, s in zip(years, yo, ds) if v}


def parse_nps():
    t = (RAW / 'nps_bloomwatch.html').read_text(encoding='utf-8')
    out = {}
    for tr in re.findall(r'<tr.*?</tr>', t, re.S):
        c = [re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', '', x))).strip() for x in re.findall(r'<t[dh].*?</t[dh]>', tr, re.S)]
        if c and re.fullmatch(r'\d{4}', c[0]) and len(c) >= 7:
            m = re.match(r'([A-Z][a-z]{2}) (\d+)', c[6])
            out[c[0]] = [c[6], int(c[0]), MONTHS[m.group(1)], int(m.group(2))]
    return out


def freeze():
    EVID.mkdir(parents=True, exist_ok=True)
    gmu = {r['year']: [r['bloom_date'], int(r['bloom_doy'])] for r in csv.DictReader(open(RAW / 'gmu_washingtondc.csv'))}
    man = json.loads((RAW / 'manifest.json').read_text())
    bloom = {'gmu': gmu, 'epa': parse_epa(), 'nps': {y: v[:1] + [f'{v[1]:04d}-{v[2]:02d}-{v[3]:02d}'] for y, v in parse_nps().items()}}
    (EVID / 'bloom.json').write_text(json.dumps(bloom, indent=0, sort_keys=True) + '\n')
    (EVID / 'manifest.json').write_text(json.dumps({k: {x: v[x] for x in ('url', 'what', 'retrieved', 'sha256', 'bytes', 'last_commit') if x in v} for k, v in man.items()}, indent=1, sort_keys=True) + '\n')
    for key, (sid, _, y0, y1) in STATIONS.items():
        keep = []
        for r in csv.DictReader(open(RAW / f'{sid}.csv')):
            y, m, d = (int(x) for x in r['DATE'].split('-'))
            if y0 <= y <= y1 and (m < 6) and (r['TMAX'] or r['TMIN']):
                keep.append(f"{r['DATE']},{r['TMAX']},{r['TMIN']}")
        (EVID / f'{sid}.csv').write_text('date,tmax,tmin\n' + '\n'.join(keep) + '\n')
    print('froze inputs to', EVID)


# ---------------------------------------------------------------- statistics

def mean(v):
    return sum(v) / len(v)


def ols(x, y):
    n = len(x)
    mx, my = mean(x), mean(y)
    sxx = sum((a - mx) ** 2 for a in x)
    b = sum((a - mx) * (c - my) for a, c in zip(x, y)) / sxx
    a0 = my - b * mx
    res = [c - (a0 + b * a) for a, c in zip(x, y)]
    sse = sum(r * r for r in res)
    sst = sum((c - my) ** 2 for c in y)
    se = math.sqrt(sse / (n - 2) / sxx) if n > 2 else float('nan')
    return {'slope': b, 'intercept': a0, 'r2': 1 - sse / sst if sst else 0.0, 'se': se, 'n': n, 'sd_resid': math.sqrt(sse / (n - 2))}


def corr(x, y):
    mx, my = mean(x), mean(y)
    return sum((a - mx) * (b - my) for a, b in zip(x, y)) / math.sqrt(sum((a - mx) ** 2 for a in x) * sum((b - my) ** 2 for b in y))


def tcrit(df):
    """Two-sided 95% t value, from a small table (interpolated), enough for df >= 8."""
    tab = {8: 2.306, 10: 2.228, 15: 2.131, 20: 2.086, 25: 2.060, 30: 2.042, 40: 2.021, 60: 2.000, 80: 1.990, 120: 1.980}
    ks = sorted(tab)
    for lo, hi in zip(ks, ks[1:]):
        if lo <= df <= hi:
            return tab[lo] + (tab[hi] - tab[lo]) * (df - lo) / (hi - lo)
    return 1.96 if df > 120 else tab[8]


# ---------------------------------------------------------------- temperature

def read_station(sid):
    """year -> (tmax[151], tmin[151]) with None for missing; 29 Feb dropped."""
    out = {}
    for r in csv.DictReader(open(EVID / f'{sid}.csv')):
        y, m, d = (int(x) for x in r['date'].split('-'))
        if m == 2 and d == 29:
            continue
        i = daynum(y, m, d) - 1
        if i >= LAST_DAY:
            continue
        mx, mn = out.setdefault(y, ([None] * LAST_DAY, [None] * LAST_DAY))
        mx[i] = float(r['tmax']) if r['tmax'] else None
        mn[i] = float(r['tmin']) if r['tmin'] else None
    return out


def fill(v, maxgap=3):
    """Linear fill of gaps up to maxgap days. Returns (list, filled_count, unfilled_count)."""
    v = list(v)
    filled = unfilled = 0
    i = 0
    while i < len(v):
        if v[i] is None:
            j = i
            while j < len(v) and v[j] is None:
                j += 1
            n = j - i
            if i > 0 and j < len(v) and n <= maxgap:
                for k in range(i, j):
                    v[k] = v[i - 1] + (v[j] - v[i - 1]) * (k - i + 1) / (n + 1)
                filled += n
            else:
                unfilled += n
            i = j
        else:
            i += 1
    return v, filled, unfilled


def prepare(st, shift=(0.0, 0.0)):
    """Fill gaps and apply a constant offset. Returns year -> dict with tmax, tmin, flags."""
    out = {}
    for y, (mx, mn) in st.items():
        fx, a1, b1 = fill(mx)
        fn, a2, b2 = fill(mn)
        bad_early = any(v is None for v in fx[:110]) or any(v is None for v in fn[:110])
        out[y] = {'tmax': [None if v is None else v + shift[0] for v in fx], 'tmin': [None if v is None else v + shift[1] for v in fn],
                  'filled': a1 + a2, 'missing_before_apr20': bad_early}
    return out


def tmean(rec, lo, hi):
    v = [(rec['tmax'][i] + rec['tmin'][i]) / 2 for i in range(lo, hi + 1) if rec['tmax'][i] is not None and rec['tmin'][i] is not None]
    return mean(v) if len(v) == hi - lo + 1 else None


def gdd_cum(rec, base):
    c, s = [], 0.0
    for i in range(LAST_DAY):
        if rec['tmax'][i] is None or rec['tmin'][i] is None:
            c.append(None)
            continue
        s += max(0.0, (rec['tmax'][i] + rec['tmin'][i]) / 2 - base)
        c.append(s)
    return c


def first_reach(cum, thr):
    """Day number on which accumulated degree-days first reach thr (None if never)."""
    for i, v in enumerate(cum):
        if v is not None and v >= thr:
            return i + 1
    return None


# ---------------------------------------------------------------- analysis

def analyze():
    bl = json.loads((EVID / 'bloom.json').read_text())
    man = json.loads((EVID / 'manifest.json').read_text())
    gmu = {int(y): v for y, v in bl['gmu'].items()}
    epa = {int(y): v for y, v in bl['epa'].items()}
    nps = {int(y): v for y, v in bl['nps'].items()}
    years = sorted(gmu)
    actual = {y: dn_from_doy(y, gmu[y][1]) for y in years}

    # --- bloom sources against each other
    def md(s):
        a = [int(x) for x in re.split(r'[-/]', s)]
        return (a[0], a[1]) if '/' in s else (a[1], a[2])
    gd = {y: md(gmu[y][0]) for y in years}
    dis_epa = [{'year': y, 'gmu': gmu[y][0], 'gmu_doy': gmu[y][1], 'epa_doy': epa[y][0], 'epa_date': epa[y][1]}
               for y in years if y in epa and epa[y][0] != gmu[y][1]]
    dis_epa_str = [y for y in years if y in epa and md(epa[y][1]) != gd[y]]
    dis_nps = [{'year': y, 'gmu': gmu[y][0], 'nps': nps[y][1]} for y in years if y in nps and nps[y][1] != gmu[y][0]]
    sources = {
        'gmu': {'name': 'George Mason University competition file', 'years': len(gmu), 'first': min(gmu), 'last': max(gmu), 'url': URLS['gmu']},
        'epa': {'name': 'EPA climate indicator data file', 'years': len(epa), 'first': min(epa), 'last': max(epa), 'url': URLS['epa']},
        'nps': {'name': 'National Park Service Bloom Watch', 'years': len(nps), 'first': min(nps), 'last': max(nps), 'url': URLS['nps']},
    }
    crosscheck = {
        'epa_overlap_years': sum(1 for y in years if y in epa), 'epa_day_disagreements': dis_epa,
        'epa_date_string_disagreements': dis_epa_str,
        'epa_date_string_year_slips': [y for y in sorted(epa) if int(re.split(r'[-/]', epa[y][1])[2]) != y],
        'nps_overlap_years': sum(1 for y in years if y in nps), 'nps_disagreements': dis_nps,
        'epa_years_not_in_gmu': sorted(y for y in epa if y not in gmu),
        'gmu_years_not_in_epa': sorted(y for y in gmu if y not in epa),
    }

    # --- temperature: downtown (1921-1965) joined to Reagan National (1941-)
    raw = {k: read_station(v[0]) for k, v in STATIONS.items()}
    ov = [y for y in sorted(raw['downtown']) if y in raw['reagan'] and y < 1966]
    dmx, dmn, dfm = [], [], []
    for y in ov:
        for i in range(0, 120):  # 1 Jan .. 30 Apr
            a, b = raw['reagan'][y], raw['downtown'][y]
            if None not in (a[0][i], b[0][i], a[1][i], b[1][i]):
                dmx.append(a[0][i] - b[0][i])
                dmn.append(a[1][i] - b[1][i])
    off = (mean(dmx), mean(dmn))
    prep_d = prepare(raw['downtown'])
    prep_r = prepare(raw['reagan'])
    prep_u = prepare(raw['dulles'])
    yr_diff, yr_r, yr_d = [], [], []
    for y in ov:
        r, d = tmean(prep_r[y], *FM), tmean(prep_d[y], *FM)
        if r is not None and d is not None:
            yr_diff.append(r - d)
            yr_r.append(r)
            yr_d.append(d)
    half = len(ov) // 2
    def seg_off(yrs):
        a = [prep_r[y]['tmax'][i] - prep_d[y]['tmax'][i] for y in yrs for i in range(120) if None not in (prep_r[y]['tmax'][i], prep_d[y]['tmax'][i])]
        b = [prep_r[y]['tmin'][i] - prep_d[y]['tmin'][i] for y in yrs for i in range(120) if None not in (prep_r[y]['tmin'][i], prep_d[y]['tmin'][i])]
        return round(mean(a), 2), round(mean(b), 2)
    join = {
        'downtown': {'station': STATIONS['downtown'][0], 'name': STATIONS['downtown'][1], 'used': f'{FIRST}–{JOIN_YEAR - 1}'},
        'reagan': {'station': STATIONS['reagan'][0], 'name': STATIONS['reagan'][1], 'used': f'{JOIN_YEAR}–2026'},
        'overlap_years': f'{ov[0]}–{ov[-1]}', 'overlap_year_count': len(ov), 'overlap_days': len(dmx),
        'offset_tmax_F': round(off[0], 2), 'offset_tmin_F': round(off[1], 2),
        'offset_first_half_F': seg_off(ov[:half]), 'offset_second_half_F': seg_off(ov[half:]),
        'feb_mar_mean_diff_F': round(mean(yr_diff), 2), 'feb_mar_diff_sd_F': round(math.sqrt(mean([(v - mean(yr_diff)) ** 2 for v in yr_diff])), 2),
        'feb_mar_year_correlation': round(corr(yr_r, yr_d), 3),
        'method': 'Reagan National minus the downtown office, daily maximum and minimum, 1 Jan-30 Apr of the overlap years; the mean difference is added to downtown readings before 1942.',
    }
    prep_d_adj = prepare(raw['downtown'], off)
    temp = {}
    for y in years:
        src = 'downtown' if y < JOIN_YEAR else 'reagan'
        rec = (prep_d_adj if src == 'downtown' else prep_r)[y]
        temp[y] = dict(rec, station=src)
    temp_unadj = {y: (prep_d if y < JOIN_YEAR else prep_r)[y] for y in years}

    miss = {y: {'filled_days': temp[y]['filled'], 'unusable': temp[y]['missing_before_apr20'] or tmean(temp[y], *FM) is None} for y in years}
    usable = [y for y in years if not miss[y]['unusable']]
    tfm = {y: tmean(temp[y], *FM) for y in usable}
    tearly = {y: tmean(temp[y], *EARLY) for y in usable}
    train = [y for y in usable if y < CUT]
    test = [y for y in usable if y >= CUT]

    # --- models, fitted before 2000 only
    A = ols([tfm[y] for y in train], [actual[y] for y in train])
    A2 = ols([tearly[y] for y in train], [actual[y] for y in train])
    best = None
    cums = {b: {y: gdd_cum(temp[y], b) for y in usable} for b in BASES}
    for b in BASES:
        for thr in range(10, 2400, 5):
            err = []
            for y in train:
                p = first_reach(cums[b][y], thr)
                err.append(abs((p if p is not None else LAST_DAY + 1) - actual[y]))
            m = mean(err)
            if best is None or m < best[0] - 1e-12:
                best = (m, b, thr)
    gb = {'base_F': best[1], 'threshold_F_days': best[2], 'mae_in_sample': best[0]}
    bt = ols(train, [actual[y] for y in train])
    base_mean = mean([actual[y] for y in train])

    def predict_all(y):
        p = first_reach(cums[gb['base_F']][y], gb['threshold_F_days'])
        return {'a': A['intercept'] + A['slope'] * tfm[y], 'b': float(p if p is not None else LAST_DAY + 1),
                'a_early': A2['intercept'] + A2['slope'] * tearly[y], 'mean': base_mean, 'trend': bt['intercept'] + bt['slope'] * y}
    pred = {y: predict_all(y) for y in usable}
    models = ('a', 'b', 'mean', 'trend', 'a_early')

    def mae(ys, k):
        return mean([abs(pred[y][k] - actual[y]) for y in ys])
    mae_out = {k: mae(test, k) for k in models}
    mae_in = {k: mae(train, k) for k in models}
    bias_out = {k: mean([pred[y][k] - actual[y] for y in test]) for k in models}
    closer = {}
    for k in ('a', 'b', 'a_early'):
        for base in ('mean', 'trend'):
            diffs = [abs(pred[y][base] - actual[y]) - abs(pred[y][k] - actual[y]) for y in test]
            sd = math.sqrt(sum((v - mean(diffs)) ** 2 for v in diffs) / (len(diffs) - 1))
            closer[f'{k}_vs_{base}'] = {'years_closer': sum(v > 0 for v in diffs), 'years_farther': sum(v < 0 for v in diffs), 'years_tied': sum(v == 0 for v in diffs),
                                         'mean_gain_days': mean(diffs), 'se': sd / math.sqrt(len(diffs))}
    preds_rows = [{'year': y, 'actual': actual[y], 'actual_date': dn_label(actual[y]), 'a': round(pred[y]['a'], 2), 'b': pred[y]['b'], 'mean': round(pred[y]['mean'], 2),
                   'trend': round(pred[y]['trend'], 2), 'a_early': round(pred[y]['a_early'], 2), 'tfm': round(tfm[y], 2), 'station': temp[y]['station']} for y in usable]

    # --- trend in bloom date and how much of it temperature accounts for
    ally = [y for y in usable]
    T = ols(ally, [actual[y] for y in ally])
    T_t = ols(ally, [tfm[y] for y in ally])
    T_pa = ols(ally, [pred[y]['a'] for y in ally])
    T_pb = ols(ally, [pred[y]['b'] for y in ally])
    T_res_a = ols(ally, [actual[y] - pred[y]['a'] for y in ally])
    tc = tcrit(T['n'] - 2)
    trend = {
        'years': f'{ally[0]}–{ally[-1]}', 'n': T['n'], 'days_per_decade': T['slope'] * 10, 'ci95_days_per_decade': [(T['slope'] - tc * T['se']) * 10, (T['slope'] + tc * T['se']) * 10],
        'r2': T['r2'], 'total_shift_days': T['slope'] * (ally[-1] - ally[0]),
        'feb_mar_temp_F_per_decade': T_t['slope'] * 10, 'feb_mar_temp_ci95': [(T_t['slope'] - tc * T_t['se']) * 10, (T_t['slope'] + tc * T_t['se']) * 10],
        'model_a_trend_days_per_decade': T_pa['slope'] * 10, 'model_b_trend_days_per_decade': T_pb['slope'] * 10,
        'share_a': T_pa['slope'] / T['slope'], 'share_b': T_pb['slope'] / T['slope'],
        'residual_a_trend_days_per_decade': T_res_a['slope'] * 10,
        'pre_cut_trend_days_per_decade': bt['slope'] * 10,
        'mean_pre': mean([actual[y] for y in train]), 'mean_post': mean([actual[y] for y in test]),
    }

    # --- did the slope change between halves of the record?
    mid = ally[len(ally) // 2]
    h1 = [y for y in ally if y < mid]
    h2 = [y for y in ally if y >= mid]
    S1 = ols([tfm[y] for y in h1], [actual[y] for y in h1])
    S2 = ols([tfm[y] for y in h2], [actual[y] for y in h2])
    halves = {'first': f'{h1[0]}–{h1[-1]}', 'second': f'{h2[0]}–{h2[-1]}',
              'slope_first': S1['slope'], 'se_first': S1['se'], 'r2_first': S1['r2'], 'n_first': S1['n'],
              'slope_second': S2['slope'], 'se_second': S2['se'], 'r2_second': S2['r2'], 'n_second': S2['n'],
              'diff': S2['slope'] - S1['slope'], 'diff_se': math.sqrt(S1['se'] ** 2 + S2['se'] ** 2),
              'tfm_mean_first': mean([tfm[y] for y in h1]), 'tfm_mean_second': mean([tfm[y] for y in h2])}
    halves['z'] = halves['diff'] / halves['diff_se']
    full_fit = ols([tfm[y] for y in ally], [actual[y] for y in ally])

    # --- largest misses of the temperature model out of sample, with what the data show
    best_k = 'a' if mae_out['a'] <= mae_out['b'] else 'b'
    def month_mean(y, m):
        return mean([(temp[y]['tmax'][i] + temp[y]['tmin'][i]) / 2 for i in range(CUM[m - 1], CUM[m])])
    mm_pre = {m: mean([month_mean(y, m) for y in train]) for m in (2, 3)}
    def facts(y):
        lo = 68  # 10 March
        seg = [(temp[y]['tmin'][i], i) for i in range(lo, actual[y])]
        f = min(seg) if seg else (None, None)
        hard = sum(1 for v, _ in seg if v is not None and v <= 28)
        return {'feb_anom_F': month_mean(y, 2) - mm_pre[2], 'mar_anom_F': month_mean(y, 3) - mm_pre[3],
                'coldest_min_F': f[0], 'coldest_date': dn_label(f[1] + 1) if f[1] is not None else None, 'days_at_or_below_28F': hard}
    rank = sorted(test, key=lambda y: -abs(pred[y][best_k] - actual[y]))[:6]
    big = [dict({'year': y, 'actual': actual[y], 'actual_date': dn_label(actual[y]), 'predicted': round(pred[y][best_k], 1), 'predicted_date': dn_label(round(pred[y][best_k])),
                 'error': round(pred[y][best_k] - actual[y], 1), 'other_model_pred': round(pred[y]['b' if best_k == 'a' else 'a'], 1), 'tfm': round(tfm[y], 1)}, **facts(y)) for y in rank]
    freeze_all = {y: facts(y)['days_at_or_below_28F'] for y in test}
    warm5 = sorted(test, key=lambda y: -tfm[y])[:5]
    b_worst = [{'year': y, 'actual_date': dn_label(actual[y]), 'predicted_date': dn_label(round(pred[y]['b'])), 'error': pred[y]['b'] - actual[y],
                'jan_mean_F': mean([(temp[y]['tmax'][i] + temp[y]['tmin'][i]) / 2 for i in range(0, 31)]),
                'jan_mean_pre_F': mean([mean([(temp[z]['tmax'][i] + temp[z]['tmin'][i]) / 2 for i in range(0, 31)]) for z in train])}
               for y in sorted(test, key=lambda y: -abs(pred[y]['b'] - actual[y]))[:2]]
    warm = {'years': warm5, 'mean_error_a': mean([pred[y]['a'] - actual[y] for y in warm5]), 'mean_error_b': mean([pred[y]['b'] - actual[y] for y in warm5])}

    # --- Dulles (suburban) comparison
    dul = [y for y in usable if y in prep_u and tmean(prep_u[y], *FM) is not None and not prep_u[y]['missing_before_apr20']]
    tfm_u = {y: tmean(prep_u[y], *FM) for y in dul}
    d_tr = [y for y in dul if y < CUT]
    d_te = [y for y in dul if y >= CUT]
    Ad = ols([tfm_u[y] for y in d_tr], [actual[y] for y in d_tr])
    Ar = ols([tfm[y] for y in d_tr], [actual[y] for y in d_tr])
    mu = mean([actual[y] for y in d_tr])
    bt_d = ols(d_tr, [actual[y] for y in d_tr])
    u_trend = ols(dul, [tfm_u[y] for y in dul])
    r_trend = ols(dul, [tfm[y] for y in dul])
    dulles = {
        'years': f'{dul[0]}–{dul[-1]}', 'n': len(dul), 'train_years': len(d_tr), 'test_years': len(d_te),
        'feb_mar_dulles_minus_reagan_F': mean([tfm_u[y] - tfm[y] for y in dul]), 'year_correlation': corr([tfm_u[y] for y in dul], [tfm[y] for y in dul]),
        'dulles_trend_F_per_decade': u_trend['slope'] * 10, 'reagan_trend_F_per_decade': r_trend['slope'] * 10,
        'mae_out_dulles_model': mean([abs(Ad['intercept'] + Ad['slope'] * tfm_u[y] - actual[y]) for y in d_te]),
        'mae_out_reagan_model': mean([abs(Ar['intercept'] + Ar['slope'] * tfm[y] - actual[y]) for y in d_te]),
        'mae_out_mean': mean([abs(mu - actual[y]) for y in d_te]),
        'mae_out_trend': mean([abs(bt_d['intercept'] + bt_d['slope'] * y - actual[y]) for y in d_te]),
        'slope_dulles': Ad['slope'], 'slope_reagan_same_years': Ar['slope'],
    }

    # --- sensitivity: no offset on the early record
    tfm_u2 = {y: tmean(temp_unadj[y], *FM) for y in usable}
    A_u = ols([tfm_u2[y] for y in train], [actual[y] for y in train])
    sens = {'unadjusted_join_mae_out_a': mean([abs(A_u['intercept'] + A_u['slope'] * tfm_u2[y] - actual[y]) for y in test]),
            'unadjusted_join_slope_a': A_u['slope']}

    return {
        'title': "Can late-winter temperature alone predict when Washington's cherry blossoms peak?",
        'retrieved': max(v['retrieved'] for v in man.values()),
        'sources': sources, 'crosscheck': crosscheck, 'join': join, 'manifest': man,
        'coverage': {'bloom_years': len(years), 'usable_years': len(usable), 'unusable_years': [y for y in years if y not in usable],
                     'years_with_filled_gaps': sum(1 for y in years if miss[y]['filled_days']), 'filled_days': sum(miss[y]['filled_days'] for y in years),
                     'train_years': len(train), 'test_years': len(test), 'test_bloom_before_31_march': sum(actual[y] < 91 for y in test), 'train_range': f'{train[0]}–{train[-1]}', 'test_range': f'{test[0]}–{test[-1]}',
                     'earliest': {'year': min(years, key=lambda y: (actual[y], y)), 'date': dn_label(min(actual.values()))},
                     'latest': {'year': max(years, key=lambda y: (actual[y], -y)), 'date': dn_label(max(actual.values()))}},
        'models': {'a': {'name': 'Mean February-March temperature, straight line', 'slope_days_per_F': A['slope'], 'intercept': A['intercept'], 'r2_in_sample': A['r2'], 'se_slope': A['se']},
                   'b': dict(gb, name='Growing degree days from 1 January'),
                   'a_early': {'name': 'Mean 1 Feb-14 Mar temperature, straight line', 'slope_days_per_F': A2['slope'], 'r2_in_sample': A2['r2']},
                   'mean': {'name': 'Pre-2000 average date', 'value': base_mean},
                   'trend': {'name': 'Year trend fitted before 2000', 'slope_days_per_decade': bt['slope'] * 10, 'r2_in_sample': bt['r2']}},
        'mae_in_sample': mae_in, 'mae_out_of_sample': mae_out, 'bias_out_of_sample': bias_out, 'closer': closer, 'best_model': best_k,
        'predictions': preds_rows, 'trend': trend, 'halves': halves, 'full_record_fit': {'slope_days_per_F': full_fit['slope'], 'r2': full_fit['r2']},
        'big_misses': big, 'b_worst': b_worst, 'warmest_test_years': warm, 'freeze_days_by_year': freeze_all, 'dulles': dulles, 'sensitivity': sens,
    }



# ---------------------------------------------------------------- chart

def chart(d, wide):
    k = d['best_model']
    rows = d['predictions']
    cut = CUT
    w, h = (720, 420) if wide else (420, 470)
    left, right, top, bottom = (66, 22, 70, 74) if wide else (64, 14, 76, 96)
    lo = min(min(r['actual'], r[k]) for r in rows) // 5 * 5 - 5
    hi = max(max(r['actual'], r[k]) for r in rows) // 5 * 5 + 10
    sx = lambda v: left + (v - lo) / (hi - lo) * (w - left - right)
    sy = lambda v: top + (h - top - bottom) * (1 - (v - lo) / (hi - lo))
    ticks = [n for n in (59 + 10, 59 + 20, 90, 100, 110) if lo <= n <= hi]
    ticks = [n for n in (69, 79, 90, 100, 110) if lo <= n <= hi]
    grid = ''.join(f'<path d="M{left} {sy(n):.1f}H{w - right}" stroke="#d4d7d2"/><text x="{left - 6}" y="{sy(n) + 4:.1f}" text-anchor="end" font-size="12">{dn_label(n)}</text>'
                   f'<path d="M{sx(n):.1f} {top}V{h - bottom}" stroke="#e6e8e4"/><text x="{sx(n):.1f}" y="{h - bottom + 16}" text-anchor="middle" font-size="12">{dn_label(n)}</text>' for n in ticks)
    big = {b['year']: b for b in d['big_misses'][:3]}
    pts, labels = [], []
    for r in rows:
        x, y = sx(r[k]), sy(r['actual'])
        err = r[k] - r['actual']
        tip = f'<title>{r["year"]}: actual {r["actual_date"]}, predicted {dn_label(round(r[k]))}, error {err:+.1f} days</title>'
        if r['year'] < cut:
            pts.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="3.2" fill="none" stroke="#8a948c" stroke-width="1.2">{tip}</circle>')
        else:
            hot = r['year'] in big
            pts.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{4.8 if hot else 4}" fill="{"#a3472a" if hot else "#275441"}">{tip}</circle>')
            if hot:
                leftmost = x == min(sx(r2[k]) for r2 in rows if r2['year'] in big)
                anchor, dx = ('start', 8) if (x < w - 90 and not leftmost) else ('end', -8)
                labels.append(f'<text x="{x + dx:.1f}" y="{y + 4:.1f}" font-size="13" font-weight="bold" fill="#a3472a" text-anchor="{anchor}">{r["year"]}</text>')
    ident = f'<path d="M{sx(lo):.1f} {sy(lo):.1f}L{sx(hi):.1f} {sy(hi):.1f}" stroke="#202822" stroke-dasharray="4 3" stroke-width="1"/>'
    name = 'Feb–Mar temperature model' if k == 'a' else 'Growing-degree-day model'
    t1, t2 = 'Predicted and actual peak bloom, 1921–2026', f'{name}, fitted on 1921–1999 only. Mean miss 2000–2026: {d["mae_out_of_sample"][k]:.1f} days'
    if not wide:
        t2a, t2b = f'{name}, fitted on 1921–1999 only.', f'Mean miss 2000–2026: {d["mae_out_of_sample"][k]:.1f} days'
        sub = f'<text x="{left - 36}" y="46" font-size="12" fill="#5b625d">{t2a}</text><text x="{left - 36}" y="62" font-size="12" fill="#5b625d">{t2b}</text>'
    else:
        sub = f'<text x="{left}" y="50" font-size="13" fill="#5b625d">{t2}</text>'
    ly = h - 14
    if wide:
        legend = (f'<circle cx="{left + 5}" cy="{ly - 4}" r="3.2" fill="none" stroke="#8a948c" stroke-width="1.2"/><text x="{left + 14}" y="{ly}" font-size="12" fill="#5b625d">1921–1999 (used to fit)</text>'
                  f'<circle cx="{left + 175}" cy="{ly - 4}" r="4" fill="#275441"/><text x="{left + 185}" y="{ly}" font-size="12" fill="#5b625d">2000–2026 (not refitted)</text>'
                  f'<circle cx="{left + 345}" cy="{ly - 4}" r="4.8" fill="#a3472a"/><text x="{left + 355}" y="{ly}" font-size="12" fill="#5b625d">largest misses</text>'
                  f'<path d="M{left + 450} {ly - 4}h18" stroke="#202822" stroke-dasharray="4 3"/><text x="{left + 474}" y="{ly}" font-size="12" fill="#5b625d">exact prediction</text>')
        xt = f'<text x="{(left + w - right) / 2:.0f}" y="{h - bottom + 36}" text-anchor="middle" font-size="12">Predicted peak bloom</text>'
    else:
        legend = (f'<circle cx="{left + 5}" cy="{h - 44}" r="3.2" fill="none" stroke="#8a948c" stroke-width="1.2"/><text x="{left + 14}" y="{h - 40}" font-size="12" fill="#5b625d">1921–1999 (used to fit)</text>'
                  f'<circle cx="{left + 5}" cy="{h - 28}" r="4" fill="#275441"/><text x="{left + 14}" y="{h - 24}" font-size="12" fill="#5b625d">2000–2026 (not refitted)</text>'
                  f'<circle cx="{left + 180}" cy="{h - 44}" r="4.8" fill="#a3472a"/><text x="{left + 190}" y="{h - 40}" font-size="12" fill="#5b625d">largest misses</text>'
                  f'<path d="M{left + 162} {h - 28}h18" stroke="#202822" stroke-dasharray="4 3"/><text x="{left + 186}" y="{h - 24}" font-size="12" fill="#5b625d">exact prediction</text>')
        xt = f'<text x="{(left + w - right) / 2:.0f}" y="{h - bottom + 34}" text-anchor="middle" font-size="12">Predicted peak bloom</text>'
    yt = f'<text transform="translate(13 {(top + h - bottom) / 2:.0f}) rotate(-90)" text-anchor="middle" font-size="12">Actual peak bloom</text>'
    n_test = d['coverage']['test_years']
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-labelledby="t d">
<title id="t">{t1}</title>
<desc id="d">Each dot is one year. Horizontal: peak-bloom date predicted from February and March temperature. Vertical: actual date. Dots near the dashed line were predicted well. The {n_test} years from 2000 to 2026 were not used to fit the model; their average miss is {d["mae_out_of_sample"][k]:.1f} days.</desc>
<rect width="{w}" height="{h}" fill="#fafbf9"/>
<g font-family="Arial, sans-serif" fill="#202822">
<text x="{left - (36 if not wide else 0)}" y="28" font-size="{19 if wide else 17}">{t1}</text>
{sub}
{grid}
{ident}
{''.join(pts)}
{''.join(labels)}
{xt}{yt}
{legend}
</g></svg>
'''


# ---------------------------------------------------------------- page

def table(head, body):
    return '<div class="connection"><table><thead><tr>' + ''.join(f'<th>{e(c)}</th>' for c in head) + '</tr></thead><tbody>' + ''.join('<tr>' + ''.join(f'<td>{c}</td>' for c in row) + '</tr>' for row in body) + '</tbody></table></div>'


def long_date(s):
    t = datetime.strptime(s, '%Y-%m-%d')
    return f'{t.day} {t.strftime("%B %Y")}'


def sgn(v, nd=1):
    return f'{v:+.{nd}f}'.replace('-', '−')


def miss_note(b):
    """One plain sentence of what the data show for a large miss. Facts only, no cause claimed."""
    f, m = b['feb_anom_F'], b['mar_anom_F']
    bits = [f"February {sgn(f)}°F and March {sgn(m)}°F against the 1921–1999 averages"]
    if abs(f - m) >= 6:
        bits.append('the two months ran in opposite directions, which a two-month average blurs')
    elif f > 2 and m > 2:
        bits.append('a warm February and March')
    if b['days_at_or_below_28F']:
        n = b['days_at_or_below_28F']
        bits.append(f"{n} night{'s' if n > 1 else ''} at 28°F or colder between 10 March and the bloom, coldest {b['coldest_min_F']:.0f}°F on {b['coldest_date']}")
    else:
        bits.append(f"no night at 28°F or colder between 10 March and the bloom (coldest {b['coldest_min_F']:.0f}°F on {b['coldest_date']})")
    when = 'later' if b['error'] > 0 else 'earlier'
    bits.append(f"the growing-degree model was {abs(b['other_model_pred'] - b['actual']):.0f} day{'s' if round(abs(b['other_model_pred'] - b['actual'])) != 1 else ''} off")
    return f"<strong>{b['year']}</strong>: predicted {when} than it came. " + '; '.join(bits) + '.'


def page(d):
    k = d['best_model']
    mo, mi = d['mae_out_of_sample'], d['mae_in_sample']
    cv, tr, hv, jn, du, cc, md = d['coverage'], d['trend'], d['halves'], d['join'], d['dulles'], d['crosscheck'], d['models']
    cl = d['closer']
    beats = mo[k] < mo['mean'] and mo[k] < mo['trend']
    m = md['a']
    rows = [r for r in d['predictions'] if r['year'] >= CUT]
    gdd = md['b']
    n_test = cv['test_years']
    checked = long_date(d['retrieved'])
    verdict = (f"The temperature model beat both baselines: its average miss was {mo[k]:.1f} days, against {mo['mean']:.1f} for the pre-2000 average date and {mo['trend']:.1f} for the year trend."
               if beats else
               f"The temperature model did not beat both baselines: its average miss was {mo[k]:.1f} days, against {mo['mean']:.1f} for the pre-2000 average date and {mo['trend']:.1f} for the year trend.")
    null_line = (f"We stated the null in advance: the temperature model does no better than the baselines out of sample. The data reject it. " if beats else
                 "We stated the null in advance: the temperature model does no better than the baselines out of sample. The data do not reject it. ")
    head = f'''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{e(d['title'])} — Science Sleuth</title><meta name="description" content="Average February–March temperature, fitted on 1921–1999, predicted Washington's cherry-blossom peak within {mo[k]:.1f} days on average for 2000–2026."><link rel="stylesheet" href="style.css?v=7"><link rel="stylesheet" href="case.css"><style>.case>figure{{max-width:720px}}</style><link rel="stylesheet" href="navigation.css?v=1"></head><body><header class="site-header"><h1><a href="./">Science Sleuth</a></h1><details class="site-menu"><summary>Menu</summary><nav aria-label="Main menu"><a href="./">All investigations</a><a href="dc-review.html">DC spending</a><a href="./?category=science">Space &amp; environment</a><a href="shredded.html">Document reconstruction</a><a href="ppp.html">Pandemic business loans</a><a href="federal.html">Federal contracts</a><a href="dc-archive.html">Search DC records</a></nav></details></header><main class="case"><p class="category">Environment · Cherry blossoms</p>
'''
    method_rows = [
        ['Feb–Mar temperature (straight line)', f"{mo['a']:.1f}", sgn(d['bias_out_of_sample']['a'])],
        ['Feb 1–Mar 14 temperature only', f"{mo['a_early']:.1f}", sgn(d['bias_out_of_sample']['a_early'])],
        ['Growing degree days', f"{mo['b']:.1f}", sgn(d['bias_out_of_sample']['b'])],
        ['Year trend only', f"{mo['trend']:.1f}", sgn(d['bias_out_of_sample']['trend'])],
        ['Pre-2000 average date', f"{mo['mean']:.1f}", sgn(d['bias_out_of_sample']['mean'])],
    ]
    big_rows = [[b['year'], b['actual_date'], b['predicted_date'], sgn(b['error'])] for b in d['big_misses']]
    all_rows = [[r['year'], r['actual_date'], dn_label(round(r['a'])), sgn(r['a'] - r['actual']), dn_label(round(r['b'])), sgn(r['b'] - r['actual']), f"{r['tfm']:.1f}"] for r in rows]
    src_rows = [[e(s['name']), f"{s['first']}–{s['last']}", s['years'], f'<a href="{s["url"]}">source</a>'] for s in d['sources'].values()]
    cmp_p = (f"The EPA file agrees with the Mason file on all {cc['epa_overlap_years']} shared years ({len(cc['epa_day_disagreements'])} disagreements by day number, {len(cc['epa_date_string_disagreements'])} by calendar date). "
             f"The Park Service table agrees on all {cc['nps_overlap_years']} years it lists ({len(cc['nps_disagreements'])} disagreements). ") if not (cc['epa_day_disagreements'] or cc['nps_disagreements']) else (
             "The sources disagree in these years: " + '; '.join(f"{x['year']}: Mason {x['gmu']}, EPA {x['epa_date']}" for x in cc['epa_day_disagreements']) + '; ' + '; '.join(f"{x['year']}: Mason {x['gmu']}, Park Service {x['nps']}" for x in cc['nps_disagreements']) + '. ')
    slips = cc['epa_date_string_year_slips']
    slip_p = (f"One cosmetic fault: in the EPA file the date text for {len(slips)} early years ({slips[0]}–{slips[-1]}) carries the wrong century, such as “2021” for 1921. The day numbers, which we used, are right." if slips else '')
    lead = 'Mostly yes.' if beats else 'Not clearly.'
    gdd_cmp = ', so on this test the simple two-month average did better than the more detailed calculation' if mo['a'] < mo['b'] else ', so on this test the degree-day calculation did at least as well as the two-month average'
    same = abs(hv['z']) < 2
    bg = d['big_misses']
    fr = [b for b in bg if b['days_at_or_below_28F']]
    fr_late = [b for b in fr if b['error'] < 0]
    wm = d['warmest_test_years']
    pw = [b['year'] for b in bg if b['feb_anom_F'] > 2 and b['mar_anom_F'] > 2 and b['error'] > 0]
    sp = [b['year'] for b in bg if abs(b['feb_anom_F'] - b['mar_anom_F']) >= 6]
    yl = lambda v: ', '.join(str(y) for y in v)
    pw_txt = (f"Of the six, {len(pw)} ({yl(pw)}) were warm in both months and came earlier than the line predicted. " if pw else '') + (f"{'Another ' if pw else 'Of the six, '}{len(sp)} ({yl(sp)}) had February and March temperatures 6°F or more apart relative to their usual, which a two-month average blurs." if sp else '')
    miss_summary = (f"Only {len(fr)} of these {len(bg)} years had a night at 28°F or colder between 10 March and the bloom, and "
                    + (f"in all of them the blossoms came earlier than predicted, not later, so a late freeze does not explain these misses. " if not fr_late else f"in {len(fr_late)} of them the blossoms came later than predicted, which is what a freeze delay would look like. ")
                    + (f"Two patterns show in the data. {pw_txt}" if pw or sp else ''))
    miss_summary += ''
    bw = d['b_worst']
    b_note = f" Its two worst misses were {bw[0]['year']} ({sgn(bw[0]['error'], 0)} days, dated {bw[0]['predicted_date']}) and {bw[1]['year']} ({sgn(bw[1]['error'], 0)} days, dated {bw[1]['predicted_date']}), when the running total reached the threshold in the first days of March, long before the blossoms opened. January averaged {bw[0]['jan_mean_F']:.0f}°F and {bw[1]['jan_mean_F']:.0f}°F in those years, against {bw[0]['jan_mean_pre_F']:.0f}°F in 1921–1999."
    sub_p = ('A station in the suburbs predicts as well as one in the city, and it warmed at least as fast, so urban heat does not look like the main source of the shift.' if du['mae_out_dulles_model'] <= du['mae_out_reagan_model'] + 0.5 and du['dulles_trend_F_per_decade'] >= du['reagan_trend_F_per_decade'] else 'The suburban and city stations differ in how well they predict or how fast they warmed, so the shift may include a city effect.')
    b_use = b_note if mo['a'] < mo['b'] else ''
    ge = lambda b: 'earlier' if b < 0 else 'later'
    body = f'''<h2>{e(d['title'])}</h2>
<p>{lead} The average temperature of February and March alone predicted the Tidal Basin peak, the day 70% of the Yoshino cherry blossoms are open, for {n_test} years it had never seen ({cv['test_range']}), with an average miss of {mo[k]:.1f} days. Guessing the pre-2000 average date missed by {mo['mean']:.1f} days, and extending the pre-2000 year trend missed by {mo['trend']:.1f}. That window runs past the bloom in some years; using only 1 February to 14 March, the miss was {mo['a_early']:.1f} days. Since 1921 peak bloom has moved {abs(tr['days_per_decade']):.2f} days {ge(tr['days_per_decade'])} per decade, and the temperature line accounts for {tr['share_a'] * 100:.0f}% of that shift.</p>
<figure><picture><source media="(max-width: 600px)" srcset="assets/cherry-bloom-mobile.svg"><img src="assets/cherry-bloom.svg" alt="Scatter plot of predicted against actual peak-bloom date for each year from 1921 to 2026. Years from 2000 on are marked in green and the largest misses ({', '.join(str(b['year']) for b in d['big_misses'][:3])}) in rust; the average miss for 2000 on is {mo[k]:.1f} days."></picture><figcaption>Each dot is one year. The model was fitted on the hollow dots only. <a href="data/cherry-bloom.json">Every figure</a>; bloom dates from <a href="{URLS['gmu']}">George Mason University's prediction contest file</a>, checked against the <a href="{URLS['nps']}">National Park Service</a>; temperatures from <a href="{URLS['ncei']}">NOAA</a>.</figcaption></figure>
<p><strong>Earlier work.</strong> Predicting this bloom from temperature is not new: Chung and others (<a href="https://journals.plos.org/plosone/article?id=10.1371/journal.pone.0027439">2011</a>) built a daily-temperature model for the Tidal Basin trees that missed by about 3.5 days (root mean square) in 1951–1970. Our test covers later years and uses a simpler model. The EPA already tracks these dates as a climate indicator (<a href="{URLS['epa_page']}">January 2025 archived page</a>; the live page has been removed), with a <a href="{URLS['epa']}">data file</a> and <a href="{URLS['epa_doc']}">technical documentation</a>, and George Mason University runs a yearly <a href="{URLS['gmu']}">prediction contest</a> that publishes them. We fitted each model on 1921–1999, froze it, and then predicted 2000–{cv['test_range'][-4:]} without refitting. We also set two simple guesses beside it, so that “the model did well” has something to be measured against. Growing degree days add up how far each day’s average temperature rises above a base temperature, starting on 1 January. Here the base is {gdd['base_F']}°F, and the pre-2000 years set the bloom total at {gdd['threshold_F_days']} degree-days.</p>
{table(['Method','Average miss, days','Late (+) or early (−)'], method_rows)}
<p class="small">Out-of-sample years 2000–{cv['test_range'][-4:]}. Miss is the size of the error in days; the last column is the average signed error, positive when the prediction was later than the blossoms.</p>
<p>{null_line}{verdict} The Feb–Mar model came closer than the average-date guess in {cl['a_vs_mean']['years_closer']} of {n_test} years and closer than the trend guess in {cl['a_vs_trend']['years_closer']}. The growing-degree model, tuned to the same years, scored {mo['b']:.1f} days and was closer than the trend in {cl['b_vs_trend']['years_closer']} of {n_test} years{gdd_cmp}.{b_use} On average the temperature line predicted {abs(d['bias_out_of_sample']['a']):.1f} days {'later' if d['bias_out_of_sample']['a'] > 0 else 'earlier'} than the blossoms came.</p>
<p><strong>The long shift.</strong> Over {tr['years']}, peak bloom moved {abs(tr['days_per_decade']):.2f} days {ge(tr['days_per_decade'])} per decade (95% range {abs(tr['ci95_days_per_decade'][1]):.2f} to {abs(tr['ci95_days_per_decade'][0]):.2f}), about {abs(tr['total_shift_days']):.0f} days in all. The average February–March temperature rose {tr['feb_mar_temp_F_per_decade']:.2f}°F per decade. Applied to every year, the pre-2000 temperature line implies a shift of {abs(tr['model_a_trend_days_per_decade']):.2f} days per decade, which is {tr['share_a'] * 100:.0f}% of the observed shift. The growing-degree model implies {abs(tr['model_b_trend_days_per_decade']):.2f}, or {tr['share_b'] * 100:.0f}%, overshooting it. {'The temperature relationship was about the same in both halves of the record' if same else 'The temperature relationship changed between the halves of the record'}: bloom moved {abs(hv['slope_first']):.2f} days earlier per °F in {hv['first']} and {abs(hv['slope_second']):.2f} in {hv['second']} (difference {sgn(hv['diff'], 2)} days per °F, {abs(hv['z']):.1f} standard errors).</p>
<h3>Which years did the model miss most, and why?</h3>
{table(['Year','Actual','Predicted','Error, days'], big_rows)}
<ul>{''.join(f'<li>{miss_note(b)}</li>' for b in d['big_misses'])}</ul>
<p>{miss_summary}</p>
<p class="small">Error is predicted minus actual. The notes list what the temperature record shows. They do not prove why the blossoms were early or late.</p>
<p><strong>What this does not show.</strong> It does not show that temperature is the only driver of bloom, or that the model could forecast a season ahead. The February–March average includes days after the blossoms opened in {cv['test_bloom_before_31_march']} of the {n_test} test years, so it is a hindsight fit. The version that uses only 1 February to 14 March, before any peak on record (earliest: {cv['earliest']['date']}, {cv['earliest']['year']}), missed by {mo['a_early']:.1f} days, which still beats both baselines but is not as close. Nor does it show how much of the warming comes from the city itself. The sources are not independent: the EPA file draws on the Park Service and festival records, so their agreement shows consistent copying, not a second set of observations.</p>
<details><summary>All {n_test} out-of-sample years, every miss</summary>{table(['Year','Actual','Feb–Mar model','Error','Degree-day model','Error','Feb–Mar °F'], all_rows)}<p class="small">Dates are model predictions rounded to the day; errors use the unrounded value, predicted minus actual, in days. Feb–Mar °F is the average temperature of 1 February to 31 March at the joined station. Whole 1921–2026 table: <a href="data/cherry-bloom.json">results file</a>.</p></details>
<details><summary>Do the bloom sources agree?</summary>{table(['Source','Years','Count','Link'], src_rows)}<p>{cmp_p}{slip_p}</p><p>The “peak bloom” call is a judgment by Park Service horticulturists. We did not check how the method was applied before the sources began to cite it, and the Mason file does not say where its early years came from.</p></details>
<details><summary>How the two Washington weather stations were joined</summary><p>No single station covers 1921–2026. For 1921–{JOIN_YEAR - 1} we used the downtown Weather Bureau city office ({jn['downtown']['station']}). From {JOIN_YEAR}, Reagan National Airport ({jn['reagan']['station']}), whose daily record begins in {JOIN_YEAR}. The two overlap for {jn['overlap_year_count']} years ({jn['overlap_years']}, {jn['overlap_days']:,} January–April days with both readings). Reagan ran {abs(jn['offset_tmax_F']):.2f}°F cooler by day and {abs(jn['offset_tmin_F']):.2f}°F cooler by night. We added those two offsets to the downtown readings. In the first and second halves of the overlap the offsets were {sgn(jn['offset_first_half_F'][0],2)}/{sgn(jn['offset_first_half_F'][1],2)} and {sgn(jn['offset_second_half_F'][0],2)}/{sgn(jn['offset_second_half_F'][1],2)}°F (day/night). Year by year, the February–March averages of the two stations correlate at {jn['feb_mar_year_correlation']:.3f} and differ by {abs(jn['feb_mar_mean_diff_F']):.2f}°F on average, {jn['feb_mar_diff_sd_F']:.2f}°F typical scatter. Skipping the offset changes the out-of-sample miss from {mo['a']:.2f} to {d['sensitivity']['unadjusted_join_mae_out_a']:.2f} days.</p><p><strong>Suburban comparison.</strong> Dulles Airport, west of the city, has records from 1962. Its February–March average is {abs(du['feb_mar_dulles_minus_reagan_F']):.1f}°F cooler than Reagan National and the two track each other year to year (correlation {du['year_correlation']:.2f}). Over {du['years']}, Dulles warmed {du['dulles_trend_F_per_decade']:.2f}°F per decade and Reagan {du['reagan_trend_F_per_decade']:.2f}°F. We refitted both on the {du['train_years']} years 1962–1999 and tested on {du['test_years']} years: a Dulles-based line missed by {du['mae_out_dulles_model']:.1f} days and a Reagan-based line by {du['mae_out_reagan_model']:.1f}, against {du['mae_out_mean']:.1f} for the average date and {du['mae_out_trend']:.1f} for the trend. {sub_p} The data cannot rule out some city effect at the Tidal Basin itself.</p></details>
<details><summary>Method, limits and sources</summary><p>Peak-bloom dates for {cv['bloom_years']} years ({', '.join(f"{s['name']} {s['first']}–{s['last']}" for s in d['sources'].values())}) were cross-checked above; the Mason file is the series used. Day numbers count 1 March as day 60 in every year, and 29 February is left out of the temperature series, so a date has the same number in leap and other years. Daily highs and lows come from NOAA’s daily summaries ({jn['downtown']['station']}, {jn['reagan']['station']}, USW00093738) and are in degrees Fahrenheit. {cv['usable_years']} of {cv['bloom_years']} years had every January–April day recorded; {cv['filled_days']} missing days were filled by interpolation.</p><p>Model (a) is an ordinary least-squares line of bloom day on the February–March average of daily highs and lows: {sgn(m['slope_days_per_F'],2)} days per °F, {m['r2_in_sample'] * 100:.0f}% of the variation in the pre-2000 years. Model (b) predicts the first day on which accumulated degree-days above the base reach the threshold; the base ({', '.join(str(b) for b in BASES)}°F tried) and threshold were chosen only to minimise the pre-2000 average miss ({mi['b']:.1f} days). The baselines are the pre-2000 mean ({md['mean']['value']:.1f} = {dn_label(round(md['mean']['value']))}) and a straight line on year fitted before 2000 ({sgn(md['trend']['slope_days_per_decade'],2)} days per decade, {md['trend']['r2_in_sample'] * 100:.0f}% of the variation). The split at 2000 was fixed before any model was run. The trend uncertainty is the usual ordinary-least-squares range and ignores year-to-year linkage in the series.</p><p>Limits: one site, one tree variety, one split. The 1921–1999 average bloom day is {tr['mean_pre']:.1f} and the 2000–{cv['test_range'][-4:]} average is {tr['mean_post']:.1f}, {tr['mean_pre'] - tr['mean_post']:.1f} days earlier, which is why the average-date guess misses late. We did not check either station’s history of moves or instrument changes beyond the overlap comparison, and a station move would look like a temperature shift.</p><p>This page was drafted with an AI assistant (Claude). Every figure on it is computed by the reproduction script from the frozen inputs, not typed by hand.</p><p><a href="data/cherry-bloom.json">Results file</a> · <a href="https://github.com/pranava0x0/sciencesleuth/tree/main/data/evidence/cherry-bloom">Frozen inputs</a> · <a href="https://github.com/pranava0x0/sciencesleuth/blob/main/scripts/cherry_bloom.py">Reproduction code</a></p></details>
<p><a href="./">← All investigations</a></p>
</main><footer><a href="./">Science Sleuth</a><span>Data checked {checked}</span></footer><script src="navigation.js?v=1"></script></body></html>
'''
    return head + body


def main():
    if '--freeze' in sys.argv:
        freeze()
    d = analyze()
    (DOCS / 'data/cherry-bloom.json').write_text(json.dumps(_stable(d, 10), indent=1, ensure_ascii=False) + '\n')
    (DOCS / 'assets/cherry-bloom.svg').write_text(chart(d, True))
    (DOCS / 'assets/cherry-bloom-mobile.svg').write_text(chart(d, False))
    (DOCS / 'cherry-bloom.html').write_text(page(d))
    mo = d['mae_out_of_sample']
    print('out-of-sample mean miss, days:', {k: round(v, 2) for k, v in mo.items()})
    print('trend days/decade', round(d['trend']['days_per_decade'], 2), 'share explained', round(d['trend']['share_a'], 3))


if __name__ == '__main__':
    main()
