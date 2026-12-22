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
    s = str(x).strip().replace('−', '-')  # a value with a comma is left out: 1,016 could mean 1.016 or 1016
    try:
        v = float(s)
    except ValueError:
        return None
    return v if math.isfinite(v) else None


P_RE = re.compile(r'^\s*(p\s*)?([<>=≤≥]{0,2})\s*([-−]?[0-9]*\.?[0-9]+(?:[eE][-+]?[0-9]+)?)\s*$', re.I)


def parse_p(x):
    """Return (comparator, value) or None. Comparator is '<', '>' or '='."""
    if x is None:
        return None
    m = P_RE.match(str(x).replace(',', '.') if str(x).count(',') == 1 and '.' not in str(x) else str(x))
    if not m:
        return None
    comp = m.group(2) or '='
    comp = '<' if comp[0] in '<≤' else '>' if comp[0] in '>≥' else '='
    return comp, float(m.group(3).replace('−', '-'))


def inclusive_p(x):
    """True when a posted bound includes its endpoint: "p <= 0.05", "p ≥ 1"."""
    m = P_RE.match(str(x)) if x is not None else None
    return bool(m and (m.group(2)[:1] in ('≤', '≥') or (m.group(2)[:1] in ('<', '>') and '=' in m.group(2))))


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
    # Whole word only: "concentration" and "duration" contain the letters but are not ratios.
    if re.search(r'\bratios?\b', pt) and 'difference' not in pt:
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
        # Some sponsor-typed ratios are posted as percentages (100 = no difference). The numbers alone cannot
        # tell a percentage near 100 from a genuinely large ratio, so the record has to say so.
        says_percent = re.search(r'%|percent', text_of(a) + ' ' + str(a.get('unit') or ''))
        if not standard(a) and lo > 40 and hi < 250 and (est is None or est > 40):
            if not says_percent:
                return None
            null = 100.0
        elif not standard(a) and says_percent and (est if est is not None else math.sqrt(lo * hi)) >= 10:
            return None       # may be a percentage with a wide interval; the scale cannot be settled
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
    # A bound is impossible only if no p-value between 0 and 1 satisfies it: "< 1.5" is odd but possible.
    # "p >= 1" and "p <= 0" still allow the endpoint, so they are possible.
    incl = inclusive_p(a.get('pValue'))
    if p and ((p[0] == '=' and p[1] > 1) or (p[0] == '>' and (p[1] > 1 or (p[1] == 1 and not incl)))):
        out.append('p_above_one')
    elif p and ((p[0] == '=' and p[1] < 0) or (p[0] == '<' and (p[1] < 0 or (p[1] == 0 and not incl)))):
        out.append('p_below_zero')
    if family(a) == 'ratio' and any(v is not None and v < 0 for v in (est, lo, hi)):
        # A negative estimate cannot be a ratio. A negative limit beside a positive estimate can be: an
        # interval computed directly on the ratio scale, without a log, may run below zero. Counted apart.
        which = 'ratio' if est is not None and est < 0 else 'limit'
        out.append(f'negative_{which}_registry_label' if standard(a) else f'negative_{which}_typed_label')
    if lo is not None and hi is not None:
        if lo > hi:
            out.append('limits_reversed')
        elif est is not None and a.get('ciNumSides') == 'TWO_SIDED' and not lo <= est <= hi:
            # Allow for rounding of the estimate or a limit to the posted number of digits.
            tol = 0.5 * 10 ** -min(decimals(a.get('paramValue')), decimals(a.get('ciLowerLimit')), decimals(a.get('ciUpperLimit')))
            if est < lo - tol or est > hi + tol:
                out.append('estimate_outside_interval')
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
    if not p or not imp or not 0 <= p[1] <= 1:
        return None, imp
    comp, pv = p
    if imp['excludes'] and imp['p_hi'] < FAR_P and comp != '<' and pv >= LARGE_P:
        return 'p_large_ci_far', imp
    if not imp['excludes'] and imp['p_lo'] > NEAR_P and comp != '>' and pv <= SMALL_P:
        return 'p_small_ci_near', imp
    # An interval at level L excludes "no effect" exactly when p is below 1 - L (0.05 for 95%, 0.10 for 90%).
    alpha = round(1 - imp['pct'] / 100, 6)
    if comp == '=':
        below = pv < alpha if pv != alpha else None
    elif comp == '<':
        # "p < 0.10" does not say which side of 0.05, and "p <= 0.05" allows 0.05 itself.
        below = True if pv < alpha or (pv == alpha and not inclusive_p(a.get('pValue'))) else None
    else:
        below = False if pv >= alpha else None     # "p > 0.01" does not either
    if below is None:
        return None, imp
    if below != imp['excludes']:
        return 'side_mismatch', imp
    return 'agree', imp


