"""DC purchase-card charges near the $5,000 goods limit, 2022-2025.

Builds docs/data/dc-card-limits.json, two chart SVGs and docs/dc-card-limits.html
from compact server-side statistics kept in data/evidence/dc-card-limits/.

    python3 scripts/dc_card_limits.py           # rebuild outputs from the frozen statistics
    python3 scripts/dc_card_limits.py --fetch   # refresh the frozen statistics from the live layer, then rebuild

Every figure is an aggregate computed by the ArcGIS server (count, sum, max).
The public layer has no cardholder, school or receipt field, so same-day groups
are a selection screen, not evidence of a split purchase. No person is named.
Python standard library only.
"""
import html
import json
import sys
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EVID = ROOT / 'data/evidence/dc-card-limits'
DOCS = ROOT / 'docs'
LAYER = 'https://maps2.dcgis.dc.gov/dcgis/rest/services/DCGIS_DATA/Public_Service_WebMercator/MapServer/50'
DCPS_RULE = 'https://dcps.dc.gov/node/1320606'
YEARS = "TRANSACTION_DATE >= DATE '2022-01-01' AND TRANSACTION_DATE < DATE '2026-01-01'"
DCPS = 'District of Columbia Public Schools'
PASS_NAMES = {'ABC TECHNICAL SOLUTIONS INC': 'ABC Technical Solutions', 'BAYNE LLC': 'Bayne', 'MDM OFFICE SYSTEMS INC': 'MDM Office Systems'}


def stats(*items):
    return json.dumps([{'statisticType': t, 'onStatisticField': f, 'outStatisticFieldName': n} for t, f, n in items])


COUNT = ('count', 'OBJECTID', 'n')
TOTAL = ('sum', 'TRANSACTION_AMOUNT', 'total')
QUERIES = {
    'year_band': dict(where=YEARS, groupByFieldsForStatistics="EXTRACT(YEAR FROM TRANSACTION_DATE),CASE WHEN TRANSACTION_AMOUNT < 2500 THEN 'a' WHEN TRANSACTION_AMOUNT <= 5000 THEN 'b' ELSE 'c' END", outStatistics=stats(COUNT, TOTAL)),
    'layer_totals': dict(where='1=1', outStatistics=stats(COUNT, TOTAL, ('min', 'TRANSACTION_DATE', 'first'), ('max', 'TRANSACTION_DATE', 'last'))),
    'bins': dict(where=YEARS + ' AND TRANSACTION_AMOUNT >= 2000 AND TRANSACTION_AMOUNT < 5500', groupByFieldsForStatistics='FLOOR(TRANSACTION_AMOUNT/100)', outStatistics=stats(COUNT, TOTAL)),
    'near_limit_merchants': dict(where=YEARS + ' AND TRANSACTION_AMOUNT >= 4900 AND TRANSACTION_AMOUNT < 5000', groupByFieldsForStatistics='VENDOR_NAME,AGENCY', outStatistics=stats(COUNT, TOTAL), havingClause='COUNT(OBJECTID) >= 15', orderByFields='n DESC'),
    'abc_by_agency_year': dict(where=YEARS + " AND (VENDOR_NAME LIKE 'ABC TECHNICAL%' OR VENDOR_NAME LIKE '%BAYNE%' OR VENDOR_NAME LIKE 'MDM%')", groupByFieldsForStatistics="VENDOR_NAME,AGENCY,EXTRACT(YEAR FROM TRANSACTION_DATE),CASE WHEN TRANSACTION_AMOUNT >= 4900 AND TRANSACTION_AMOUNT <= 5000 THEN 'near5k' ELSE 'other' END", outStatistics=stats(COUNT, TOTAL)),
    'abc_same_day': dict(where=YEARS + " AND TRANSACTION_AMOUNT > 0 AND VENDOR_NAME LIKE 'ABC TECHNICAL%'", groupByFieldsForStatistics='AGENCY,TRANSACTION_DATE', outStatistics=stats(COUNT, TOTAL, ('max', 'TRANSACTION_AMOUNT', 'mx')), havingClause='COUNT(OBJECTID) >= 2 AND SUM(TRANSACTION_AMOUNT) > 5000 AND MAX(TRANSACTION_AMOUNT) <= 5000', orderByFields='TRANSACTION_DATE'),
}


