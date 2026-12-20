"""Single charges far above the card limit (GAO-03-678G). Some cards carry raised limits, so a charge
over the limit needs the card's approved limit before it means anything. card_cap counts against the limit in effect on each date."""
from .common import CARD_LAYER, Query, between, records

NAME = 'card_over_limit'
CATEGORY = 'Charges above the card limit'
QUESTION = 'Which card charges are far above the card limit?'
PARAMS = {
    'start': '2022-01-01',
    'end': '2026-01-01',
    'threshold': 10000,        # above both the $5,000 and the later $10,000 limit
    'pair_flag_total': 50000,  # flag agency-seller pairs whose charges over the threshold reach this
}


def queries(p):
    return {'pairs': Query(CARD_LAYER, f"{between('TRANSACTION_DATE', p['start'], p['end'])} AND TRANSACTION_AMOUNT > {p['threshold']}",
                           ['agency', 'vendor', 'n', 't', 'mx'], ['AGENCY', 'VENDOR_NAME'],
                           [('count', 'OBJECTID', 'n'), ('sum', 'TRANSACTION_AMOUNT', 't'), ('max', 'TRANSACTION_AMOUNT', 'mx')])}


def analyze(data, p):
    rows = records(data['pairs'])
    n, t = sum(r['n'] for r in rows), round(sum(r['t'] for r in rows), 2)
    flags = sorted(({'agency': r['agency'], 'vendor': r['vendor'], 'charges': r['n'], 'total': round(r['t'], 2), 'largest': r['mx']}
                    for r in rows if r['t'] >= p['pair_flag_total']), key=lambda f: -f['total'])
    ag = {}
    for r in rows:
        a = ag.setdefault(r['agency'], [0, 0.0])
        a[0] += r['n']
        a[1] += r['t']
    return {'summary': f"{n} charges over ${p['threshold']:,} total ${t:,.2f}; {len(flags)} agency and seller pairs reach "
                       f"${p['pair_flag_total']:,}.", 'charges': n, 'total': t,
            'by_agency': sorted(([k, v[0], round(v[1], 2)] for k, v in ag.items()), key=lambda r: -r[2]), 'flags': flags}
