"""Orders of $1 million or more against the Council-approval rule (D.C. Code 1-204.51; OIG 23-E-09).
For the most-revised large orders, each contract number was searched in the Council's legislative
system (LIMS) with document text included. A missing match is a question, not a finding: grants and
provider agreements are outside the rule, and a filing can write the number differently."""
import re
from .common import records
from .order_revisions import largest_rows

NAME = 'order_council'
CATEGORY = 'Council approval of orders of $1 million or more'
QUESTION = 'Do the largest and most-revised orders have the Council approvals the $1 million rule requires?'
PARAMS = {
    'line': 1_000_000,
    'near': [990_000, 1_000_000],   # band just under the line, from the $1 million line page
    'above': [1_000_000, 1_200_000],
}
INPUTS = {'largest': ('order_revisions', 'largest'), 'largest_v10': ('order_revisions', 'largest_v10'),
          'largest_v5to9': ('order_revisions', 'largest_v5to9')}   # files that are missing are skipped
STATIC = {'caps': 'data/evidence/dc-caps/caps.json', 'council': 'data/evidence/dc-million-line/council.json',
          'line_orders': 'data/evidence/dc-million-line/orders.json'}
KINDS = {
    'each_step': 'Each option or increase has a Council filing',
    'after_the_fact': 'The Council approved the contract or its changes after the work began',
    'filed_amount_exceeded': 'A filing exists, but the order is larger than the amount filed',
    'term_unclear': 'The order file shows only the latest revision date, which falls near or after the end of the filed term, so whether work ran past the term cannot be told',
    'none_found': 'No Council filing names the contract number',
    'not_a_contract': 'The number looks like a grant or provider agreement',
}


def contract_key(s):
    s = (s or '').strip().upper()
    return re.split(r'\s+(?:TO|M0|MOD)\s*\d*', s)[0].strip()


def queries(p):
    return {}   # inputs are the order file's largest revised orders and LIMS searches saved under data/evidence


def analyze(data, p):
    lims = {r['contract']: r for r in records(data['lims'])}
    rows = []
    for r in largest_rows(data):
        if r['pototal'] < p['line']:
            continue
        hit = lims.get(r['contract'], {})
        rows.append({'po': r['ponumber'], 'amount': r['pototal'], 'agency': r['agency'], 'supplier': r['supplier'],
                     'contract': r['contract'], 'kind': hit.get('by_order', {}).get(r['ponumber'], hit.get('kind', 'not searched')), 'records': hit.get('records', []),
                     'note': hit.get('order_notes', {}).get(r['ponumber'], hit.get('note', ''))})
    counts = {k: sum(1 for r in rows if r['kind'] == k) for k in KINDS}
    council = data['council']['by_contract']

    def found(lo, hi):
        keys = [contract_key(o['CONTRACTNUMBER']) for o in data['line_orders']['rows'] if lo <= o['POTOTAL'] < hi]
        searched = [k for k in keys if k in council]
        return {'orders': len(keys), 'searched': len(searched), 'found': sum(1 for k in searched if council[k])}
    near, above = found(*p['near']), found(*p['above'])
    flags = [r for r in rows if r['kind'] in ('none_found', 'filed_amount_exceeded')]
    c = next(x for x in data['caps']['caps'] if x['id'] == 'council_1m')
    return {
        'summary': f"Of {len(rows)} most-revised orders of $1 million or more, {counts['each_step']} have a filing for each step, "
                   f"{counts['after_the_fact']} were approved after the work began, {counts['filed_amount_exceeded']} is above the "
                   f"amount filed, {counts['term_unclear']} cannot be checked against the filed term because only the latest revision date is public, {counts['not_a_contract']} is a grant-like number and {counts['none_found']} have no filing found.",
        'orders': rows, 'counts': counts, 'kinds': KINDS,
        'line_comparison': {'just_under': near, 'just_over': above,
                            'note': 'Orders searched in the $1 million line study; just-under orders do not need approval on their own.'},
        'flags': flags,
        'rule': {k: c[k] for k in ('cap', 'why', 'lawful_exceedance', 'who_approves', 'public_record')},
        'audits': [{'source': data['caps']['sources'][s], 'finding': f} for s, f in c['audits']],
    }
