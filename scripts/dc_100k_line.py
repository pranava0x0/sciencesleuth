"""DC purchase orders at or just under the $100,000 small-purchase limit, 2022-2025.

Builds docs/data/dc-100k-line.json, two chart SVGs and docs/dc-100k-line.html
from compact inputs kept in data/evidence/dc-100k-line/.

    python3 scripts/dc_100k_line.py            # rebuild outputs from the frozen inputs
    python3 scripts/dc_100k_line.py --freeze   # rebuild the frozen inputs from local raw downloads first

--freeze needs the unfiltered purchase-order download (dc-all-2022.json ... dc-all-2025.json)
and the responses saved by scripts/dc_100k_fetch.py under data/raw/new/hundredk/. Set
SLEUTH_RAW to read raw downloads from another checkout.

An order near a procurement limit is not evidence that the limit was avoided. The contract
field is typed by hand. No person is named. Python standard library only.
"""
import html
import json
import os
import re
import sys
from collections import Counter, defaultdict
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from zoneinfo import ZoneInfo
from dc_dates import order_day

ROOT = Path(__file__).resolve().parents[1]
RAW = Path(os.environ.get('SLEUTH_RAW', ROOT / 'data/raw/new'))
EVID = ROOT / 'data/evidence/dc-100k-line'
DOCS = ROOT / 'docs'
TZ = ZoneInfo('America/New_York')
PASS = 'https://maps2.dcgis.dc.gov/dcgis/rest/services/DCGIS_DATA/Government_Operations/MapServer/16'
CODE = 'https://code.dccouncil.gov/us/dc/council/code/sections/'
DCMR = 'https://dcregs.dc.gov/Common/DCMR/SectionList.aspx?SectionNumber=27-1800'
PAYMENTS = 'https://contracts.ocp.dc.gov/payments/search'
CONTRACTS = 'https://contracts.ocp.dc.gov/contracts/search'
LIMIT = 100_000
BAND_LOW = 99_000
KEEP_HIGH = 101_000
FIELDS = ['PONUMBER', 'AGENCYCODE', 'AGENCY_ACRONYM', 'AGENCY_NAME', 'STATUS', 'CONTRACTNUMBER', 'SUPPLIER', 'ORDEREDDATE', 'POTOTAL', 'FISCALYEAR', 'POTITLE', 'COMMODITYNAME']
# Contract-field entries that name no contract.
NONE = {'', 'N/A', 'NA', 'NONE', 'TBD', 'N/S', 'NTP', 'SMALL PURCHASE', 'N\\A', '-', 'NOT APPLICABLE'}
EXAMPLES = dict(cityschools=('PO712808', 'PO712860'), apco=('PO725378', 'PO725379'))
SUPPLIER_FILES = dict(citybridge='citybridge-education', cityschools='cityschools-collaborative', apco='association-of-public-safety')


def cents(x):
    return Decimal(str(x)).quantize(Decimal('.01'))


def money(x, places=2):
    return f'${Decimal(str(x)):,.{places}f}'


def day(r):
    """Corrected order date: the layer's timestamps carry the Eastern offset twice (scripts/dc_dates.py)."""
    return order_day(r['ORDEREDDATE'])


def published_day(r):
    """Order date as the layer publishes it, read in New York time. Used only to count rows the correction moves."""
    return datetime.fromtimestamp(r['ORDEREDDATE'] / 1000, TZ).strftime('%Y-%m-%d')


def base_po(p):
    return re.split(r'-V\d+$', p)[0]


def contract_class(r):
    c = (r['CONTRACTNUMBER'] or '').strip().upper()
    if c in NONE:
        return 'none'
    return 'number' if re.search(r'\d{3}', c) else 'text'


def e(s):
    return html.escape(str(s))


def plain(s):
    t = re.sub(r'<script.*?</script>|<style.*?</style>', '', s, flags=re.S)
    return re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', ' ', t))).strip()


# ---------------------------------------------------------------- freeze