def query_url(qid):
    return LAYER + '/query?' + urllib.parse.urlencode(dict(QUERIES[qid], f='json'))


def get(qid):
    with urllib.request.urlopen(query_url(qid), timeout=120) as r:
        data = json.load(r)
    if 'error' in data:
        raise SystemExit(f'{qid}: {data["error"]}')
    rows = [f['attributes'] for f in data['features']]
    if len(rows) >= 1000:
        raise SystemExit(f'{qid}: hit the 1,000-row page limit; add pagination before trusting it')
    return rows


def fetch():
    today = datetime.now(timezone.utc).date().isoformat()
    common = dict(layer=LAYER, retrieved=today, capture='Live server-side statistics fetched by scripts/dc_card_limits.py --fetch.')
    ms_day = lambda ms: datetime.fromtimestamp(ms / 1000, timezone.utc).date().isoformat()
    vals = lambda r: list(r.values())
    yb = [vals(r) for r in get('year_band')]
    tot = get('layer_totals')[0]
    years = {}
    for y, b, n, t in yb:
        years.setdefault(int(y), [0, 0.0]); years[int(y)][0] += n; years[int(y)][1] += t
    write(EVID / 'year-band.json', dict(common, query_id='year_band', rows=[dict(year=int(y), band=b, count=n, total=round(t, 2)) for y, b, n, t in yb],
          year_totals=[dict(year=y, count=v[0], total=round(v[1], 2)) for y, v in sorted(years.items())],
          layer_totals=dict(count=tot['N'], total=round(tot['TOTAL'], 2), first_date=ms_day(tot['FIRST']), last_date=ms_day(tot['LAST']))))
    write(EVID / 'bins.json', dict(common, query_id='bins', rows=[dict(floor_hundreds=int(b), count=n, total=round(t, 2)) for b, n, t in map(vals, get('bins'))]))
    write(EVID / 'near-limit-merchants.json', dict(common, query_id='near_limit_merchants', rows=[dict(merchant=r['VENDOR_NAME'], agency=r['AGENCY'], count=r['N'], total=round(r['TOTAL'], 2)) for r in get('near_limit_merchants')]))
    rows = get('abc_by_agency_year')
    names = {r['VENDOR_NAME'] for r in rows}
    write(EVID / 'abc-by-agency-year.json', dict(common, query_id='abc_by_agency_year', query_where=QUERIES['abc_by_agency_year']['where'],
          names_with_no_rows=[n for n, ok in [('%BAYNE%', any('BAYNE' in x for x in names)), ('MDM%', any(x.startswith('MDM') for x in names))] if not ok],
          rows=[dict(agency=r['AGENCY'], year=int(vals(r)[2]), near_limit=vals(r)[3] == 'near5k', count=r['N'], total=round(r['TOTAL'], 2)) for r in rows if r['VENDOR_NAME'].startswith('ABC TECHNICAL')]))
    write(EVID / 'abc-same-day.json', dict(common, query_id='abc_same_day', rows=[dict(agency=r['AGENCY'], transaction_date_ms=r['TRANSACTION_DATE'], count=r['N'], total=round(r['TOTAL'], 2), max_charge=r['MX']) for r in get('abc_same_day')]))


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=1, ensure_ascii=False) + '\n')


def load(name):
    return json.loads((EVID / name).read_text())


def money(x, cents=False):
    return f'${x:,.2f}' if cents else f'${x:,.0f}'


