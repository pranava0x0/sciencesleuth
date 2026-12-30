"""Which DC agencies place the most purchase orders in the last weeks of the fiscal year?

Builds docs/data/dc-year-end.json, two chart SVGs and docs/dc-year-end.html from the
compact inputs kept in data/evidence/dc-year-end/.

    python3 scripts/dc_year_end.py            # rebuild outputs from the frozen inputs
    python3 scripts/dc_year_end.py --freeze   # rebuild the frozen inputs from local raw downloads first

--freeze needs the unfiltered purchase-order download (dc-all-2022.json to dc-all-2025.json) and
the payment responses saved by scripts/dc_year_end_fetch.py. Set SLEUTH_RAW to read raw
downloads from another checkout (default data/raw/new).

DC's fiscal year runs 1 October to 30 September. The "final 14 days" are 17-30 September.
Only fiscal years 2023-2025 are complete in the download. A revised order shows its revision
date, so results are given for first orders (no -V suffix) and for all orders. Order timing
alone does not show improper spending. No person is named. Python standard library only.
"""
import html
import json
import os
import re
import statistics
import textwrap
import sys
from collections import Counter, defaultdict
from math import comb
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from zoneinfo import ZoneInfo
from dc_dates import order_time

ROOT = Path(__file__).resolve().parents[1]
RAW = Path(os.environ.get('SLEUTH_RAW', ROOT / 'data/raw/new'))
EVID = ROOT / 'data/evidence/dc-year-end'
DOCS = ROOT / 'docs'
TZ = ZoneInfo('America/New_York')
PASS = 'https://maps2.dcgis.dc.gov/dcgis/rest/services/DCGIS_DATA/Government_Operations/MapServer/16'
PAYMENTS_API = 'https://contracts.ocp.dc.gov/api/payments/search'
PAYMENTS = 'https://contracts.ocp.dc.gov/payments/search'
FYS = (2023, 2024, 2025)
FOCUS = ('FEMS', 'DGS', 'OCTO')
MONTHS = [10, 11, 12, 1, 2, 3, 4, 5, 6, 7, 8, 9]
MNAME = {m: n for m, n in zip(range(1, 13), 'Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec'.split())}
MIN_ORDERS = 100
EXAMPLE_SUPPLIER = 'ARI Phoenix Inc dba ARI Hetra'
EXAMPLE_SUPPLIER_SLUG = 'ari-phoenix-hetra'
EXAMPLE_ORDERS = ('PO712365', 'PO713764', 'PO721366')
SMALL = 1_000_000  # $10,000 in cents
FIELDS = ['PONUMBER', 'AGENCYCODE', 'AGENCY_ACRONYM', 'AGENCY_NAME', 'STATUS', 'CONTRACTNUMBER', 'COMMODITYNAME', 'SUPPLIER', 'ORDEREDDATE', 'POTOTAL', 'FISCALYEAR', 'POTITLE']
CELL_COLUMNS = ['fiscal_year', 'agency', 'month', 'final14', 'revision', 'orders', 'cents', 'small', 'no_contract', 'small_no_contract']


# ---------------------------------------------------------------- helpers

def cents(x):
    return int((Decimal(str(x)) * 100).to_integral_value())


def money(c, places=0):
    return f'${Decimal(c) / 100:,.{places}f}'


def e(s):
    return html.escape(str(s))


def pct(a, b, places=1):
    return round(100 * a / b, places) if b else None


def agency_key(r):
    return (r['AGENCY_ACRONYM'] or r['AGENCYCODE'] or '?').strip()


def no_contract(s):
    """The contract field holds no digit: blank, N/A, none, TBD, 'PO ONLY' and similar."""
    return not re.search(r'\d', s or '')


def commodity(s):
    s = re.sub(r'^\s*\d+\s*:\s*', '', s or '').strip()
    s = re.sub(r'\s+', ' ', s)
    return s.capitalize() if s.isupper() else s


def load_orders():
    """One row per purchase-order number; cancelled and zero orders removed; fiscal year from the order date."""
    versions = {}
    for y in range(2022, 2026):
        for r in json.loads((RAW / f'dc-all-{y}.json').read_text()):
            k = (r['PONUMBER'] or '').strip()
            if k and (k not in versions or (r['AGENCY_ACRONYM'] and not versions[k]['AGENCY_ACRONYM'])):
                versions[k] = r
    out = []
    for r in versions.values():
        if r['POTOTAL'] > 0 and r['STATUS'].lower() not in ('cancelled', 'canceled') and r['ORDEREDDATE']:
            d = order_time(r['ORDEREDDATE'])   # corrected local time (scripts/dc_dates.py)
            r = dict(r, d=d, fy=d.year + (d.month >= 10), final14=d.month == 9 and d.day >= 17,
                     revision=bool(re.search(r'-V\d+$', r['PONUMBER'])), agency=agency_key(r))
            out.append(r)
    return sorted(out, key=lambda r: r['PONUMBER'])


def payment_targets(rows):
    """Focus-agency first orders from the final 14 days, plus, for each agency, as many evenly spaced other first orders."""
    out = []
    for ag in FOCUS:
        pool = [r for r in rows if r['fy'] in FYS and r['agency'] == ag and not r['revision']]
        late = [r for r in pool if r['final14']]
        rest = [r for r in pool if not r['final14']]
        step = len(rest) // len(late)
        out += late + rest[::step][:len(late)]
    return out


# ---------------------------------------------------------------- freeze

def parse_date(s):
    m, d, y = s.split('/')
    return f'{int(y):04d}-{int(m):02d}-{int(d):02d}'


def parse_payments(po):
    p = RAW / 'yearend' / f'{po}.json'
    seen, out = set(), []
    for v in json.loads(p.read_text())['results']:
        if v['poNumber'] != po or v['voucherNumber'] in seen:
            continue
        seen.add(v['voucherNumber'])
        out.append([parse_date(v['paymentDate']), cents(v['voucherAmount'].replace('$', '').replace(',', ''))])
    return sorted(out)


