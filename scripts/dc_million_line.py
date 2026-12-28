"""DC purchase orders just under the $1 million Council-review line, 2022-2025.

Builds docs/data/dc-million-line.json, two chart SVGs and docs/dc-million-line.html
from compact inputs kept in data/evidence/dc-million-line/.

    python3 scripts/dc_million_line.py            # rebuild outputs from the frozen inputs
    python3 scripts/dc_million_line.py --freeze   # rebuild the frozen inputs from local raw downloads first

--freeze needs the unfiltered purchase-order download (scripts/dc_four_years_fetch.py)
and the responses saved by scripts/dc_million_fetch.py under data/raw/new/. Set
SLEUTH_RAW to read raw downloads from another checkout.

An order just under $1 million is not evidence that Council review was avoided.
Council-record matches come from a text search and can miss filings. No person is named.
Python standard library only.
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
EVID = ROOT / 'data/evidence/dc-million-line'
DOCS = ROOT / 'docs'
TZ = ZoneInfo('America/New_York')
PASS = 'https://maps2.dcgis.dc.gov/dcgis/rest/services/DCGIS_DATA/Government_Operations/MapServer/16'
LAW = 'https://code.dccouncil.gov/us/dc/council/code/sections/1-204.51'
CRITERIA = 'https://code.dccouncil.gov/us/dc/council/code/sections/2-352.02'
PAYMENTS = 'https://contracts.ocp.dc.gov/payments/search'
CONTRACTS = 'https://contracts.ocp.dc.gov/contracts/search'
MIGRANT_LAW = 'https://code.dccouncil.gov/us/dc/council/laws/24-234'
LIMS = 'https://lims.dccouncil.gov/Legislation/'
LOW, LINE, HIGH = 800_000, 1_000_000, 1_200_000
SAMU = 'SAMU FOUNDATION'
HUMANE = 'WASHINGTON HUMANE'
FIELDS = ['PONUMBER', 'AGENCYCODE', 'AGENCY_ACRONYM', 'AGENCY_NAME', 'STATUS', 'CONTRACTNUMBER', 'SUPPLIER', 'ORDEREDDATE', 'POTOTAL', 'FISCALYEAR', 'POTITLE']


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


def contract_key(s):
    """Contract number without task-order or modification suffix, upper case."""
    s = (s or '').strip().upper()
    return re.split(r'\s+(?:TO|M0|MOD)\s*\d*', s)[0].strip()


def e(s):
    return html.escape(str(s))


# ---------------------------------------------------------------- freeze

def freeze():
    versions = {}
    for y in range(2022, 2026):
        for r in json.loads((RAW / f'dc-all-{y}.json').read_text()):
            k = (r['PONUMBER'] or '').strip()
            if k and (k not in versions or (r['AGENCY_ACRONYM'] and not versions[k]['AGENCY_ACRONYM'])):
                versions[k] = r
    live = [r for r in versions.values() if r['POTOTAL'] > 0 and r['STATUS'].lower() not in ('cancelled', 'canceled')]
    keep = [r for r in live if LOW <= r['POTOTAL'] < HIGH or SAMU in r['SUPPLIER'].upper() or HUMANE in r['SUPPLIER'].upper()]
    keep.sort(key=lambda r: r['PONUMBER'])
    EVID.mkdir(parents=True, exist_ok=True)
    (EVID / 'orders.json').write_text(json.dumps(dict(
        source=PASS, population=dict(distinct_orders=len(versions), counted_orders=len(live)),
        rule='Rows with POTOTAL from $800,000 to $1,199,999.99, plus every SAMU Foundation and Washington Humane Society order. Cancelled and zero-amount orders are excluded.',
        rows=[{f: r[f] for f in FIELDS} for r in keep]), indent=1) + '\n')
    M = RAW / 'million'
    near = [r for r in keep if 990_000 <= r['POTOTAL'] < LINE]
    sp = json.loads((M / 'supplier-payments-samu-foundation--dba-samu-first-response.json').read_text())['results']
    (EVID / 'samu-payments.json').write_text(json.dumps(dict(source='https://contracts.ocp.dc.gov/api/payments/search', filter='Supplier = SAMU Foundation (dba SAMU First Response',
        rows=sorted(({k: v[k] for k in ('poNumber', 'voucherNumber', 'paymentDate', 'voucherAmount', 'contractNumber')} for v in sp), key=lambda v: v['voucherNumber'] or '')), indent=1) + '\n')
    council = {}
    numbers = sorted({contract_key(r['CONTRACTNUMBER']) for r in near if re.search(r'\d{3}', contract_key(r['CONTRACTNUMBER']))})
    numbers += [c for c in sorted({contract_key(r['CONTRACTNUMBER']) for r in keep if SAMU in r['SUPPLIER'].upper() and re.search(r'\d{3}', contract_key(r['CONTRACTNUMBER']))}) if c not in numbers]
    for c in numbers:
        slug = ''.join(ch if ch.isalnum() else '-' for ch in c.lower())
        p = M / f'limsc-{slug}.json'
        hits = []
        for r in json.loads(p.read_text())['searchResults']['results'] or []:
            text = (r['title'] or '') + ' ' + ' '.join(re.sub(r'<[^>]+>', '', s) for h in (r.get('documentHighlightValues') or []) for s in (h.get('item3') or []))
            text = html.unescape(re.sub(r'<[^>]+>', '', text)).upper()
            # Permit line wraps inside the ID, but not another ID with this prefix.
            pattern = r'(?<![A-Z0-9])' + r'\s*'.join(re.escape(ch) for ch in re.sub(r'\s+', '', c.upper())) + r'(?![A-Z0-9])'
            if re.search(pattern, text):
                hits.append(dict(number=r['legislationNumber'], introduced=r['introductionDate'][:10], title=r['title']))
        council[c] = hits
    named = []
    for name in ('samu-foundation', 'migrant-services', 'humane-rescue-alliance'):
        for r in json.loads((M / f'lims-{name}-0.json').read_text())['searchResults']['results'] or []:
            named.append(dict(search=name, number=r['legislationNumber'], introduced=r['introductionDate'][:10], act=r.get('actNumber'), title=r['title']))
    act = json.loads((M / 'lims-samu-first-response-1.json').read_text())['searchResults']['results'][0]
    enrolled = ' '.join(re.sub(r'<[^>]+>', '', s) for h in act['documentHighlightValues'] for s in h['item3'])
    retrieved = json.loads((M / 'manifest.json').read_text())['retrieved_utc'][:10]
    (EVID / 'council.json').write_text(json.dumps(dict(
        source='https://lims.dccouncil.gov/api/Search/SearchResult', retrieved=retrieved,
        rule='Document search for each quoted contract number. A record counts only when its title or returned text excerpt contains the exact number.',
        by_contract=council, name_searches=named,
        samu_2023_act=dict(number=act['legislationNumber'], act=act['actNumber'], introduced=act['introductionDate'][:10], enrolled_excerpt=re.sub(r'\s+', ' ', enrolled).strip())), indent=1) + '\n')
    print('froze', len(keep), 'orders,', len(sp), 'SAMU vouchers,', len(council), 'contract numbers')


# ---------------------------------------------------------------- analysis

def contract_list_check():
    """The same pile-up test on the city's contract list, where amount and period are the contract's own,
    not a hand-typed field on an order. Each row is one contract period (base or option year)."""
    src = json.loads((ROOT / 'data/evidence/dc-contract-list/contracts.json').read_text())
    council = json.loads((ROOT / 'data/evidence/dc-contract-list/council.json').read_text())['by_contract']
    rows = [dict(zip(src['fields'], r)) for r in src['rows']]
    amt = lambda r: r['amount'] or 0
    band = [r for r in rows if LOW <= amt(r) < HIGH]
    bins = Counter(int(amt(r) // 10_000) * 10_000 for r in band)
    bins = [dict(floor=k, count=bins.get(k, 0)) for k in range(LOW, HIGH, 10_000)]
    base = [b['count'] for b in bins if 800_000 <= b['floor'] < 950_000]
    near = [r for r in band if 990_000 <= amt(r) < LINE]
    common = Counter(amt(r) for r in near).most_common(3)
    # Same baseline with round $10,000 amounts (for example $900,000) taken out of every range, so round ceilings
    # do not drive the comparison.
    unround = lambda rs: [r for r in rs if amt(r) % 10_000]
    base_unround = [sum(1 for r in unround(band) if k <= amt(r) < k + 10_000) for k in range(800_000, 950_000, 10_000)]
    near_unround = unround(near)
    contracts = sorted({r['contract'] for r in near})
    searched = [c for c in contracts if c in council]
    with_record = [c for c in searched if council[c]]
    return dict(source=src['source'], retrieved=src['retrieved'], periods=len(rows), rule='One row per contract period (base or option year); amount as listed',
                near_periods=len(near), near_contracts=len(contracts), exactly_1m=sum(1 for r in band if amt(r) == LINE),
                just_above=sum(1 for r in band if LINE < amt(r) <= 1_010_000), baseline_mean=round(sum(base) / len(base), 1), ratio=round(len(near) / (sum(base) / len(base)), 1),
                common_amounts=[dict(amount=a, periods=n) for a, n in common],
                unround=dict(near=len(near_unround), baseline_mean=round(sum(base_unround) / len(base_unround), 1), ratio=round(len(near_unround) / (sum(base_unround) / len(base_unround)), 1)),
                by_period=dict(Counter(r['period'] for r in near).most_common()), by_agency=[dict(agency=a, periods=n) for a, n in Counter(r['agency'] for r in near).most_common(4)],
                council=dict(contracts_searched=len(searched), with_record=len(with_record), rule='Council lookup from data/evidence/dc-contract-list/council.json; covers only contracts in that search'),
                bins=bins)


def analyze():
    src = json.loads((EVID / 'orders.json').read_text())
    rows = src['rows']
    council = json.loads((EVID / 'council.json').read_text())
    band = [r for r in rows if LOW <= r['POTOTAL'] < HIGH]
    bins = Counter(int(r['POTOTAL'] // 10_000) * 10_000 for r in band)
    bins = [dict(floor=k, count=bins.get(k, 0)) for k in range(LOW, HIGH, 10_000)]
    near = sorted((r for r in band if 990_000 <= r['POTOTAL'] < LINE), key=lambda r: (day(r), r['PONUMBER']))
    exact = [r for r in band if r['POTOTAL'] == LINE]
    above = [r for r in band if LINE < r['POTOTAL'] <= 1_010_000]
    baseline = [b['count'] for b in bins if 800_000 <= b['floor'] < 950_000]
    base_mean = sum(baseline) / len(baseline)

    def council_for(r):
        c = contract_key(r['CONTRACTNUMBER'])
        return c if re.search(r'\d{3}', c) else None

    def order(r):
        c = council_for(r)
        return dict(po=r['PONUMBER'], date=day(r), fiscal_year=r['FISCALYEAR'], vendor=r['SUPPLIER'].strip(), agency=r['AGENCY_ACRONYM'] or r['AGENCYCODE'],
                    agency_name=r['AGENCY_NAME'], amount=str(cents(r['POTOTAL'])), contract=(r['CONTRACTNUMBER'] or '').strip(), title=r['POTITLE'], status=r['STATUS'],
                    council_records=[h['number'] for h in council['by_contract'].get(c, [])] if c else None)

    near_out = [order(r) for r in near]
    numbers = sorted({council_for(r) for r in near if council_for(r)})
    found = [c for c in numbers if council['by_contract'].get(c)]
    amounts = Counter(str(cents(r['POTOTAL'])) for r in near).most_common(4)
    agencies = Counter(r['AGENCY_NAME'] for r in near).most_common(6)
    vendors = defaultdict(list)
    for r in near:
        vendors[(r['SUPPLIER'].strip(), r['AGENCY_NAME'])].append(r)
    repeat = sorted(((k, v) for k, v in vendors.items() if len(v) >= 3), key=lambda x: (-len(x[1]), x[0]))

    samu = sorted((r for r in rows if SAMU in r['SUPPLIER'].upper()), key=lambda r: (day(r), r['PONUMBER']))
    assert {r['AGENCY_NAME'] for r in samu} == {'Department of Human Services'}
    samu_pay = json.loads((EVID / 'samu-payments.json').read_text())['rows']
    assert len({v['voucherNumber'] for v in samu_pay}) == len(samu_pay)
    sp = defaultdict(Decimal)
    for v in samu_pay:
        sp[v['poNumber'].split('-V')[0]] += cents(v['voucherAmount'].replace('$', '').replace(',', ''))
    by_contract = defaultdict(list)
    for r in samu:
        by_contract[(r['CONTRACTNUMBER'] or '').strip()].append(r)
    fy = {}
    for y in ('2024', '2025'):
        a = [r for r in samu if r['FISCALYEAR'] == y]
        fy[y] = dict(orders=len(a), ordered=str(sum(cents(r['POTOTAL']) for r in a)), contract_entries=len({(r['CONTRACTNUMBER'] or '').strip() for r in a}),
                     paid=str(sum(sp.get(r['PONUMBER'].split('-V')[0], Decimal(0)) for r in a)))
    monthly = [r for r in samu if cents(r['POTOTAL']) == Decimal('992874.51')]
    assert len(monthly) == 4 and len({r['CONTRACTNUMBER'] for r in monthly}) == 4
    for r in monthly:
        assert sp[r['PONUMBER']] == Decimal('992874.51')
    big = by_contract['CW119312']
    samu_numbers = sorted({contract_key(r['CONTRACTNUMBER']) for r in samu if re.search(r'\d{3}', contract_key(r['CONTRACTNUMBER']))})
    samu_found = {c: [h for h in council['by_contract'].get(c, []) if 'SAMU' in h['title'].upper()] for c in samu_numbers}
    # No contract number typed on a SAMU order has a Council record. Three orders cite CW103897; the act approved CW103879.
    assert all(not v for v in samu_found.values()), samu_found
    assert 'CW103897' in samu_numbers and 'CW103879' not in samu_numbers
    portal = json.loads((EVID / 'samu-contracts.json').read_text())
    pc = portal['rows']
    assert len({c['contract'] for c in pc}) == len(pc)
    by_number = {c['contract']: c for c in pc}
    later = [c for c in pc if c['start'] >= '2023-10-01']
    annual = by_number['CW113915']
    assert [c['contract'] for c in pc if c['council_records']] == ['CW103879']
    assert all(Decimal(c['amount']) < LINE for c in later if c is not annual) and Decimal(annual['amount']) > LINE
    assert not any(contract_key(r['CONTRACTNUMBER']) == 'CW113915' for r in samu)
    # Orders whose contract field is not in the contract list, matched to a listed contract by identical amount.
    amount_match = []
    for r in samu:
        if contract_key(r['CONTRACTNUMBER']) == 'CW103897':
            same = [c for c in pc if Decimal(c['amount']) == cents(r['POTOTAL'])]
            assert len(same) == 1, r['PONUMBER']
            amount_match.append(dict(po=r['PONUMBER'], contract_field='CW103897', amount=str(cents(r['POTOTAL'])), listed_contract=same[0]['contract'], listed_title=same[0]['title'], start=same[0]['start'], end=same[0]['end']))
    assert len(amount_match) == 3
    contract_list = dict(source=portal['source'], retrieved=portal['retrieved'], supplier_name='SAMU First Response', records=len(pc),
                         from_october_2023=dict(records=len(later), total=str(sum(Decimal(c['amount']) for c in later)), largest_other=str(max(Decimal(c['amount']) for c in later if c is not annual)),
                                                one_month_or_less=sum((datetime.strptime(c['end'], '%Y-%m-%d') - datetime.strptime(c['start'], '%Y-%m-%d')).days <= 31 for c in later),
                                                with_council_record=sum(bool(c['council_records']) for c in later)),
                         cw113915=annual, cw119312=by_number['CW119312'], cw103879=by_number['CW103879'], not_listed_numbers_matched_by_amount=amount_match)
    samu_named = [h for h in council['name_searches'] if h['search'] == 'samu-foundation']
    assert {h['number'] for h in samu_named} == {'B25-0458', 'PR25-0378'}
    excerpt = council['samu_2023_act']['enrolled_excerpt']
    assert '$2,964,514.56' in excerpt and 'March 6, 2023, through September 30, 2023' in excerpt and '1-204.51' in excerpt

    humane = sorted((r for r in rows if HUMANE in r['SUPPLIER'].upper() and r['FISCALYEAR'] == '2023'), key=lambda r: (day(r), r['PONUMBER']))
    letter = [r for r in near if 'letter' in r['POTITLE'].lower()]

    return dict(
        retrieved=council['retrieved'],
        title="Did separate monthly migrant contracts avoid Council review?",
        status='New check of public records. No finding that Council review was avoided.',
        sources=dict(purchase_orders=PASS, law=LAW, review_criteria=CRITERIA, payments=PAYMENTS, council_records='https://lims.dccouncil.gov/'),
        population=src['population'],
        heaping=dict(bins=bins, bin_width=10_000, near_count=len(near), exactly_1m=len(exact), just_above_count=len(above), baseline_mean=round(base_mean, 1),
                     baseline_rule='Average of the fifteen $10,000 ranges from $800,000 to $949,999.99', ratio=round(len(near) / base_mean, 1),
                     near_total=str(sum(cents(r['POTOTAL']) for r in near)), common_amounts=[dict(amount=a, orders=n) for a, n in amounts],
                     by_agency=[dict(agency=a, orders=n) for a, n in agencies], by_year=dict(sorted(Counter(day(r)[:4] for r in near).items())),
                     letter_contract_titles=len(letter), revised_orders=sum(bool(re.search(r'-V\d+$', r['PONUMBER'])) for r in near)),
        council_search=dict(contract_numbers=len(numbers), with_record=len(found), without_record=len(numbers) - len(found),
                            orders_without_usable_number=sum(1 for r in near if not council_for(r)), rule=council['rule']),
        repeat_vendors=[dict(vendor=k[0], agency=k[1], orders=len(v), total=str(sum(cents(r['POTOTAL']) for r in v)), contract_numbers=len({contract_key(r['CONTRACTNUMBER']) for r in v}),
                             letter_contract_titles=sum('letter' in r['POTITLE'].lower() for r in v)) for k, v in repeat],
        samu=dict(vendor='SAMU Foundation (dba SAMU First Response)', agency='Department of Human Services',
                  monthly_orders=[dict(po=r['PONUMBER'], date=day(r), title=r['POTITLE'], contract=r['CONTRACTNUMBER'], amount=str(cents(r['POTOTAL'])), paid=str(sp[r['PONUMBER']])) for r in monthly],
                  fiscal_years=fy,
                  cw119312=dict(orders=len(big), ordered=str(sum(cents(r['POTOTAL']) for r in big)), first=min(day(r) for r in big), last=max(day(r) for r in big),
                                paid=str(sum(sp.get(r['PONUMBER'].split('-V')[0], Decimal(0)) for r in big))),
                  contract_numbers_searched=len(samu_numbers), council_records_by_name=samu_named, contract_list=contract_list, act_2023=council['samu_2023_act'],
                  orders=[dict(po=r['PONUMBER'], date=day(r), fiscal_year=r['FISCALYEAR'], title=r['POTITLE'], contract=(r['CONTRACTNUMBER'] or '').strip(), amount=str(cents(r['POTOTAL'])),
                               paid=str(sp.get(r['PONUMBER'].split('-V')[0], Decimal(0)))) for r in samu]),
        humane_2023=dict(vendor='The Washington Humane Society (Humane Rescue Alliance)', agency='DC Health',
                         orders=[dict(po=r['PONUMBER'], date=day(r), title=r['POTITLE'], contract=r['CONTRACTNUMBER'], amount=str(cents(r['POTOTAL']))) for r in humane],
                         council_records=[h for h in council['name_searches'] if h['search'] == 'humane-rescue-alliance' and h['number'].startswith(('CA25', 'B25', 'PR25'))]),
        near_orders=near_out,
        contract_list=contract_list_check(),
        limitations=[
            'An amount just under $1 million is common when an agency caps a first order, a letter contract or a partial-year payment. It does not show that review was avoided.',
            'The law counts a contract’s spending over 12 months. Purchase orders are funding documents; several orders can belong to one approved contract, and one order can cover part of a contract. The Council must also approve multiyear contracts and option years that pass the line.',
            'The count just above $1 million is not a like-for-like baseline. Round ceilings attract amounts, and a contract above the line can be funded through several smaller orders.',
            f'Order dates are corrected for a fault in the layer: its timestamps carry the Eastern time offset twice, so as published they run four or five hours late. Each timestamp is moved back by the offset once more, which puts the busiest hours at 8 a.m. to 5 p.m. The correction moves {sum(day(r) != published_day(r) for r in near)} of the {len(near)} orders here to the previous day.',
            'The contract field in purchase-order records is typed by hand. It includes entries such as “TBD” and misspelled numbers.',
            'The Council search is a text search of titles and filed documents. A missing match can mean the filing used another number or scanned text that the search cannot read.',
            'This is the current snapshot of the purchase-order file. A revised order can show its revision date and amount instead of the original.',
            'Paid totals come from the city’s public payment search by order number. Cancelled and zero-amount orders are excluded from counts.',
        ],
        next_records=[
            'The contract files for CW115239, CW115321, CW116144 and CW116146, including the reason each month was a separate contract',
            'Any Council transmittal or approval covering CW113915 or the monthly 2024–2025 migrant-services contracts',
            'The contract file for CW113915, including whether any payment was made under it',
            'The emergency or sole-source determinations behind the monthly contracts',
            'For other vendors: the definitized contract and Council filing that followed each letter contract',
        ],
        reproduce='python3 scripts/dc_million_line.py',
    )


# ---------------------------------------------------------------- outputs

def chart(d, wide):
    rows = d['heaping']['bins']
    w, h = (720, 420) if wide else (420, 470)
    left, right, top, bottom = (58, 20, 62, 62) if wide else (46, 14, 92, 70)
    mx = max(r['count'] for r in rows)
    top_tick = (mx // 50 + 1) * 50
    bw = (w - left - right) / len(rows)
    y = lambda v: top + (h - top - bottom) * (1 - v / top_tick)
    bars = []
    for i, r in enumerate(rows):
        hot = r['floor'] == 990_000
        bars.append(f'<rect x="{left + i * bw + 1:.1f}" y="{y(r["count"]):.1f}" width="{bw - 2:.1f}" height="{h - bottom - y(r["count"]):.1f}" fill="{"#275441" if hot else "#a9bcb0"}"><title>${r["floor"]:,}–${r["floor"] + 9_999:,}.99: {r["count"]:,} orders</title></rect>')
    peak = next(r for r in rows if r['floor'] == 990_000)
    px = left + (990_000 - LOW) / 10_000 * bw + bw / 2
    ticks = ''.join(f'<path d="M{left} {y(v):.1f}H{w - right}" stroke="#d4d7d2"/><text x="{left - 6}" y="{y(v) + 4:.1f}" text-anchor="end" font-size="12">{v:,}</text>' for v in range(0, top_tick + 1, 50))
    marks = (800, 900, 1000, 1100, 1200) if wide else (800, 1000, 1200)
    xt = ''.join(f'<text x="{left + (k * 1000 - LOW) / 10_000 * bw:.1f}" y="{h - bottom + 18}" font-size="12" text-anchor="{"end" if k == 1200 else "middle"}">{"$1 million" if k == 1000 else f"${k},000" if k < 1000 else f"${k / 1000:.1f}m"}</text>' for k in marks)
    lx = left + (LINE - LOW) / 10_000 * bw
    line = f'<path d="M{lx:.1f} {top}V{h - bottom}" stroke="#a3472a" stroke-dasharray="4 3"/>'
    label_y = top - 12
    note = (f'<path d="M{px:.1f} {label_y + 4:.1f}V{y(peak["count"]) - 3:.1f}" stroke="#275441"/>'
            f'<text x="{px + 6:.1f}" y="{label_y:.1f}" text-anchor="end" font-size="14" font-weight="bold">$990,000–$999,999.99: {peak["count"]:,} orders</text>')
    t1, t2 = 'Purchase orders by amount, 2022–2025', '$10,000 ranges from $800,000 to $1,199,999.99'
    legend_text = 'Dashed line: contracts above $1 million in 12 months need Council approval.'
    legend = (f'<text x="{left}" y="{h - 12}" font-size="12" fill="#5b625d">{legend_text}</text>' if wide else
              f'<text x="{left}" y="{h - 28}" font-size="12" fill="#5b625d">Dashed line: contracts above $1 million in</text>'
              f'<text x="{left}" y="{h - 12}" font-size="12" fill="#5b625d">12 months need Council approval.</text>')
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-labelledby="t d">
<title id="t">{t1}</title>
<desc id="d">Counts of DC purchase orders in $10,000 ranges. The range from $990,000 to $999,999.99 has {peak["count"]} orders, several times its neighbors. Counts fall sharply above $1 million.</desc>
<rect width="{w}" height="{h}" fill="#fafbf9"/>
<g font-family="Arial, sans-serif" fill="#202822">
<text x="{left}" y="28" font-size="{19 if wide else 17}">{t1}</text>
<text x="{left}" y="48" font-size="13" fill="#5b625d">{t2}</text>
{ticks}
{''.join(bars)}
{line}
{note}
{xt}
{legend}
</g></svg>
'''


def table(head, body):
    return '<div class="connection"><table><thead><tr>' + ''.join(f'<th>{e(c)}</th>' for c in head) + '</tr></thead><tbody>' + ''.join('<tr>' + ''.join(f'<td>{c}</td>' for c in row) + '</tr>' for row in body) + '</tbody></table></div>'


def long_date(s):
    t = datetime.strptime(s, '%Y-%m-%d')
    return f'{t.day} {t.strftime("%B %Y")}'


def page(d):
    cx_path = DOCS / 'data/dc-million-council-catalog-crosscheck.json'
    catalog_note = ''
    if cx_path.exists():
        cx = json.loads(cx_path.read_text())
        found = [r for r in cx['rows'] if r.get('matched_filings')]
        if 'finding' in cx and len(found) == 2:
            catalog_note = (f"For {cx['orders_with_candidate_filing']} of the orders with no match, the Council's contract list has a filing naming the same vendor within about 13 months. "
                            f"We read each of those filings: only two cover the order itself, Blue Skye Construction's on-call repair contract (<a href='{LIMS}CA25-1055'>CA25-1055</a>) and a $990,000 Winmar letter contract that reached the Council inside a larger roof contract (<a href='{LIMS}CA25-0571'>CA25-0571</a>). "
                            f"The rest are other contracts with the same vendor (<a href=\"data/dc-million-council-catalog-crosscheck.json\">details</a>).")
    hp, s, cs = d['heaping'], d['samu'], d['council_search']
    f24, f25, big = s['fiscal_years']['2024'], s['fiscal_years']['2025'], s['cw119312']
    m = lambda x: money(x, 0)
    millions = lambda x: f'${Decimal(x) / 1_000_000:.1f}m'
    lims = lambda n: f'<a href="{LIMS}{e(n)}">{e(n)}</a>'
    monthly = table(['Contract', 'Amount', 'Order title'],
                    [[e(o['contract']), money(o['amount']), e(o['title']) + f' ({e(o["po"])})'] for o in s['monthly_orders']])
    samu_all = table(['Ordered', 'Order', 'Order title', 'Contract field', 'Amount', 'Paid'],
                     [[o['date'], e(o['po']), e(o['title']), e(o['contract']), money(o['amount']), money(o['paid'])] for o in s['orders'] if o['fiscal_year'] in ('2024', '2025')])
    repeat = table(['Vendor', 'Agency', 'Orders', 'Contract numbers', 'Titles saying “letter”'],
                   [[e(r['vendor']), e(r['agency']), r['orders'], r['contract_numbers'], r['letter_contract_titles']] for r in d['repeat_vendors']])
    cl = s['contract_list']
    late, annual, aug = cl['from_october_2023'], cl['cw113915'], cl['cw119312']
    contract_rows = table(['Contract', 'Title in the contract list', 'Start', 'End', 'Amount', 'Council record'],
                          [[e(c['contract']), e(c['title']), c['start'], c['end'], money(c['amount']), ', '.join(lims(h['number']) for h in c['council_records']) or 'None found']
                           for c in json.loads((EVID / 'samu-contracts.json').read_text())['rows']])
    matched = '; '.join(f"{e(x['po'])} equals {e(x['listed_contract'])} ({e(x['listed_title'])})" for x in cl['not_listed_numbers_matched_by_amount'])
    hum = d['humane_2023']
    hum_rows = table(['Ordered', 'Order title', 'Contract', 'Amount'], [[o['date'], e(o['title']), e(o['contract']), money(o['amount'])] for o in hum['orders']])
    hum_ca = next(h for h in hum['council_records'] if h['number'] == 'CA25-0055')
    all_rows = table(['Ordered', 'Vendor', 'Agency', 'Amount', 'Contract field', 'Council record'],
                     [[o['date'], e(o['vendor']), e(o['agency']), money(o['amount']), e(o['contract']),
                       '—' if o['council_records'] is None else (lims(o['council_records'][0]) + (f' +{len(o["council_records"]) - 1}' if len(o['council_records']) > 1 else '') if o['council_records'] else 'None found')] for o in d['near_orders']])
    amounts = ', '.join(f'{money(a["amount"], 0)} ({a["orders"]})' for a in hp['common_amounts'][:2])
    agencies = '; '.join(f'{e(a["agency"])} {a["orders"]}' for a in hp['by_agency'][:3])
    checked = long_date(d['retrieved'])
    cl2 = d['contract_list']
    cl_amounts = ', '.join(f"{money(a['amount'], 0)} ({a['periods']})" for a in cl2['common_amounts'])
    cl_agencies = '; '.join(f"{e(a['agency'])} {a['periods']}" for a in cl2['by_agency'])
    cc = cl2['council']
    cl_council = (f"The Council lookup covers {cc['contracts_searched']} of these {cl2['near_contracts']} contracts; {cc['with_record']} have a filing that names the number." if cc['contracts_searched'] else 'These contracts were not in the Council lookup.')
    head = '''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{title} — Science Sleuth</title><meta name="description" content="Four contracts for consecutive months of SAMU migrant services were each $992,874.51. That repeated service is the concern to investigate; a citywide pile-up below $1 million cannot establish avoided review. The published records still do not explain why the work was contracted month by month."><link rel="stylesheet" href="style.css?v=7"><link rel="stylesheet" href="case.css"><link rel="stylesheet" href="dc-review.css?v=4"><link rel="stylesheet" href="navigation.css?v=1"></head><body>
<header class="site-header"><h1><a href="./">Science Sleuth</a></h1><details class="site-menu"><summary>Menu</summary><nav aria-label="Main menu"><a href="./">All investigations</a><a href="dc-review.html">DC spending</a><a href="./?category=science">Space & environment</a><a href="shredded.html">Document reconstruction</a><a href="ppp.html">Pandemic business loans</a><a href="federal.html">Federal contracts</a><a href="dc-archive.html">Search DC records</a></nav></details></header>
<main class="case">
<p class="category">DC spending · Council review of large contracts</p>
'''.format(title=e(d['title']))
    body = f'''<h2>{e(d['title'])}</h2>
<p>Four contracts for consecutive months of SAMU migrant services were each $992,874.51. That repeated service is the concern to investigate; a citywide pile-up below $1 million cannot establish avoided review. The published records still do not explain why the work was contracted month by month.</p>
<p>DC law requires the Council to approve any contract that spends more than $1 million in 12 months. The test applies to a contract, not to a single purchase order. In purchase-order records for 2022–2025, {hp['near_count']} orders fall between $990,000 and $999,999.99. Only {hp['just_above_count']} fall in the $10,000 above the line, and {hp['exactly_1m']} are exactly $1 million.</p>
<figure><picture><source media="(max-width: 600px)" srcset="assets/dc-million-line-mobile.svg"><img src="assets/dc-million-line.svg" alt="Bar chart of purchase orders in $10,000 ranges. Ranges from $800,000 to $950,000 hold about {hp['baseline_mean']:.0f} orders each; $990,000 to $999,999.99 holds {hp['near_count']}. Ranges above $1 million hold far fewer."></picture><figcaption>The bar just above the line includes the {hp['exactly_1m']} orders of exactly $1 million. <a href="data/dc-million-line.json">Counts</a> from the <a href="{PASS}">city's purchase-order records</a>; the rule is <a href="{LAW}">DC Code § 1-204.51(b)</a>.</figcaption></figure>
<p><strong>New check.</strong> Most of these orders have an ordinary explanation. A letter contract lets work start before final terms are set, and <a href="{CRITERIA}">the law</a> lets the Council approve it later with the final contract; {hp['letter_contract_titles']} order titles say “letter contract”. The most common amounts are {amounts}. An order just under the line does not show that review was avoided.</p>
<h3>Why did one vendor get four monthly contracts at $992,874.51?</h3>
<p>SAMU First Response is a nonprofit that ran reception and shelter services for migrants arriving in DC, for the Department of Human Services (DHS). Its services for January, February, March and April 2024 were bought under four separate contract numbers, each for the same amount, $7,125.49 under the line. All four were paid in full.</p>
{monthly}
<p>In fiscal year 2024, DHS placed {f24['orders']} orders with SAMU totaling {millions(f24['ordered'])}, under {f24['contract_entries']} different contract entries. No order reached $1 million. In fiscal year 2025 it placed {f25['orders']} more, totaling {millions(f25['ordered'])}; across the two years, {big['orders']} orders ({millions(big['ordered'])}) cite one contract number, CW119312. The city's <a href="{CONTRACTS}">contract list</a> shows CW119312 as a one-month contract for August 2024 ({m(aug['amount'])}) and gives later months their own numbers, so the repeated number may be one entry reused in the order field rather than one {millions(big['ordered'])} contract.</p>
<p>The contract list has {late['records']} SAMU contracts that start in October 2023 or later, {millions(late['total'])} in all. {late['one_month_or_less']} of them cover one month or less, and all but one are under $1 million; the largest of those is {money(late['largest_other'])}. The exception is {e(annual['contract'])}, “{e(annual['title'])}”, listed at {money(annual['amount'])} for {long_date(annual['start'])} to {long_date(annual['end'])}. No purchase order cites that number.</p>
<p>The Council approved one SAMU contract, after the fact. An emergency act in September 2023 ({lims('B25-0458')}) approved contract CW103879 and payment of up to $2,964,514.56 for services from 6 March to 30 September 2023. Our search of Council records found no filing that names SAMU after that, and none containing any of the {s['contract_numbers_searched']} contract numbers on its orders or the {late['records']} later numbers in the contract list.</p>
<p><strong>What this does not show.</strong> We have not read the contracts, so we do not know why each month was bought separately, whether the purchases were emergency procurements, or whether {e(annual['contract'])} was ever used. The 2022 <a href="{MIGRANT_LAW}">migrant-services law</a> let the Mayor buy these services without the usual contracting procedures, but it said it did not override the Home Rule Act, where the $1 million rule sits, and that section ended with the 2022 emergency act; the 2023 and 2024 extensions have no contracting section. A Council filing may exist under a number or name our search missed. No audit or official finding about these contracts was located. The amount range itself is a known screen: the DC inspector general’s <a href="https://www.oig.dc.gov/sites/default/files/Reports/OIG%20Final%20Report%20No.%2021-1-29MA%20--%20FY%202022%20Procurement%20Risk%20Assessment.pdf#page=48">2022 procurement risk assessment</a> (PDF page 48) ran a citywide “contract stringing” test on orders between $900,000 and $1 million.</p>
<details><summary>All SAMU migrant-services orders, fiscal years 2024–2025</summary>{samu_all}<p class="small">Paid amounts are from the city's <a href="{PAYMENTS}">payment search</a>. The contract field is typed by hand; “TBD” and “CW11932” are as entered. Three orders cite CW103897, which is not in the contract list; each has the same amount as a listed contract: {matched}. Fiscal year 2024 orders were paid {money(f24['paid'])}; fiscal year 2025 orders, {money(f25['paid'])}.</p></details>
<details><summary>All {cl['records']} SAMU contracts in the city's contract list</summary>{contract_rows}<p class="small">From the <a href="{CONTRACTS}">contract search</a> of the Office of Contracting and Procurement for the supplier name “{e(cl['supplier_name'])}”, read on {long_date(cl['retrieved'])}. Dates and amounts are as listed; two end dates in 2025 look like typing errors. The Council column is a search for each contract number.</p></details>
<details><summary>The same test on the city's contract list</summary><p>The purchase-order contract field is typed by hand, so we repeated the count on the <a href="{CONTRACTS}">contract list</a>, where each row is one contract period with its own amount. Of {cl2['periods']:,} periods, {cl2['near_periods']} ({cl2['near_contracts']} contracts) are priced from $990,000 to $999,999.99, {cl2['ratio']:.1f} times the average $10,000 range from $800,000 to $949,999.99 ({cl2['baseline_mean']:.0f}). {cl2['exactly_1m']} are exactly $1 million and {cl2['just_above']} fall in the $10,000 above. The most common amounts are {cl_amounts}. Leaving out amounts in round $10,000s from every range, {cl2['unround']['near']} periods remain just under the line, {cl2['unround']['ratio']:.1f} times the average ({cl2['unround']['baseline_mean']:.0f}). Largest agencies: {cl_agencies}. Each option year is its own period, and the law counts spending per 12 months, so a series of option years each under $1 million is ordinary. {cl_council}</p></details>
<details><summary>Council records for the other orders</summary><p>The {hp['near_count']} orders cite {cs['contract_numbers']} usable contract numbers. A search of Council records found a filing that contains {cs['with_record']} of them and none for the other {cs['without_record']}. The search reads titles and filed text, so a missing match is a question, not a finding. {catalog_note}</p><p>Largest buyers: {agencies}. Vendors with three or more orders in this range:</p>{repeat}</details>
<details><summary>Two $990,000 emergency contracts for the animal shelter</summary><p>The Humane Rescue Alliance runs DC's animal shelter for DC Health. In early 2023 it received two orders of exactly $990,000 under two contract numbers, one titled “2nd Emergency Contract”. A proposed contract with the alliance was sent to the Council on {long_date(hum_ca['introduced'])} ({lims('CA25-0055')}), between the two orders. The DC Auditor later <a href="dc-review.html#reports">questioned shelter costs outside the contract</a>; that audit is a separate matter.</p>{hum_rows}</details>
<details><summary>All {hp['near_count']} orders from $990,000 to $999,999.99</summary>{all_rows}<p class="small">“None found” means the Council search returned no record containing that contract number. “—” means the contract field holds no usable number.</p></details>
<details><summary>Records that would settle the question</summary><ul>{''.join(f'<li>{e(x)}</li>' for x in d['next_records'])}</ul></details>
<details><summary>Method, limits and sources</summary><p>Orders come from the unfiltered 2022–2025 download of the <a href="{PASS}">purchase-order layer</a> already used on this site ({d['population']['counted_orders']:,} orders after removing cancelled and zero-amount rows). The baseline is the average of the fifteen $10,000 ranges from $800,000 to $949,999.99 ({hp['baseline_mean']:.0f} orders); the range just under the line holds {hp['ratio']:.1f} times that. SAMU payments were searched by supplier name in the city's <a href="{PAYMENTS}">payment records</a>. Council records were searched in the <a href="https://lims.dccouncil.gov/">Legislative Information Management System</a> for each quoted contract number; a record counts only when its title or returned text contains the exact number.</p><ul>{''.join(f'<li>{e(x)}</li>' for x in d['limitations'])}</ul><p>This page was drafted with an AI assistant (Claude). Every figure on it is computed by the reproduction script from the frozen inputs, not typed by hand.</p><p><a href="data/dc-million-line.json">Results file</a> · <a href="https://github.com/pranava0x0/sciencesleuth/tree/main/data/evidence/dc-million-line">Frozen inputs</a> · <a href="https://github.com/pranava0x0/sciencesleuth/blob/main/scripts/dc_million_line.py">Reproduction code</a></p></details>
<p><a href="dc-review.html">← DC spending investigations</a></p>
</main><footer><a href="./">Science Sleuth</a><span>Data checked {checked}</span></footer><script src="navigation.js?v=1"></script></body></html>
'''
    return head + body


def main():
    if '--freeze' in sys.argv:
        freeze()
    d = analyze()
    (DOCS / 'data/dc-million-line.json').write_text(json.dumps(d, indent=1, ensure_ascii=False) + '\n')
    (DOCS / 'assets/dc-million-line.svg').write_text(chart(d, True))
    (DOCS / 'assets/dc-million-line-mobile.svg').write_text(chart(d, False))
    (DOCS / 'dc-million-line.html').write_text(page(d))
    hp = d['heaping']
    print(f"{hp['near_count']} orders just under $1m; {hp['exactly_1m']} exact; {hp['just_above_count']} just above; ratio {hp['ratio']}")
    print('council', d['council_search'])
    print('samu', d['samu']['fiscal_years'], d['samu']['cw119312'])


if __name__ == '__main__':
    main()