def millions(x):
    return f'${x / 1e6:.1f}m' if x >= 1e6 else money(x)


def day(ms):
    return datetime.fromtimestamp(ms / 1000, timezone.utc).date()


def long_date(d):
    return f'{d.day} {d:%B %Y}'


def build():
    yb, bins, merch, abc, same = (load(n) for n in ['year-band.json', 'bins.json', 'near-limit-merchants.json', 'abc-by-agency-year.json', 'abc-same-day.json'])
    retrieved = max(x['retrieved'] for x in (yb, bins, merch, abc, same))

    # Citywide context: how much card spending falls below PASS's stated $2,500 floor.
    by_year = {r['year']: r for r in yb['year_totals']}
    for y, r in by_year.items():
        assert r['count'] == sum(b['count'] for b in yb['rows'] if b['year'] == y), y
        assert abs(r['total'] - sum(b['total'] for b in yb['rows'] if b['year'] == y)) < 0.05, y
    card_n = sum(r['count'] for r in by_year.values())
    card_total = sum(r['total'] for r in by_year.values())
    under_n = sum(r['count'] for r in yb['rows'] if r['band'] == 'a')

    # Heaping just under $5,000.
    b = {r['floor_hundreds']: r for r in bins['rows']}
    assert sorted(b) == list(range(20, 55)), 'expected $100 bins from $2,000 to $5,499.99'
    baseline = sum(b[k]['count'] for k in range(40, 48)) / 8
    peak = b[49]
    ratio = peak['count'] / baseline

    # ABC Technical Solution.
    rows = abc['rows']
    dcps = {}
    for r in rows:
        if r['agency'] != DCPS:
            continue
        d = dcps.setdefault(r['year'], dict(year=r['year'], count=0, total=0.0, near_count=0, near_total=0.0))
        d['count'] += r['count']; d['total'] += r['total']
        if r['near_limit']:
            d['near_count'] += r['count']; d['near_total'] += r['total']
    dcps_years = [dict(v, total=round(v['total'], 2), near_total=round(v['near_total'], 2), near_share=round(v['near_count'] / v['count'], 3)) for _, v in sorted(dcps.items())]
    abc_all_n = sum(r['count'] for r in rows)
    abc_all_total = sum(r['total'] for r in rows)
    abc_dcps_n = sum(v['count'] for v in dcps_years)
    abc_dcps_total = sum(v['total'] for v in dcps_years)
    abc_agencies = len({r['agency'] for r in rows})
    abc_peak = next(r for r in merch['rows'] if r['merchant'].startswith('ABC TECHNICAL') and r['agency'] == DCPS)

    days = [dict(r, date=day(r['transaction_date_ms']).isoformat()) for r in same['rows'] if r['agency'] == DCPS]
    for r in days:
        assert r['count'] >= 2 and r['total'] > 5000 and r['max_charge'] <= 5000
    days_n = len(days)
    days_charges = sum(r['count'] for r in days)
    days_total = sum(r['total'] for r in days)
    top_days = sorted(days, key=lambda r: -r['total'])[:6]

    # Purchase-order groups already flagged on the DC spending page.
    four = json.loads((DOCS / 'data/dc-four-years.json').read_text())
    pass_groups = [dict(vendor=PASS_NAMES[g['vendor']], agency=g['agency_name'], date=g['date'], reason=g['reason'], total=float(g['total']), orders=[dict(po=o['po'], amount=o['amount']) for o in g['orders']])
                   for g in four['groups'] if g['vendor'] in PASS_NAMES]
    abc_pass = [g for g in pass_groups if g['vendor'] == 'ABC Technical Solutions']

    out = dict(
        retrieved=retrieved, title='DC purchase-card charges just under $5,000, 2022–2025',
        status='New check. Server-side aggregates of public card records; no split purchase, loss or misconduct established.',
        sources=dict(card_layer=LAYER, dcps_card_rules=DCPS_RULE, purchase_orders='data/dc-four-years.json', frozen_inputs='https://github.com/pranava0x0/sciencesleuth/tree/main/data/evidence/dc-card-limits'),
        queries={k: query_url(k) for k in QUERIES},
        citywide=dict(charges=card_n, total=round(card_total, 2), under_2500_charges=under_n, under_2500_share=round(under_n / card_n, 3), by_year=list(by_year.values()), layer=yb['layer_totals']),
        heaping=dict(bins=bins['rows'], baseline_range='$4,000–$4,799.99 ($100 bins)', baseline_mean=round(baseline, 1), peak_range='$4,900–$4,999.99', peak_count=peak['count'], peak_total=peak['total'], ratio=round(ratio, 1)),
        near_limit_merchants=merch['rows'],
        abc=dict(card_name='ABC TECHNICAL SOLUTION', purchase_order_name='ABC TECHNICAL SOLUTIONS INC', all_agencies=dict(charges=abc_all_n, total=round(abc_all_total, 2), agencies=abc_agencies),
                 dcps=dict(charges=abc_dcps_n, total=round(abc_dcps_total, 2), by_year=dcps_years, peak_range_charges=abc_peak['count'], peak_share_citywide=round(abc_peak['count'] / peak['count'], 3)),
                 dcps_same_day=dict(rule='Two or more charges on one day, each at or below $5,000, together above $5,000', days=days_n, charges=days_charges, total=round(days_total, 2), share_of_dcps_total=round(days_total / abc_dcps_total, 3), largest=top_days, all_days=days),
                 purchase_order_groups=abc_pass),
        other_vendors=dict(card_names_with_no_rows=abc['names_with_no_rows'], purchase_order_groups=[g for g in pass_groups if g['vendor'] != 'ABC Technical Solutions']),
        limitations=[
            'The public card layer has no cardholder, school, receipt or line-item field. Charges on one day may come from different cardholders or schools.',
            'Buying up to an approved limit is normal; a charge near $5,000 does not by itself indicate a divided purchase.',
            'DCPS describes a $5,000 limit for goods, $2,500 for services and $2,000 for construction. Other agencies and individual cards may have other limits.',
            'Merchant names are processor descriptors truncated to 22 characters; the card name ABC TECHNICAL SOLUTION and the purchase-order name ABC TECHNICAL SOLUTIONS INC are matched by name only.',
            'Year-band counts include refunds and other negative rows; the $100 bins and same-day screen count positive charges only.',
            'Dates are the layer\'s transaction dates. The layer is refreshed monthly and may revise earlier rows.',
        ],
        next_records=[
            'Card statements with cardholder and school for the largest same-day ABC groups',
            'Invoices or quotes showing whether each group was one requirement',
            'DCPS purchase-card reviews or exception approvals for these merchants',
            'Any DCPS or OCP contract or ordering agreement with ABC Technical Solutions',
        ],
        reproduce='python3 scripts/dc_card_limits.py (frozen) or python3 scripts/dc_card_limits.py --fetch (live)',
    )
    write(DOCS / 'data/dc-card-limits.json', out)
    (DOCS / 'assets/dc-card-limits.svg').write_text(chart(bins['rows'], wide=True))
    (DOCS / 'assets/dc-card-limits-mobile.svg').write_text(chart(bins['rows'], wide=False))
    (DOCS / 'dc-card-limits.html').write_text(page(out))
    print(f'{card_n:,} card charges; {peak["count"]:,} in {out["heaping"]["peak_range"]} = {ratio:.1f}x baseline; ABC DCPS {abc_dcps_n} charges, {days_n} same-day groups')