def freeze():
    versions = {}
    for y in range(2022, 2026):
        for r in json.loads((RAW / f'dc-all-{y}.json').read_text()):
            k = (r['PONUMBER'] or '').strip()
            if k and (k not in versions or (r['AGENCY_ACRONYM'] and not versions[k]['AGENCY_ACRONYM'])):
                versions[k] = r
    # Same rule as the $1 million and year-end pages: status Canceled is removed, the in-progress status Canceling is kept.
    live = [r for r in versions.values() if r['POTOTAL'] > 0 and r['STATUS'].lower() not in ('cancelled', 'canceled')]
    bins = []
    for k in range(90, 100):
        bins.append(dict(lo=k * 1000, hi=(k + 1) * 1000, kind='below', count=sum(k * 1000 <= r['POTOTAL'] < (k + 1) * 1000 for r in live)))
    bins.append(dict(lo=LIMIT, hi=LIMIT, kind='exact', count=sum(r['POTOTAL'] == LIMIT for r in live)))
    for k in range(100, 110):
        bins.append(dict(lo=k * 1000, hi=(k + 1) * 1000, kind='above', count=sum(k * 1000 < r['POTOTAL'] <= (k + 1) * 1000 for r in live)))
    keep = sorted((r for r in live if BAND_LOW <= r['POTOTAL'] <= KEEP_HIGH), key=lambda r: r['PONUMBER'])
    EVID.mkdir(parents=True, exist_ok=True)
    (EVID / 'orders.json').write_text(json.dumps(dict(
        source=PASS, population=dict(distinct_orders=len(versions), counted_orders=len(live)), bins=bins,
        rule='Rows with POTOTAL from $99,000 to $101,000 inclusive, one row per PO number (the row with an agency acronym is preferred). Cancelled and zero-amount orders are excluded. Bins are counts over all counted orders from $90,000 to $110,000.',
        rows=[{f: r[f] for f in FIELDS} for r in keep]), indent=1) + '\n')

    H = RAW / 'hundredk'
    man = json.loads((H / 'manifest.json').read_text())
    t7 = plain((H / '2-354.07.html').read_text())
    t2 = plain((H / '2-354.02.html').read_text())
    dc = (H / 'dcmr-27-1800-text.txt').read_text()

    def cut(text, start, end):
        i = text.index(start)
        return text[i:text.index(end, i)].strip()

    def dcmr(n):
        m = re.search(r'^' + re.escape(n) + r'\n(.+)$', dc, flags=re.M)
        return m.group(1).strip()
    rules = dict(
        retrieved=man['retrieved_utc'][:10],
        dc_code_2_354_07=dict(url=CODE + '2-354.07', a=cut(t7, '(a) The CPO may establish', '(a-1)'), b=cut(t7, '(b) Procurement requirements', '(c) The CPO')),
        dc_code_2_354_02=dict(url=CODE + '2-354.02', a=cut(t2, '(a) Contracts exceeding', '(b) Bids')),
        dcmr_27_1800=dict(url=DCMR, effective='2013-06-28', s1800_1=dcmr('1800.1'), s1800_2=dcmr('1800.2'), s1800_4=dcmr('1800.4')))
    assert '$100,000' in rules['dc_code_2_354_07']['a'] and 'not exceeding' in rules['dc_code_2_354_07']['a']
    assert 'does not exceed' in rules['dcmr_27_1800']['s1800_1'] and 'less than or equal to' in rules['dcmr_27_1800']['s1800_4']
    (EVID / 'rules.json').write_text(json.dumps(rules, indent=1, ensure_ascii=False) + '\n')

    # Payments for every order in a repeat group, and the supplier-level searches for the two examples.
    groups = repeat_groups([r for r in keep if r['POTOTAL'] < LIMIT])
    pays = {}
    for g in groups:
        for r in g:
            po = base_po(r['PONUMBER'])
            rows = json.loads((H / f'payments-{po}.json').read_text())['results']
            pays[po] = sorted(({k: v[k] for k in ('poNumber', 'voucherNumber', 'paymentDate', 'voucherAmount', 'contractNumber', 'vendorName')} for v in rows), key=lambda v: v['voucherNumber'])
    suppliers = {}
    for key, slug in SUPPLIER_FILES.items():
        pr = json.loads((H / f'payments-supplier-{slug}.json').read_text())['results']
        cr = json.loads((H / f'contracts-supplier-{slug}.json').read_text())['results']
        suppliers[key] = dict(
            contracts=[{k: c[k] for k in ('contractNumber', 'title', 'vendor', 'awardDate', 'contractAmount') if k in c} for c in cr],
            payments=sorted(({k: v[k] for k in ('poNumber', 'vendorName', 'agencyName', 'paymentDate', 'voucherAmount', 'voucherNumber')} for v in pr), key=lambda v: v['voucherNumber']))
    (EVID / 'payments.json').write_text(json.dumps(dict(
        source='https://contracts.ocp.dc.gov/api/payments/search and /api/contracts/search', retrieved=man['retrieved_utc'][:10],
        by_po=dict(sorted(pays.items())), by_supplier=suppliers), indent=1) + '\n')
    print('froze', len(keep), 'orders,', len(pays), 'payment sets,', len(suppliers), 'supplier searches')


def repeat_groups(rows):
    """Two or more orders of $99,000-$99,999.99 for one supplier, agency and fiscal year, each with no contract named, adding up to more than $100,000."""
    g = defaultdict(list)
    for r in rows:
        if BAND_LOW <= r['POTOTAL'] < LIMIT and contract_class(r) == 'none':
            g[(r['SUPPLIER'].strip(), r['AGENCY_NAME'], r['FISCALYEAR'])].append(r)
    out = [sorted(v, key=lambda r: (r['ORDEREDDATE'], r['PONUMBER'])) for v in g.values() if len(v) >= 2 and sum(cents(r['POTOTAL']) for r in v) > LIMIT]
    return sorted(out, key=lambda v: (-sum(cents(r['POTOTAL']) for r in v), v[0]['SUPPLIER']))


