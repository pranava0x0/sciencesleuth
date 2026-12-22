"""Check posted ClinicalTrials.gov statistics against themselves.

    python3 scripts/trial_stats.py            # read data/raw/new/trial-stats/, write docs/data/trial-stats*.{json,csv}
    python3 scripts/trial_stats.py --sample 40 --kind p_large_ci_far   # print a random sample of one flag for reading

Each posted analysis can carry an estimate, a confidence interval and a p-value. This script asks
three questions that need no outside information:

1. Is the record arithmetically possible? (estimate inside its interval, lower limit below upper
   limit, p between 0 and 1, ratio limits above zero)
2. Do the p-value and the interval tell the same story about the no-effect value?
3. Where both arms' means, standard deviations and counts are posted and the method is a t-test,
   does a recomputed t-test give the posted p-value?

A flag means two posted numbers cannot both be right as labelled. It does not say which one is
wrong, and it says nothing about the trial's conduct or the treatment.
Input comes from scripts/trial_stats_fetch.py. Python standard library only.
"""
import csv
import gzip
import json
import math
import os
import random
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path
from statistics import NormalDist

ROOT = Path(__file__).resolve().parents[1]
RAW = Path(os.environ.get('SLEUTH_RAW', ROOT / 'data/raw/new')) / 'trial-stats'
OUT = ROOT / 'docs/data'
N01 = NormalDist()

# The registry's own estimate types. Sponsors can also type their own label; those are matched by
# wording and reported separately ("standard" false).
STANDARD = {'mean difference (final values)': 'difference', 'mean difference (net)': 'difference',
            'median difference (final values)': 'difference', 'median difference (net)': 'difference',
            'risk difference (rd)': 'difference', 'slope': 'difference',
            'odds ratio (or)': 'ratio', 'risk ratio (rr)': 'ratio', 'hazard ratio (hr)': 'ratio',
            'odds ratio, log': 'log ratio', 'risk ratio, log': 'log ratio', 'hazard ratio, log': 'log ratio'}
# Thresholds for "cannot both be right". Wide on purpose: a different test for the p-value than
# for the interval, small samples or rounding move a p-value by far less than this.
FAR_P = 0.001      # interval puts the no-effect value this far out ...
LARGE_P = 0.10     # ... while the posted p-value is at least this
NEAR_P = 0.30      # interval comfortably contains the no-effect value ...
SMALL_P = 0.01     # ... while the posted p-value is at most this


def num(x):
    if x is None:
        return None
    if isinstance(x, (int, float)):
        return float(x)
    s = str(x).strip().replace(',', '').replace('−', '-')
    try:
        v = float(s)
    except ValueError:
        return None
    return v if math.isfinite(v) else None


P_RE = re.compile(r'^\s*(p\s*)?([<>=≤≥]{0,2})\s*([0-9]*\.?[0-9]+(?:[eE][-+]?[0-9]+)?)\s*$', re.I)


def parse_p(x):
    """Return (comparator, value) or None. Comparator is '<', '>' or '='."""
    if x is None:
        return None
    m = P_RE.match(str(x).replace(',', '.') if str(x).count(',') == 1 and '.' not in str(x) else str(x))
    if not m:
        return None
    comp = m.group(2) or '='
    comp = '<' if comp[0] in '<≤' else '>' if comp[0] in '>≥' else '='
    return comp, float(m.group(3))


def two_sided_p(z):
    return math.erfc(abs(z) / math.sqrt(2))


def betacf(a, b, x):
    c, d = 1.0, 1.0 - (a + b) * x / (a + 1)
    d = 1 / (d if abs(d) > 1e-300 else 1e-300)
    h = d
    for m in range(1, 300):
        m2 = 2 * m
        aa = m * (b - m) * x / ((a + m2 - 1) * (a + m2))
        d = 1 + aa * d
        d = 1 / (d if abs(d) > 1e-300 else 1e-300)
        c = 1 + aa / c
        c = c if abs(c) > 1e-300 else 1e-300
        h *= d * c
        aa = -(a + m) * (a + b + m) * x / ((a + m2) * (a + m2 + 1))
        d = 1 + aa * d
        d = 1 / (d if abs(d) > 1e-300 else 1e-300)
        c = 1 + aa / c
        c = c if abs(c) > 1e-300 else 1e-300
        delta = d * c
        h *= delta
        if abs(delta - 1) < 1e-12:
            break
    return h


def betai(a, b, x):
    if x <= 0:
        return 0.0
    if x >= 1:
        return 1.0
    bt = math.exp(math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b) + a * math.log(x) + b * math.log(1 - x))
    if x < (a + 1) / (a + b + 2):
        return bt * betacf(a, b, x) / a
    return 1 - bt * betacf(b, a, 1 - x) / b


def t_two_sided_p(t, df):
    return betai(df / 2, 0.5, df / (df + t * t))


