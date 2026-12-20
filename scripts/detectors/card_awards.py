"""Card charges at award sellers (trophies, plaques, medals, engravers and the US Mint) against the
$50 cap on a tangible award to an employee (6B DCMR 1905.2). Item counts and recipients are not in the
card data, so the cap itself cannot be tested; the detector shows where award money goes, which
charges pass the card limit, and how many sit just under it."""
from .common import CARD_LAYER, Query, between, day, records

NAME = 'card_awards'
CATEGORY = 'Awards and recognition items'
QUESTION = 'Where does award and trophy money go, and do any charges pass the card limit or sit just under it?'
PARAMS = {
    'start': '2022-01-01',
    'end': '2026-01-01',
    'words': ['MINT', 'TROPHY', 'TROPHIES', 'AWARD', 'PLAQUE', 'MEDAL', 'ENGRAV'],
    # seller names that match a word above but are not award sellers or are contest entry fees
    'not_words': ['MINTON', 'ASTROPHYSICS', 'TELLY', 'HERMES', 'USNEWS'],
    'large': 4000,             # list single charges of at least this
    'card_limit': 5000,        # default single-purchase limit for goods in 2022-2025
    'near_band': [4500, 5000], # just under the limit
    'flag_charge': 10000,
}
STATIC = {'caps': 'data/evidence/dc-caps/caps.json'}


def where(p, amount='TRANSACTION_AMOUNT > 0'):
    inc = ' OR '.join(f"VENDOR_NAME LIKE '%{w}%'" for w in p['words'])
    exc = ' AND '.join(f"VENDOR_NAME NOT LIKE '%{w}%'" for w in p['not_words'])
    return f"{between('TRANSACTION_DATE', p['start'], p['end'])} AND {amount} AND ({inc}) AND {exc}"


def queries(p):
    f = ['OBJECTID', 'AGENCY', 'VENDOR_NAME', 'TRANSACTION_DATE', 'TRANSACTION_AMOUNT']
    return {
        'by_agency': Query(CARD_LAYER, where(p), ['agency', 'n', 't', 'mx'], ['AGENCY'],
                           [('count', 'OBJECTID', 'n'), ('sum', 'TRANSACTION_AMOUNT', 't'), ('max', 'TRANSACTION_AMOUNT', 'mx')]),
        'large': Query(CARD_LAYER, where(p, f"TRANSACTION_AMOUNT >= {p['large']}"), ['id', 'agency', 'vendor', 'date_ms', 'amount'],
                       out_fields=f, order_by='TRANSACTION_AMOUNT DESC', limit=200),
    }


def analyze(data, p):
    ag = sorted(records(data['by_agency']), key=lambda r: -r['t'])
    big = records(data['large'])
    n, t = sum(r['n'] for r in ag), round(sum(r['t'] for r in ag), 2)
    over = [r for r in big if r['amount'] > p['card_limit']]
    lo, hi = p['near_band']
    near = [r for r in big if lo <= r['amount'] < hi]
    flags = [{'charge': r['id'], 'agency': r['agency'], 'vendor': r['vendor'], 'date': day(r['date_ms']), 'amount': r['amount']}
             for r in big if r['amount'] >= p['flag_charge']]
    by_near = {}
    for r in near:
        by_near[r['agency']] = by_near.get(r['agency'], 0) + 1
    c = next(x for x in data['caps']['caps'] if x['id'] == 'awards')
    return {
        'summary': f"{n} charges at award sellers total ${t:,.2f}; {len(over)} pass the ${p['card_limit']:,} card limit "
                   f"(${sum(r['amount'] for r in over):,.2f}) and {len(near)} sit between ${lo:,} and ${hi - 0.01:,.2f}.",
        'charges': n, 'total': t,
        'by_agency': [[r['agency'], r['n'], round(r['t'], 2), r['mx']] for r in ag],
        'over_card_limit': [[r['id'], r['agency'], r['vendor'], day(r['date_ms']), r['amount']] for r in over],
        'near_limit': {'charges': len(near), 'by_agency': sorted(by_near.items(), key=lambda kv: -kv[1])},
        'flags': flags,
        'rule': {k: c[k] for k in ('cap', 'why', 'lawful_exceedance', 'who_approves', 'public_record')},
        'audits': [{'source': data['caps']['sources'][s], 'finding': f} for s, f in c['audits']],
    }
