"""Purchase orders that repeat: the same agency, supplier, day and total under different order numbers.
The Institute of Internal Auditors lists duplicate dates and amounts among its standard data tests
(GTAG 13). The UK National Fraud Initiative, which runs the same match on payments, says no
assumption can be made about whether a match is fraud, error or neither."""
from collections import defaultdict
from .rules import band_under
from .contracts import LINE, SMALL, AMOUNTS, ORDER_SOURCE, order_rows, public_name

NAME = 'order_duplicates'
CATEGORY = 'Orders repeated on the same day for the same amount'
QUESTION = 'Which agencies issued two or more orders to one supplier on one day for exactly the same total?'
PARAMS = {'min_amount': 5000, 'list_top': 40, 'near_line': band_under(LINE), 'near_small': band_under(SMALL)}   # from data/rules/thresholds.json
STATIC = {'orders': AMOUNTS}


def queries(p):
    return {}


def analyze(data, p):
    groups = defaultdict(list)
    for r in order_rows(data['orders']):
        if r['total'] >= p['min_amount'] and r['day']:
            groups[(r['agency'] or 'not given', r['supplier'], r['day'], r['total'])].append(r)
    out = []
    for (agency, supplier, day, total), g in groups.items():
        if len(g) < 2:
            continue
        out.append({'agency': agency, 'supplier': public_name(supplier), 'day': day, 'total': total, 'orders': len(g), 'combined': round(total * len(g), 2),
                    'cite_contract': sum(r['cites_contract'] for r in g),
                    'each_under_council_line': p['near_line'][0] <= total < p['near_line'][1] and total * len(g) > p['near_line'][1],
                    'each_under_small_purchase_limit': p['near_small'][0] <= total < p['near_small'][1]})
    out.sort(key=lambda x: -x['combined'])
    under = [x for x in out if x['each_under_council_line'] or x['each_under_small_purchase_limit']]
    by_agency = defaultdict(lambda: [0, 0.0])
    for x in out:
        by_agency[x['agency']][0] += 1
        by_agency[x['agency']][1] += x['combined']
    return {
        'summary': f"{len(out):,} sets of two or more orders share an agency, supplier, day and total of $5,000 or more ({sum(x['orders'] for x in out):,} orders, "
                   f"${sum(x['combined'] for x in out) / 1e6:.0f} million). In {len(under)} sets each order is just under $100,000 or $1 million.",
        'sets': len(out), 'orders': sum(x['orders'] for x in out), 'combined': round(sum(x['combined'] for x in out), 2),
        'by_agency': sorted(([a, n, round(t, 2)] for a, (n, t) in by_agency.items()), key=lambda x: -x[2])[:12],
        'rows': out[:p['list_top']], 'flags': under[:p['list_top']], 'flag_count': len(under),
        'sources': [ORDER_SOURCE,
                    {'label': 'IIA GTAG 13, Fraud prevention and detection in an automated world', 'url': 'https://www.theiia.org/en/content/guidance/recommended/supplemental/gtags/gtag-fraud-prevention-and-detection-in-an-automated-world/'},
                    {'label': 'UK National Fraud Initiative report 2022-24', 'url': 'https://gov.uk/government/publications/national-fraud-initiative-reports/national-fraud-initiative-report-2022-2024-html'}],
        'limits': ['These are orders, not payments. Two identical orders can fund two buildings, two schools, two grant periods or two budget lines.',
                   'The data has no invoice number, so a true duplicate-payment test is not possible here.',
                   'In one National Fraud Initiative pilot a council cleared 428 of 456 matches. Most matches of this kind have an ordinary explanation.',
                   'A revised order shows only its latest total.',
                   'The two thresholds are the District’s. Another government’s orders need that government’s limits.',
                   'Supplier names with no company word may be people, such as grant recipients; those names are not printed.'],
    }
