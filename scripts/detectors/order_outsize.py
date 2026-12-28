"""Relative size factor (Nigrini, Forensic Analytics, 2011): for each agency and supplier, the largest
order divided by the second largest. A high ratio marks one order out of line with the rest for
that supplier. Nigrini's use is finding keying errors and one inflated invoice."""
from collections import defaultdict
from .contracts import AMOUNTS, ORDER_SOURCE, order_rows, public_name

NAME = 'order_outsize'
CATEGORY = 'One order far larger than the rest for a supplier'
QUESTION = 'For which agency and supplier is the largest order at least ten times the second largest?'
PARAMS = {'min_orders': 5, 'min_ratio': 10, 'min_largest': 100_000, 'list_top': 40}
STATIC = {'orders': AMOUNTS}


def queries(p):
    return {}


def analyze(data, p):
    pairs = defaultdict(list)
    for r in order_rows(data['orders']):
        pairs[(r['agency'] or 'not given', r['supplier'])].append(r)
    tested, out = 0, []
    for (agency, supplier), g in pairs.items():
        if len(g) < p['min_orders']:
            continue
        tested += 1
        g.sort(key=lambda r: -r['total'])
        ratio = g[0]['total'] / g[1]['total']
        if ratio >= p['min_ratio'] and g[0]['total'] >= p['min_largest']:
            rest = sorted(r['total'] for r in g[1:])
            out.append({'agency': agency, 'supplier': public_name(supplier), 'orders': len(g), 'largest': g[0]['total'], 'largest_day': g[0]['day'],
                        'largest_cites_contract': bool(g[0]['cites_contract']), 'second': g[1]['total'], 'ratio': round(ratio, 1), 'median_of_rest': rest[len(rest) // 2]})
    out.sort(key=lambda x: -x['ratio'])
    no_contract = [x for x in out if not x['largest_cites_contract']]
    return {
        'summary': f"Of {tested:,} agency-and-supplier pairs with five or more orders, {len(out)} have a largest order of $100,000 or more that is at least ten times the second largest. "
                   f"In {len(no_contract)} of them the largest order cites no contract number.",
        'pairs_tested': tested, 'pairs_listed': len(out), 'rows': out[:p['list_top']], 'flags': no_contract[:p['list_top']], 'flag_count': len(no_contract),
        'sources': [ORDER_SOURCE, {'label': 'Nigrini’s tests, summarised from Forensic Analytics chapter 11', 'url': 'https://ideascripting.com/node/6'}],
        'limits': ['A supplier can hold one large contract and many small ones. A system purchase followed by small maintenance orders gives a high ratio.',
                   'The test finds entries to check against the contract, not overpayments.',
                   'A revised order shows only its latest total.',
                   'Supplier names with no company word may be people, such as grant recipients; those names are not printed.'],
    }
