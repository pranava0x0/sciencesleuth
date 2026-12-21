"""Large orders revised many times (World Bank and OECD warning signs: contract value growth after
award). The layer keeps only the latest version of each order (the -V number), not the first amount,
so this measures how often a large order was changed, not how much it grew."""
from .common import PO_LAYER, Query, records
from .orders import END, START, universe

NAME = 'order_revisions'
CATEGORY = 'Orders that grow after award'
QUESTION = 'Which large purchase orders were revised many times?'
PARAMS = {
    'start': START,
    'end': END,
    'large': 1000000,    # orders at or above this are "large"
    'many': 5,           # five or more versions counts as heavily revised
    'top': 10,           # how many of the largest 5-9 version orders to list (all 10+ version large orders are listed)
}
BAND = ("CASE WHEN (PONUMBER LIKE '%-V__' OR PONUMBER LIKE '%-V___') THEN 'v10plus' WHEN PONUMBER LIKE '%-V5' OR PONUMBER LIKE '%-V6' OR PONUMBER LIKE '%-V7' "
        "OR PONUMBER LIKE '%-V8' OR PONUMBER LIKE '%-V9' THEN 'v5to9' WHEN PONUMBER LIKE '%-V2' OR PONUMBER LIKE '%-V3' "
        "OR PONUMBER LIKE '%-V4' THEN 'v2to4' ELSE 'v1' END")


def queries(p):
    u = universe(p)
    size = f"CASE WHEN POTOTAL >= {p['large']} THEN '1m' ELSE 'lt1m' END"
    cols = ['PONUMBER', 'POTOTAL', 'ORDEREDDATE', 'AGENCY_ACRONYM', 'SUPPLIER', 'CONTRACTNUMBER']
    f = ['ponumber', 'pototal', 'ordereddate', 'agency', 'supplier', 'contract']
    return {'by_band': Query(PO_LAYER, u, ['revisions', 'size', 'n', 't'], [BAND, size],
                             [('count', 'OBJECT_ID', 'n'), ('sum', 'POTOTAL', 't')]),
            'largest_v10': Query(PO_LAYER, f"{u} AND (PONUMBER LIKE '%-V__' OR PONUMBER LIKE '%-V___') AND POTOTAL >= {p['large']}", f, out_fields=cols,
                                 order_by='POTOTAL DESC'),
            'largest_v5to9': Query(PO_LAYER, f"{u} AND POTOTAL >= {p['large']} AND (PONUMBER LIKE '%-V5' OR PONUMBER LIKE '%-V6' OR "
                                   "PONUMBER LIKE '%-V7' OR PONUMBER LIKE '%-V8' OR PONUMBER LIKE '%-V9')", f, out_fields=cols,
                                   order_by='POTOTAL DESC', limit=p['top'])}


def revisions(ponumber):
    tail = ponumber.rsplit('-V', 1)
    return int(tail[1]) if len(tail) == 2 and tail[1].isdigit() else 1


def largest_rows(data):
    """The largest heavily revised orders. A --fetch run saves two lists; the first browser capture kept both in one file."""
    if 'largest_v10' in data and 'largest_v5to9' in data:
        return records(data['largest_v10']) + records(data['largest_v5to9'])
    return records(data['largest'])


def analyze(data, p):
    bands = records(data['by_band'])
    def share(size):
        rows = [r for r in bands if r['size'] == size]
        n = sum(r['n'] for r in rows)
        heavy = [r for r in rows if r['revisions'] in ('v5to9', 'v10plus')]
        return {'orders': n, 'heavily_revised': sum(r['n'] for r in heavy), 'heavily_revised_total': round(sum(r['t'] for r in heavy), 2),
                'share': round(sum(r['n'] for r in heavy) / n, 4) if n else 0}
    large, small = share('1m'), share('lt1m')
    rows = largest_rows(data)
    flags = sorted(({'order': r['ponumber'], 'versions': revisions(r['ponumber']), 'total': r['pototal'], 'agency': r['agency'],
                     'supplier': r['supplier'], 'contract': r['contract']} for r in rows), key=lambda f: -f['total'])
    return {'summary': f"{large['heavily_revised']} of {large['orders']:,} orders of ${p['large']:,} or more ({large['share']:.1%}) have "
                       f"{p['many']} or more versions, against {small['share']:.1%} of smaller orders.",
            'large': large, 'small': small, 'bands': bands, 'flags': flags}