def freeze():
    rows = [r for r in load_orders() if r['fy'] in FYS]
    names = {}
    cells = defaultdict(lambda: [0, 0, 0, 0, 0])
    for r in rows:
        names.setdefault(r['agency'], r['AGENCY_NAME'])
        c = cents(r['POTOTAL'])
        small, nc = c <= SMALL, no_contract(r['CONTRACTNUMBER'])
        a = cells[(r['fy'], r['agency'], r['d'].month, int(r['final14']), int(r['revision']))]
        a[0] += 1
        a[1] += c
        a[2] += small
        a[3] += nc
        a[4] += small and nc
    (EVID / 'cells.json').parent.mkdir(parents=True, exist_ok=True)
    body = ',\n'.join(json.dumps(list(k) + v) for k, v in sorted(cells.items()))
    (EVID / 'cells.json').write_text('{"source": %s, "population": %s, "rule": %s, "columns": %s, "agency_names": %s, "rows": [\n%s\n]}\n' % (
        json.dumps(PASS), json.dumps(dict(distinct_orders_fy2023_2025=len(rows))),
        json.dumps('One row per purchase-order number, cancelled and zero-amount orders removed, fiscal year taken from the order date (1 October to 30 September), fiscal years 2023-2025 only. Revision = PO number ends in -V and a number. Dollar amounts are cents. no_contract = the contract field holds no digit.'),
        json.dumps(CELL_COLUMNS), json.dumps(dict(sorted(names.items())), indent=0), body))
    # Commodity counts for first orders: final 14 days against the rest of the year.
    com = defaultdict(lambda: [0, 0, 0, 0])
    for r in rows:
        if r['revision']:
            continue
        a = com[commodity(r['COMMODITYNAME']).lower()]
        a[0 if r['final14'] else 2] += 1
        a[1 if r['final14'] else 3] += cents(r['POTOTAL'])
    disp = {}
    for r in rows:
        disp.setdefault(commodity(r['COMMODITYNAME']).lower(), commodity(r['COMMODITYNAME']))
    top = set()
    for i in (0, 1, 2):
        top |= {k for k, _ in sorted(com.items(), key=lambda kv: (-kv[1][i], kv[0]))[:30]}
    (EVID / 'commodities.json').write_text(json.dumps(dict(
        rule='First orders only (no revision suffix), fiscal years 2023-2025. Columns: final-14-day orders, final-14-day cents, other-day orders, other-day cents. Kept: the 30 largest categories by each of the first three columns.',
        columns=['category', 'final14_orders', 'final14_cents', 'rest_orders', 'rest_cents'],
        rows=[[disp[k]] + com[k] for k in sorted(top)]), indent=0) + '\n')
    # Focus-agency orders with their payment vouchers.
    focus = []
    targets = payment_targets(load_orders())
    for r in targets:
        pay = parse_payments(r['PONUMBER'])
        focus.append(dict(po=r['PONUMBER'], group='final14' if r['final14'] else 'comparison', agency=r['agency'], date=r['d'].strftime('%Y-%m-%d'),
                          vendor=r['SUPPLIER'].strip(), cents=cents(r['POTOTAL']), contract=(r['CONTRACTNUMBER'] or '').strip(), status=r['STATUS'],
                          modification=bool(re.match(r'\s*modification', r['POTITLE'] or '', re.I)), title=(r['POTITLE'] or '').strip()[:120], payments=pay))
    sup = json.loads((RAW / 'yearend' / f'supplier-{EXAMPLE_SUPPLIER_SLUG}.json').read_text())['results']
    allrows = {r['PONUMBER']: r for r in load_orders()}
    example = dict(supplier=EXAMPLE_SUPPLIER, filter="Supplier = '%s'" % EXAMPLE_SUPPLIER,
                   vouchers=sorted((dict(po=v['poNumber'], voucher=v['voucherNumber'], date=parse_date(v['paymentDate']), cents=cents(v['voucherAmount'].replace('$', '').replace(',', '')), agency=v['agencyName']) for v in sup), key=lambda v: v['voucher']),
                   orders=[dict(po=po, date=allrows[po]['d'].strftime('%Y-%m-%d'), cents=cents(allrows[po]['POTOTAL']), status=allrows[po]['STATUS'], contract=(allrows[po]['CONTRACTNUMBER'] or '').strip(), title=allrows[po]['POTITLE'].strip()) for po in EXAMPLE_ORDERS])
    man = json.loads((RAW / 'yearend' / 'manifest.json').read_text())
    entry = next(x for x in json.loads((DOCS / 'data/dc-review-evidence.json').read_text())['report_priorities'] if x['rank'] == 11 and x['title'].startswith('Year-end spending'))
    (EVID / 'oig.json').write_text(json.dumps(dict(source='docs/data/dc-review-evidence.json, report_priorities, rank 11', entry={k: entry[k] for k in ('title', 'summary', 'source_title', 'url', 'source_page', 'date', 'next_check', 'context')}), indent=1) + '\n')
    (EVID / 'focus-orders.json').write_text(json.dumps(dict(
        source=PAYMENTS_API, retrieved=man['retrieved_utc'][:10], request="POST {'FilterBy':[{'name':'PONumber','value':'PO...'}],'OrderBy':[]}",
        rule='First orders (no revision suffix) of FEMS, DGS and OCTO placed 17-30 September in fiscal years 2023-2025, plus an evenly spaced sample of their other first orders in those years. payments = [date, voucher cents], one entry per voucher number.',
        supplier_check=example, rows=focus), indent=0) + '\n')
    print('froze', len(cells), 'cells', len(top), 'categories', len(focus), 'orders with payments')



# ---------------------------------------------------------------- analysis

def read(name):
    return json.loads((EVID / name).read_text())


class Cells:
    def __init__(self, src):
        self.rows = [dict(zip(src['columns'], r)) for r in src['rows']]

    def sum(self, revision=None, **kw):
        t = dict(orders=0, cents=0, small=0, no_contract=0, small_no_contract=0)
        for r in self.rows:
            if revision is not None and r['revision'] != revision:
                continue
            if any(r[k] != v for k, v in kw.items()):
                continue
            for k in t:
                t[k] += r[k]
        return t


def share_block(c, revision, **kw):
    a, b = c.sum(revision, **kw), c.sum(revision, **{k: v for k, v in kw.items() if k not in ('final14', 'month')})
    return dict(orders=a['orders'], cents=a['cents'], order_share=pct(a['orders'], b['orders']), dollar_share=pct(a['cents'], b['cents']))


def rank_agencies(c, revision, names):
    out = []
    agencies = sorted({r['agency'] for r in c.rows})
    for ag in agencies:
        yrs = {y: c.sum(revision, fiscal_year=y, agency=ag) for y in FYS}
        if min(v['orders'] for v in yrs.values()) < MIN_ORDERS:
            continue
        per = {}
        for y in FYS:
            late = c.sum(revision, fiscal_year=y, agency=ag, final14=1)
            sep = c.sum(revision, fiscal_year=y, agency=ag, month=9)
            per[y] = dict(orders=yrs[y]['orders'], final14_orders=late['orders'], order_share=pct(late['orders'], yrs[y]['orders']),
                          dollar_share=pct(late['cents'], yrs[y]['cents']), sep_order_share=pct(sep['orders'], yrs[y]['orders']), sep_dollar_share=pct(sep['cents'], yrs[y]['cents']))
        tot = {k: sum(yrs[y][k] for y in FYS) for k in ('orders', 'cents')}
        late = {k: sum(c.sum(revision, fiscal_year=y, agency=ag, final14=1)[k] for y in FYS) for k in ('orders', 'cents')}
        sep = {k: sum(c.sum(revision, fiscal_year=y, agency=ag, month=9)[k] for y in FYS) for k in ('orders', 'cents')}
        late_rev = sum(c.sum(1, fiscal_year=y, agency=ag, final14=1)['orders'] for y in FYS)
        late_all = sum(c.sum(None, fiscal_year=y, agency=ag, final14=1)['orders'] for y in FYS)
        out.append(dict(agency=ag, name=names[ag], years=per, orders=tot['orders'], final14_orders=late['orders'], order_share=pct(late['orders'], tot['orders']),
                        dollar_share=pct(late['cents'], tot['cents']), final14_cents=late['cents'], sep_order_share=pct(sep['orders'], tot['orders']), sep_dollar_share=pct(sep['cents'], tot['cents']),
                        lowest_year_share=min(v['order_share'] for v in per.values()), revision_share_of_final14_rows=pct(late_rev, late_all)))
    out.sort(key=lambda a: (-a['order_share'], a['agency']))
    for i, a in enumerate(out, 1):
        a['rank'] = i
    return out