def text_of(a):
    return ' '.join(str(a.get(k, '')) for k in ('pValueComment', 'statisticalComment', 'estimateComment',
                                                'nonInferiorityComment', 'otherAnalysisDescription', 'statisticalMethod', 'paramType')).lower()


def explain(kind, a, imp):
    """Sort a gross flag by the most likely ordinary reason. 'unexplained' is what is left."""
    text = text_of(a)
    if re.search(r'bayes|posterior', text):
        return 'posterior probability in the p-value field'
    if re.search(r'bioequiv|80.{0,6}125|outside interval|\btost\b', text) or (imp['null'] == 100.0 and imp['pct'] == 90):
        return 'bioequivalence test'
    if re.search(r'among the|overall|degrees? of freedom|three groups|3 groups|all groups|global|omnibus|across (the )?(groups|arms|treatments)', text):
        return 'p-value covers more than these two groups'
    est, lo, hi = num(a.get('paramValue')), num(a.get('ciLowerLimit')), num(a.get('ciUpperLimit'))
    p = parse_p(a.get('pValue'))
    if kind == 'p_large_ci_far' and family(a) in ('difference', 'log ratio') and lo > 0:
        # Read the same numbers as a plain ratio (no effect = 1). If that agrees with the posted p, the label is wrong.
        mid = math.log(est) if est and est > 0 else (math.log(lo) + math.log(hi)) / 2
        se = (math.log(hi) - math.log(lo)) / (2 * N01.inv_cdf(0.5 + imp['pct'] / 200))
        p_alt = two_sided_p(mid / se)
        if p_alt >= 0.05 or (p[1] > 0 and 0.1 <= p_alt / p[1] <= 10):
            return 'ratio posted under a ' + ('difference' if family(a) == 'difference' else 'log-ratio') + ' label'
    if re.search(r'wilcoxon|rank|mann|kruskal|hodges|van elteren|median test|sign test|friedman', text):
        return 'rank test beside an interval from another method'
    return 'unexplained'


CLUSTER = re.compile(r'cluster|\bclinics?\b|\bclinic[- ]level|\bpractices?\b|site[- ]level|per[- ]site|\bschools?\b|\bvillages?\b|'
                     r'\bcommunit(y|ies)\b(?![- ]acquired)|\bhouseholds?\b|\bwards?\b|hospital[- ]level|\bfacilit(y|ies)\b|classroom|'
                     r'per[- ]clinician|\bproviders?\b|group[- ]randomi[sz]|stepped[- ]wedge', re.I)


def maybe_cluster(a, study):
    """Cluster-randomised trials widen intervals for a legitimate reason, so they are set aside, not tested."""
    return bool(CLUSTER.search(' '.join((study.get('title') or '', a.get('otitle') or '', text_of(a)))))


def arm_size_test(a):
    """A second, independent sign. Standard errors shrink with group size; standard deviations do not.

    For arms of clearly unequal size, returns 'se' if the two spreads differ the way standard errors
    would (ratio near sqrt(n2/n1)), 'sd' if they are closer to equal, None if the arms are too similar in size.
    """
    vals = [(num(m.get('sd')), num(m.get('n'))) for m in a.get('meas') or []]
    if len(vals) != 2 or any(sd is None or n is None or sd <= 0 or n <= 0 for sd, n in vals):
        return None
    (s1, n1), (s2, n2) = vals
    if max(n1, n2) / min(n1, n2) < 1.5:
        return None
    observed, if_se = math.log(s1 / s2), 0.5 * math.log(n2 / n1)
    return 'se' if abs(observed - if_se) < abs(observed) else 'sd'


