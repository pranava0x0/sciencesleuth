"""Card charges on weekends and city holidays (ACFE and GAO-03-678G). Agencies that work around the
clock (police, fire) or run weekend programs will show higher shares for ordinary reasons. The layer
does not say whether its transaction date is the purchase day or the posting day."""
from .common import CARD_LAYER, Query, between, records, weekend_and_holidays

NAME = 'weekend_holiday'
CATEGORY = 'Weekend and holiday charges'
QUESTION = 'Which agencies have an unusual share of card charges on weekends and holidays?'
PARAMS = {
    'year': 2025,
    'holidays': ['01-01', '01-20', '02-17', '04-16', '05-26', '06-19', '07-04', '09-01', '10-13', '11-11', '11-27', '12-25'],  # DC holidays observed in 2025
    'min_charges': 100,    # agencies with at least this many charges in the year
    'share_ratio': 1.5,    # flag if the agency's weekend and holiday share is this multiple of the citywide share
}


def queries(p):
    y = p['year']
    base = f"{between('TRANSACTION_DATE', f'{y}-01-01', f'{y + 1}-01-01')} AND TRANSACTION_AMOUNT > 0"
    days = ','.join(f"TIMESTAMP '{d} 00:00:00'" for d in weekend_and_holidays(y, p['holidays']))
    stats = [('count', 'OBJECTID', 'n'), ('sum', 'TRANSACTION_AMOUNT', 't')]
    return {'weekend': Query(CARD_LAYER, f'{base} AND TRANSACTION_DATE IN ({days})', ['agency', 'n', 't'], ['AGENCY'], stats),
            'all_days': Query(CARD_LAYER, base, ['agency', 'n', 't'], ['AGENCY'], stats)}


def analyze(data, p):
    wk = {r['agency']: r for r in records(data['weekend'])}
    alld = records(data['all_days'])
    n_all, n_wk = sum(r['n'] for r in alld), sum(r['n'] for r in wk.values())
    city = n_wk / n_all
    rows = []
    for r in alld:
        w = wk.get(r['agency'], {'n': 0, 't': 0})
        if r['n'] >= p['min_charges']:
            rows.append({'agency': r['agency'], 'charges': r['n'], 'weekend_holiday': w['n'], 'share': round(w['n'] / r['n'], 3),
                         'weekend_total': round(w['t'], 2)})
    rows.sort(key=lambda r: -r['share'])
    flags = [r for r in rows if r['share'] >= p['share_ratio'] * city]
    return {'summary': f"{n_wk:,} of {n_all:,} charges in {p['year']} ({city:.1%}) are dated on a weekend or holiday; "
                       f"{len(flags)} agencies with {p['min_charges']} or more charges reach {p['share_ratio']}× that share.",
            'citywide_share': round(city, 4), 'days': len(weekend_and_holidays(p['year'], p['holidays'])), 'agencies': rows, 'flags': flags}