def days_between(a, b):
    return (datetime.strptime(b, '%Y-%m-%d') - datetime.strptime(a, '%Y-%m-%d')).days


def payment_block(rows):
    paid = [r for r in rows if r['payments']]
    lag = [days_between(r['date'], r['payments'][0][0]) for r in paid]
    return dict(orders=len(rows), with_payment=len(paid), without_payment=len(rows) - len(paid), median_days_to_first_payment=statistics.median(lag),
                paid_within_30=sum(x <= 30 for x in lag), paid_after_90=sum(x > 90 for x in lag), longest_days=max(lag),
                share_paid_in_full_first_voucher=pct(sum(r['payments'][0][1] >= r['cents'] for r in paid), len(paid), 0))


def fisher_two_sided(a, b, c, d):
    """Two-sided Fisher exact p-value for the table [[a, b], [c, d]]."""
    n, r1, c1 = a + b + c + d, a + b, a + c
    prob = lambda x: comb(r1, x) * comb(n - r1, c1 - x) / comb(n, c1)
    p0 = prob(a)
    return sum(prob(x) for x in range(max(0, c1 - (n - r1)), min(r1, c1) + 1) if prob(x) <= p0 * (1 + 1e-9))


def focus_block(rows, ag):
    mine = [r for r in rows if r['agency'] == ag]
    late = [r for r in mine if r['group'] == 'final14']
    rest = [r for r in mine if r['group'] == 'comparison']
    byday = Counter(r['date'] for r in late)
    sameday = Counter((r['date'], r['vendor']) for r in late)
    vendors = Counter(r['vendor'] for r in late)
    return dict(agency=ag, final14=payment_block(late), comparison=payment_block(rest), final14_cents=sum(r['cents'] for r in late),
                final14_small=sum(r['cents'] <= SMALL for r in late), final14_modification=sum(r['modification'] for r in late), comparison_modification=sum(r['modification'] for r in rest),
                busiest_three_days=sum(n for _, n in byday.most_common(3)), busiest_days=[dict(date=k, orders=n) for k, n in byday.most_common(3)],
                same_day_same_vendor_groups=sum(n >= 3 for n in sameday.values()), same_day_same_vendor_orders=sum(n for n in sameday.values() if n >= 3),
                top_vendors=[dict(vendor=k, orders=n) for k, n in vendors.most_common(3)],
                year_end_in_title=sum(bool(re.search(r'year[ -]?end', r['title'], re.I)) for r in late),
                no_payment_p_value=float(f"{fisher_two_sided(sum(not r['payments'] for r in late), sum(bool(r['payments']) for r in late), sum(not r['payments'] for r in rest), sum(bool(r['payments']) for r in rest)):.2g}"),
                no_payment_status_ordered=sum(1 for r in late if not r['payments'] and r['status'] == 'Ordered'),
                no_payment=[dict(po=r['po'], date=r['date'], vendor=r['vendor'], cents=r['cents'], status=r['status']) for r in late if not r['payments']])


def datefix_summary():
    """Counts for the order-date correction, from the rows it was applied with (data/evidence/dc-year-end/date-fix.json)."""
    from dc_dates import NY
    fix = read('date-fix.json')
    moved = len(fix['boundary']['rows'])
    left = [r for r in fix['boundary']['rows'] if not re.search(r'-V\d+$', r[0]) and order_time(r[2]).month == 9
            and datetime.fromtimestamp(r[2] / 1000, NY).day == 17]
    early = set(fix['focus']['orders'])
    in_sample = sum(1 for r in read('focus-orders.json')['rows'] if r['po'] in early)
    sampled_left = [r[0] for r in left if r[1] in FOCUS]
    words = {1: 'one', 2: 'two', 3: 'three', 4: 'four', 5: 'five'}
    k = len(sampled_left)
    return (f'{moved} orders moved to an earlier month or out of the final 14 days. In the payment sample, {in_sample} order dates moved '
            f'back one day; {words.get(k, k)} sampled orders that moved from 17 to 16 September left the sample, and as many comparison '
            'orders were dropped to keep the groups equal')