def family(a):
    pt = str(a.get('paramType') or '').strip().lower()
    if pt in STANDARD:
        return STANDARD[pt]
    if re.search(r'percent|%|efficacy|reduction|change', pt):
        return None
    if 'ratio' in pt and 'difference' not in pt:
        return 'log ratio' if re.search(r'\blog|\bln\b', pt) else 'ratio'
    if 'difference' in pt or 'slope' in pt:
        return 'difference'
    return None


def standard(a):
    return str(a.get('paramType') or '').strip().lower() in STANDARD


def implied(a):
    """Implied two-sided p-values from the posted interval, or (None, reason).

    Returns (p_from_side_nearest_null, p_from_full_width, null, scale).
    """
    fam = family(a)
    est, lo, hi = num(a.get('paramValue')), num(a.get('ciLowerLimit')), num(a.get('ciUpperLimit'))
    pct = num(a.get('ciPctValue'))
    if fam is None or lo is None or hi is None or pct is None or not 50 <= pct < 100:
        return None
    if a.get('ciNumSides') != 'TWO_SIDED' or not lo < hi:
        return None
    null, scale = 0.0, 'linear'
    if fam == 'ratio':
        if lo <= 0:
            return None
        # A few records post ratios as percentages (100 = no difference).
        if lo > 40 and hi < 250 and (est is None or est > 40):
            null = 100.0
        else:
            null = 1.0
        scale = 'log'
        lo, hi, null = math.log(lo), math.log(hi), math.log(null)
        if est is not None:
            if est <= 0:
                return None
            est = math.log(est)
    if est is None:
        est = (lo + hi) / 2
    if not lo <= est <= hi:
        return None
    zc = N01.inv_cdf(0.5 + pct / 200)
    full_se = (hi - lo) / (2 * zc)
    near = (est - lo) if est >= null else (hi - est)
    ps = [two_sided_p((est - null) / full_se)]
    if near > 0:
        ps.append(two_sided_p((est - null) / (near / zc)))
    excludes = not lo <= null <= hi
    return {'p_lo': min(ps), 'p_hi': max(ps), 'excludes': excludes, 'pct': pct, 'scale': scale,
            'null': 100.0 if (fam == 'ratio' and null > 1) else (1.0 if fam == 'ratio' else 0.0)}


def impossible(a):
    """Arithmetic impossibilities that need no assumption about the test."""
    out = []
    est, lo, hi = num(a.get('paramValue')), num(a.get('ciLowerLimit')), num(a.get('ciUpperLimit'))
    p = parse_p(a.get('pValue'))
    if p and (p[1] > 1 or (p[1] == 0 and p[0] == '<')):
        out.append('p_out_of_range')
    if lo is not None and hi is not None:
        if lo > hi:
            out.append('limits_reversed')
        elif est is not None and a.get('ciNumSides') == 'TWO_SIDED' and not lo <= est <= hi:
            # Allow for rounding of the estimate or a limit to the posted number of digits.
            tol = 0.5 * 10 ** -min(decimals(a.get('paramValue')), decimals(a.get('ciLowerLimit')), decimals(a.get('ciUpperLimit')))
            if est < lo - tol or est > hi + tol:
                out.append('estimate_outside_interval')
        if family(a) == 'ratio' and (lo < 0 or (est is not None and est < 0)):
            out.append('negative_ratio')
    return out


def decimals(x):
    s = str(x).strip()
    if 'e' in s.lower():
        return 6
    return len(s.split('.')[1]) if '.' in s else 0


def clean_scope(a):
    """Two groups, a superiority test, and nothing saying the p-value was adjusted or one-sided."""
    if len(a.get('groupIds') or []) != 2:
        return False
    if not str(a.get('nonInferiorityType') or 'SUPERIORITY').startswith('SUPERIORITY'):
        return False
    text = ' '.join(str(a.get(k, '')) for k in ('pValueComment', 'statisticalComment', 'estimateComment', 'statisticalMethod')).lower()
    if re.search(r'one[- ]sided|1[- ]sided|one[- ]tailed|non-?inferior|equivalen|adjust(ed|ment) for multipl|bonferroni|hochberg|holm|hommel|dunnett|tukey|multiplicity|interaction|trend|nominal', text):
        return False
    return True


def classify(a):
    """Return (flag or None, details) for the p-value versus interval comparison."""
    p = parse_p(a.get('pValue'))
    imp = implied(a)
    if not p or not imp or p[1] > 1:
        return None, imp
    comp, pv = p
    if imp['excludes'] and imp['p_hi'] < FAR_P and comp != '<' and pv >= LARGE_P:
        return 'p_large_ci_far', imp
    if not imp['excludes'] and imp['p_lo'] > NEAR_P and comp != '>' and pv <= SMALL_P:
        return 'p_small_ci_near', imp
    if imp['pct'] == 95:
        if imp['excludes'] and comp != '<' and pv > 0.05:
            return 'side_mismatch', imp
        if not imp['excludes'] and comp != '>' and pv < 0.05:
            return 'side_mismatch', imp
    return 'agree', imp