# ---------------------------------------------------------------- analysis

def vsum(rows):
    return sum((cents(v['voucherAmount'].replace('$', '').replace(',', '')) for v in rows), Decimal(0))


def clean_title(t):
    return re.split(r'\s+-\s+(?:Local Funds|Ready for)', t)[0].strip()


def analyze():
    src = json.loads((EVID / 'orders.json').read_text())
    rules = json.loads((EVID / 'rules.json').read_text())
    pay = json.loads((EVID / 'payments.json').read_text())
    rows = src['rows']
    near = sorted((r for r in rows if BAND_LOW <= r['POTOTAL'] < LIMIT), key=lambda r: (day(r), r['PONUMBER']))
    exact = [r for r in rows if r['POTOTAL'] == LIMIT]
    above = [r for r in rows if LIMIT < r['POTOTAL'] <= KEEP_HIGH]
    bins = src['bins']
    below_counts = [b['count'] for b in bins if b['kind'] == 'below' and b['lo'] < BAND_LOW]
    above_counts = [b['count'] for b in bins if b['kind'] == 'above' and b['lo'] > LIMIT]
    base_mean = sum(below_counts) / len(below_counts)
    by_bin = {b['lo']: b['count'] for b in bins if b['kind'] == 'below'}
    assert by_bin[BAND_LOW] == len(near)

    def classes(rs):
        c = Counter(contract_class(r) for r in rs)
        return dict(number=c['number'], none=c['none'], text=c['text'])
    agencies = Counter(r['AGENCY_NAME'] for r in near)
    ag_none = Counter(r['AGENCY_NAME'] for r in near if contract_class(r) == 'none')
    vendors = Counter(r['SUPPLIER'].strip() for r in near)
    vendor_num = Counter(r['SUPPLIER'].strip() for r in near if contract_class(r) == 'number')
    exact_ag = Counter(r['AGENCY_NAME'] for r in exact)
    amounts = Counter(str(cents(r['POTOTAL'])) for r in near).most_common(4)
    top5 = vendors.most_common(5)

    groups = []
    for g in repeat_groups([r for r in rows if r['POTOTAL'] < LIMIT]):
        orders = []
        for r in g:
            vs = pay['by_po'][base_po(r['PONUMBER'])]
            orders.append(dict(po=r['PONUMBER'], date=day(r), title=clean_title(r['POTITLE']), amount=str(cents(r['POTOTAL'])), contract=(r['CONTRACTNUMBER'] or '').strip(),
                               vouchers=len(vs), paid=str(vsum(vs)), payment_names=sorted({v['vendorName'] for v in vs})))
        days = (datetime.strptime(orders[-1]['date'], '%Y-%m-%d') - datetime.strptime(orders[0]['date'], '%Y-%m-%d')).days
        groups.append(dict(vendor=g[0]['SUPPLIER'].strip(), agency=g[0]['AGENCY_NAME'], fiscal_year=g[0]['FISCALYEAR'], orders=orders,
                           total=str(sum(cents(r['POTOTAL']) for r in g)), days_between_first_and_last=days))

    def example(po_pair):
        out = []
        for po in po_pair:
            r = next(x for x in rows if base_po(x['PONUMBER']) == po)
            vs = pay['by_po'][po]
            out.append(dict(po=r['PONUMBER'], date=day(r), title=clean_title(r['POTITLE']), amount=str(cents(r['POTOTAL'])), contract=(r['CONTRACTNUMBER'] or '').strip(),
                            commodity=r['COMMODITYNAME'], vouchers=len(vs), paid=str(vsum(vs)), voucher_amounts=sorted({v['voucherAmount'] for v in vs}),
                            last_payment=max(datetime.strptime(v['paymentDate'], '%m/%d/%Y') for v in vs).strftime('%Y-%m-%d'),
                            first_payment=min(datetime.strptime(v['paymentDate'], '%m/%d/%Y') for v in vs).strftime('%Y-%m-%d'),
                            payment_vendor=sorted({v['vendorName'] for v in vs})))
        return out
    cs = example(EXAMPLES['cityschools'])
    ap = example(EXAMPLES['apco'])
    sup = pay['by_supplier']
    cb_names = defaultdict(set)
    for v in sup['citybridge']['payments'] + sup['cityschools']['payments']:
        cb_names[v['poNumber']].add(v['vendorName'])
    both_names = sorted(po for po, n in cb_names.items() if len(n) > 1)
    cb_contract = sup['citybridge']['contracts']
    unit = Decimal(ap[0]['voucher_amounts'][0].replace('$', '').replace(',', ''))
    assert all(o['voucher_amounts'] == ap[0]['voucher_amounts'] and len(o['voucher_amounts']) == 1 for o in ap)
    seats = Decimal(ap[0]['amount']) / unit
    assert seats == int(seats) and Decimal(ap[1]['amount']) == Decimal(ap[0]['amount'])
    assert all(o['vouchers'] == 1 and o['paid'] == o['amount'] for o in cs) and cs[0]['last_payment'] == cs[1]['last_payment']

    def short(o):
        return dict(po=o['po'], date=o['date'], title=o['title'], amount=o['amount'], contract=o['contract'], paid=o['paid'], vouchers=o['vouchers'])
    return dict(
        retrieved=rules['retrieved'],
        title="Were two $99,900 training orders one purchase?",
        status='New check of public records. No finding that any rule was avoided.',
        sources=dict(purchase_orders=PASS, small_purchase_law=rules['dc_code_2_354_07']['url'], bidding_law=rules['dc_code_2_354_02']['url'], small_purchase_rules=DCMR, payments=PAYMENTS, contracts=CONTRACTS),
        rules=rules,
        population=src['population'],
        heaping=dict(bins=bins, near_count=len(near), exact_count=len(exact), exact_canceling=sorted(r['PONUMBER'] for r in exact if r['STATUS'].lower() == 'canceling'),
                     near_canceling=sum(r['STATUS'].lower() == 'canceling' for r in near), above_count=len(above), baseline_mean=round(base_mean, 1),
                     baseline_rule='Average of the nine $1,000 ranges from $90,000 to $98,999.99', ratio_near=round(len(near) / base_mean, 1),
                     above_mean=round(sum(above_counts) / len(above_counts), 1), near_total=str(sum(cents(r['POTOTAL']) for r in near)),
                     common_amounts=[dict(amount=a, orders=n) for a, n in amounts], by_year=dict(sorted(Counter(day(r)[:4] for r in near).items()))),
        contract_field=dict(near=classes(near), exact=classes(exact)),
        who=dict(agencies=len(agencies), vendors=len(vendors), top_agencies=[dict(agency=a, orders=n, no_contract=ag_none.get(a, 0)) for a, n in agencies.most_common(8)],
                 top_vendors=[dict(vendor=v, orders=n, cites_number=vendor_num.get(v, 0)) for v, n in vendors.most_common(8)],
                 top5_vendor_orders=sum(n for _, n in top5), exact_top_agencies=[dict(agency=a, orders=n) for a, n in exact_ag.most_common(4)], exact_agencies=len(exact_ag)),
        repeat=dict(rule='Same supplier, same agency, same fiscal year; two or more orders from $99,000 to $99,999.99; contract field empty, N/A, TBD or similar; combined amount over $100,000.',
                    groups=groups, group_count=len(groups), order_count=sum(len(g['orders']) for g in groups), combined=str(sum(Decimal(g['total']) for g in groups))),
        examples=dict(
            cityschools=dict(vendor='CitySchools Collaborative', agency='Office of the State Superintendent of Education', orders=cs, combined=str(sum(Decimal(o['amount']) for o in cs)),
                             payment_vendor_name=cs[0]['payment_vendor'][0], other_po_under_both_names=both_names, contracts_under_order_name=len(sup['cityschools']['contracts']),
                             contracts_under_payment_name=[dict(vendor=c['vendor'], number=c['contractNumber'], title=c['title'], award=datetime.strptime(c['awardDate'], '%m/%d/%Y').strftime('%Y-%m-%d'), amount=c['contractAmount']) for c in cb_contract]),
            apco=dict(vendor='Association of Public-Safety Communications Officials (APCO)', record_name='ASSOCIATION OF PUBLIC SAFETY', agency='Office of Unified Communications', orders=ap,
                      combined=str(sum(Decimal(o['amount']) for o in ap)), unit=str(unit), seats=int(seats), contracts_under_name=len(sup['apco']['contracts']),
                      unpaid=str(Decimal(ap[1]['amount']) - Decimal(ap[1]['paid'])))),
        limitations=[
            'An amount near a limit is common when an agency sets a round cap, when a price is a unit fee times a count, or when several different needs are bought from one vendor. It does not show that a rule was avoided.',
            'An order that cites a contract number may be a release under a contract or schedule that was competed earlier. The contract field is typed by hand, so we did not check each number against the contract record.',
            'The law counts one procurement requirement, not one order. Two orders for different needs can each be a valid small purchase. The records show amounts, dates and titles, not the requirement behind them.',
            'Orders are the current snapshot of the purchase-order file. A revised order (a PO number ending in a version such as -V2) shows its latest amount and date.',
            f'Order dates are corrected for a fault in the layer: its timestamps carry the Eastern time offset twice, so as published they run four or five hours late. Each timestamp is moved back by the offset once more, which puts the busiest hours at 8 a.m. to 5 p.m. The correction moves {sum(day(r) != published_day(r) for r in near)} of the {len(near)} orders here to the previous day; neither example pair is affected.',
            'Payment totals come from the city public payment search by order number and may lag. Purchases paid for with grants or by other agencies may follow other rules.',
        ],
        next_records=[
            'The three written quotations, or the sole-source finding, for each order in the examples',
            'The requisitions that led to each pair of orders and the date each need was identified',
            'For OSSE: why the two September 2024 orders were not one purchase, and how they relate to contract CW120067',
            'For the Office of Unified Communications: the course invoices that show the number of seats on each order',
        ],
        near_orders=[dict(po=r['PONUMBER'], date=day(r), vendor=r['SUPPLIER'].strip(), agency=r['AGENCY_NAME'], amount=str(cents(r['POTOTAL'])), contract=(r['CONTRACTNUMBER'] or '').strip(), kind=contract_class(r)) for r in near],
        reproduce='python3 scripts/dc_100k_line.py',
    )


