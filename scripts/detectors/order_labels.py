"""Orders made without competition or without a contract (OCP 2024 red flags; World Bank). Order titles
that say sole source, emergency or letter contract are counted. Contract numbers are not used to find
non-competitive awards: DGS numbers such as DCAM-22-NC-... mark non-construction work, not a
non-competitive award. A title word is a lead, not a finding; many emergency orders are proper.
An order has no contract number when the field is empty or holds a placeholder such as N/A, None or PO.
The first capture (19 December 2026) used an unrecorded list of placeholders; the 20 December 2026 fetch
uses the list in PARAMS, which gives the same 16 agencies with slightly different shares."""
from .common import PO_ID, PO_LAYER, Query, dedupe_identical, records
from .orders import END, START, universe

NAME = 'order_labels'
CATEGORY = 'Non-competitive and no-contract orders'
QUESTION = 'Which agencies place the most orders labeled sole source or emergency, or with no contract?'
PARAMS = {
    'start': START,
    'end': END,
    'words': ['SOLE SOURCE', 'EMERGENCY', 'LETTER CONTRACT'],  # words in the order title
    'keyword_min_total': 5000000,    # flag agencies whose labeled orders reach this
    # contract-number entries counted as no contract number, compared in upper case, besides an empty field
    'no_contract_values': ['N/A', 'NA', 'NONE', 'PO', 'SEE PO', 'PO ISSUE', 'PO ISSUED', 'TBD', 'QUOTE', ' '],
    'none_share_flag': 0.25,         # flag agencies with this share of order dollars on orders with no contract number
    'none_min_agency_total': 10000000,
}


def queries(p):
    u = universe(p)
    words = ' OR '.join(f"UPPER(POTITLE) LIKE '%{w}%'" for w in p['words'])
    stats = [('count', PO_ID, 'n'), ('sum', 'POTOTAL', 't')]
    blanks = ','.join(f"'{v}'" for v in p['no_contract_values'])
    return {'title_keywords': Query(PO_LAYER, f'{u} AND ({words})', ['agency', 'n', 't'], ['AGENCY_ACRONYM'], stats),
            'by_agency_raw': Query(PO_LAYER, u, ['agency', 'bucket', 'n', 't'],
                                   ['AGENCY_ACRONYM', f"CASE WHEN CONTRACTNUMBER IS NULL OR UPPER(CONTRACTNUMBER) IN ({blanks}) THEN 'none' ELSE 'k' END"], stats)}


def agency_totals(rows):
    """Per agency: all-order total and no-contract total. Rows may carry extra buckets (the first
    capture split contracts into 'k' and 'nc'); every bucket counts toward the total."""
    out = {}
    for r in rows:
        a = out.setdefault(r['agency'], {'agency': r['agency'], 'orders': 0, 'total': 0.0, 'none_orders': 0, 'none_total': 0.0})
        a['orders'] += r['n']
        a['total'] += r['t']
        if r['bucket'] == 'none':
            a['none_orders'] += r['n']
            a['none_total'] += r['t']
    rows = [dict(v, total=round(v['total'], 2), none_total=round(v['none_total'], 2)) for v in out.values()]
    # Two copies are enough here: four totals identical to the cent do not happen by chance (OCA and ORE, OFRA and OSA, SI and SIA).
    return dedupe_identical(rows, ['agency'], ['orders', 'total', 'none_orders', 'none_total'], min_copies=2)


def collapse_pairs(rows, groups):
    """Agencies whose order totals are copies of each other (see agency_totals) also repeat their
    keyword rows; keep one row per group when the rows match exactly."""
    out, done, collapsed = [], set(), []
    for r in rows:
        g = next((g for g in groups if r['agency'] in g), None)
        if g is None or r.get('listed_under'):
            out.append(r)
            continue
        twins = [x for x in rows if x['agency'] in g and (x['n'], x['t']) == (r['n'], r['t'])]
        key = (tuple(g), r['n'], r['t'])
        if len(twins) < 2:
            out.append(r)
        elif key not in done:
            done.add(key)
            names = sorted(x['agency'] for x in twins)
            out.append(dict(r, agency=names[0], listed_under=names))
            collapsed.append(names)
    return out, collapsed


def analyze(data, p):
    totals, dup_totals = agency_totals(records(data['by_agency_raw']))
    by_ag = {name: t for t in totals for name in (t.get('listed_under') or [t['agency']])}
    kw, dup_kw = dedupe_identical(records(data['title_keywords']), ['agency'], ['n', 't'])
    kw, dup_pairs = collapse_pairs(kw, dup_totals)
    keyword = []
    for r in sorted(kw, key=lambda r: -r['t']):
        tot = by_ag.get(r['agency'], {}).get('total', 0)
        keyword.append({'agency': r['agency'], 'orders': r['n'], 'total': round(r['t'], 2), 'share_of_agency': round(r['t'] / tot, 4) if tot else None,
                        'listed_under': r.get('listed_under')})
    none = sorted(({**t, 'none_share': round(t['none_total'] / t['total'], 4)} for t in totals
                   if t['total'] >= p['none_min_agency_total'] and t['none_total'] / t['total'] >= p['none_share_flag']),
                  key=lambda t: -t['none_total'])
    flags = [k for k in keyword if k['total'] >= p['keyword_min_total']]
    return {'summary': f"{sum(k['orders'] for k in keyword):,} orders worth ${sum(k['total'] for k in keyword) / 1e6:,.1f}m have titles that say "
                       f"{', '.join(w.lower() for w in p['words'])}; {len(flags)} agencies reach ${p['keyword_min_total'] / 1e6:.0f}m, and "
                       f"{len(none)} agencies put {p['none_share_flag']:.0%} or more of their order dollars on orders with no contract number.",
            'duplicate_listings': dup_totals + [d for d in dup_kw + dup_pairs if d not in dup_totals], 'keyword': keyword, 'no_contract': none, 'flags': flags}
