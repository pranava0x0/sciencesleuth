"""Apply the order-date correction to the frozen year-end inputs.

The year-end inputs (cells.json, commodities.json, focus-orders.json) were frozen from the raw
purchase-order download with dates read in New York time as published. The layer's timestamps carry
the Eastern offset twice (scripts/dc_dates.py), so an order published in the early hours was placed the
evening before. The raw download is not in this checkout, so instead of refreezing, this script moves
the orders that change month, fiscal year or final-14-day flag, using rows read from the live layer
(data/evidence/dc-year-end/date-fix.json), and moves the dates of focus orders published in the early
hours back one day.

    python3 scripts/dc_year_end_datefix.py                # apply once; refuses to run twice
    python3 scripts/dc_year_end_datefix.py --focus-urls   # print the browser queries for the focus orders

dc_year_end.py --freeze reads corrected dates directly, so a fresh freeze needs no second pass.
Standard library only."""
import json
import re
import sys
import urllib.parse
from datetime import date, datetime, timedelta
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from dc_dates import NY, order_bound, order_time  # noqa: E402
import dc_year_end as ye  # noqa: E402

EVID = ye.EVID
MARK = 'Order dates corrected on 2026-12-20 (scripts/dc_year_end_datefix.py)'


def fy(d):
    return d.year + (d.month >= 10)


def final14(d):
    return d.month == 9 and d.day >= 17


def focus_urls():
    rows = json.loads((EVID / 'focus-orders.json').read_text())['rows']
    dates = sorted({r['date'] for r in rows})
    for i in range(0, len(dates), 55):
        w = ("AGENCY_ACRONYM IN ('FEMS','DGS','OCTO') AND PONUMBER NOT LIKE '%-V%' AND ("
             + ' OR '.join(f"(ORDEREDDATE >= TIMESTAMP '{x} 00:00:00' AND ORDEREDDATE < {order_bound(x)})" for x in dates[i:i + 55]) + ')')
        print(ye.PASS + '/query?' + urllib.parse.urlencode(dict(f='json', where=w, returnGeometry='false', returnDistinctValues='true',
                                                                 outFields='PONUMBER', orderByFields='PONUMBER')))


def write_cells(c):
    body = ',\n'.join(json.dumps(r) for r in c['rows'])
    head = {k: v for k, v in c.items() if k != 'rows'}
    text = json.dumps(head, indent=0)[:-2] + ',\n"rows": [\n' + body + '\n]}\n'
    json.loads(text)
    (EVID / 'cells.json').write_text(text)


def main():
    fix = json.loads((EVID / 'date-fix.json').read_text())
    cells = json.loads((EVID / 'cells.json').read_text())
    if MARK in cells['rule']:
        sys.exit('already applied')
    idx = {tuple(r[:5]): r for r in cells['rows']}
    com = json.loads((EVID / 'commodities.json').read_text())
    comidx = {r[0].lower(): r for r in com['rows']}
    moved = {'month': 0, 'fiscal_year': 0, 'out_of_final14': 0, 'into_final14': 0, 'commodity_rows': 0}
    for po, ag, ms, total, contract, commodity in fix['boundary']['rows']:
        pub, cor = datetime.fromtimestamp(ms / 1000, NY), order_time(ms)
        rev = int(bool(re.search(r'-V\d+$', po)))
        c = ye.cents(total)
        small, nc = int(c <= ye.SMALL), int(ye.no_contract(contract))
        delta = [1, int(c), small, nc, small and nc]
        if fy(pub) in ye.FYS:
            r = idx[(fy(pub), ag, pub.month, int(final14(pub)), rev)]
            for i, v in enumerate(delta):
                r[5 + i] -= v
        if fy(cor) in ye.FYS:
            k = (fy(cor), ag, cor.month, int(final14(cor)), rev)
            if k not in idx:
                idx[k] = list(k) + [0, 0, 0, 0, 0]
                cells['rows'].append(idx[k])
            for i, v in enumerate(delta):
                idx[k][5 + i] += v
        moved['month'] += pub.month != cor.month
        moved['fiscal_year'] += fy(pub) != fy(cor)
        moved['out_of_final14'] += final14(pub) and not final14(cor)
        moved['into_final14'] += final14(cor) and not final14(pub)
        if not rev and final14(pub) != final14(cor):
            row = comidx.get(ye.commodity(commodity).lower())
            if row:
                sign = 1 if final14(pub) else -1   # +1: leaves the final 14 days
                row[1] -= sign
                row[2] -= sign * int(c)
                row[3] += sign
                row[4] += sign * int(c)
                moved['commodity_rows'] += 1
    assert all(v >= 0 for r in cells['rows'] for v in r[5:]), 'a cell went negative'
    cells['rows'] = sorted((r for r in cells['rows'] if r[5]), key=lambda r: (r[0], r[1], r[2], r[3], r[4]))
    cells['rule'] += (f' {MARK}: {len(fix["boundary"]["rows"])} orders published in the early hours of a month\'s first day or of '
                      '17 September were moved to the previous day (data/evidence/dc-year-end/date-fix.json).')
    write_cells(cells)
    com['rule'] += f' {MARK}.'
    (EVID / 'commodities.json').write_text(json.dumps(com, indent=0) + '\n')

    focus = json.loads((EVID / 'focus-orders.json').read_text())
    early = set(fix['focus']['orders'])
    regroup = []
    for r in focus['rows']:
        if r['po'] in early:
            d = date.fromisoformat(r['date']) - timedelta(days=1)
            r['date'] = d.isoformat()
            g = 'final14' if d.month == 9 and d.day >= 17 else 'comparison'
            if g != r['group']:
                regroup.append((r['po'], r['group'], g))
                r['group'] = None
    # An order that moves out of the final 14 days was drawn for that group, not by the even spacing of the
    # comparison draw, so it leaves the sample. The comparison group is then cut to the same size, keeping
    # the first orders of the even-spaced draw, as the original rest[::step][:len(late)] did.
    focus['rows'] = [r for r in focus['rows'] if r['group']]
    for ag in ye.FOCUS:
        n = sum(r['agency'] == ag and r['group'] == 'final14' for r in focus['rows'])
        seen, keep = 0, []
        for r in focus['rows']:
            if r['agency'] == ag and r['group'] == 'comparison':
                seen += 1
                if seen > n:
                    regroup.append((r['po'], 'comparison', 'dropped to keep the groups equal'))
                    continue
            keep.append(r)
        focus['rows'] = keep
    focus['rule'] += (f' {MARK}: dates of orders published in the early hours moved back one day. Orders that moved out of the '
                      'final 14 days left the sample, and the comparison group was cut to the same size.')
    (EVID / 'focus-orders.json').write_text(json.dumps(focus, indent=0) + '\n')
    print(json.dumps(dict(moved=moved, focus_dates_moved=sum(r['po'] in early for r in focus['rows']), regrouped=regroup)))


if __name__ == '__main__':
    focus_urls() if '--focus-urls' in sys.argv else main()
