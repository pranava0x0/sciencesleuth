"""Contract amounts just under the $1 million Council-approval line. The public-finance test for a
threshold is a bunching estimate: fit a smooth curve to the counts away from the line and compare it
with the counts just below (Kleven, Annual Review of Economics 2016). Here most of the excess sits at
a few round ceilings, so the round amounts are reported one by one."""
import math
import random
from collections import Counter
from .rules import band_under
from .contracts import LINE, LIST, RULE, SOURCES, is_schedule, rows

NAME = 'contract_ceilings'
CATEGORY = 'Contract amounts just under the $1 million Council line'
QUESTION = 'How many contracts in the city’s list are set just under $1 million, and which amounts repeat?'
PARAMS = {
    'bin': 50_000, 'fit_range': [300_000, 2_000_000], 'window': band_under(LINE), 'degree': 3,
    'placebo_windows': [[600_000, 700_000], [1_200_000, 1_300_000], [1_500_000, 1_600_000]],
    'repeat_min': 10,   # an exact amount is listed when at least this many records carry it
    'exclude_fit': [[900_000, 1_050_000]],
    'round_placebos': [[450_000, 500_000], [700_000, 750_000], [1_450_000, 1_500_000]],   # just under round amounts with no rule attached
    'degrees': [2, 3, 4], 'bootstrap': 1000, 'seed': 20261220,
    'agency_band': [500_000, 2_000_000], 'agency_min': 20, 'fdr': 0.05,
}
STATIC = {'contracts': LIST}


def queries(p):
    return {}


def polyfit(xs, ys, deg):
    """Least-squares polynomial by normal equations (standard library only)."""
    n = deg + 1
    a = [[sum(x ** (i + j) for x in xs) for j in range(n)] for i in range(n)]
    b = [sum(y * x ** i for x, y in zip(xs, ys)) for i in range(n)]
    for i in range(n):
        piv = max(range(i, n), key=lambda r: abs(a[r][i]))
        a[i], a[piv], b[i], b[piv] = a[piv], a[i], b[piv], b[i]
        for r in range(i + 1, n):
            f = a[r][i] / a[i][i]
            a[r] = [x - f * y for x, y in zip(a[r], a[i])]
            b[r] -= f * b[i]
    c = [0.0] * n
    for i in reversed(range(n)):
        c[i] = (b[i] - sum(a[i][j] * c[j] for j in range(i + 1, n))) / a[i][i]
    return lambda x: sum(ci * x ** i for i, ci in enumerate(c))


