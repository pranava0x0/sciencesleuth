"""Orders in one fiscal year that total more than $1 million against a contract whose every listed
amount is under $1 million. Comparing spending with the authorised ceiling is a standard contract
audit test; the DC Inspector General applied it to the Council line in report 23-E-09."""
from collections import defaultdict
from .contracts import COUNCIL, COUNCIL_LIMIT, COUNCIL_SOURCE, council_filings, council_state, LINE, LIST, ORDERS, RULE, SOURCES, contract_key, is_schedule, rows

NAME = 'contract_spend'
CATEGORY = 'Orders past $1 million on contracts listed under $1 million'
QUESTION = 'Which contracts listed under $1 million have orders totalling more than $1 million in one fiscal year?'
PARAMS = {'line': LINE, 'list_top': 60}
STATIC = {'contracts': LIST, 'orders': ORDERS, 'council': COUNCIL}


def queries(p):
    return {}


def analyze(data, p):
    listed = defaultdict(list)
    for r in rows(data['contracts']):
        listed[r['contract']].append(r)
    under = {c: rs for c, rs in listed.items() if max(r['amount'] for r in rs) < p['line'] and max(r['amount'] for r in rs) > 0}
    spend = defaultdict(lambda: {'orders': 0, 'total': 0.0, 'suppliers': defaultdict(float), 'agencies': defaultdict(float)})
    for o in rows(data['orders']):
        k = contract_key(o['contract'])
        if k in under:
            s = spend[(k, o['fiscal_year'])]
            s['orders'] += o['orders']; s['total'] += o['total']
            s['suppliers'][o['supplier']] += o['total']; s['agencies'][o['agency'] or 'not given'] += o['total']
    out = []
    for (c, fy), s in spend.items():
        if s['total'] <= p['line']:
            continue
        rs = under[c]
        top_supplier, top_amt = max(s['suppliers'].items(), key=lambda kv: kv[1])
        out.append({'contract': c, 'fiscal_year': fy, 'orders': s['orders'], 'orders_total': round(s['total'], 2),
                    'largest_listed_amount': max(r['amount'] for r in rs), 'listed_vendor': rs[0]['vendor'], 'title': rs[0]['title'],
                    'standing_agreement': is_schedule(rs[0]['title']), 'order_suppliers': len(s['suppliers']),
                    'top_order_supplier': top_supplier, 'top_supplier_share': round(top_amt / s['total'], 2),
                    'agencies_ordering': len(s['agencies']), 'council_filings': council_filings(data.get('council'), c), 'ratio_to_listed': round(s['total'] / max(r['amount'] for r in rs), 1)})
    out.sort(key=lambda r: -r['orders_total'])
    one_vendor = [r for r in out if r['order_suppliers'] == 1]
    flags = [r for r in one_vendor if not r['standing_agreement']]
    for r in out:
        r['council'] = council_state(r['council_filings'])
    count = lambda state: sum(1 for r in flags if r['council'] == state)
    order = ['none found', 'names the vendor only', 'not searched', 'names the contract']
    flags.sort(key=lambda r: (order.index(r['council']), -r['orders_total']))
    return {
        'summary': f"{len({r['contract'] for r in out}):,} contracts whose listed amounts are all under $1 million have orders totalling more than $1 million in a fiscal year "
                   f"({len(out):,} contract-years). In {len(one_vendor):,} contract-years every order went to one supplier; {len(flags):,} of those are not standing agreements. "
                   f"Among those {len(flags):,}, a Council filing names the contract number in {count('names the contract'):,}, "
                   f"names only the vendor in {count('names the vendor only'):,}, and none was found for {count('none found'):,}.",
        'council_counts': {k: count(k) for k in order},
        'contract_years': len(out), 'contracts': len({r['contract'] for r in out}), 'single_supplier_contract_years': len(one_vendor),
        'rows': out[:p['list_top']], 'flags': flags[:p['list_top']], 'flag_count': len(flags),
        'rule': RULE, 'sources': SOURCES + [COUNCIL_SOURCE, {'label': 'DC Inspector General report 23-E-09', 'url': 'https://oig.dc.gov'}],
        'limits': ['The order’s contract field is typed by hand. Orders that cite a number by mistake are counted against it; orders with several suppliers under one number are a sign of that.',
                   'A listed amount can be one agency’s ceiling while several agencies order against the same number.',
                   'An order total is the amount ordered, not paid, and a revised order shows only its latest total.',
                   COUNCIL_LIMIT],
    }