def other_scale(a):
    """Is the posted difference on another scale than the arm averages (for example other units)?

    A difference of means should be close to the difference of the two posted averages, in either
    order. If it is more than three times as large and further away than 1.5 of the interval's own
    standard errors, the spread test would compare unlike things, so the record is set aside.
    """
    ms = a.get('meas') or []
    est, lo, hi, pct = (num(a.get(k)) for k in ('paramValue', 'ciLowerLimit', 'ciUpperLimit', 'ciPctValue'))
    vals = [num(m.get('v')) for m in ms]
    if len(vals) != 2 or None in vals or None in (est, lo, hi, pct) or not 50 <= pct < 100 or not lo < hi:
        return False
    d = abs(vals[0] - vals[1])
    se_ci = (hi - lo) / (2 * N01.inv_cdf(0.5 + pct / 200))
    return abs(est) > 3 * d and abs(abs(est) - d) > 1.5 * se_ci


def power_of_ten_units(a):
    """Does one factor of 10, 100 or 1,000 explain both the posted difference and the interval width?

    A small difference can escape other_scale() because its interval is wide. If the posted difference is
    the difference of the averages times such a factor, within rounding, and the interval divided by the
    same factor fits standard deviations as labelled, the record mixes units and its label is not in doubt.
    """
    ms = a.get('meas') or []
    vals = [(num(m.get('v')), num(m.get('sd')), num(m.get('n'))) for m in ms]
    est, lo, hi, pct = (num(a.get(k)) for k in ('paramValue', 'ciLowerLimit', 'ciUpperLimit', 'ciPctValue'))
    if len(vals) != 2 or any(None in v or v[1] <= 0 or v[2] <= 0 for v in vals) or None in (est, lo, hi, pct):
        return False
    if not 50 <= pct < 100 or not lo < hi:
        return False
    d = abs(vals[0][0] - vals[1][0])
    step = sum(0.5 * 10 ** -decimals(m.get('v')) for m in ms)          # rounding of the two averages
    if d <= 2 * step:
        return False                                                  # too coarse to show a factor
    as_sd = math.sqrt(sum(sd * sd / n for _, sd, n in vals))
    r = (hi - lo) / (2 * N01.inv_cdf(0.5 + pct / 200)) / as_sd
    return any(abs(abs(est) - k * d) <= k * step + 0.5 * 10 ** -decimals(a.get('paramValue')) and 0.4 <= r / k <= 1.6
               for k in (10, 100, 1000))


UNADJUSTED = re.compile(r't[- ]?test|\banova\b|wilcoxon|mann|kruskal', re.I)
ADJUSTED = re.compile(r'ancova|covaria|mixed|mmrm|repeated|regress|least[- ]squares?|\bls ?m|\bls\b|adjust|model|estimating|\bgee\b|stratif|baseline as', re.I)
# "Unadjusted" and "no adjustment" say that nothing was adjusted. "No further adjustment" does not.
NOT_ADJUSTED = re.compile(r'\bun-?adjusted\b|\bnon-?adjusted\b|\b(?:no|not|without)\s+(?:any\s+)?'
                          r'(?:(?:covariates?|baseline|statistical|multiplicity)\s+)?adjust\w*', re.I)


def independent_means(a):
    """Does the record show that the two group averages are plain, separately estimated averages?

    Averages estimated from one shared statistical model can be strongly correlated even when the groups
    hold different people. Then the difference is known better than SE1^2 + SE2^2 suggests, and a narrow
    interval beside correct standard errors proves nothing. The registry does not post the covariance, so
    the record must say the averages are plain means and name a test that adjusts for nothing.
    """
    return (str(a.get('oparam')).upper() == 'MEAN' and bool(UNADJUSTED.search(str(a.get('statisticalMethod') or '')))
            and not ADJUSTED.search(NOT_ADJUSTED.sub(' ', text_of(a))))


