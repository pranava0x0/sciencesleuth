"""Digit tests on purchase order totals (Nigrini, Forensic Analytics, 2011): first-two digits against
Benford's expected frequencies, and the share of totals ending in round hundreds. The tests show where
amounts are set by people or rules. They do not show that anything is wrong: capped, catalogue and recurring amounts
fail Benford with nothing wrong (Journal of Accountancy 2022; Cerqueti and Lupi 2021)."""
import math
from collections import Counter, defaultdict
from .contract_ceilings import benjamini_hochberg, binom_upper
from .contracts import AMOUNTS, ORDER_SOURCE, order_rows

NAME = 'order_digits'
CATEGORY = 'Leading digits of purchase order totals'
QUESTION = 'Which leading digits appear more often in order totals than Benford’s law predicts, and at which agencies?'
PARAMS = {'min_amount': 10, 'agency_min': 1000, 'list_pairs': 8, 'fdr': 0.05,
          'bands': {'close': 0.0012, 'acceptable': 0.0018, 'marginal': 0.0022}}   # Nigrini's first-two-digit bands
STATIC = {'orders': AMOUNTS}


def queries(p):
    return {}


def first_two(a):
    return int(f"{a:.2f}".replace('.', '').lstrip('0')[:2])


def expected(k):
    return math.log10(1 + 1 / k)


def mad(counts, n):
    return sum(abs(counts.get(k, 0) / n - expected(k)) for k in range(10, 100)) / 90


def band(m, bands):
    return next((name for name, top in bands.items() if m <= top), 'does not conform')


def magnitude(a):
    e = int(math.floor(math.log10(a)))
    lo = 10 ** e
    return f"${lo:,.0f} to under ${lo * 10:,.0f}"


def analyze(data, p):
    rs = [r for r in order_rows(data['orders']) if r['total'] >= p['min_amount']]
    n = len(rs)
    counts = Counter(first_two(r['total']) for r in rs)
    city = mad(counts, n)
    pairs = []
    for k in range(10, 100):
        e = expected(k)
        pairs.append({'digits': k, 'orders': counts[k], 'expected': round(n * e), 'z': round((counts[k] / n - e) / math.sqrt(e * (1 - e) / n), 1)})
    pairs.sort(key=lambda x: -x['z'])
    top = pairs[:p['list_pairs']]
    for x in top:
        mine = [r for r in rs if first_two(r['total']) == x['digits']]
        x['by_size'] = Counter(magnitude(r['total']) for r in mine).most_common(3)
        x['top_agencies'] = Counter(r['agency'] or 'not given' for r in mine).most_common(3)
    lead = top[0]['digits']
    by = defaultdict(list)
    for r in rs:
        by[r['agency'] or 'not given'].append(r)
    agencies = []
    for a, mine in by.items():
        if len(mine) < p['agency_min']:
            continue
        c = Counter(first_two(r['total']) for r in mine)
        rest_share = (counts[lead] - c[lead]) / (n - len(mine))
        m = mad(c, len(mine))
        agencies.append({'agency': a, 'orders': len(mine), 'mad': round(m, 4), 'band': band(m, p['bands']),
                         'lead_pair_orders': c[lead], 'lead_pair_share': round(c[lead] / len(mine), 4), 'other_agencies_share': round(rest_share, 4),
                         'p': binom_upper(c[lead], len(mine), rest_share), 'most_common': c.most_common(3)})
    keep = benjamini_hochberg([a['p'] for a in agencies], p['fdr'])
    for i, a in enumerate(agencies):
        a['passes_fdr'] = i in keep
        a['p'] = float(f"{a['p']:.2g}")
    agencies.sort(key=lambda a: a['p'])
    big = [r for r in rs if r['total'] >= 1000]
    return {
        'summary': f"Across {n:,} orders the first-two-digit mean absolute deviation is {city:.4f} ({band(city, p['bands'])} on Nigrini’s bands). "
                   f"Totals beginning {lead} appear {top[0]['orders']:,} times against {top[0]['expected']:,} expected; the next are "
                   f"{', '.join(str(x['digits']) for x in top[1:4])}. {sum(a['passes_fdr'] for a in agencies)} of {len(agencies)} agencies with 1,000 or more orders "
                   f"use totals beginning {lead} more than the other agencies do, after false-discovery control.",
        'orders': n, 'mad': round(city, 5), 'band': band(city, p['bands']), 'lead_pair': lead, 'pairs': top, 'agencies': agencies,
        'whole_dollar_share': round(sum(1 for r in rs if r['total'] == int(r['total'])) / n, 3),
        'ends_00_share_over_1000': round(sum(1 for r in big if int(r['total']) % 100 == 0) / len(big), 3),
        'flags': [a for a in agencies if a['passes_fdr']],
        'sources': [ORDER_SOURCE,
                    {'label': 'Nigrini’s tests, summarised from Forensic Analytics chapter 11', 'url': 'https://ideascripting.com/node/6'},
                    {'label': 'Cerqueti and Lupi on the conformity bands', 'url': 'https://ar5iv.labs.arxiv.org/html/2202.05237'},
                    {'label': 'Journal of Accountancy, Benford’s law and journal entries', 'url': 'https://www.journalofaccountancy.com/issues/2022/sep/using-benfords-law-reveal-journal-entry-irregularities/'}],
        'limits': ['Benford’s law fits amounts that arise from many multiplied quantities. Order totals include ceilings, grants of fixed size, rents and catalogue prices, which break it with nothing wrong.',
                   'The bands are rules of thumb. Cerqueti and Lupi show the statistic depends on sample size, so a band is not a test result.',
                   'Totals beginning 99 include $99,000 to $99,999 (under the $100,000 small purchase limit) and $990,000 to $999,999 (under the $1 million Council line). Those thresholds have their own checks.',
                   'A revised order shows only its latest total.'],
    }