def analyze():
    src = read('cells.json')
    c = Cells(src)
    names = src['agency_names']
    com = read('commodities.json')
    foc = read('focus-orders.json')
    oig = read('oig.json')['entry']
    even14, even_month = pct(14, 365), pct(1, 12)

    monthly = {}
    for rev, label in ((None, 'all'), (0, 'first')):
        monthly[label] = {}
        for y in FYS:
            tot = c.sum(rev, fiscal_year=y)
            monthly[label][y] = [dict(month=MNAME[m], orders=c.sum(rev, fiscal_year=y, month=m)['orders'], cents=c.sum(rev, fiscal_year=y, month=m)['cents'],
                                      order_share=pct(c.sum(rev, fiscal_year=y, month=m)['orders'], tot['orders']), dollar_share=pct(c.sum(rev, fiscal_year=y, month=m)['cents'], tot['cents'])) for m in MONTHS]
            monthly[label][y + 0] = dict(total_orders=tot['orders'], total_cents=tot['cents'], months=monthly[label][y])
    city = {}
    for rev, label in ((None, 'all'), (0, 'first')):
        city[label] = {}
        for y in FYS:
            late = share_block(c, rev, fiscal_year=y, final14=1)
            sep = share_block(c, rev, fiscal_year=y, month=9)
            aug = share_block(c, rev, fiscal_year=y, month=8)
            city[label][y] = dict(final14=late, september=sep, august=aug, orders=c.sum(rev, fiscal_year=y)['orders'], cents=c.sum(rev, fiscal_year=y)['cents'])
        t = c.sum(rev)
        t14 = c.sum(rev, final14=1)
        city[label]['pooled'] = dict(orders=t['orders'], final14_orders=t14['orders'], order_share=pct(t14['orders'], t['orders']), dollar_share=pct(t14['cents'], t['cents']), final14_cents=t14['cents'])
    late_all, late_rev = c.sum(None, final14=1), c.sum(1, final14=1)
    rank_first = rank_agencies(c, 0, names)
    rank_all = rank_agencies(c, None, names)
    assert {a['agency'] for a in rank_first[:3]} == set(FOCUS), [a['agency'] for a in rank_first[:4]]
    assert rank_all[0]['agency'] == 'DDS'

    # What is bought: first orders, final 14 days against the rest.
    lt = c.sum(0, final14=1)
    rt = c.sum(0, final14=0)
    cats = []
    for name, lo, lc, ro, rc in com['rows']:
        cats.append(dict(category=name, final14_orders=lo, final14_cents=lc, rest_orders=ro, rest_cents=rc, final14_order_share=pct(lo, lt['orders']), rest_order_share=pct(ro, rt['orders']),
                         final14_dollar_share=pct(lc, lt['cents']), rest_dollar_share=pct(rc, rt['cents']),
                         ratio=round((lo / lt['orders']) / (ro / rt['orders']), 1) if ro else None, order_rate=pct(lo, lo + ro)))
    by_orders = sorted(cats, key=lambda x: (-x['final14_orders'], x['category']))[:8]
    by_dollars = sorted(cats, key=lambda x: (-x['final14_cents'], x['category']))[:8]
    over = sorted((x for x in cats if x['final14_orders'] >= 30), key=lambda x: (-x['order_rate'], x['category']))[:6]

    def small_block(rev):
        a, b = c.sum(rev, final14=1), c.sum(rev, final14=0)
        return dict(final14_orders=a['orders'], rest_orders=b['orders'],
                    small_share_final14=pct(a['small'], a['orders']), small_share_rest=pct(b['small'], b['orders']),
                    no_contract_share_final14=pct(a['no_contract'], a['orders']), no_contract_share_rest=pct(b['no_contract'], b['orders']),
                    small_no_contract_share_final14=pct(a['small_no_contract'], a['orders']), small_no_contract_share_rest=pct(b['small_no_contract'], b['orders']))
    smalls = dict(first=small_block(0), all=small_block(None))

    rows = foc['rows']
    focus = {ag: focus_block(rows, ag) for ag in FOCUS}
    sc = foc['supplier_check']
    vs = {v['po']: v for v in sc['vouchers']}
    od = {o['po']: o for o in sc['orders']}
    ari = dict(supplier=sc['supplier'], orders=sc['orders'], vouchers=sc['vouchers'],
               year_end_order_has_payment=any(r['payments'] for r in rows if r['po'] == 'PO713764'),
               later_same_amount_order=od['PO721366']['po'], later_paid=vs['PO721366']['date'], days_year_end_to_later_payment=days_between(od['PO713764']['date'], vs['PO721366']['date']),
               august_order_days_to_payment=days_between(od['PO712365']['date'], vs['PO712365']['date']))
    assert od['PO721366']['cents'] == od['PO713764']['cents'] == vs['PO721366']['cents'] and not ari['year_end_order_has_payment']
    tri = [r for r in rows if r['po'] in ('PO695469', 'PO695489', 'PO695492')]
    assert len(tri) == 3 and len({(r['date'], r['vendor'], r['contract']) for r in tri}) == 1
    tricore = dict(vendor=tri[0]['vendor'], date=tri[0]['date'], contract=tri[0]['contract'], orders=[dict(po=r['po'], cents=r['cents'], title=r['title'], first_payment=r['payments'][0][0], paid=r['payments'][0][1]) for r in tri],
                   total=sum(r['cents'] for r in tri), days_to_payment=days_between(tri[0]['date'], tri[0]['payments'][0][0]))
    # DGS security-guard task orders placed on 27 Sep 2023 whose titles give a service period that ended earlier. Period ends are read from the titles.
    periods = {'PO695514': ('July1-July5', '2023-07-05'), 'PO695512': ('Apr11-Jun30', '2023-06-30'), 'PO694632': ('JULY 5, 2023 -AUGUST 26, 2023', '2023-08-26'), 'PO695373': ('July6-Sept11', '2023-09-11')}
    dgs_service = []
    for po, (text, end) in periods.items():
        r = next(x for x in rows if x['po'] == po)
        assert text in r['title'] and r['agency'] == 'DGS' and r['date'] == '2023-09-27'
        dgs_service.append(dict(po=po, title=r['title'], period_text=text, period_end=end, order_date=r['date'], days_after_period_end=days_between(end, r['date']), cents=r['cents'],
                                paid_cents=sum(v[1] for v in r['payments']), first_payment=r['payments'][0][0] if r['payments'] else None, status=r['status'], contract=r['contract'], vendor=r['vendor']))
    assert len({x['vendor'] for x in dgs_service}) == 1
    assert all(v > 50 for v in {y: pct(c.sum(1, fiscal_year=y, month=9)['cents'], c.sum(None, fiscal_year=y, month=9)['cents']) for y in FYS}.values())
    dgs_day = [r for r in rows if r['agency'] == 'DGS' and r['group'] == 'final14' and r['date'] == '2023-09-27']
    dgs_day_block = dict(date='2023-09-27', orders=len(dgs_day), cents=sum(r['cents'] for r in dgs_day), paid_oct_17=sum(1 for r in dgs_day if r['payments'] and r['payments'][0][0] == '2023-10-17'),
                         with_payment=sum(1 for r in dgs_day if r['payments']))
    fy_of_date = lambda ds: int(ds[:4]) + (int(ds[5:7]) >= 10)
    unpaid_2023 = [dict(po=r['po'], agency=r['agency'], date=r['date'], vendor=r['vendor'], cents=r['cents'], status=r['status']) for r in rows
                   if r['group'] == 'final14' and not r['payments'] and fy_of_date(r['date']) == 2023]
    unpaid_cmp_2023 = sum(1 for r in rows if r['group'] == 'comparison' and not r['payments'] and fy_of_date(r['date']) == 2023)
    mods = next(r for r in rows if r['po'] == 'PO713992')
    octo_day = [r for r in rows if r['agency'] == 'OCTO' and r['group'] == 'final14' and r['date'] == '2024-09-26' and r['vendor'] == 'COMPUTER AID, INC' and r['modification']]
    octo_example = dict(date='2024-09-26', vendor='COMPUTER AID, INC', contract='CW95481', orders=[dict(po=r['po'], cents=r['cents'], title=r['title'], first_payment=r['payments'][0][0] if r['payments'] else None) for r in sorted(octo_day, key=lambda r: r['po'])],
                        total=sum(r['cents'] for r in octo_day))
    assert len(octo_day) >= 4 and mods

    return dict(
        retrieved=foc['retrieved'],
        title='Which DC agencies place the most purchase orders in the last two weeks of the fiscal year?',
        status='New check of public records. No finding of improper spending.',
        sources=dict(purchase_orders=PASS, inspector_general_2022=oig['url'], payments=PAYMENTS), inspector_general=oig,
        population=dict(orders_fy2023_2025=src['population']['distinct_orders_fy2023_2025'], first_orders=c.sum(0)['orders'], revised_orders=c.sum(1)['orders']),
        baselines=dict(even_final14_share=even14, even_month_share=even_month),
        citywide=city, monthly=monthly,
        final14_rows_that_are_revisions=pct(late_rev['orders'], late_all['orders']), final14_rows_that_are_revisions_dollars=pct(late_rev['cents'], late_all['cents']),
        revisions_share_all_rows=pct(c.sum(1)['orders'], c.sum(None)['orders']),
        agencies_first_orders=rank_first, agencies_all_orders=rank_all, min_orders_per_year=MIN_ORDERS,
        categories=dict(top_by_orders=by_orders, top_by_dollars=by_dollars, most_over_represented=over, final14_orders=lt['orders'], rest_orders=rt['orders'], final14_cents=lt['cents'], rest_cents=rt['cents']),
        small_orders=smalls, focus=focus, example_hetra=ari, example_tricore=tricore, example_octo=octo_example, example_dgs_service=dgs_service, dgs_27_sep_2023=dgs_day_block,
        september_dollars_in_revisions={y: pct(c.sum(1, fiscal_year=y, month=9)['cents'], c.sum(None, fiscal_year=y, month=9)['cents']) for y in FYS},
        unpaid_fy2023=dict(final14=unpaid_2023, comparison_count=unpaid_cmp_2023, final14_orders=sum(1 for r in rows if r['group'] == 'final14' and fy_of_date(r['date']) == 2023), comparison_orders=sum(1 for r in rows if r['group'] == 'comparison' and fy_of_date(r['date']) == 2023)),
        limitations=[
            'A revised order shows its revision date and current amount. First orders (no -V suffix) show when the order was placed, so they are the main count. The all-orders count is shown because it matches the citywide September shares.',
            'Fiscal years 2023 to 2025 only. The download starts in January 2022, so fiscal year 2022 lacks October to December 2021 and fiscal year 2026 is incomplete.',
            'The order date is the date entered in the purchasing system. It is not the date goods arrived or services were performed.',
            'The payment search lists vouchers by order number. A payment made under a different order number is not found by that search. The payment records show when the city paid, not when the work was done.',
            'Legitimate reasons for year-end orders include spending authority that must be committed by 30 September, grant deadlines, budget release timing, and (for DC Public Schools) the start of the school year in August.',
            'The contract field is typed by hand. “No contract number” here means the field holds no digit, for example blank, N/A, none or PO ONLY.',
            'Only three agencies were checked against payment records, and only first orders. They were chosen because they rank highest, so their gaps are not a sample of all agencies. The other agencies in the ranking were not checked.',
            'Order dates are corrected for a fault in the layer: its timestamps carry the Eastern time offset twice, so as published they run four or five hours late and an evening order shows the next day’s date. Each timestamp is moved back by the offset once more (scripts/dc_dates.py). The frozen inputs were corrected on 20 December 2026 from orders read again from the layer: ' + datefix_summary() + ' (scripts/dc_year_end_datefix.py).',
        ],
        next_records=[
            'For PO713764: the receiving record or delivery date for the Hetra mobile lifts, and whether PO721366 replaced it',
            'For the 17 October 2023 payments on PO695469, PO695489 and PO695492: the delivery records and the blanket purchase agreement terms',
            'Delivery or receiving dates for any order in the ranking, to compare against the order date',
            'The agency’s own year-end procurement guidance and spending-deadline memos, if any',
        ],
        reproduce='python3 scripts/dc_year_end.py',
    )