def welch(a):
    """Recompute a two-sample t-test from posted arm means, SDs and counts. Returns p or None."""
    ms = a.get('meas') or []
    if len(ms) != 2 or str(a.get('oparam')).upper() != 'MEAN' or str(a.get('odisp')).upper().replace(' ', '_') != 'STANDARD_DEVIATION':
        return None
    method = str(a.get('statisticalMethod', '')).lower()
    if 't-test' not in method or 'paired' in method:
        return None
    vals = [(num(m.get('v')), num(m.get('sd')), num(m.get('n'))) for m in ms]
    if any(v is None or s is None or n is None or n < 2 or s <= 0 for v, s, n in vals):
        return None
    (m1, s1, n1), (m2, s2, n2) = vals
    v1, v2 = s1 * s1 / n1, s2 * s2 / n2
    t = (m1 - m2) / math.sqrt(v1 + v2)
    df_w = (v1 + v2) ** 2 / (v1 * v1 / (n1 - 1) + v2 * v2 / (n2 - 1))
    sp = math.sqrt(((n1 - 1) * s1 * s1 + (n2 - 1) * s2 * s2) / (n1 + n2 - 2))
    t_pooled = (m1 - m2) / (sp * math.sqrt(1 / n1 + 1 / n2))
    return {'welch': t_two_sided_p(t, df_w), 'pooled': t_two_sided_p(t_pooled, n1 + n2 - 2), 'n': n1 + n2}


def load(name):
    seen = set()
    with gzip.open(RAW / f'{name}.jsonl.gz', 'rt', encoding='utf-8') as f:
        for line in f:
            r = json.loads(line)
            key = (r.get('nct'), r.get('oi'), r.get('ai'))
            if key in seen:
                continue
            seen.add(key)
            yield r


def rate(k, n):
    return {'flagged': k, 'of': n, 'percent': round(100 * k / n, 2) if n else None}