def spread_check(a, model):
    """Is the posted arm spread a standard deviation or a standard error? The interval decides.

    For a parallel-group mean difference, the interval's standard error should be close to
    sqrt(sd1^2/n1 + sd2^2/n2) if the arms carry standard deviations, or sqrt(se1^2 + se2^2) if
    they carry standard errors. Both sums assume uncorrelated averages. Correlation can make an interval
    much narrower but at most sqrt(2) times wider, so it cannot turn a standard deviation into the
    "standard error" verdict (ratio of 3 or more). It can imitate the reverse verdict, so main() tests
    outcomes labelled standard error only where independent_means() holds.
    Returns (label, verdict, ratio) or None.
    """
    ms = a.get('meas') or []
    disp = str(a.get('odisp')).lower()
    if len(ms) != 2 or model != 'PARALLEL' or family(a) != 'difference' or a.get('ciNumSides') != 'TWO_SIDED':
        return None
    label = str(a.get('paramType') or '').lower()
    if 'difference' not in label or re.search(r'slope|proportion|percent|%|rate|risk|median|ratio|odds|hazard', label):
        return None       # only a difference of means is on the same scale as the arms' spreads
    if str(a.get('oparam')).upper() not in ('MEAN', 'LEAST_SQUARES_MEAN') or disp not in ('standard deviation', 'standard error'):
        return None
    lo, hi, pct = num(a.get('ciLowerLimit')), num(a.get('ciUpperLimit')), num(a.get('ciPctValue'))
    vals = [(num(m.get('sd')), num(m.get('n'))) for m in ms]
    if lo is None or hi is None or pct is None or not 50 <= pct < 100 or not lo < hi:
        return None
    if any(sd is None or n is None or sd <= 0 or n < 30 for sd, n in vals):
        return None
    se_ci = (hi - lo) / (2 * N01.inv_cdf(0.5 + pct / 200))
    as_sd = math.sqrt(sum(sd * sd / n for sd, n in vals))
    as_se = math.sqrt(sum(sd * sd for sd, n in vals))
    r_sd, r_se = se_ci / as_sd, se_ci / as_se
    if disp == 'standard deviation':
        verdict = 'fits label' if 0.4 <= r_sd <= 1.6 else 'fits standard error instead' if r_sd >= 3 and 0.6 <= r_se <= 1.5 else 'fits neither'
        return 'standard deviation', verdict, r_sd
    verdict = 'fits label' if 0.5 <= r_se <= 1.6 else 'fits standard deviation instead' if r_se <= 0.25 and 0.6 <= r_sd <= 1.5 else 'fits neither'
    return 'standard error', verdict, r_se


def welch(a, model='PARALLEL'):
    """Recompute a two-sample t-test from posted arm means, SDs and counts. Returns p or None.

    Only parallel-group studies: in a crossover or other design the same people are in both arms, and a
    paired test on them can be valid where the independent-samples test disagrees.
    """
    ms = a.get('meas') or []
    if model != 'PARALLEL':
        return None
    if len(ms) != 2 or str(a.get('oparam')).upper() != 'MEAN' or str(a.get('odisp')).upper().replace(' ', '_') != 'STANDARD_DEVIATION':
        return None
    method = str(a.get('statisticalMethod', '')).lower()
    # Paired, one-sample and within-group tests are not a comparison of the two arms.
    if 't-test' not in method or re.search(r'(?<!un)paired|(one|single|1)[- ]sample|within[- ](group|subject|arm)', method):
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
    t_se = (m1 - m2) / math.sqrt(s1 * s1 + s2 * s2)
    return {'welch': t_two_sided_p(t, df_w), 'pooled': t_two_sided_p(t_pooled, n1 + n2 - 2), 'n': n1 + n2,
            'as_se': t_two_sided_p(t_se, n1 + n2 - 2)}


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


def z_of(p):
    return N01.inv_cdf(1 - min(max(p, 1e-15), 1) / 2)


def brief(kind, a, imp, note):
    arms = '; '.join(f"{m.get('v')}±{m.get('sd')} n={m.get('n')}" for m in a.get('meas') or [])
    ip = f"{imp['p_lo']:.2g}..{imp['p_hi']:.2g}" if imp and 'p_lo' in imp else ''
    return ' | '.join(str(x) for x in (
        kind, note or '', a['nct'], f"o{a['oi']}a{a['ai']}", (a.get('statisticalMethod') or '')[:28], (a.get('paramType') or '')[:28],
        f"est {a.get('paramValue')} [{a.get('ciLowerLimit')}, {a.get('ciUpperLimit')}] {a.get('ciPctValue')}%", f"p {a.get('pValue')}",
        f"implied {ip}", f"{a.get('oparam')}/{a.get('odisp')}", arms, (a.get('otitle') or '')[:60]))