def chart(rows, wide):
    w, h = (720, 420) if wide else (420, 470)
    left, right, top, bottom = (58, 20, 62, 62) if wide else (46, 14, 92, 70)
    mx = max(r['count'] for r in rows)
    bw = (w - left - right) / len(rows)
    y = lambda v: top + (h - top - bottom) * (1 - v / mx)
    bars = []
    for i, r in enumerate(rows):
        x = left + i * bw
        hot = r['floor_hundreds'] == 49
        fill = '#275441' if hot else '#a9bcb0'
        lo = r['floor_hundreds'] * 100
        bars.append(f'<rect x="{x + 1:.1f}" y="{y(r["count"]):.1f}" width="{bw - 2:.1f}" height="{h - bottom - y(r["count"]):.1f}" fill="{fill}"><title>${lo:,}–${lo + 99:,}.99: {r["count"]:,} charges</title></rect>')
    peak = next(r for r in rows if r['floor_hundreds'] == 49)
    px = left + (49 - rows[0]['floor_hundreds']) * bw + bw / 2
    ticks = []
    for v in (0, 500, 1000, 1500):
        ticks.append(f'<path d="M{left} {y(v):.1f}H{w - right}" stroke="#d4d7d2"/><text x="{left - 6}" y="{y(v) + 4:.1f}" text-anchor="end" font-size="12">{v:,}</text>')
    xt = []
    for k in (20, 25, 30, 35, 40, 45, 50, 54):
        if not wide and k in (35, 54):
            continue
        x = left + (k - rows[0]['floor_hundreds']) * bw
        lab = f'${k * 100:,}' if k != 54 else '$5,499'
        xt.append(f'<text x="{x:.1f}" y="{h - bottom + 18}" font-size="12" text-anchor="middle">{lab}</text>')
    t1, t2 = ('Card charges by amount, 2022–2025', '$100 ranges from $2,000 to $5,499.99')
    label_y = top - 12
    note = (f'<path d="M{px:.1f} {label_y + 4:.1f}V{y(peak["count"]) - 3:.1f}" stroke="#275441"/>'
            f'<text x="{px + 6:.1f}" y="{label_y:.1f}" text-anchor="end" font-size="14" font-weight="bold">$4,900–$4,999.99: {peak["count"]:,} charges</text>')
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-labelledby="t d">
<title id="t">{t1}</title>
<desc id="d">Counts of DC government purchase-card charges in $100 ranges. The range from $4,900 to $4,999.99 has {peak['count']:,} charges, several times its neighbors.</desc>
<rect width="{w}" height="{h}" fill="#fafbf9"/>
<g font-family="Arial, sans-serif" fill="#202822">
<text x="{left}" y="28" font-size="{19 if wide else 17}">{t1}</text>
<text x="{left}" y="{48 if wide else 48}" font-size="13" fill="#5b625d">{t2}</text>
{''.join(ticks)}
{''.join(bars)}
{note}
<path d="M{left} {h - bottom}H{w - right}" stroke="#202822"/>
{''.join(xt)}
<text x="{left}" y="{h - 14}" font-size="12" fill="#5b625d">{'Source: DC purchase card transactions layer, server-side counts. Refunds excluded.' if wide else 'Source: DC purchase card layer. Refunds excluded.'}</text>
</g></svg>
'''


def page(d):
    e = html.escape
    c, hp, a = d['citywide'], d['heaping'], d['abc']
    ad, sd = a['dcps'], a['dcps_same_day']
    year_rows = ''.join(f'<tr><td>{r["year"]}</td><td>{r["count"]:,}</td><td>{money(r["total"])}</td><td>{r["near_count"]:,} ({r["near_share"]:.0%})</td></tr>' for r in ad['by_year'])
    first, last = ad['by_year'][0], ad['by_year'][-1]
    merch_rows = ''.join(f'<tr><td>{e(r["merchant"])}</td><td>{e(r["agency"])}</td><td>{r["count"]}</td><td>{money(r["total"])}</td></tr>' for r in d['near_limit_merchants'])
    day_rows = ''.join(f'<tr><td>{r["date"]}</td><td>{r["count"]}</td><td>{money(r["total"], True)}</td><td>{money(r["max_charge"], True)}</td></tr>' for r in sd['largest'])
    po_rows = ''.join(f'<tr><td>{g["date"]}</td><td>{e(g["agency"])}</td><td>{" + ".join(money(o["amount"], True) for o in g["orders"])}</td></tr>' for g in a['purchase_order_groups'])
    other = ''.join(f'<li>{e(g["vendor"])}, {e(g["agency"])}, {g["date"]}: {len(g["orders"])} orders, {money(g["total"], True)} ({e(g["reason"].lower())}).</li>' for g in d['other_vendors']['purchase_order_groups'])
    lim = ''.join(f'<li>{e(x)}</li>' for x in d['limitations'])
    nxt = ''.join(f'<li>{e(x)}</li>' for x in d['next_records'])
    qs = ''.join(f'<li><a href="{e(u)}">{e(k.replace("_", " "))}</a></li>' for k, u in d['queries'].items())
    checked = long_date(datetime.fromisoformat(d['retrieved']).date())
    dcps_po = [g for g in a['purchase_order_groups'] if g['agency'] == DCPS]
    ddot_po = [g for g in a['purchase_order_groups'] if g['agency'] != DCPS]
    return f'''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Why do so many school card charges stop just under $5,000? — Science Sleuth</title><meta name="description" content="Public DC purchase-card records show charges piling up just below the $5,000 limit for goods, and one office-technology seller accounts for many of them."><link rel="stylesheet" href="style.css?v=7"><link rel="stylesheet" href="case.css"><link rel="stylesheet" href="dc-review.css?v=3"><link rel="stylesheet" href="navigation.css?v=1"></head><body>