# ---------------------------------------------------------------- outputs

COLORS = {2023: '#857d70', 2024: '#a3472a', 2025: '#275441'}


def chart(d, wide):
    w, h = (720, 460) if wide else (420, 590)
    left, right = (50, 24) if wide else (40, 16)
    tops = (96, 266) if wide else (112, 330)
    ph = 120 if wide else 150
    ymax = 20
    pw = w - left - right
    xs = [left + 10 + i * (pw - 20) / 11 for i in range(12)]
    yy = lambda top, v: top + ph * (1 - v / ymax)
    mon = d['monthly']['all']
    t1 = 'Share of each fiscal year’s purchase orders, by month' if wide else 'Share of each year’s orders, by month'
    t2 = 'October to September, fiscal years 2023–2025, all orders'
    sep = {y: mon[str(y)]['months'][-1] for y in FYS}
    parts = []
    for (top, key, label) in ((tops[0], 'order_share', 'Orders placed'), (tops[1], 'dollar_share', 'Order dollars')):
        g = [f'<rect x="{xs[-1] - (pw - 20) / 22:.1f}" y="{top}" width="{w - right - (xs[-1] - (pw - 20) / 22):.1f}" height="{ph}" fill="#f1e3dc"/>',
             f'<text x="{left}" y="{top - 8}" font-size="13" font-weight="bold">{label}</text>']
        for v in (0, 10, 20):
            g.append(f'<path d="M{left} {yy(top, v):.1f}H{w - right}" stroke="#d4d7d2"/><text x="{left - 6}" y="{yy(top, v) + 4:.1f}" text-anchor="end" font-size="12">{v}%</text>')
        ev = d['baselines']['even_month_share']
        g.append(f'<path d="M{left} {yy(top, ev):.1f}H{w - right}" stroke="#5b625d" stroke-dasharray="4 3"/>')
        for y in FYS:
            pts = [(xs[i], yy(top, m[key])) for i, m in enumerate(mon[str(y)]['months'])]
            g.append(f'<polyline fill="none" stroke="{COLORS[y]}" stroke-width="2.2" points="{" ".join(f"{x:.1f},{v:.1f}" for x, v in pts)}"/>')
            for i, (x, v) in enumerate(pts):
                m = mon[str(y)]['months'][i]
                g.append(f'<circle cx="{x:.1f}" cy="{v:.1f}" r="{3.2 if i == 11 else 2.2}" fill="{COLORS[y]}"><title>FY{y} {m["month"]}: {m["orders"]:,} orders, {money(m["cents"])} ({m[key]}% of the year)</title></circle>')
        parts.append(''.join(g))
    xt = ''.join(f'<text x="{x:.1f}" y="{tops[1] + ph + 18}" font-size="{12 if wide else 10}" text-anchor="middle">{mon["2023"]["months"][i]["month"]}</text>' for i, x in enumerate(xs))
    lg = ''.join(f'<path d="M{(left + k * (150 if wide else 100)):.0f} {(66 if wide else 70)}h22" stroke="{COLORS[y]}" stroke-width="3"/><text x="{(left + k * (150 if wide else 100)) + 28:.0f}" y="{(70 if wide else 74)}" font-size="13">FY{y}</text>' for k, y in enumerate(FYS))
    note1 = f'September holds {sep[2023]["dollar_share"]}%, {sep[2024]["dollar_share"]}% and {sep[2025]["dollar_share"]}% of the year’s order dollars (FY2023, FY2024, FY2025).'
    note2 = f'Shaded: September. Dashed: an equal share per month, {d["baselines"]["even_month_share"]}%. Revised orders show their revision date.'
    wrap = 105 if wide else 58
    lines = [(t, '') for t in textwrap.wrap(note1, wrap)] + [(t, ' fill="#5b625d"') for t in textwrap.wrap(note2, wrap)]
    base = tops[1] + ph + 44
    notes = ''.join(f'<text x="{left}" y="{base + 17 * i}" font-size="{12 if wide else 11}"{extra}>{e(t)}</text>' for i, (t, extra) in enumerate(lines))
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-labelledby="t d">
<title id="t">{t1}</title>
<desc id="d">Two line charts, orders and dollars, by month of the fiscal year for fiscal years 2023 to 2025. September is the highest month in both. {e(note1)}</desc>
<rect width="{w}" height="{h}" fill="#fafbf9"/>
<g font-family="Arial, sans-serif" fill="#202822">
<text x="{left}" y="28" font-size="{19 if wide else 16}">{t1}</text>
<text x="{left}" y="48" font-size="13" fill="#5b625d">{t2}</text>
{lg}
{parts[0]}
{parts[1]}
{xt}
{notes}
</g></svg>
'''



def table(head, body):
    return '<div class="connection"><table><thead><tr>' + ''.join(f'<th>{e(c)}</th>' for c in head) + '</tr></thead><tbody>' + ''.join('<tr>' + ''.join(f'<td>{c}</td>' for c in row) + '</tr>' for row in body) + '</tbody></table></div>'


def long_date(s):
    t = datetime.strptime(s, '%Y-%m-%d')
    return f'{t.day} {t.strftime("%B %Y")}'


def short_date(s):
    t = datetime.strptime(s, '%Y-%m-%d')
    return f'{t.day} {t.strftime("%b %Y")}'


def page(d):
    m = lambda c: money(c, 0)
    mm = lambda c: f'${Decimal(c) / 100_000_000:.1f}m'
    P = lambda x: f'{x}%'
    ca, cf = d['citywide']['all'], d['citywide']['first']
    A = {a['agency']: a for a in d['agencies_first_orders']}
    top3 = d['agencies_first_orders'][:3]
    F = d['focus']
    sm = d['small_orders']['first']
    cat = d['categories']
    yrs = [str(y) for y in FYS]
    sep_all = ' / '.join(P(ca[y]['september']['dollar_share']) for y in yrs)
    sep_first = ' / '.join(P(cf[y]['september']['dollar_share']) for y in yrs)
    dds = d['agencies_all_orders'][0]
    checked = long_date(d['retrieved']) + ' (dates corrected 20 December 2026)'
    names = {a['agency']: a['name'] for a in d['agencies_first_orders'] + d['agencies_all_orders']}
    nm = lambda ag: f'{names[ag]} ({ag})'
    vend = lambda v: ' '.join(w.upper() if w.upper() in ('LLC', 'LP') else w.capitalize() if w.isupper() else w for w in v.split())

    # Table 1: citywide measures
    t_city = table(['Measure', 'All orders', 'First orders only'], [
        ['Orders in the final 14 days', P(ca['pooled']['order_share']), P(cf['pooled']['order_share'])],
        ['Dollars in the final 14 days', P(ca['pooled']['dollar_share']), P(cf['pooled']['dollar_share'])],
        ['September dollars, FY2023 / 24 / 25', sep_all, sep_first],
    ])
    # Table 2: agency ranking, top 8
    t_rank = table(['Agency', 'Orders in final 14 days, 3 years', 'FY2023 / 24 / 25'], [
        [e(names[a['agency']]), P(a['order_share']), ' / '.join(P(a['years'][y]['order_share']) for y in yrs)] for a in d['agencies_first_orders'][:8]])
    # Table 3: categories
    t_cat = table(['Category', 'Final 14 days', 'Rest of year'], [
        [e(x['category']), P(x['final14_order_share']), P(x['rest_order_share'])] for x in cat['top_by_orders'][:6]])
    # Table 4: payments
    def pay_row(ag):
        f = F[ag]
        return [e(ag), f'{f["final14"]["median_days_to_first_payment"]:g} / {f["comparison"]["median_days_to_first_payment"]:g}', f'{f["final14"]["without_payment"]} of {f["final14"]["orders"]} / {f["comparison"]["without_payment"]} of {f["comparison"]["orders"]}']
    t_pay = table(['Agency', 'Median days to first payment: final 14 days / other', 'No payment found: final 14 days / other'], [pay_row(a) for a in FOCUS])
    # Details
    t_all = table(['Agency', 'Rank', 'FY2023', 'FY2024', 'FY2025', 'Orders, 3 years', 'Share of orders', 'Share of dollars', 'September, orders'],
                  [[e(a['name']) + f' ({e(a["agency"])})', a['rank']] + [f'{a["years"][y]["final14_orders"]} of {a["years"][y]["orders"]:,} ({a["years"][y]["order_share"]}%)' for y in yrs] +
                   [f'{a["orders"]:,}', P(a['order_share']), P(a['dollar_share']), P(a['sep_order_share'])] for a in d['agencies_first_orders']])
    t_rev = table(['Agency', 'Share of orders, all orders', 'Share of dollars', 'Rows that are revisions'],
                  [[e(a['name']) + f' ({e(a["agency"])})', P(a['order_share']), P(a['dollar_share']), P(a['revision_share_of_final14_rows'])] for a in d['agencies_all_orders'][:10]])
    t_month = table(['Month'] + [f'FY{y} orders / dollars' for y in yrs],
                    [[d['monthly']['all'][yrs[0]]['months'][i]['month']] + [f'{d["monthly"]["all"][y]["months"][i]["order_share"]}% / {d["monthly"]["all"][y]["months"][i]["dollar_share"]}%' for y in yrs] for i in range(12)])
    t_cat2 = table(['Category', 'Orders, final 14 days', 'Share of dollars, final 14 days', 'Share of dollars, rest'],
                   [[e(x['category']), x['final14_orders'], P(x['final14_dollar_share']), P(x['rest_dollar_share'])] for x in cat['top_by_dollars']])
    t_over = table(['Category', 'Orders in final 14 days', 'Share of the category’s orders'], [[e(x['category']), x['final14_orders'], P(x['order_rate'])] for x in cat['most_over_represented']])
    t_pay2 = table(['Agency / group', 'Orders', 'With payment', 'Paid within 30 days', 'Paid after 90 days', 'No payment found'],
                   [[f'{e(ag)} {lab}', b['orders'], b['with_payment'], b['paid_within_30'], b['paid_after_90'], b['without_payment']] for ag in FOCUS for lab, b in (('final 14 days', F[ag]['final14']), ('other days', F[ag]['comparison']))])
    hx = d['example_hetra']
    t_het = table(['Order', 'Ordered', 'Amount', 'Paid'], [
        [e(o['po']) + ' ' + e(o['title']), short_date(o['date']), money(o['cents'], 2),
         next((short_date(v['date']) + ' under ' + e(v['po']) for v in hx['vouchers'] if v['po'] == o['po']), 'No payment found')] for o in hx['orders']])
    tc = d['example_tricore']
    t_tri = table(['Order', 'Amount', 'Paid'], [[e(o['po']) + ' ' + e(o['title']), money(o['cents'], 2), short_date(o['first_payment'])] for o in tc['orders']])
    oc = d['example_octo']
    t_oct = table(['Order', 'Amount', 'First payment'], [[e(o['po']) + ' ' + e(o['title'][:100]), money(o['cents'], 2), short_date(o['first_payment'])] for o in oc['orders']])
    t_dgs = table(['Order', 'Period in title ends', 'Ordered', 'Amount', 'Paid'], [
        [e(o['po']) + ' ' + e(o['period_text']), short_date(o['period_end']), f'{short_date(o["order_date"])} ({o["days_after_period_end"]} days later)', money(o['cents'], 2), money(o['paid_cents'], 2) if o['paid_cents'] else 'No payment found'] for o in d['example_dgs_service']])
    t_unpaid = table(['Order', 'Agency', 'Vendor', 'Amount', 'Status'], [[e(o['po']) + ' ' + short_date(o['date']), e(o['agency']), e(o['vendor']), money(o['cents'], 2), e(o['status'])] for o in d['unpaid_fy2023']['final14']])
    dg, dd = F['DGS'], d['dgs_27_sep_2023']
    fe, oc_f = F['FEMS'], F['OCTO']
    up = d['unpaid_fy2023']
    head = '''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{title} — Science Sleuth</title><meta name="description" content="Share of DC purchase orders placed in the last 14 days of the fiscal year, by agency, with a payment-record check of three agencies."><link rel="stylesheet" href="style.css?v=7"><link rel="stylesheet" href="case.css"><link rel="stylesheet" href="dc-review.css?v=4"><link rel="stylesheet" href="navigation.css?v=1"></head><body>
