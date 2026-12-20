"""Contract amounts just under the $1 million Council-approval line. The public-finance test for a
threshold is a bunching estimate: fit a smooth curve to the counts away from the line and compare it
with the counts just below (Kleven, Annual Review of Economics 2016). Here most of the excess sits at
a few round ceilings, so the round amounts are reported one by one."""
from collections import Counter
from .contracts import LINE, LIST, RULE, SOURCES, is_schedule, rows

NAME = 'contract_ceilings'
CATEGORY = 'Contract amounts just under the $1 million Council line'
QUESTION = 'How many contracts in the city’s list are set just under $1 million, and which amounts repeat?'
PARAMS = {
    'bin': 50_000, 'fit_range': [300_000, 2_000_000], 'window': [900_000, 1_000_000], 'degree': 3,
    'placebo_windows': [[600_000, 700_000], [1_200_000, 1_300_000], [1_500_000, 1_600_000]],
    'repeat_min': 10,   # an exact amount is listed when at least this many records carry it
    'exclude_fit': [[900_000, 1_050_000]],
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


def excess(amounts, p, window, exclude):
    lo, hi = p['fit_range']
    bins = Counter(int((a - lo) // p['bin']) for a in amounts if lo <= a < hi)
    centers = [lo + (i + 0.5) * p['bin'] for i in range(int((hi - lo) // p['bin']))]
    inside = lambda c: any(e0 <= c < e1 for e0, e1 in exclude)
    fit_x = [(c - LINE) / 1e6 for c in centers if not inside(c)]
    fit_y = [bins.get(i, 0) for i, c in enumerate(centers) if not inside(c)]
    f = polyfit(fit_x, fit_y, p['degree'])
    win = [(i, c) for i, c in enumerate(centers) if window[0] <= c < window[1]]
    seen = sum(bins.get(i, 0) for i, _ in win)
    expected = max(sum(f((c - LINE) / 1e6) for _, c in win), 0.5)
    return {'window': window, 'seen': seen, 'expected': round(expected, 1), 'ratio': round(seen / expected, 1)}


def analyze(data, p):
    rs = [r for r in rows(data['contracts']) if r['amount'] > 0]
    amounts = [r['amount'] for r in rs]
    main = excess(amounts, p, p['window'], p['exclude_fit'])
    placebos = [excess(amounts, p, w, p['exclude_fit'] + [w]) for w in p['placebo_windows']]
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
    flags = [{'agency': a, 'records': n} for a, n in by_agency.most_common(10)]
    return {
        'summary': f"{len(near):,} of {len(rs):,} contract records are from ${p['window'][0]:,} up to $1 million, {main['ratio']} times the {main['expected']:.0f} a smooth curve predicts; "
                   f"{sum(r['records'] for r in repeats):,} of them sit at {len(repeats)} repeated amounts, led by ${repeats[0]['amount']:,.0f} ({repeats[0]['records']}). "
                   f"{sum(is_schedule(r['title']) for r in near):,} are standing agreements that agencies order against.",
        'records': len(rs), 'near_line': len(near), 'bunching': main, 'placebos': placebos, 'repeated_amounts': repeats,
        'exactly_at_line': sum(1 for a in amounts if a == LINE), 'just_over': sum(1 for a in amounts if LINE < a <= LINE + 100_000),
        'not_standing_agreements': len(not_standing), 'flags': flags,
        'rule': RULE, 'sources': SOURCES,
        'limits': ['A listed amount is a ceiling or award value, not money spent.',
                   'Each option year is its own record, so one contract can appear up to five times.',
                   'The curve is a cubic fitted to $50,000 bins from $300,000 to $2 million, leaving out $900,000 to $1.05 million. Other round amounts also attract contracts, which the placebo windows show.',
                   'The list is the procurement office’s; agencies that buy for themselves are mostly not in it.'],
    }