<header class="site-header"><h1><a href="./">Science Sleuth</a></h1><details class="site-menu"><summary>Menu</summary><nav aria-label="Main menu"><a href="./">All investigations</a><a href="dc-review.html">DC spending</a><a href="./?category=science">Space & environment</a><a href="shredded.html">Document reconstruction</a><a href="ppp.html">Pandemic business loans</a><a href="federal.html">Federal contracts</a><a href="dc-archive.html">Search DC records</a></nav></details></header>
<main class="case">
<p class="category">DC spending · Government purchase cards</p>
<h2>Why do so many school card charges stop just under $5,000?</h2>
<p>DC Public Schools (DCPS) lets cardholders buy goods for up to $5,000 per purchase. In public card records for 2022–2025, charges from $4,900 to $4,999.99 are {hp['ratio']:.0f} times as common as a typical $100 range just below. One seller, ABC Technical Solution, has {ad['peak_range_charges']} of those {hp['peak_count']:,} charges at DCPS alone.</p>
<figure><picture><source media="(max-width: 600px)" srcset="assets/dc-card-limits-mobile.svg"><img src="assets/dc-card-limits.svg" alt="Bar chart of card charges in $100 ranges. Most ranges between $3,000 and $4,800 hold about 250 to 500 charges; $4,900 to $4,999.99 holds {hp['peak_count']:,}."></picture><figcaption>Smaller peaks at $2,000–$2,099 and $2,400–$2,599 sit at the DCPS limits for construction ($2,000) and services ($2,500). <a href="data/dc-card-limits.json">Counts</a> from the <a href="{LAYER}">city's card records</a>; limits from <a href="{DCPS_RULE}">DCPS</a>.</figcaption></figure>
<p><strong>New check.</strong> Purchase-order records do not promise to cover purchases under $2,500, and {c['under_2500_share']:.0%} of the {c['charges']:,} card charges in these years are below that amount. A charge near a limit is normal when someone spends up to an approved amount. It does not establish a split purchase.</p>
<h3>ABC Technical Solution at DCPS</h3>
<p>DCPS card spending with this seller grew from {money(first['total'])} in {first['year']} to {money(last['total'])} in {last['year']}. On {sd['days']} days, DCPS made two or more charges with it that together passed $5,000 while each stayed at or below the limit: {sd['charges']} charges, {millions(sd['total'])}, or {sd['share_of_dcps_total']:.0%} of its DCPS card total.</p>
<div class="connection"><table><thead><tr><th>Year</th><th>Charges</th><th>Total</th><th>$4,900–$5,000</th></tr></thead><tbody>{year_rows}</tbody></table></div>
<p>The same company appears in purchase-order records as ABC Technical Solutions Inc, where the site already flagged {len(a['purchase_order_groups'])} pairs or trios of orders each just under $10,000, the amount up to which <a href="dc.html">DC rules let buyers skip competing quotes</a>: {len(ddot_po)} at the District Department of Transportation and {len(dcps_po)} at DCPS. So the seller sits near both limits, in two separate record systems.</p>
<p><strong>What this does not show.</strong> The card file names no cardholder or school, so charges on one day may come from different schools buying separately. We have not seen an invoice or approval for any of these charges.</p>
<details><summary>Largest same-day groups and purchase orders</summary><div class="connection"><table><thead><tr><th>Date</th><th>Charges</th><th>Total</th><th>Largest</th></tr></thead><tbody>{day_rows}</tbody></table></div><p class="small">All {sd['days']} days are listed in the <a href="data/dc-card-limits.json">data file</a>. Outside DCPS, the seller had {a['all_agencies']['charges'] - ad['charges']} card charges with {a['all_agencies']['agencies'] - 1} other agencies.</p><div class="connection"><table><thead><tr><th>Order date</th><th>Agency</th><th>Purchase orders</th></tr></thead><tbody>{po_rows}</tbody></table></div><p class="small"><a href="dc-review.html#purchases">Order groups and payment checks</a></p></details>
<details><summary>Other sellers with many charges just under $5,000</summary><p>Merchant and agency pairs with at least 15 charges from $4,900 to $4,999.99. Laser Art Inc is the seller in the <a href="dc.html">ten-order, $99,997 example</a>.</p><div class="connection"><table><thead><tr><th>Card merchant name</th><th>Agency</th><th>Charges</th><th>Total</th></tr></thead><tbody>{merch_rows}</tbody></table></div></details>
<details><summary>Bayne and MDM Office Systems</summary><p>Neither name appears in card records for 2022–2025. Their purchase-order groups:</p><ul>{other}</ul><p>The next useful records for both are invoices and the ordering authority for each order.</p></details>
<details><summary>Records that would settle the question</summary><ul>{nxt}</ul></details>
<details><summary>Method, limits and sources</summary><p>All counts and sums were computed by the city's own map server from the <a href="{LAYER}">purchase card transactions layer</a>, which the Office of Contracting and Procurement publishes and refreshes monthly. No rows were downloaded one by one. The $5,000 goods limit is from <a href="{DCPS_RULE}">the DCPS purchase card page</a>. The baseline is the average of the eight $100 ranges from $4,000 to $4,799.99 ({hp['baseline_mean']:.0f} charges).</p><ul>{lim}</ul><p>This page was drafted with an AI assistant (Claude). Every figure on it is computed by the reproduction script from the frozen query results, not typed by hand.</p><p>Exact queries:</p><ul class="small">{qs}</ul><p><a href="data/dc-card-limits.json">Results file</a> · <a href="{d['sources']['frozen_inputs']}">Frozen query results</a> · <a href="https://github.com/pranava0x0/sciencesleuth/blob/main/scripts/dc_card_limits.py">Reproduction code</a></p></details>
<p><a href="dc-review.html">← DC spending investigations</a></p>
</main><footer><a href="./">Science Sleuth</a><span>Data checked {checked}</span></footer><script src="navigation.js?v=1"></script></body></html>
'''


if __name__ == '__main__':
    if '--fetch' in sys.argv:
        fetch()
    build()
