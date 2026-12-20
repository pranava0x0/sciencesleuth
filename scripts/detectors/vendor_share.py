"""One supplier holding a large share of an agency's orders (World Bank warning signs; OECD 2025).
Large single awards for arenas, shelters or road programs are often planned; the share shows where
one company's performance matters most to an agency."""
from .common import PO_ID, PO_LAYER, Query, records
from .order_labels import agency_totals
from .orders import END, START, universe

NAME = 'vendor_share'
CATEGORY = 'One supplier dominating an agency'
QUESTION = "Which suppliers hold the largest share of an agency's purchase orders?"
PARAMS = {
    'start': START,
    'end': END,
    'min_pair_total': 75000000,   # agency-supplier pairs with at least this much in orders
    'share_flag': 0.25,           # flag pairs holding this share of the agency's order dollars
}
INPUTS = {'by_agency_raw': ('order_labels', 'by_agency_raw')}


def queries(p):
    return {'top_pairs': Query(PO_LAYER, universe(p), ['agency', 'supplier', 'n', 't'], ['AGENCY_ACRONYM', 'SUPPLIER'],
                               [('count', PO_ID, 'n'), ('sum', 'POTOTAL', 't')], having=f"SUM(POTOTAL) >= {p['min_pair_total']}")}


def analyze(data, p):
    totals, _ = agency_totals(records(data['by_agency_raw']))
    by_ag = {t['agency']: t['total'] for t in totals}
    for t in totals:
        for name in t.get('listed_under') or []:
            by_ag[name] = t['total']
    pairs = []
    for r in records(data['top_pairs']):
        if r['t'] < p['min_pair_total']:
            continue
        tot = by_ag.get(r['agency'])
        pairs.append({'agency': r['agency'], 'supplier': r['supplier'], 'orders': r['n'], 'total': round(r['t'], 2),
                      'agency_total': tot, 'share': round(r['t'] / tot, 4) if tot else None})
    pairs.sort(key=lambda r: -(r['share'] or 0))
    flags = [r for r in pairs if (r['share'] or 0) >= p['share_flag']]
    return {'summary': f"{len(pairs)} agency and supplier pairs reach ${p['min_pair_total'] / 1e6:.0f}m in 2022-2025 orders; in {len(flags)} the "
                       f"supplier holds {p['share_flag']:.0%} or more of the agency's order dollars.", 'pairs': pairs, 'flags': flags}
