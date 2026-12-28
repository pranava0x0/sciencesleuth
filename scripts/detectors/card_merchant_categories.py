"""Charges in merchant categories that point to personal goods (GAO-03-678G; DoD IG). A category
describes the seller, not the purchase. Hotel-casino brand codes are lodging and are left out."""
from .common import CARD_LAYER, Query, between, records

NAME = 'card_merchant_categories'
CATEGORY = 'Personal or blocked merchant categories'
QUESTION = 'How much did DC cards spend in merchant categories auditors watch?'
PARAMS = {
    'start': '2022-01-01',
    'end': '2026-01-01',
    # words in the category name; % stands for any characters, because the layer writes "GIFT  CARD" with two spaces
    'words': ['LIQUOR', 'BAR LOUNGE', 'JEWELRY', 'BEAUTY', 'GOLF', 'GIFT%CARD', 'CRUISE', 'TIMESHARE'],
    'flag_total': 10000,   # flag categories with at least this much
}


def queries(p):
    words = ' OR '.join(f"MCC_DESCRIPTION LIKE '%{w}%'" for w in p['words'])
    return {'by_category': Query(CARD_LAYER, f"{between('TRANSACTION_DATE', p['start'], p['end'])} AND TRANSACTION_AMOUNT > 0 AND ({words})",
                                 ['mcc', 'n', 't'], ['MCC_DESCRIPTION'], [('count', 'OBJECTID', 'n'), ('sum', 'TRANSACTION_AMOUNT', 't')])}


def analyze(data, p):
    rows = sorted(records(data['by_category']), key=lambda r: -r['t'])
    total = round(sum(r['t'] for r in rows), 2)
    flags = [{'category': r['mcc'], 'charges': r['n'], 'total': round(r['t'], 2)} for r in rows if r['t'] >= p['flag_total']]
    return {'summary': f"{sum(r['n'] for r in rows):,} charges in watched categories total ${total:,.2f}; "
                       f"{len(flags)} categories reach ${p['flag_total']:,}.", 'total': total,
            'categories': [[r['mcc'], r['n'], round(r['t'], 2)] for r in rows], 'flags': flags}