# ---------------------------------------------------------------- outputs

def chart(d, wide):
    bins = d['heaping']['bins']
    n = len(bins)
    w, h = (720, 440) if wide else (420, 480)
    left, right, top, bottom = (58, 20, 96, 62) if wide else (46, 14, 106, 70)
    mx = max(b['count'] for b in bins)
    top_tick = (mx // 100 + 1) * 100
    bw = (w - left - right) / n
    y = lambda v: top + (h - top - bottom) * (1 - v / top_tick)
    near_i = next(i for i, b in enumerate(bins) if b['kind'] == 'below' and b['lo'] == BAND_LOW)
    ex_i = next(i for i, b in enumerate(bins) if b['kind'] == 'exact')

    def label(b):
        if b['kind'] == 'exact':
            return 'Exactly $100,000'
        if b['kind'] == 'above':
            return f'${b["lo"]:,}.01–${b["hi"]:,}'
        return f'${b["lo"]:,}–${b["hi"] - 1:,}.99'
    bars = []
    for i, b in enumerate(bins):
        hot = i in (near_i, ex_i)
        bars.append(f'<rect x="{left + i * bw + 1:.1f}" y="{y(b["count"]):.1f}" width="{bw - 2:.1f}" height="{h - bottom - y(b["count"]):.1f}" fill="{"#275441" if hot else "#a9bcb0"}"><title>{label(b)}: {b["count"]:,} orders</title></rect>')
    ticks = ''.join(f'<path d="M{left} {y(v):.1f}H{w - right}" stroke="#d4d7d2"/><text x="{left - 6}" y="{y(v) + 4:.1f}" text-anchor="end" font-size="12">{v:,}</text>' for v in range(0, top_tick + 1, 100))
    xs = [(0, '$90,000', 'start'), (ex_i + .5, '$100,000', 'middle'), (n, '$110,000', 'end')] + ([(5, '$95,000', 'middle'), (ex_i + 6, '$105,000', 'middle')] if wide else [])
    xt = ''.join(f'<text x="{left + i * bw:.1f}" y="{h - bottom + 18}" font-size="12" text-anchor="{a}">{t}</text>' for i, t, a in xs)
    lx = left + (ex_i + 1) * bw
    line = f'<path d="M{lx:.1f} {top - 4}V{h - bottom}" stroke="#a3472a" stroke-dasharray="4 3"/>'
    ex = bins[ex_i]
    nr = bins[near_i]
    exx = left + (ex_i + .5) * bw
    nx = left + (near_i + .5) * bw
    fs = 14 if wide else 12
    ly = top - 14
    note = (f'<path d="M{exx:.1f} {ly + 4:.1f}V{y(ex["count"]) - 3:.1f}" stroke="#275441"/>'
            f'<text x="{exx + (6 if wide else 40):.1f}" y="{ly:.1f}" text-anchor="{"start" if wide else "end"}" font-size="{fs}" font-weight="bold">Exactly $100,000: {ex["count"]:,} orders</text>'
            f'<text x="{nx - 4:.1f}" y="{y(nr["count"]) - 8:.1f}" text-anchor="end" font-size="{fs}" font-weight="bold">$99,000–$99,999.99: {nr["count"]:,}</text>')
    t1 = 'Purchase orders by amount, 2022–2025'
    t2 = '$1,000 ranges from $90,000 to $110,000; exactly $100,000 shown alone' if wide else '$1,000 ranges; exactly $100,000 shown alone'
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-labelledby="t d">
<title id="t">{t1}</title>
<desc id="d">Counts of DC purchase orders in $1,000 ranges. {ex["count"]} orders are for exactly $100,000 and {nr["count"]} are from $99,000 to $99,999.99. Ranges below $99,000 hold about {d["heaping"]["baseline_mean"]:.0f} orders each and ranges above $100,000 hold about {d["heaping"]["above_mean"]:.0f}.</desc>
<rect width="{w}" height="{h}" fill="#fafbf9"/>
<g font-family="Arial, sans-serif" fill="#202822">
<text x="{left}" y="28" font-size="{19 if wide else 17}">{t1}</text>
<text x="{left}" y="48" font-size="{13 if wide else 12}" fill="#5b625d">{t2}</text>
{ticks}
{''.join(bars)}
{line}
{note}
{xt}
<text x="{left}" y="{h - 12}" font-size="12" fill="#5b625d">Dashed line: above $100,000 the small-purchase rules stop.</text>
</g></svg>
'''


def table(head, body):
    return '<div class="connection"><table><thead><tr>' + ''.join(f'<th>{e(c)}</th>' for c in head) + '</tr></thead><tbody>' + ''.join('<tr>' + ''.join(f'<td>{c}</td>' for c in row) + '</tr>' for row in body) + '</tbody></table></div>'


def long_date(s):
    t = datetime.strptime(s, '%Y-%m-%d')
    return f'{t.day} {t.strftime("%B %Y")}'


def page(d):
    hp, cf, who, rep, ex = d['heaping'], d['contract_field'], d['who'], d['repeat'], d['examples']
    cs, ap = ex['cityschools'], ex['apco']
    c1, c2 = cs['orders']
    a1, a2 = ap['orders']
    ru = d['rules']
    near_n, exact_n = hp['near_count'], hp['exact_count']
    cancelling = hp['exact_canceling']
    assert len(cancelling) == 1 and hp['near_canceling'] == 0
    canceling_note = f'One of the {exact_n} orders at exactly $100,000 ({e(cancelling[0])}) has the status Canceling; without it the count is {exact_n - 1}. None of the {near_n} orders just under the limit has that status.'
    pct = lambda a, b: f'{round(100 * a / b)}%'
    agency_rows = table(['Agency', 'Orders', 'No contract named'], [[e(a['agency']), a['orders'], a['no_contract']] for a in who['top_agencies'][:5]])
    vend = '; '.join(f'{e(v["vendor"])} {v["orders"]}' for v in who['top_vendors'][:4])
    grp_rows = table(['Vendor and agency', 'Orders', 'Combined'], [[e(g['vendor']) + '<br>' + e(g['agency']) + ' · FY' + e(g['fiscal_year']), len(g['orders']), money(g['total'], 0)] for g in rep['groups']])
    grp_all = table(['Ordered', 'Order', 'Amount', 'Paid'], [[o['date'], e(o['po']) + '<br>' + e(o['title'][:70]), money(o['amount']), money(o['paid'])] for g in rep['groups'] for o in g['orders']])
    ag_all = table(['Agency', 'Orders'], [[e(a['agency']), a['orders']] for a in who['top_agencies']])
    vn_all = table(['Vendor', 'Orders', 'Cite a contract number'], [[e(v['vendor']), v['orders'], v['cites_number']] for v in who['top_vendors']])
    cs_tbl = table(['Order', 'Placed', 'Amount'], [[e(o['po']) + '<br>' + e(o['title']), long_date(o['date']), money(o['amount'])] for o in cs['orders']])
    ap_tbl = table(['Order', 'Placed', 'Amount'], [[e(o['po']) + '<br>' + e(o['title']), long_date(o['date']), money(o['amount'])] for o in ap['orders']])
    cb = cs['contracts_under_payment_name'][0]
    all_rows = table(['Ordered', 'Vendor', 'Amount', 'Contract field'], [[o['date'], e(o['vendor']) + '<br>' + e(o['agency']), money(o['amount']), e(o['contract']) or '(blank)'] for o in d['near_orders']])
    amounts = ', '.join(f'{money(a["amount"], 0) if Decimal(a["amount"]) == Decimal(a["amount"]).to_integral() else money(a["amount"])} ({a["orders"]})' for a in hp['common_amounts'][:3])
    checked = long_date(d['retrieved'])
    head = '''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{title} — Science Sleuth</title><meta name="description" content="The education office placed two CitySchools training orders on consecutive days, totaling $199,800, with no contract number entered. Their scopes, quotes and approval records are needed to determine whether they were separate requirements. Round amounts elsewhere in the dataset do not answer that question."><link rel="stylesheet" href="style.css?v=7"><link rel="stylesheet" href="case.css"><link rel="stylesheet" href="dc-review.css?v=4"><link rel="stylesheet" href="navigation.css?v=1"></head><body>
<header class="site-header"><h1><a href="./">Science Sleuth</a></h1><details class="site-menu"><summary>Menu</summary><nav aria-label="Main menu"><a href="./">All investigations</a><a href="dc-review.html">DC spending</a><a href="./?category=science">Space & environment</a><a href="shredded.html">Document reconstruction</a><a href="ppp.html">Pandemic business loans</a><a href="federal.html">Federal contracts</a><a href="dc-archive.html">Search DC records</a></nav></details></header>
<main class="case">
<p class="category">DC spending · Small-purchase limit</p>
'''.format(title=e(d['title']), exact=exact_n, near=near_n)
    body = f'''<h2>{e(d['title'])}</h2>
<p>The education office placed two CitySchools training orders on consecutive days, totaling $199,800, with no contract number entered. Their scopes, quotes and approval records are needed to determine whether they were separate requirements. Round amounts elsewhere in the dataset do not answer that question.</p>
<p>DC lets agencies use simplified “small purchase” rules for goods and services that do not exceed $100,000. Anything larger needs formal bidding or proposals. In purchase-order records for 2022–2025, {exact_n} orders are for exactly $100,000, which is inside the limit, and {near_n} more fall from $99,000 to $99,999.99. Only {hp['above_count']} fall in the $1,000 above the line.</p>
<figure><picture><source media="(max-width: 600px)" srcset="assets/dc-100k-line-mobile.svg"><img src="assets/dc-100k-line.svg" alt="Bar chart of purchase orders in $1,000 ranges from $90,000 to $110,000. Ranges below $99,000 hold about {hp['baseline_mean']:.0f} orders each. The range from $99,000 to $99,999.99 holds {near_n}. Exactly $100,000 holds {exact_n}. Ranges above $100,000 hold about {hp['above_mean']:.0f} each."></picture><figcaption>Exactly $100,000 is its own bar. <a href="data/dc-100k-line.json">Counts</a> from the <a href="{PASS}">city's purchase-order records</a>.</figcaption></figure>
<p><strong>The rule.</strong> <a href="{ru['dc_code_2_354_07']['url']}">D.C. Code § 2-354.07(a)</a> allows a streamlined process for contracts “not exceeding $100,000”, and the Chief Procurement Officer (CPO) sets its terms. The city rule, <a href="{DCMR}">27 DCMR § 1800.1</a>, says the procedures may be used if the total “does not exceed” $100,000. For purchases over $10,000 and up to $100,000, § 1800.4 asks for at least three written quotations. <a href="{ru['dc_code_2_354_02']['url']}">Section 2-354.02(a)</a> sends contracts “exceeding $100,000” to competitive sealed bidding. So an order of exactly $100,000 is a small purchase, and $100,000.01 is not. Both texts also bar splitting a requirement to stay under the limit.</p>
<p><strong>New check.</strong> A round cap is the ordinary explanation. Of the {exact_n} orders at exactly $100,000, {cf['exact']['number']} cite a contract number, and an order released under a contract that was competed earlier is not a new small purchase. In the {near_n} orders just under, {cf['near']['number']} cite a number and {cf['near']['none']} do not ({cf['near']['text']} give only text such as “BPA”, a blanket purchase agreement). The range just under the limit holds {hp['ratio_near']:.1f} times the average of the nine ranges below it ({hp['baseline_mean']:.0f}). The most common amounts are {amounts}. Amounts near a limit establish nothing by themselves.</p>
<h3>Who placed the {near_n} orders, and with whom?</h3>
<p>They come from {who['agencies']} agencies and {who['vendors']} vendors. The five largest vendors hold {who['top5_vendor_orders']} orders. Largest buyers:</p>
{agency_rows}
<p>Most frequent vendors: {vend}. Of the {exact_n} orders at exactly $100,000, the largest buyers are {e(who['exact_top_agencies'][0]['agency'])} ({who['exact_top_agencies'][0]['orders']}) and {e(who['exact_top_agencies'][1]['agency'])} ({who['exact_top_agencies'][1]['orders']}).</p>
<h3>Does one vendor get several such orders from one agency in a year?</h3>
<p>We looked for a vendor that received two or more orders in this range from one agency in one fiscal year, with no contract named, where the orders together pass $100,000. There are {rep['group_count']} such groups, with {rep['order_count']} orders worth {money(rep['combined'], 0)}. Each order is below the limit on its own. Several groups are plainly separate purchases, such as different events or orders months apart; a group is a question about the records, not a sign of splitting.</p>
{grp_rows}
<h3>Why did the state education office place two training orders a day apart?</h3>
<p>The Office of the State Superintendent of Education (OSSE) bought professional-development training on “design sprints” from CitySchools Collaborative. It placed two orders of {money(c1['amount'])}, on {long_date(c1['date'])} and {long_date(c2['date'])}, together {money(cs['combined'])}. Both name no contract. Each was paid in one voucher of {money(c1['paid'])}, both on {long_date(c1['last_payment'])}.</p>
{cs_tbl}
<p>The city's payment search lists the payee as {e(cb['vendor'])}. A later order, {e(cs['other_po_under_both_names'][0])}, appears under both names, so the two names point to one payee. The contract search finds no contract under CitySchools Collaborative. It finds one under CityBridge Education, {e(cb['number'])}, awarded {long_date(cb['award'])} for “{e(cb['title'])}” ({money(cb['amount'].replace('$', '').replace(',', ''), 0)}). The title describes a different service, so we do not link it to these orders. “LEA” in the titles means local education agency, such as a school or charter network.</p>
<h3>Why did the emergency call office buy two training courses?</h3>
<p>The Office of Unified Communications (OUC), DC's 911 call center, ordered two courses on {long_date(a1['date'])} and {long_date(a2['date'])} from a supplier recorded as “{e(ap['record_name'])}”. The titles say APCO, which we read as the Association of Public-Safety Communications Officials. The orders are {money(a1['amount'])} each. Every payment on both orders is {money(ap['unit'])}, and {money(a1['amount'])} is exactly {ap['seats']} payments of that size. That fits a per-student course fee times {ap['seats']} seats, which would set the order amount by headcount rather than by the limit. The first order is paid in full. The second has paid {money(a2['paid'])}, leaving {money(ap['unpaid'])}, one more payment, as of {checked}.</p>
{ap_tbl}
<p><strong>What this does not show.</strong> We do not know whether either agency collected three quotations, used a sole-source finding, or treated these as separate needs. For the OSSE pair, the records give the same amount, two nearly identical titles and consecutive dates, which is a reason to ask for the requisitions. It is not a finding. For the OUC pair, the seat arithmetic is our reading of the payment pattern, not a statement in the records. No audit or official finding about these orders was located.</p>
<details><summary>All {rep['group_count']} vendor-and-agency groups, with payments</summary>{grp_all}<p class="small">Paid amounts are from the city's <a href="{PAYMENTS}">payment search</a> by order number, as of {checked}. “-V2” marks a revised order.</p></details>
<details><summary>Agencies and vendors in the {near_n} orders</summary>{ag_all}{vn_all}<p class="small">An agency count of “no contract named” covers entries that are blank, “N/A”, “TBD”, “NONE” or “SMALL PURCHASE”.</p></details>
<details><summary>All {near_n} orders from $99,000 to $99,999.99</summary>{all_rows}</details>
<details><summary>Records that would settle the question</summary><ul>{''.join(f'<li>{e(x)}</li>' for x in d['next_records'])}</ul></details>
<details><summary>Method, limits and sources</summary><p>Orders come from the unfiltered 2022–2025 download of the <a href="{PASS}">purchase-order layer</a>: {d['population']['distinct_orders']:,} distinct order numbers, {d['population']['counted_orders']:,} after removing cancelled and zero-amount rows. Each order number counts once. Orders with the status Canceled are removed; orders with the status Canceling are kept, as on the other purchase-order pages. {canceling_note} The $1,000 ranges below the limit include their lower end. The ranges above start just over $100,000 and include their upper end, so exactly $101,000 is in the first one. The baseline is the average of the nine ranges from $90,000 to $98,999.99. Contract fields are sorted into three groups: a number (three or more digits), no contract (blank, N/A and similar), and text without a number. Rule text was read from <a href="{ru['dc_code_2_354_07']['url']}">D.C. Code § 2-354.07</a>, <a href="{ru['dc_code_2_354_02']['url']}">§ 2-354.02</a> and <a href="{DCMR}">27 DCMR chapter 18</a> (current version effective {long_date(ru['dcmr_27_1800']['effective'])}) on {checked}. Payments and contracts come from the <a href="{PAYMENTS}">payment</a> and <a href="{CONTRACTS}">contract</a> searches of the Office of Contracting and Procurement.</p><ul>{''.join(f'<li>{e(x)}</li>' for x in d['limitations'])}</ul><p>This page was drafted with an AI assistant (Claude). Every figure on it is computed by the reproduction script from the frozen inputs, not typed by hand.</p><p><a href="data/dc-100k-line.json">Results file</a> · <a href="https://github.com/pranava0x0/sciencesleuth/tree/main/data/evidence/dc-100k-line">Frozen inputs</a> · <a href="https://github.com/pranava0x0/sciencesleuth/blob/main/scripts/dc_100k_line.py">Reproduction code</a></p></details>
<p><a href="dc-review.html">← DC spending investigations</a></p>
</main><footer><a href="./">Science Sleuth</a><span>Data checked {checked}</span></footer><script src="navigation.js?v=1"></script></body></html>
'''
    return head + body


def main():
    if '--freeze' in sys.argv:
        freeze()
    d = analyze()
    (DOCS / 'data/dc-100k-line.json').write_text(json.dumps(d, indent=1, ensure_ascii=False) + '\n')
    (DOCS / 'assets/dc-100k-line.svg').write_text(chart(d, True))
    (DOCS / 'assets/dc-100k-line-mobile.svg').write_text(chart(d, False))
    (DOCS / 'dc-100k-line.html').write_text(page(d))
    hp = d['heaping']
    print(f"{hp['near_count']} just under; {hp['exact_count']} exactly $100,000; {hp['above_count']} just above; ratio {hp['ratio_near']}")
    print('contract field', d['contract_field'])
    print('repeat groups', d['repeat']['group_count'], d['repeat']['order_count'], d['repeat']['combined'])


if __name__ == '__main__':
    main()