def main():
    studies = {s['nct']: s for s in load('studies')}
    manifest = json.loads((RAW / 'manifest.json').read_text())
    if '--vocab' in sys.argv:
        for key in ('paramType', 'nonInferiorityType', 'ciNumSides', 'statisticalMethod', 'oparam', 'odisp', 'ciPctValue'):
            c = Counter(str(a.get(key)) for a in load('analyses'))
            print(key, len(c), c.most_common(45))
        return
    counts = Counter()
    flags = []                                   # (kind, analysis, implied, note)
    trials = defaultdict(set)
    by = defaultdict(lambda: defaultdict(Counter))
    spread = defaultdict(Counter)
    spread_seen = set()
    hist = defaultdict(Counter)                  # label -> tenth-of-a-decade bin of interval SE / SE expected from the label
    t_counts = Counter()
    arm_test = defaultdict(lambda: defaultdict(Counter))   # label -> verdict -> what unequal arm sizes say

    def flag(kind, a, imp=None, note=None):
        counts[kind] += 1
        trials[kind].add(a['nct'])
        if note:
            counts[f'{kind}: {note}'] += 1
            trials[f'{kind}: {note}'].add(a['nct'])
        flags.append((kind, a, imp, note))

    for a in load('analyses'):
        counts['analyses_with_p_or_interval'] += 1
        st = studies.get(a['nct'], {})
        imps = impossible(a)
        if num(a.get('ciLowerLimit')) is not None and num(a.get('ciUpperLimit')) is not None:
            counts['with_both_limits'] += 1
            if family(a) == 'ratio':
                counts['ratio_with_limits_' + ('registry_label' if standard(a) else 'typed_label')] += 1
        if parse_p(a.get('pValue')):
            counts['with_readable_p'] += 1
        for kind in imps:
            flag(kind, a)

        sp = spread_check(a, st.get('model'))
        key = (a['nct'], a['oi'], tuple(sorted(a.get('groupIds') or [])))
        if sp and key not in spread_seen and maybe_cluster(a, st):
            spread_seen.add(key)
            spread[sp[0]]['set aside: possible cluster design'] += 1
            if sp[1].startswith('fits standard'):
                spread[sp[0]]['set aside with a mismatch'] += 1
        elif sp and key not in spread_seen and sp[0] == 'standard error' and not independent_means(a):
            spread_seen.add(key)
            spread[sp[0]]['set aside: averages may be correlated'] += 1
            if sp[1].startswith('fits standard'):
                spread[sp[0]]['set aside as possibly correlated with a mismatch'] += 1
        elif sp and key not in spread_seen and (other_scale(a) or (sp[1].startswith('fits standard error') and power_of_ten_units(a))):
            spread_seen.add(key)
            spread[sp[0]]['set aside: difference on another scale'] += 1
            if sp[1].startswith('fits standard'):
                spread[sp[0]]['set aside on another scale with a mismatch'] += 1
        elif sp and key not in spread_seen:
            spread_seen.add(key)
            label, verdict, r = sp
            size = arm_size_test(a)
            if size:
                arm_test[label][verdict][size] += 1
            spread[label][verdict] += 1
            hist[label][max(-20, min(24, math.floor(10 * math.log10(r))))] += 1
            trials[f'spread {label}'].add(a['nct'])
            if verdict.startswith('fits standard'):
                flag('spread_' + ('se_posted_as_sd' if label == 'standard deviation' else 'sd_posted_as_se'), a, None, f'ratio {r:.2f}')

        w = welch(a, st.get('model'))
        pp = parse_p(a.get('pValue'))
        if w and pp and 0 <= pp[1] <= 1 and clean_scope(a) and '1 sided' not in str(a.get('statisticalMethod')) and maybe_cluster(a, st):
            # A cluster or site-level analysis has fewer independent units than participants, so a posted
            # p-value far from the participant-level one is expected. Counted, not tested.
            t_counts['set aside: possible cluster design'] += 1
        elif w and pp and 0 <= pp[1] <= 1 and clean_scope(a) and '1 sided' not in str(a.get('statisticalMethod')):
            comp, pv = pp
            t_counts['recomputed'] += 1
            lo, hi = min(w['welch'], w['pooled']), max(w['welch'], w['pooled'])
            zp = z_of(max(pv, 1e-15))
            near = min(abs(z_of(w['welch']) - zp), abs(z_of(w['pooled']) - zp))   # either version may be the one posted
            if (comp == '<' and lo < pv) or (comp == '>' and hi > pv) or (comp == '=' and near < 0.5):
                t_counts['matches posted p'] += 1
            elif comp == '=' and abs(z_of(w['as_se']) - zp) < 0.25 and near > 2:
                t_counts['matches only if the spread is a standard error'] += 1
                flag('t_test_fits_standard_error', a, {'p_lo': lo, 'p_hi': hi})
            else:
                t_counts['matches neither'] += 1
            if comp != '<' and pv >= LARGE_P and hi < FAR_P:
                flag('t_test_p_large_arms_far', a, {'p_lo': lo, 'p_hi': hi})
            elif comp != '>' and pv <= SMALL_P and lo > NEAR_P:
                flag('t_test_p_small_arms_near', a, {'p_lo': lo, 'p_hi': hi})

        if imps or not clean_scope(a):
            continue
        kind, imp = classify(a)
        if kind is None:
            continue
        dims = {'sponsor': st.get('sponsor_class') or 'UNKNOWN', 'outcome': a.get('otype') or 'UNKNOWN',
                'posted': (st.get('results_first_posted') or '????')[:4], 'family': family(a),
                'label': 'registry standard type' if standard(a) else 'sponsor-typed label'}
        counts['comparable'] += 1
        trials['comparable'].add(a['nct'])
        note = explain(kind, a, imp) if kind in ('p_large_ci_far', 'p_small_ci_near') else None
        for d, v in dims.items():
            by[d][v]['comparable'] += 1
            if kind != 'agree':
                by[d][v]['unexplained' if note == 'unexplained' else 'explained' if note else 'side_mismatch'] += 1
        if kind == 'side_mismatch':
            counts[kind] += 1
        elif kind != 'agree':
            flag(kind, a, imp, note)

    if '--sample' in sys.argv:
        k = int(sys.argv[sys.argv.index('--sample') + 1])
        want = sys.argv[sys.argv.index('--kind') + 1] if '--kind' in sys.argv else None
        note_has = sys.argv[sys.argv.index('--note') + 1] if '--note' in sys.argv else None
        pool = [f for f in flags if (want is None or f[0] == want) and (note_has is None or note_has in (f[3] or ''))]
        random.seed(20261222)
        print(f'# {len(pool)} records match; showing {min(k, len(pool))}')
        for f in random.sample(pool, min(k, len(pool))):
            print(brief(*f))
        return

    gross = ('p_large_ci_far', 'p_small_ci_near')
    n_cmp = counts['comparable']
    reasons = Counter()
    reason_trials = defaultdict(set)
    for kind, a, imp, note in flags:
        if kind in gross:
            reasons[note] += 1
            reason_trials[note].add(a['nct'])
    n_gross = sum(counts[g] for g in gross)
    summary = {
        'source': manifest,
        'thresholds': {'interval_far_p_below': FAR_P, 'posted_p_at_least': LARGE_P,
                       'interval_near_p_above': NEAR_P, 'posted_p_at_most': SMALL_P},
        'studies_with_results': len(studies),
        'counts': {k: v for k, v in sorted(counts.items()) if ': ' not in k},
        'p_versus_interval': {
            'comparable_analyses': n_cmp, 'comparable_trials': len(trials['comparable']),
            'agree_percent': round(100 * (1 - (counts['side_mismatch'] + n_gross) / n_cmp), 2) if n_cmp else None,
            'mild_disagreement': rate(counts['side_mismatch'], n_cmp),
            'gross_disagreement': {**rate(n_gross, n_cmp), 'trials': len(trials['p_large_ci_far'] | trials['p_small_ci_near'])},
            'gross_by_reason': {r: {'analyses': c, 'trials': len(reason_trials[r])} for r, c in reasons.most_common()},
        },
        'impossible_values': {k: {'analyses': counts[k], 'trials': len(trials[k])}
                              for k in ('estimate_outside_interval', 'limits_reversed', 'p_above_one', 'p_below_zero',
                                        'negative_ratio_registry_label', 'negative_ratio_typed_label',
                                        'negative_limit_registry_label', 'negative_limit_typed_label')},
        'spread_label_check': {label: {'outcomes_checked': sum(v for k, v in c.items() if not k.startswith('set aside')),
                                       'trials': len(trials[f'spread {label}']), **dict(c)} for label, c in spread.items()},
        'spread_unequal_arm_test': {label: {verdict: dict(c) for verdict, c in v.items()} for label, v in arm_test.items()},
        'spread_ratio_histogram': {label: {f'{b / 10:.1f}': c[b] for b in range(-20, 25)} for label, c in hist.items()},
        'spread_flag_trials': {k: len(trials[k]) for k in ('spread_se_posted_as_sd', 'spread_sd_posted_as_se')},
        't_test_recomputed': {**dict(t_counts), 'trials_fitting_standard_error': len(trials['t_test_fits_standard_error']),
                              'arms_far_apart_but_p_large': {'analyses': counts['t_test_p_large_arms_far'], 'trials': len(trials['t_test_p_large_arms_far'])},
                              'arms_close_but_p_small': {'analyses': counts['t_test_p_small_arms_near'], 'trials': len(trials['t_test_p_small_arms_near'])}},
        'breakdown': {d: {v: dict(c) for v, c in sorted(vals.items())} for d, vals in by.items()},
    }
    def pick(kind, k):
        """One record per trial, largest trials first, so the examples on the page are not hand-picked."""
        def size(a):
            return sum(num(m.get('n')) or 0 for m in a.get('meas') or [])
        seen, out = set(), []
        for _, a, _, note in sorted((f for f in flags if f[0] == kind), key=lambda f: (-size(f[1]), f[1]['nct'], f[1]['oi'], f[1]['ai'])):
            if a['nct'] in seen:
                continue
            seen.add(a['nct'])
            out.append({'nct': a['nct'], 'outcome': a.get('otitle'), 'estimate_type': a.get('paramType'),
                        'estimate': a.get('paramValue'), 'ci_lower': a.get('ciLowerLimit'), 'ci_upper': a.get('ciUpperLimit'),
                        'arms': [{'value': m.get('v'), 'spread': m.get('sd'), 'n': m.get('n')} for m in a.get('meas') or []],
                        'note': note})
            if len(out) == k:
                break
        return out

    summary['examples'] = {'spread_se_posted_as_sd': pick('spread_se_posted_as_sd', 8),
                           'negative_ratio_registry_label': pick('negative_ratio_registry_label', 5)}
    summary['flagged_records'] = len(flags)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / 'trial-stats.json').write_text(json.dumps(summary, indent=1) + '\n')
    cols = ['flag', 'likely_reason', 'nct', 'url', 'outcome_type', 'outcome_title', 'method', 'estimate_type', 'estimate', 'ci_percent',
            'ci_lower', 'ci_upper', 'posted_p', 'implied_p_low', 'implied_p_high', 'arm_values', 'spread_label',
            'sponsor_class', 'results_first_posted']
    flags.sort(key=lambda f: (f[0], f[3] or '', f[1]['nct'], f[1]['oi'], f[1]['ai']))
    with open(OUT / 'trial-stats-flagged.csv', 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f)
        w.writerow(cols)
        for kind, a, imp, note in flags:
            st = studies.get(a['nct'], {})
            arms = '; '.join(f"{m.get('v')} ({m.get('sd')}) n={m.get('n')}" for m in a.get('meas') or [])
            w.writerow([kind, note or '', a['nct'], f"https://clinicaltrials.gov/study/{a['nct']}?tab=results", a.get('otype'), a.get('otitle'),
                        a.get('statisticalMethod'), a.get('paramType'), a.get('paramValue'), a.get('ciPctValue'),
                        a.get('ciLowerLimit'), a.get('ciUpperLimit'), a.get('pValue'),
                        f"{imp['p_lo']:.3g}" if imp else '', f"{imp['p_hi']:.3g}" if imp else '', arms, a.get('odisp') or '',
                        st.get('sponsor_class'), st.get('results_first_posted')])
    print(json.dumps({k: v for k, v in summary.items() if k not in ('breakdown', 'source', 'spread_ratio_histogram', 'examples')}, indent=1))


if __name__ == '__main__':
    main()
