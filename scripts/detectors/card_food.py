"""Card charges at food sellers: caterers, restaurants, fast food, bakeries and grocery stores (GAO
B-288266; DC Auditor on Winter Storm Jonas). A food charge can be lawful, for a program for residents,
an emergency, or a training or award event, and the card data does not say which."""
from .common import CARD_LAYER, Query, between, day, records

NAME = 'card_food'
CATEGORY = 'Food bought with cards'
QUESTION = 'How much do DC cards spend on food, where, and do any large charges have a public explanation?'
PARAMS = {
    'start': '2022-01-01',
    'end': '2026-01-01',
    # category names; % stands for any characters because the layer writes some names with doubled spaces
    'categories': ['CATERERS', 'EATING%PLACES%', 'FAST%FOOD%', 'BAKERIES', 'GROCERY%STORES%'],
    'large': 5000,           # list single charges of at least this
    'flag_charge': 10000,    # flag single charges of at least this
    'flag_agency_total': 100000,  # flag agencies whose food charges reach this
}
STATIC = {'caps': 'data/evidence/dc-caps/caps.json', 'context': 'data/evidence/dc-caps/context.json'}


def where(p, amount='TRANSACTION_AMOUNT > 0'):
    cats = ' OR '.join(f"MCC_DESCRIPTION LIKE '{c}'" for c in p['categories'])
    return f"{between('TRANSACTION_DATE', p['start'], p['end'])} AND {amount} AND ({cats})"


def queries(p):
    st = [('count', 'OBJECTID', 'n'), ('sum', 'TRANSACTION_AMOUNT', 't'), ('max', 'TRANSACTION_AMOUNT', 'mx')]
    f = ['OBJECTID', 'AGENCY', 'VENDOR_NAME', 'TRANSACTION_DATE', 'TRANSACTION_AMOUNT']
    return {
        'by_category': Query(CARD_LAYER, where(p), ['mcc', 'n', 't', 'mx'], ['MCC_DESCRIPTION'], st),
        'by_agency': Query(CARD_LAYER, where(p), ['agency', 'n', 't', 'mx'], ['AGENCY'], st),
        'large': Query(CARD_LAYER, where(p, f"TRANSACTION_AMOUNT >= {p['large']}"), ['id', 'agency', 'vendor', 'date_ms', 'amount'],
                       out_fields=f, order_by='TRANSACTION_AMOUNT DESC', limit=200),
    }


def analyze(data, p):
    cats = sorted(records(data['by_category']), key=lambda r: -r['t'])
    ag = sorted(records(data['by_agency']), key=lambda r: -r['t'])
    big = records(data['large'])
    ctx = data['context'].get('card_charges', {})
    n, t = sum(r['n'] for r in cats), round(sum(r['t'] for r in cats), 2)
    flags = [{'charge': r['id'], 'agency': r['agency'], 'vendor': r['vendor'], 'date': day(r['date_ms']), 'amount': r['amount'],
              'public_context': ctx.get(str(r['id']), {}).get('note', 'none found')}
             for r in big if r['amount'] >= p['flag_charge']]
    agency_flags = [{'agency': r['agency'], 'charges': r['n'], 'total': round(r['t'], 2)} for r in ag if r['t'] >= p['flag_agency_total']]
    explained = sum(1 for f in flags if f['public_context'] != 'none found')
    c = next(x for x in data['caps']['caps'] if x['id'] == 'food')
    return {
        'summary': f"{n:,} food charges total ${t:,.2f}; {len(big)} are ${p['large']:,} or more and {len(flags)} reach "
                   f"${p['flag_charge']:,}; a public explanation was found for {explained} of them.",
        'charges': n, 'total': t,
        'categories': [[r['mcc'], r['n'], round(r['t'], 2), r['mx']] for r in cats],
        'by_agency': [[r['agency'], r['n'], round(r['t'], 2), r['mx']] for r in ag],
        'large': [[r['id'], r['agency'], r['vendor'], day(r['date_ms']), r['amount']] for r in big],
        'flags': flags, 'agency_flags': agency_flags,
        'rule': {k: c[k] for k in ('cap', 'why', 'lawful_exceedance', 'who_approves', 'public_record')},
        'audits': [{'source': data['caps']['sources'][s], 'finding': f} for s, f in c['audits']],
    }
