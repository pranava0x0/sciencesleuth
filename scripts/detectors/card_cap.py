"""Card charges above the single-purchase limit in effect on the charge date, by year and by agency
(KPMG FY2012 management letter; OCFO card audit 2021). Cardholders can carry raised limits that are
not published, so a charge above the default limit has no public approval to check against. Charges
inside a declared emergency are counted apart, because emergency rules let the Chief Procurement
Officer lift card limits."""
import json
from .common import CARD_LAYER, LIMIT_CHANGE, ROOT, Query, between, records, ts

NAME = 'card_cap'
CATEGORY = 'Charges above the card limit in effect'
QUESTION = 'How often do card charges go past the limit in effect on the day, and is it a big deal?'
PARAMS = {
    'limits': [['2009-01-01', 2500], ['2014-09-02', 5000], [LIMIT_CHANGE, 10000]],  # start date and default limit
    'start': '2022-01-01',            # agency table covers 2022-2025
    'end': '2026-01-01',
    'agency_flag_total': 100000,      # flag agencies whose over-limit charges reach this total in 2022-2025
    'agency_flag_charges': 25,        # or this many charges
    'snow_window': ['2016-01-15', '2016-06-01'],   # OCP card payments after Winter Storm Jonas
}
STATIC = {'caps': 'data/evidence/dc-caps/caps.json'}


def over_expr(p):
    """SQL true when a charge is above the default limit in effect on its date."""
    parts, lims = [], p['limits']
    for i, (start, lim) in enumerate(lims):
        end = lims[i + 1][0] if i + 1 < len(lims) else None
        cond = f'TRANSACTION_DATE >= {ts(start)}' if i else f'TRANSACTION_DATE < {ts(lims[1][0])}'
        if i and end:
            cond += f' AND TRANSACTION_DATE < {ts(end)}'
        parts.append(f'({cond} AND TRANSACTION_AMOUNT > {lim})')
    return ' OR '.join(parts)


def queries(p):
    over = over_expr(p)
    st = [('count', 'OBJECTID', 'n'), ('sum', 'TRANSACTION_AMOUNT', 't')]
    return {
        'by_year': Query(CARD_LAYER, 'TRANSACTION_AMOUNT > 0', ['year', 'band', 'n', 't'],
                         ['EXTRACT(YEAR FROM TRANSACTION_DATE)', f"CASE WHEN {over} THEN 'over' ELSE 'within' END"], st),
        'by_agency': Query(CARD_LAYER, f"{between('TRANSACTION_DATE', p['start'], p['end'])} AND TRANSACTION_AMOUNT > 0 AND ({over})",
                           ['agency', 'n', 't', 'mx'], ['AGENCY'], st + [('max', 'TRANSACTION_AMOUNT', 'mx')]),
        'snow_2016': Query(CARD_LAYER, f"{between('TRANSACTION_DATE', *p['snow_window'])} AND AGENCY = 'Office of Contracting & Procurement' "
                           f'AND TRANSACTION_AMOUNT > 5000', ['vendor', 'n', 't', 'mx', 'first', 'last'], ['VENDOR_NAME'],
                           st + [('max', 'TRANSACTION_AMOUNT', 'mx'), ('min', 'TRANSACTION_DATE', 'first'), ('max', 'TRANSACTION_DATE', 'last')]),
    }


def cap(data, cid):
    return next(c for c in data['caps']['caps'] if c['id'] == cid)


def analyze(data, p):
    years = {}
    for r in records(data['by_year']):
        y = years.setdefault(int(r['year']), {'year': int(r['year']), 'over_n': 0, 'over_total': 0.0, 'all_n': 0, 'all_total': 0.0})
        y['all_n'] += r['n']
        y['all_total'] += r['t']
        if r['band'] == 'over':
            y['over_n'] += r['n']
            y['over_total'] += r['t']
    snow = records(data['snow_2016'])
    snow_n, snow_t = sum(r['n'] for r in snow), round(sum(r['t'] for r in snow), 2)
    table = []
    for y in sorted(years):
        v = years[y]
        row = {k: (round(x, 2) if isinstance(x, float) else x) for k, x in v.items()}
        row['share_of_charges'] = round(v['over_n'] / v['all_n'], 5) if v['all_n'] else 0
        row['share_of_dollars'] = round(v['over_total'] / v['all_total'], 4) if v['all_total'] else 0
        row['limit_at_year_end'] = max(lim for start, lim in p['limits'] if start <= f'{y}-12-31')
        if y == 2016:
            row['emergency_total'] = snow_t
        table.append(row)
    window = [r for r in table if p['start'][:4] <= str(r['year']) < p['end'][:4]]
    w_n, w_t = sum(r['over_n'] for r in window), round(sum(r['over_total'] for r in window), 2)
    all_t = sum(r['all_total'] for r in window)
    ag = sorted(records(data['by_agency']), key=lambda r: -r['t'])
    flags = [{'agency': r['agency'], 'charges': r['n'], 'total': round(r['t'], 2), 'largest': r['mx'], 'approval': 'not public'}
             for r in ag if r['t'] >= p['agency_flag_total'] or r['n'] >= p['agency_flag_charges']]
    c = cap(data, 'card_limit')
    return {
        'summary': f"{w_n} charges in {p['start'][:4]}-{int(p['end'][:4]) - 1} went past the limit in effect, ${w_t:,.2f} or "
                   f"{w_t / all_t:.1%} of card dollars; {len(flags)} agencies reach ${p['agency_flag_total']:,} or "
                   f"{p['agency_flag_charges']} charges. No raised limit is published, so none can be matched to an approval.",
        'charges': w_n, 'total': w_t, 'share_of_dollars': round(w_t / all_t, 4),
        'by_year': table,
        'emergency_2016': {'charges': snow_n, 'total': snow_t, 'largest_sellers': [[r['vendor'], r['n'], round(r['t'], 2)] for r in sorted(snow, key=lambda r: -r['t'])[:6]],
                           'note': 'Office of Contracting & Procurement card payments to snow-removal, equipment and paving firms after Winter Storm Jonas.'},
        'by_agency': [[r['agency'], r['n'], round(r['t'], 2), r['mx']] for r in ag],
        'flags': flags,
        'rule': {k: c[k] for k in ('cap', 'why', 'lawful_exceedance', 'who_approves', 'public_record')},
        'audits': [{'source': data['caps']['sources'][s], 'finding': f} for s, f in c['audits']],
    }