def binned(amounts, p):
    lo, hi = p['fit_range']
    bins = Counter(int((a - lo) // p['bin']) for a in amounts if lo <= a < hi)
    centers = [lo + (i + 0.5) * p['bin'] for i in range(int((hi - lo) // p['bin']))]
    return centers, [bins.get(i, 0) for i in range(len(centers))]


def excess_binned(centers, counts, degree, window, exclude):
    inside = lambda c: any(e0 <= c < e1 for e0, e1 in exclude)
    keep = [i for i, c in enumerate(centers) if not inside(c)]
    f = polyfit([(centers[i] - LINE) / 1e6 for i in keep], [counts[i] for i in keep], degree)
    win = [i for i, c in enumerate(centers) if window[0] <= c < window[1]]
    fitted = [f((c - LINE) / 1e6) for c in centers]
    return sum(counts[i] for i in win), max(sum(fitted[i] for i in win), 0.5), fitted, keep


def excess(amounts, p, window, exclude, degree=None):
    centers, counts = binned(amounts, p)
    seen, expected, _, _ = excess_binned(centers, counts, degree or p['degree'], window, exclude)
    return {'window': window, 'seen': seen, 'expected': round(expected, 1), 'ratio': round(seen / expected, 1)}


def bootstrap_interval(amounts, p):
    """Kleven (2016): resample the residuals of the fitted curve, refit, and re-estimate the excess."""
    centers, counts = binned(amounts, p)
    seen, expected, fitted, keep = excess_binned(centers, counts, p['degree'], p['window'], p['exclude_fit'])
    resid = [counts[i] - fitted[i] for i in keep]
    rng, ratios = random.Random(p['seed']), []
    for _ in range(p['bootstrap']):
        fake = list(counts)
        for i in keep:
            fake[i] = max(fitted[i] + rng.choice(resid), 0)
        _, e, _, _ = excess_binned(centers, fake, p['degree'], p['window'], p['exclude_fit'])
        ratios.append(seen / e)
    ratios.sort()
    return [round(ratios[int(0.025 * len(ratios))], 1), round(ratios[int(0.975 * len(ratios)) - 1], 1)]


def binom_upper(k, n, q):
    """P(X >= k) for X ~ Binomial(n, q)."""
    if k <= 0:
        return 1.0
    logp = lambda i: math.lgamma(n + 1) - math.lgamma(i + 1) - math.lgamma(n - i + 1) + i * math.log(q) + (n - i) * math.log(1 - q)
    return min(1.0, sum(math.exp(logp(i)) for i in range(k, n + 1)))


def benjamini_hochberg(pvalues, q):
    """Indexes kept at false discovery rate q (Benjamini and Hochberg 1995)."""
    order = sorted(range(len(pvalues)), key=lambda i: pvalues[i])
    last = -1
    for rank, i in enumerate(order, 1):
        if pvalues[i] <= rank / len(pvalues) * q:
            last = rank
    return set(order[:max(last, 0)])


def agency_scores(rs, p):
    """Each agency's share of its own contracts in the band that sit just under the line, against every other agency's."""
    best = {}
    for r in rs:
        if not is_schedule(r['title']) and (r['contract'] not in best or r['amount'] > best[r['contract']]['amount']):
            best[r['contract']] = r
    band = [r for r in best.values() if p['agency_band'][0] <= r['amount'] < p['agency_band'][1]]
    near = lambda r: p['window'][0] <= r['amount'] < LINE
    out = []
    for a in sorted({r['agency'] for r in band if r['agency']}):
        mine = [r for r in band if r['agency'] == a]
        rest = [r for r in band if r['agency'] != a]
        if len(mine) < p['agency_min'] or not rest:
            continue
        k, q = sum(map(near, mine)), min(max(sum(map(near, rest)) / len(rest), 1e-9), 1 - 1e-9)
        out.append({'agency': a, 'contracts_in_band': len(mine), 'just_under': k, 'share': round(k / len(mine), 3), 'other_agencies_share': round(q, 3),
                    'p': binom_upper(k, len(mine), q)})
    keep = benjamini_hochberg([o['p'] for o in out], p['fdr'])
    for i, o in enumerate(out):
        o['passes_fdr'] = i in keep
        o['p'] = float(f"{o['p']:.2g}")
    return sorted(out, key=lambda o: o['p'])


def analyze(data, p):
    rs = [r for r in rows(data['contracts']) if r['amount'] > 0]
    amounts = [r['amount'] for r in rs]
    main = excess(amounts, p, p['window'], p['exclude_fit'])
    main['interval_95'] = bootstrap_interval(amounts, p)
    main['by_degree'] = {str(dg): excess(amounts, p, p['window'], p['exclude_fit'], dg)['ratio'] for dg in p['degrees']}
    placebos = [excess(amounts, p, w, p['exclude_fit'] + [w]) for w in p['placebo_windows']]
    round_placebos = [excess(amounts, p, w, p['exclude_fit'] + [w]) for w in p['round_placebos']]
    agencies = agency_scores(rs, p)
    near = [r for r in rs if p['window'][0] <= r['amount'] < LINE]
    exact = Counter(r['amount'] for r in near)
    repeats = []
    for amt, n in exact.most_common():
        if n < p['repeat_min']:
            break
        grp = [r for r in near if r['amount'] == amt]
        repeats.append({'amount': amt, 'records': n, 'contracts': len({r['contract'] for r in grp}), 'vendors': len({r['vendor'] for r in grp}),
                        'standing_agreements': sum(is_schedule(r['title']) for r in grp),
                        'top_agencies': Counter(r['agency'] or 'Agency not given' for r in grp).most_common(3),
                        'example_titles': [t for t, _ in Counter(r['title'] for r in grp).most_common(3)]})
    not_standing = [r for r in near if not is_schedule(r['title'])]
    by_agency = Counter(r['agency'] or 'Agency not given' for r in not_standing)
    flags = [dict(o, records=by_agency.get(o['agency'], 0)) for o in agencies if o['passes_fdr']]
    return {
        'summary': f"{len(near):,} of {len(rs):,} contract records are from ${p['window'][0]:,} up to $1 million, {main['ratio']} times the {main['expected']:.0f} a smooth curve predicts "
                   f"(95% interval {main['interval_95'][0]} to {main['interval_95'][1]}; windows just under $500,000, $750,000 and $1.5 million give "
                   f"{', '.join(str(x['ratio']) for x in round_placebos)}); "
                   f"{sum(r['records'] for r in repeats):,} of them sit at {len(repeats)} repeated amounts, led by ${repeats[0]['amount']:,.0f} ({repeats[0]['records']}). "
                   f"{sum(is_schedule(r['title']) for r in near):,} are standing agreements that agencies order against. "
                   f"{len(flags)} of {len(agencies)} agencies put a larger share of their own contracts just under the line than the other agencies do, after false-discovery control.",
        'records': len(rs), 'near_line': len(near), 'bunching': main, 'placebos': placebos, 'round_placebos': round_placebos, 'agencies': agencies, 'repeated_amounts': repeats,
        'exactly_at_line': sum(1 for a in amounts if a == LINE), 'just_over': sum(1 for a in amounts if LINE < a <= LINE + 100_000),
        'not_standing_agreements': len(not_standing), 'flags': flags,
        'rule': RULE, 'sources': SOURCES + [
            {'label': 'Kleven, Bunching, Annual Review of Economics 2016', 'url': 'https://eml.berkeley.edu/~saez/course/kleven_annualreview.pdf'},
            {'label': 'Carril, Rules versus discretion in public procurement', 'url': 'https://rcarril.com/carrilJMP.pdf'}],
        'limits': ['A listed amount is a ceiling or award value, not money spent.',
                   'Each option year is its own record, so one contract can appear up to five times.',
                   'The curve is a cubic fitted to $50,000 bins from $300,000 to $2 million, leaving out $900,000 to $1.05 million. Other round amounts also attract contracts, which the placebo windows show.',
                   'The interval resamples the curve’s residuals 1,000 times. It measures uncertainty in the curve, not in why the amounts were chosen.',
                   'The agency comparison counts each contract once at its largest listed amount, leaves out standing agreements, and compares contracts from $500,000 to $2 million. '
                   'An agency that buys many services priced near the line will pass the test for that reason alone.',
                   'A study of the federal $100,000 to $150,000 threshold change found bunching that contract splitting did not explain (Carril). A pile-up shows buyers staying under a rule, not that work was divided.',
                   'The list is the procurement office’s; agencies that buy for themselves are mostly not in it.'],
    }