<header class="site-header"><h1><a href="./">Science Sleuth</a></h1><details class="site-menu"><summary>Menu</summary><nav aria-label="Main menu"><a href="./">All investigations</a><a href="dc-review.html">DC spending</a><a href="./?category=science">Space & environment</a><a href="shredded.html">Document reconstruction</a><a href="ppp.html">Pandemic business loans</a><a href="federal.html">Federal contracts</a><a href="dc-archive.html">Search DC records</a></nav></details></header>
<main class="case">
<p class="category">DC spending · Year-end purchasing</p>
'''.format(title=e(d['title']))
    body = f'''<h2>{e(d['title'])}</h2>
<p>DC’s fiscal year ends on 30 September. In fiscal years 2023 to 2025, {P(cf['pooled']['order_share'])} of new purchase orders were placed in the final 14 days, against {P(d['baselines']['even_final14_share'])} if orders were spread evenly through the year. Three agencies tie near 10%: {'; '.join(f'{e(nm(a["agency"]))} at {P(a["order_share"])}' for a in top3)}. The September peak in dollars ({', '.join(P(ca[y]['september']['dollar_share']) for y in yrs[:2])} and {P(ca['2025']['september']['dollar_share'])} of each year’s order dollars in fiscal years 2023, 2024 and 2025) comes mostly from revised orders, which show their revision date. They make up {P(d['final14_rows_that_are_revisions_dollars'])} of the dollars and {P(d['final14_rows_that_are_revisions'])} of the orders dated in the final 14 days.</p>
<figure><picture><source media="(max-width: 600px)" srcset="assets/dc-year-end-mobile.svg"><img src="assets/dc-year-end.svg" alt="Two line charts by month of the fiscal year, orders and dollars, for fiscal years 2023, 2024 and 2025. September is the highest point in both, at {P(ca['2023']['september']['order_share'])}, {P(ca['2024']['september']['order_share'])} and {P(ca['2025']['september']['order_share'])} of orders and {sep_all.replace(' / ', ', ')} of dollars. An equal share would be {P(d['baselines']['even_month_share'])}."></picture><figcaption>All {d['population']['orders_fy2023_2025']:,} orders, including revisions, which show their revision date. <a href="data/dc-year-end.json">Counts</a> from the <a href="{PASS}">city’s purchase-order records</a>.</figcaption></figure>
{t_city}
<p><strong>New check.</strong> The DC inspector general’s 2022 <a href="{d['inspector_general']['url']}">procurement risk assessment</a> (page {d['inspector_general']['source_page']}) named weaknesses in year-end purchasing and in the records kept for purchases. It is a systemwide assessment, not a finding against a named vendor. This page measures the timing; testing September orders against delivery dates is our own suggested next step, not the inspector general's. Ordinary reasons for year-end orders include money that must be committed before 30 September, grant deadlines, the timing of budget releases, and renewals that start on 1 October. For DC Public Schools, the school year starts in August. An order placed late in September is not evidence of improper spending.</p>
<h3>Which agencies place the most orders in the final 14 days?</h3>
<p>Of {len(d['agencies_first_orders'])} agencies with at least {d['min_orders_per_year']} first orders in each year, three are close together: {', '.join(f'{e(a["agency"])} {P(a["order_share"])}' for a in top3)}. None is steady. {e(top3[0]['agency'])} ranged from {P(top3[0]['lowest_year_share'])} to {P(max(top3[0]['years'][y]['order_share'] for y in yrs))} across the three years, and {e(top3[1]['agency'])} fell from {P(top3[1]['years']['2023']['order_share'])} to {P(top3[1]['years']['2025']['order_share'])}. First orders count only orders placed new, because a revised order shows the revision date.</p>
{t_rank}
<p>Counting revisions changes the list. The {e(names[dds['agency']])} ({e(dds['agency'])}) ranks first with {P(dds['order_share'])} of its orders, but {P(dds['revision_share_of_final14_rows'])} of its rows dated in the final 14 days are revisions. Its ranking reflects changes to existing orders, not new orders.</p>
<h3>What is bought in the final 14 days?</h3>
<p>{e(cat['top_by_orders'][0]['category'])} lead the final 14 days ({cat['top_by_orders'][0]['final14_orders']} orders, {P(cat['top_by_orders'][0]['final14_order_share'])} of final-14-day orders against {P(cat['top_by_orders'][0]['rest_order_share'])} of other days; we did not look into these). Software consulting, professional services, building maintenance and software subscriptions follow. Year-end orders are larger and more often on a contract. {P(sm['small_no_contract_share_final14'])} are $10,000 or less with no contract number, against {P(sm['small_no_contract_share_rest'])} for the rest of the year.</p>
{t_cat}
<h3>Were year-end orders paid months later?</h3>
<p>The three agencies’ year-end orders were paid sooner than their other orders, not later: {fe['final14']['paid_within_30']} of {fe['final14']['with_payment']} for FEMS, {dg['final14']['paid_within_30']} of {dg['final14']['with_payment']} for DGS and {oc_f['final14']['paid_within_30']} of {oc_f['final14']['with_payment']} for OCTO were first paid within 30 days. The exception is orders with no payment found under their number: {fe['final14']['without_payment']} of {fe['final14']['orders']} for FEMS, {dg['final14']['without_payment']} of {dg['final14']['orders']} for DGS and {oc_f['final14']['without_payment']} of {oc_f['final14']['orders']} for OCTO, against {fe['comparison']['without_payment']}, {dg['comparison']['without_payment']} and {oc_f['comparison']['without_payment']} of the same number of other orders. A gap that size would rarely arise by chance for DGS (Fisher exact test, p = {dg['no_payment_p_value']:.5f}) or OCTO (p = {oc_f['no_payment_p_value']:.3f}); the FEMS gap could (p = {fe['no_payment_p_value']:.2f}). {dg['no_payment_status_ordered']} of the {dg['final14']['without_payment']} unpaid DGS orders still have the status “Ordered”, the status before goods are marked received. Payment dates come from the <a href="{PAYMENTS}">city’s payment search</a>, queried by order number.</p>
{t_pay}
<p><strong>{e(nm('FEMS'))}.</strong> {fe['final14']['orders']} first orders worth {mm(fe['final14_cents'])} in the final 14 days, including equipment, vehicle repair and software subscriptions. Only {fe['final14_small']} are $10,000 or less. On {long_date(tc['date'])}, {e(vend(tc['vendor']))} received three orders titled “Part 1”, “Part 2” and “Part 3” for closed-circuit camera parts, {money(tc['total'], 2)} in all, under one contract-field entry, {e(tc['contract'])}. The prefix BPA usually means a blanket purchase agreement, a standing agreement for repeat buying. Each was paid in full on {long_date(tc['orders'][0]['first_payment'])}, {tc['days_to_payment']} days later. One order is titled “URGENT FY24 YEAR END”: {money(hx['orders'][1]['cents'], 2)} for “Hetra Mobile lifts”, ordered {long_date(hx['orders'][1]['date'])}. The city’s payment search shows no payment under that order number. It shows a payment of exactly {money(hx['vouchers'][1]['cents'], 2)} to the same vendor on {long_date(hx['later_paid'])}, {hx['days_year_end_to_later_payment']} days after the year-end order, under a new order {e(hx['later_same_amount_order'])} placed in January 2025. The records do not say whether the two orders are the same purchase.</p>
<p><strong>{e(nm('OCTO'))}.</strong> {oc_f['final14']['orders']} first orders; {oc_f['final14_modification']} are titled “Modification”. On {long_date(oc['date'])}, {len(oc['orders'])} of them went to one vendor under contract {e(oc['contract'])}, {money(oc['total'], 2)} in all. Their titles name consulting roles, such as an enterprise architect, so they appear to add money for staff. They were paid between {short_date(min(o['first_payment'] for o in oc['orders']))} and {short_date(max(o['first_payment'] for o in oc['orders']))}. Of OCTO’s {oc_f['final14']['orders']} orders, {oc_f['same_day_same_vendor_orders']} are part of a group of three or more on the same day to the same vendor.</p>
<p><strong>{e(nm('DGS'))}.</strong> {dd['orders']} first orders worth {mm(dd['cents'])} were placed on {long_date(dd['date'])} alone. Four of them went to {e(vend(d['example_dgs_service'][0]['vendor']))} with titles that give a service period ending {', '.join(short_date(o['period_end']) for o in sorted(d['example_dgs_service'], key=lambda o: o['period_end'], reverse=True))}, which is {min(o['days_after_period_end'] for o in d['example_dgs_service'])} to {max(o['days_after_period_end'] for o in d['example_dgs_service'])} days before the order date. {dd['paid_oct_17']} of the day’s {dd['orders']} orders were first paid on 17 October 2023. One order, {e(d['example_dgs_service'][3]['po'])} ({money(d['example_dgs_service'][3]['cents'], 2)}), is also in our <a href="dc-million-line.html">check of orders just under $1 million</a>.</p>
<p><strong>What this does not show.</strong> Order dates are not delivery dates. We do not know when anything was delivered or performed, so an order after the service period may be normal billing practice, and a late payment may reflect slow invoices. A missing payment can mean the order was replaced, cancelled, paid under another number, or not paid. We checked payments for three agencies only, and {len(up['final14'])} of their {up['final14_orders']} final-14-day orders from fiscal year 2023 still have no payment under their number, against {up['comparison_count']} of {up['comparison_orders']} other orders from that year. Timing alone does not show that anything is wrong.</p>
<details><summary>All agencies: share of first orders in the final 14 days</summary><p>First orders only, agencies with at least {d['min_orders_per_year']} in each fiscal year. An even spread would be {P(d['baselines']['even_final14_share'])}.</p>{t_all}</details>
<details><summary>Ranking with revised orders included</summary><p>Revised orders carry their revision date, so this ranking mixes new buying with changes to existing orders. Agencies with at least {d['min_orders_per_year']} orders in each year, top 10.</p>{t_rev}</details>
<details><summary>Month by month, all orders</summary>{t_month}<p class="small">First orders only: September holds {sep_first.replace(' / ', ', ')} of each year’s dollars. August is high in fiscal year 2023 ({P(ca['2023']['august']['dollar_share'])} of dollars) and fiscal year 2024 ({P(ca['2024']['august']['dollar_share'])}).</p></details>
<details><summary>Categories by dollars and by concentration</summary><p>First orders. Largest categories by dollars in the final 14 days:</p>{t_cat2}<p>Categories with at least 30 final-14-day orders, by the share of the category’s orders placed then:</p>{t_over}</details>
<details><summary>Payment check, three agencies</summary><p>First orders from the final 14 days and an equal number of other first orders, spaced evenly through the order numbers of the same agency. The payment search is by order number.</p>{t_pay2}</details>
<details><summary>Examples checked against payment records</summary><p>FEMS year-end order and the later order with the same amount:</p>{t_het}<p>FEMS three-part order, {long_date(tc['date'])}, contract field {e(tc['contract'])}:</p>{t_tri}<p>OCTO, {long_date(oc['date'])}, contract {e(oc['contract'])}:</p>{t_oct}<p>DGS, {long_date(dd['date'])}, vendor {e(vend(d['example_dgs_service'][0]['vendor']))}. Service period as given in the order title:</p>{t_dgs}</details>
<details><summary>September 2023 year-end orders with no payment found</summary>{t_unpaid}<p class="small">{len(up['final14'])} of {up['final14_orders']} orders from the final 14 days of fiscal year 2023, more than three years later, against {up['comparison_count']} of {up['comparison_orders']} other FEMS, DGS and OCTO orders from that year. “Ordered” is the purchasing-system status before goods are marked received.</p></details>
<details><summary>Records that would settle the question</summary><ul>{''.join(f'<li>{e(x)}</li>' for x in d['next_records'])}</ul></details>
<details><summary>Method, limits and sources</summary><p>Orders come from the unfiltered download of the <a href="{PASS}">purchase-order layer</a> used elsewhere on this site, one row per order number, after removing cancelled and zero-amount orders. The fiscal year is taken from the order date (1 October to 30 September). The final 14 days are 17 to 30 September; September is the whole month. The even-spread baseline is 14 of 365 days ({P(d['baselines']['even_final14_share'])}) and one month in twelve ({P(d['baselines']['even_month_share'])}). {d['population']['first_orders']:,} of the {d['population']['orders_fy2023_2025']:,} orders are first orders; {d['population']['revised_orders']:,} are revisions ({P(d['revisions_share_all_rows'])}). Agencies are ranked by the share of their first orders placed in the final 14 days, three years pooled. The payment records are the city’s <a href="{PAYMENTS}">payment search</a>, queried on {long_date(d['retrieved'])}.</p><ul>{''.join(f'<li>{e(x)}</li>' for x in d['limitations'])}</ul><p>This page was drafted with an AI assistant (Claude). Every figure on it is computed by the reproduction script from the frozen inputs, not typed by hand.</p><p><a href="data/dc-year-end.json">Results file</a> · <a href="https://github.com/pranava0x0/sciencesleuth/tree/main/data/evidence/dc-year-end">Frozen inputs</a> · <a href="https://github.com/pranava0x0/sciencesleuth/blob/main/scripts/dc_year_end.py">Reproduction code</a></p></details>
<p><a href="dc-review.html">← DC spending investigations</a></p>
</main><footer><a href="./">Science Sleuth</a><span>Data checked {checked}</span></footer><script src="navigation.js?v=1"></script></body></html>
'''
    return head + body


def main():
    if '--freeze' in sys.argv:
        freeze()
    text = json.dumps(analyze(), indent=1, ensure_ascii=False) + '\n'
    d = json.loads(text)
    (DOCS / 'data/dc-year-end.json').write_text(text)
    (DOCS / 'assets/dc-year-end.svg').write_text(chart(d, True))
    (DOCS / 'assets/dc-year-end-mobile.svg').write_text(chart(d, False))
    (DOCS / 'dc-year-end.html').write_text(page(d))
    cf = d['citywide']['first']['pooled']
    print(f"final 14 days: {cf['order_share']}% of first orders; top agencies", [(a['agency'], a['order_share']) for a in d['agencies_first_orders'][:3]])


if __name__ == '__main__':
    main()