def main():
    studies = {s['nct']: s for s in load('studies')}
    manifest = json.loads((RAW / 'manifest.json').read_text())
    counts = Counter()
    flags = []
    by = defaultdict(lambda: defaultdict(Counter))
    trials_with_flag = defaultdict(set)
    trials_in_scope = set()
    welch_rows = []
    for a in load('analyses'):
        counts['analyses_with_p_or_interval'] += 1
        st = studies.get(a['nct'], {})
        dims = {'sponsor': st.get('sponsor_class') or 'UNKNOWN', 'outcome': a.get('otype') or 'UNKNOWN',
                'posted': (st.get('results_first_posted') or '????')[:4], 'family': family(a) or 'other',
                'label': 'registry standard type' if standard(a) else 'sponsor-typed label',
                'test_type': str(a.get('nonInferiorityType') or 'not stated')}
        imps = impossible(a)
        has_ci = num(a.get('ciLowerLimit')) is not None and num(a.get('ciUpperLimit')) is not None
        if has_ci:
            counts['with_both_limits'] += 1
        if has_ci and num(a.get('paramValue')) is not None:
            counts['with_estimate_and_limits'] += 1
            trials_in_scope.add(a['nct'])
        for kind in imps:
            counts[kind] += 1
            flags.append((kind, a, None))
            trials_with_flag[kind].add(a['nct'])
        w = welch(a)
        if w and parse_p(a.get('pValue')):
            comp, pv = parse_p(a['pValue'])
            if pv <= 1:
                counts['t_test_recomputable'] += 1
                near = min(w['welch'], w['pooled']), max(w['welch'], w['pooled'])
                wflag = None
                if comp != '<' and pv >= LARGE_P and near[1] < FAR_P:
                    wflag = 't_test_p_large_arms_far'
                elif comp != '>' and pv <= SMALL_P and near[0] > NEAR_P:
                    wflag = 't_test_p_small_arms_near'
                if wflag:
                    counts[wflag] += 1
                    flags.append((wflag, a, {'p_lo': near[0], 'p_hi': near[1]}))
                    trials_with_flag[wflag].add(a['nct'])
                welch_rows.append((pv, comp, near))
        if imps or not clean_scope(a):
            continue
        kind, imp = classify(a)
        if kind is None:
            continue
        counts['comparable'] += 1
        for d, v in dims.items():
            by[d][v]['comparable'] += 1
        if kind != 'agree':
            counts[kind] += 1
            for d, v in dims.items():
                by[d][v][kind] += 1
            if kind != 'side_mismatch':
                flags.append((kind, a, imp))
                trials_with_flag[kind].add(a['nct'])

    if '--vocab' in sys.argv:
        for key in ('paramType', 'nonInferiorityType', 'ciNumSides', 'statisticalMethod', 'oparam', 'odisp', 'ciPctValue'):
            c = Counter(str(a.get(key)) for a in load('analyses'))
            print(key, len(c), c.most_common(45))
        return
    if '--sample' in sys.argv:
        k = int(sys.argv[sys.argv.index('--sample') + 1])
        want = sys.argv[sys.argv.index('--kind') + 1] if '--kind' in sys.argv else None
        pool = [f for f in flags if want is None or f[0] == want]
        random.seed(20261222)
        for kind, a, imp in random.sample(pool, min(k, len(pool))):
            print(json.dumps({'flag': kind, 'implied': imp, **{x: y for x, y in a.items() if x != 'meas'}, 'meas': a.get('meas')}))
        return

    gross = ('p_large_ci_far', 'p_small_ci_near')
    n_cmp = counts['comparable']
    # How often a recomputed t-test lands within a factor of two of the posted p (or satisfies a "<" bound).
    close = sum(1 for pv, comp, (lo, hi) in welch_rows
                if (comp == '<' and lo < pv) or (comp == '>' and hi > pv) or (comp == '=' and lo / 2 <= max(pv, 1e-4) and min(pv, 1) <= max(hi * 2, 2e-4)))
    summary = {
        'source': manifest,
        'thresholds': {'interval_far_p_below': FAR_P, 'posted_p_at_least': LARGE_P,
                       'interval_near_p_above': NEAR_P, 'posted_p_at_most': SMALL_P},
        'counts': dict(counts),
        'studies_with_results': len(studies),
        'impossible': {k: {'analyses': counts[k], 'trials': len(trials_with_flag[k])}
                       for k in ('estimate_outside_interval', 'limits_reversed', 'p_out_of_range', 'negative_ratio')},
        'p_versus_interval': {
            'comparable_analyses': n_cmp,
            'interval_far_from_no_effect_but_p_large': {**rate(counts['p_large_ci_far'], n_cmp), 'trials': len(trials_with_flag['p_large_ci_far'])},
            'interval_spans_no_effect_but_p_small': {**rate(counts['p_small_ci_near'], n_cmp), 'trials': len(trials_with_flag['p_small_ci_near'])},
            'any_disagreement_about_0_05': rate(counts['side_mismatch'] + counts['p_large_ci_far'] + counts['p_small_ci_near'], n_cmp),
            'trials_with_a_gross_flag': len(trials_with_flag['p_large_ci_far'] | trials_with_flag['p_small_ci_near']),
        },
        't_test_recomputed': {
            'analyses': counts['t_test_recomputable'], 'within_factor_two': close,
            'arms_far_apart_but_p_large': {'analyses': counts['t_test_p_large_arms_far'], 'trials': len(trials_with_flag['t_test_p_large_arms_far'])},
            'arms_close_but_p_small': {'analyses': counts['t_test_p_small_arms_near'], 'trials': len(trials_with_flag['t_test_p_small_arms_near'])},
        },
        'breakdown': {d: {v: {'comparable': c['comparable'], 'gross': sum(c[g] for g in gross),
                              'gross_percent': round(100 * sum(c[g] for g in gross) / c['comparable'], 2) if c['comparable'] else None,
                              'side_mismatch': c['side_mismatch']}
                          for v, c in sorted(vals.items())} for d, vals in by.items()},
    }
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / 'trial-stats.json').write_text(json.dumps(summary, indent=1) + '\n')
    cols = ['flag', 'nct', 'url', 'outcome_type', 'outcome_title', 'method', 'param_type', 'estimate', 'ci_percent',
            'ci_lower', 'ci_upper', 'posted_p', 'implied_p_low', 'implied_p_high', 'sponsor_class', 'results_first_posted']
    flags.sort(key=lambda f: (f[0], f[1]['nct'], f[1]['oi'], f[1]['ai']))
    with open(OUT / 'trial-stats-flagged.csv', 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f)
        w.writerow(cols)
        for kind, a, imp in flags:
            st = studies.get(a['nct'], {})
            w.writerow([kind, a['nct'], f"https://clinicaltrials.gov/study/{a['nct']}?tab=results", a.get('otype'), a.get('otitle'),
                        a.get('statisticalMethod'), a.get('paramType'), a.get('paramValue'), a.get('ciPctValue'),
                        a.get('ciLowerLimit'), a.get('ciUpperLimit'), a.get('pValue'),
                        f"{imp['p_lo']:.3g}" if imp else '', f"{imp['p_hi']:.3g}" if imp else '',
                        st.get('sponsor_class'), st.get('results_first_posted')])
    print(json.dumps({k: v for k, v in summary.items() if k not in ('breakdown', 'source')}, indent=1))


if __name__ == '__main__':
    main()
