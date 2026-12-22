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
from collections import defaultdict
import json
import re
import sys
import urllib.parse
import urllib.request
from datetime import date, datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from dc_dates import order_between, order_time  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
EVID = ROOT / 'data/evidence/dc-card-limits'
DOCS = ROOT / 'docs'
LAYER = 'https://maps2.dcgis.dc.gov/dcgis/rest/services/DCGIS_DATA/Public_Service_WebMercator/MapServer/50'
DCPS_RULE = 'https://dcps.dc.gov/node/1320606'
OCP_PLAN = 'https://oca.dc.gov/sites/default/files/dc/sites/oca/FY26%20Plan%20-%20OCP.pdf'
OCP_ATT18 = 'https://lims.dccouncil.gov/Hearings/API/Public/DownloadAttachment/150FE589-4E5E-4EB6-9B52-6764F4F6742B'   # FY25-26 oversight attachments, Attachment 18 on PDF p. 252
FEMS_2004 = 'https://web.archive.org/web/20040908133444id_/http://oig.dc.gov:80/news/PDF/release/FEMS_Procurement_Report_Final.pdf'
OCP_PAR25 = 'https://oca.dc.gov/sites/default/files/dc/sites/oca/FY25%20PAR%20-%20OCP.pdf'
YEARS = "TRANSACTION_DATE >= DATE '2022-01-01' AND TRANSACTION_DATE < DATE '2026-01-01'"
DCPS = 'District of Columbia Public Schools'
PASS_NAMES = {'ABC TECHNICAL SOLUTIONS INC': 'ABC Technical Solutions', 'BAYNE LLC': 'Bayne', 'MDM OFFICE SYSTEMS INC': 'MDM Office Systems'}


def stats(*items):
    return json.dumps([{'statisticType': t, 'onStatisticField': f, 'outStatisticFieldName': n} for t, f, n in items])


PASS_LAYER = 'https://maps2.dcgis.dc.gov/dcgis/rest/services/DCGIS_DATA/Government_Operations/MapServer/16'
ORDER_YEARS = order_between('ORDEREDDATE', '2022-01-01', '2026-01-01')   # local midnight; see scripts/dc_dates.py
NEAR = "CASE WHEN TRANSACTION_AMOUNT >= 4900 AND TRANSACTION_AMOUNT < 5000 THEN 'near' ELSE 'other' END"
# DCPS card merchant descriptors with many charges just under $5,000, and the PASS supplier name each
# appears to correspond to. Matching is by name only; None means no confident purchase-order name.
COMPARE = {
    'ABC TECHNICAL SOLUTION': 'ABC TECHNICAL SOLUTIONS INC',
    'IN *PRECISION CAPITAL': 'PRECISION CAPITAL PARTNERS, LLC',
    'METROPOLITAN': None,
    'METROPOLITAN OFFICE': 'METROPOLITAN OFFICE PRODUCTS',
    'METROPOLITAN OFFICE PR': 'METROPOLITAN OFFICE PRODUCTS',
    'U.S. OFFICE SOLUTIONS': 'SKY LLC DBA/US OFFICE SOLUTIONS',
    'BLUEBAY OFFICE INC': 'BLUEBAY OFFICE INC',
    'ABC SUPPLY': None,
    'TOTAL OFFICE PRODUCTS,': 'TOTAL OFFICE PRODUCTS INC',
    'TOTAL OFFICE PRODUCTS': 'TOTAL OFFICE PRODUCTS INC',
    'LASER ART INC': 'LASER ART INC',
    'IN *GENERAL MERCHANDIS': None,
    'IN *BRISCOE & WOODS SE': None,
}
COMPARE_NAMES = list(COMPARE)
LIMIT_BANDS = ("CASE WHEN TRANSACTION_AMOUNT >= 4000 AND TRANSACTION_AMOUNT < 4800 THEN 'base5' WHEN TRANSACTION_AMOUNT >= 4900 AND TRANSACTION_AMOUNT < 5000 THEN 'near5' "
               "WHEN TRANSACTION_AMOUNT >= 9000 AND TRANSACTION_AMOUNT < 9800 THEN 'base10' WHEN TRANSACTION_AMOUNT >= 9900 AND TRANSACTION_AMOUNT < 10000 THEN 'near10' ELSE 'x' END")
COUNT = ('count', 'OBJECTID', 'n')
TOTAL = ('sum', 'TRANSACTION_AMOUNT', 'total')
QUERIES = {
    'year_band': dict(where=YEARS, groupByFieldsForStatistics="EXTRACT(YEAR FROM TRANSACTION_DATE),CASE WHEN TRANSACTION_AMOUNT < 2500 THEN 'a' WHEN TRANSACTION_AMOUNT <= 5000 THEN 'b' ELSE 'c' END", outStatistics=stats(COUNT, TOTAL)),
    'layer_totals': dict(where='1=1', outStatistics=stats(COUNT, TOTAL, ('min', 'TRANSACTION_DATE', 'first'), ('max', 'TRANSACTION_DATE', 'last'))),
    'bins': dict(where=YEARS + ' AND TRANSACTION_AMOUNT >= 2000 AND TRANSACTION_AMOUNT < 5500', groupByFieldsForStatistics='FLOOR(TRANSACTION_AMOUNT/100)', outStatistics=stats(COUNT, TOTAL)),
    'near_limit_merchants': dict(where=YEARS + ' AND TRANSACTION_AMOUNT >= 4900 AND TRANSACTION_AMOUNT < 5000', groupByFieldsForStatistics='VENDOR_NAME,AGENCY', outStatistics=stats(COUNT, TOTAL), havingClause='COUNT(OBJECTID) >= 15', orderByFields='n DESC'),
    'abc_by_agency_year': dict(where=YEARS + " AND (VENDOR_NAME LIKE 'ABC TECHNICAL%' OR VENDOR_NAME LIKE '%BAYNE%' OR VENDOR_NAME LIKE 'MDM%')", groupByFieldsForStatistics="VENDOR_NAME,AGENCY,EXTRACT(YEAR FROM TRANSACTION_DATE),CASE WHEN TRANSACTION_AMOUNT >= 4900 AND TRANSACTION_AMOUNT <= 5000 THEN 'near5k' ELSE 'other' END", outStatistics=stats(COUNT, TOTAL)),
    'dcps_merchant_share': dict(where=YEARS + f" AND AGENCY = '{DCPS}' AND TRANSACTION_AMOUNT > 0 AND VENDOR_NAME IN (" + ','.join("'" + n.replace("'", "''") + "'" for n in COMPARE_NAMES) + ')', groupByFieldsForStatistics='VENDOR_NAME,' + NEAR, outStatistics=stats(COUNT, TOTAL)),
    'dcps_year_near': dict(where=YEARS + f" AND AGENCY = '{DCPS}' AND TRANSACTION_AMOUNT > 0", groupByFieldsForStatistics='EXTRACT(YEAR FROM TRANSACTION_DATE),' + NEAR, outStatistics=stats(COUNT, TOTAL)),
    'abc_dcps_category_2500': dict(where=YEARS + f" AND AGENCY = '{DCPS}' AND TRANSACTION_AMOUNT > 0 AND VENDOR_NAME LIKE 'ABC TECHNICAL%'", groupByFieldsForStatistics="MCC_DESCRIPTION,CASE WHEN TRANSACTION_AMOUNT > 2500 THEN 'over2500' ELSE 'upto2500' END", outStatistics=stats(COUNT, TOTAL)),
    'abc_pass_dcps': dict(layer=PASS_LAYER, where="SUPPLIER LIKE 'ABC TECHNICAL%' AND AGENCYCODE = 'GA0' AND " + ORDER_YEARS, groupByFieldsForStatistics='PONUMBER,CONTRACTNUMBER', outStatistics=json.dumps([{'statisticType': 'max', 'onStatisticField': 'POTOTAL', 'outStatisticFieldName': 'amt'}, {'statisticType': 'min', 'onStatisticField': 'ORDEREDDATE', 'outStatisticFieldName': 'ordered'}]), orderByFields='ordered'),
    'dcps_same_day_sellers': dict(where=YEARS + f" AND AGENCY = '{DCPS}' AND TRANSACTION_AMOUNT > 0 AND VENDOR_NAME IN (" + ','.join("'" + n.replace("'", "''") + "'" for n in COMPARE_NAMES) + ')', groupByFieldsForStatistics='VENDOR_NAME,TRANSACTION_DATE', outStatistics=stats(COUNT), havingClause='COUNT(OBJECTID) >= 2 AND SUM(TRANSACTION_AMOUNT) > 5000 AND MAX(TRANSACTION_AMOUNT) <= 5000', orderByFields='VENDOR_NAME'),
    'limit_shift': dict(where="TRANSACTION_DATE >= DATE '2024-10-29' AND TRANSACTION_AMOUNT >= 4000 AND TRANSACTION_AMOUNT < 10000",
                        groupByFieldsForStatistics="CASE WHEN TRANSACTION_DATE < DATE '2025-10-29' THEN 'before' ELSE 'after' END," + f"CASE WHEN AGENCY = '{DCPS}' THEN 'dcps' ELSE 'other' END," + LIMIT_BANDS, outStatistics=stats(COUNT)),
    'limit_shift_agencies': dict(where="TRANSACTION_DATE >= DATE '2024-10-29' AND TRANSACTION_AMOUNT >= 9000 AND TRANSACTION_AMOUNT < 10000",
                                 groupByFieldsForStatistics="AGENCY,CASE WHEN TRANSACTION_DATE < DATE '2025-10-29' THEN 'before' ELSE 'after' END,CASE WHEN TRANSACTION_AMOUNT >= 9900 THEN 'near10' ELSE 'base10' END",
                                 outStatistics=stats(COUNT), orderByFields='AGENCY'),
    'abc_pass_ddot': dict(layer=PASS_LAYER, where="SUPPLIER LIKE 'ABC TECHNICAL%' AND AGENCYCODE = 'KA0' AND " + ORDER_YEARS, groupByFieldsForStatistics='PONUMBER,CONTRACTNUMBER', outStatistics=json.dumps([{'statisticType': 'max', 'onStatisticField': 'POTOTAL', 'outStatisticFieldName': 'amt'}, {'statisticType': 'min', 'onStatisticField': 'ORDEREDDATE', 'outStatisticFieldName': 'ordered'}]), orderByFields='ordered'),
    'ddot_near10k_suppliers': dict(layer=PASS_LAYER, where="AGENCYCODE = 'KA0' AND POTOTAL >= 9500 AND POTOTAL < 10000 AND " + ORDER_YEARS, groupByFieldsForStatistics='PONUMBER,SUPPLIER', outStatistics=json.dumps([{'statisticType': 'max', 'onStatisticField': 'POTOTAL', 'outStatisticFieldName': 'amt'}]), orderByFields='SUPPLIER'),
    'outside_dcps_near_pairs': dict(where=YEARS + f" AND AGENCY <> '{DCPS}' AND TRANSACTION_AMOUNT >= 4900 AND TRANSACTION_AMOUNT < 5000", groupByFieldsForStatistics='VENDOR_NAME,AGENCY', outStatistics=stats(COUNT), havingClause='COUNT(OBJECTID) >= 7', orderByFields='n DESC'),
    'abc_2026': dict(where=f"TRANSACTION_DATE >= DATE '2026-01-01' AND TRANSACTION_AMOUNT > 0 AND AGENCY = '{DCPS}' AND VENDOR_NAME LIKE 'ABC TECHNICAL%'", groupByFieldsForStatistics=NEAR, outStatistics=stats(COUNT, TOTAL, ('max', 'TRANSACTION_DATE', 'last'))),
    'contract_c16077': dict(layer=PASS_LAYER, where="CONTRACTNUMBER = 'C16077'", groupByFieldsForStatistics='AGENCYCODE', outStatistics=json.dumps([{'statisticType': 'count', 'onStatisticField': 'PONUMBER', 'outStatisticFieldName': 'n'}, {'statisticType': 'min', 'onStatisticField': 'ORDEREDDATE', 'outStatisticFieldName': 'first'}, {'statisticType': 'max', 'onStatisticField': 'ORDEREDDATE', 'outStatisticFieldName': 'last'}])),
    'contract_c16077_suppliers': dict(layer=PASS_LAYER, where="CONTRACTNUMBER = 'C16077'", outFields='SUPPLIER', returnDistinctValues='true', returnGeometry='false'),
    'dcps_low_limit_categories': dict(where=YEARS + f" AND AGENCY = '{DCPS}' AND ((TRANSACTION_AMOUNT >= 2400 AND TRANSACTION_AMOUNT <= 2500) OR (TRANSACTION_AMOUNT >= 1900 AND TRANSACTION_AMOUNT <= 2000))",
                                      groupByFieldsForStatistics="MCC_DESCRIPTION,CASE WHEN TRANSACTION_AMOUNT >= 2400 AND TRANSACTION_AMOUNT <= 2500 THEN 'near2500' WHEN TRANSACTION_AMOUNT >= 1900 AND TRANSACTION_AMOUNT <= 2000 THEN 'near2000' ELSE 'x' END",
                                      outStatistics=stats(COUNT), havingClause='COUNT(OBJECTID) >= 40', orderByFields='n DESC'),
    'limit_shift_months': dict(where=f"TRANSACTION_DATE >= DATE '2025-01-01' AND TRANSACTION_AMOUNT > 5000 AND TRANSACTION_AMOUNT <= 10000 AND AGENCY <> '{DCPS}'",
                               groupByFieldsForStatistics='EXTRACT(YEAR FROM TRANSACTION_DATE)*100+EXTRACT(MONTH FROM TRANSACTION_DATE)', outStatistics=stats(COUNT)),
    'abc_dcps_sign': dict(where=YEARS + f" AND AGENCY = '{DCPS}' AND VENDOR_NAME LIKE 'ABC TECHNICAL%'", groupByFieldsForStatistics="CASE WHEN TRANSACTION_AMOUNT < 0 THEN 'refund' ELSE 'charge' END", outStatistics=stats(COUNT, TOTAL)),
    'bins_wide': dict(where=YEARS + ' AND TRANSACTION_AMOUNT >= 1000 AND TRANSACTION_AMOUNT < 5000', groupByFieldsForStatistics='FLOOR(TRANSACTION_AMOUNT/100)', outStatistics=stats(COUNT)),
    'youth_rehabilitation_near': dict(where=YEARS + " AND AGENCY LIKE 'Department of%Youth Rehabilitation Services' AND TRANSACTION_AMOUNT >= 4000 AND TRANSACTION_AMOUNT < 5000",
                                      groupByFieldsForStatistics="AGENCY,CASE WHEN TRANSACTION_AMOUNT >= 4900 THEN 'near' WHEN TRANSACTION_AMOUNT < 4800 THEN 'base' ELSE 'mid' END", outStatistics=stats(COUNT)),
    'abc_same_day': dict(where=YEARS + " AND TRANSACTION_AMOUNT > 0 AND VENDOR_NAME LIKE 'ABC TECHNICAL%'", groupByFieldsForStatistics='AGENCY,TRANSACTION_DATE', outStatistics=stats(COUNT, TOTAL, ('max', 'TRANSACTION_AMOUNT', 'mx')), havingClause='COUNT(OBJECTID) >= 2 AND SUM(TRANSACTION_AMOUNT) > 5000 AND MAX(TRANSACTION_AMOUNT) <= 5000', orderByFields='TRANSACTION_DATE'),
}


def query_url(qid):
    q = dict(QUERIES[qid])
    layer = q.pop('layer', LAYER)
    return layer + '/query?' + urllib.parse.urlencode(dict(q, f='json'))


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
    write(EVID / 'dcps-merchant-share.json', dict(common, query_id='dcps_merchant_share', rows=merchant_share(get('dcps_merchant_share'))))
    write(EVID / 'dcps-year-near.json', dict(common, query_id='dcps_year_near', rows=year_near(get('dcps_year_near'))))
    write(EVID / 'abc-dcps-category-2500.json', dict(common, query_id='abc_dcps_category_2500', rows=[dict(category=vals(r)[0], over_2500=vals(r)[1] == 'over2500', count=r['N'], total=round(r['TOTAL'], 2)) for r in get('abc_dcps_category_2500')]))
    write(EVID / 'abc-pass-dcps.json', dict(common, layer=PASS_LAYER, query_id='abc_pass_dcps', rows=[dict(po=r['PONUMBER'], contract=r['CONTRACTNUMBER'], amount=r['AMT'], ordered_ms=r['ORDERED']) for r in get('abc_pass_dcps')]))
    tally = {n: 0 for n in COMPARE_NAMES}
    for r in get('dcps_same_day_sellers'):
        tally[r['VENDOR_NAME']] += 1
    write(EVID / 'dcps-same-day-sellers.json', dict(common, query_id='dcps_same_day_sellers', rule='Positive DCPS charges, 2022-2025: two or more charges with one seller on one day, each at or below $5,000, together above $5,000', rows=[dict(merchant=n, days=v) for n, v in tally.items()]))
    got = {tuple(list(r.values())[:3]): r['N'] for r in get('limit_shift')}
    old = load('limit-shift.json')
    write(EVID / 'limit-shift.json', dict(old, **common, rows=[dict(period=p, group=g, band=b, count=got.get((p, g, b), 0)) for p in ('before', 'after') for g in ('other', 'dcps') for b in ('base5', 'near5', 'base10', 'near10')]))
    old = load('limit-shift-agencies.json')
    write(EVID / 'limit-shift-agencies.json', dict(old, **common, rows=[dict(agency=r['AGENCY'], period=list(r.values())[1], band=list(r.values())[2], count=r['N']) for r in get('limit_shift_agencies')]))
    old = load('abc-pass-ddot.json')
    write(EVID / 'abc-pass-ddot.json', dict(old, **dict(common, layer=PASS_LAYER), rows=[dict(po=r['PONUMBER'], contract=r['CONTRACTNUMBER'] or '', amount=r['AMT'], ordered_ms=r['ORDERED']) for r in get('abc_pass_ddot')]))
    biz = re.compile(r'\b(INC|LLC|LLP|CORP|CORPORATION|CO|COMPANY|GROUP|UNIV|UNIVERSITY|COLLEGE|CENTER|STATE|STAPLES|SONS|LABS|INTERNATIONAL|SPA|SERVICES|PRODUCTS|SUPPLY|TECHNOLOGIES|SOLUTIONS)\b', re.I)
    tally = {}
    for r in get('ddot_near10k_suppliers'):
        name = r['SUPPLIER'] if biz.search(r['SUPPLIER'] or '') else 'Individuals (names withheld)'
        tally[name] = tally.get(name, 0) + 1
    old = load('ddot-near10k-suppliers.json')
    write(EVID / 'ddot-near10k-suppliers.json', dict(old, **dict(common, layer=PASS_LAYER), rows=[dict(supplier=k, orders=v) for k, v in sorted(tally.items(), key=lambda kv: -kv[1])]))
    pairs = get('outside_dcps_near_pairs')
    out_rows = []
    for pr in pairs:
        name, ag = pr['VENDOR_NAME'].replace("'", "''"), pr['AGENCY'].replace("'", "''")
        q = dict(where=YEARS + f" AND TRANSACTION_AMOUNT > 0 AND VENDOR_NAME = '{name}' AND AGENCY = '{ag}'", groupByFieldsForStatistics=NEAR, outStatistics=stats(COUNT, TOTAL), f='json')
        with urllib.request.urlopen(LAYER + '/query?' + urllib.parse.urlencode(q), timeout=120) as r:
            for f in json.load(r)['features']:
                a = f['attributes']
                out_rows.append(dict(merchant=pr['VENDOR_NAME'], agency=pr['AGENCY'], near=list(a.values())[0] == 'near', count=a['N'], total=round(a['TOTAL'], 2)))
    old = load('outside-dcps-near.json')
    write(EVID / 'outside-dcps-near.json', dict(old, **common, rows=out_rows))
    a26 = get('abc_2026')
    write(EVID / 'abc-2026.json', dict(common, query_id='abc_2026', rows=[dict(agency=DCPS, near=list(r.values())[0] == 'near', count=r['N'], total=round(r['TOTAL'], 2)) for r in a26], last_transaction_ms=max(r['LAST'] for r in a26)))
    old = load('contract-c16077.json')
    write(EVID / 'contract-c16077.json', dict(old, **dict(common, layer=PASS_LAYER), suppliers=sorted({r['SUPPLIER'] for r in get('contract_c16077_suppliers')}),
          rows=[dict(agency_code=r['AGENCYCODE'], lines=r['N'], first_ms=r['FIRST'], last_ms=r['LAST']) for r in get('contract_c16077')]))
    write(EVID / 'dcps-low-limit-categories.json', dict(common, query_id='dcps_low_limit_categories', rows=[dict(category=r['MCC_DESCRIPTION'], band=list(r.values())[1], count=r['N']) for r in get('dcps_low_limit_categories')]))
    fetch_checks(common)
    write(EVID / 'abc-same-day.json', dict(common, query_id='abc_same_day', rows=[dict(agency=r['AGENCY'], transaction_date_ms=r['TRANSACTION_DATE'], count=r['N'], total=round(r['TOTAL'], 2), max_charge=r['MX']) for r in get('abc_same_day')]))


def fetch_checks(common):
    """Checks added in the 20 December 2026 review: when the 2025 change shows in the records, refunds in the
    ABC count, the same pile-up test at other amounts, and the Youth Rehabilitation Services counts."""
    vals = lambda r: list(r.values())
    write(EVID / 'limit-shift-months.json', dict(common, query_id='limit_shift_months', rule='Charges above $5,000 and up to $10,000 by agencies other than DCPS, by month of transaction date, from January 2025.',
          months={str(int(m)): n for m, n in sorted(map(vals, get('limit_shift_months')))}))
    write(EVID / 'abc-dcps-sign.json', dict(common, query_id='abc_dcps_sign', rows=[dict(kind=k, count=n, total=round(t, 2)) for k, n, t in map(vals, get('abc_dcps_sign'))]))
    write(EVID / 'bins-wide.json', dict(common, query_id='bins_wide', rows=[dict(floor_hundreds=int(b), count=n) for b, n in sorted(map(vals, get('bins_wide')))]))
    yrs = {'near': 0, 'base': 0, 'mid': 0}
    names = set()
    for name, band, n in map(vals, get('youth_rehabilitation_near')):
        yrs[band] += n
        names.add(name)
    write(EVID / 'youth-rehabilitation-near.json', dict(common, query_id='youth_rehabilitation_near', agency_names_in_layer=sorted(names),
          note='The layer spells this agency with two spaces after "of"; a query for the single-space name returns no rows.', **yrs))


def merchant_share(rows):
    out = {}
    for r in rows:
        name, band = list(r.values())[:2]
        d = out.setdefault(name, dict(merchant=name, near=0, near_total=0.0, other=0, other_total=0.0))
        d[band] += r['N']; d[band + '_total'] = round(d[band + '_total'] + r['TOTAL'], 2)
    return list(out.values())


def year_near(rows):
    out = {}
    for r in rows:
        year, band = list(r.values())[:2]
        d = out.setdefault(int(year), dict(year=int(year), near=0, near_total=0.0, other=0, other_total=0.0))
        d[band] += r['N']; d[band + '_total'] = round(d[band + '_total'] + r['TOTAL'], 2)
    return [out[k] for k in sorted(out)]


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
    """Card transaction dates come back as midnight UTC of the transaction day."""
    return datetime.fromtimestamp(ms / 1000, timezone.utc).date()


def order_date(ms):
    """Purchase-order dates carry the Eastern offset twice; see scripts/dc_dates.py."""
    return order_time(ms).date()


def long_date(d):
    return f'{d.day} {d:%B %Y}'


def ad_near_check(merch):
    return next(r['count'] for r in merch['rows'] if r['merchant'].startswith('ABC TECHNICAL') and r['agency'] == DCPS)


def refund_check(groups):
    """Net ABC's DCPS refunds against the same-day groups, from the row-level capture (abc-rows.json).
    A refund cannot be tied to a charge in the public layer, so two bounds are given: refunds on the group's own
    day, and every refund dated from the group's day to 14 days later taken out of that group together. The second counts a
    refund against each group it could belong to, so it understates how many groups remain."""
    from datetime import timedelta
    src = load('abc-rows.json')
    f = src['fields']
    rows = [dict(zip(f, r)) for r in src['rows'] if r[1] == DCPS]
    charges, refunds = defaultdict(list), defaultdict(float)
    for r in rows:
        dte = day(r['transaction_date_ms'])  # row-level dates are local midnight, the same calendar day in UTC
        (charges[dte].append(r['amount']) if r['amount'] > 0 else refunds.__setitem__(dte, refunds[dte] + r['amount']))
    g = {k: v for k, v in charges.items() if len(v) >= 2 and sum(v) > 5000 and max(v) <= 5000}
    assert len(g) == groups, 'row-level capture and grouped query disagree on same-day groups'
    same = sorted(k for k in g if refunds.get(k))
    could = sorted(k for k in g if sum(g[k]) + sum(x for rd, x in refunds.items() if k <= rd <= k + timedelta(days=14)) <= 5000)
    return dict(rule='Refunds netted on the same day; and, as a lower bound, all refunds from that day to 14 days later taken out of each group',
                refunds=sum(1 for r in rows if r['amount'] < 0), refund_total=round(sum(r['amount'] for r in rows if r['amount'] < 0), 2),
                groups_with_same_day_refund=[k.isoformat() for k in same], groups_after_same_day_netting=sum(1 for k, v in g.items() if sum(v) + refunds.get(k, 0) > 5000),
                groups_refunds_could_remove=[k.isoformat() for k in could], minimum_groups=len(g) - len(could), retrieved=src['retrieved'])


def build():
    yb, bins, merch, abc, same = (load(n) for n in ['year-band.json', 'bins.json', 'near-limit-merchants.json', 'abc-by-agency-year.json', 'abc-same-day.json'])
    share, dyear, cat, apass, hist, sdays = (load(n) for n in ['dcps-merchant-share.json', 'dcps-year-near.json', 'abc-dcps-category-2500.json', 'abc-pass-dcps.json', 'card-audit-history.json', 'dcps-same-day-sellers.json'])
    shift_ag = load('limit-shift-agencies.json')
    dd, dsup = load('abc-pass-ddot.json'), load('ddot-near10k-suppliers.json')
    portal = load('ocp-portal-abc.json')
    odca = load('odca-fy25-payments.json')
    fy25n = load('fy25-transaction-count.json')
    o25 = load('outside-dcps-2500.json')
    rep = load('repeat-agencies.json')
    abc10 = load('abc-po-near10k-agencies.json')
    yrs = load('youth-rehabilitation-near.json')
    rep_out = dict(rep, rows=[dict(r, ratio=round(r['near'] / (r['base'] / 8), 1)) for r in rep['rows']],
                   youth_rehabilitation=dict(near=yrs['near'], base=yrs['base'], ratio=round(yrs['near'] / (yrs['base'] / 8), 1), agency_names_in_layer=yrs['agency_names_in_layer']))
    sign = {r['kind']: r for r in load('abc-dcps-sign.json')['rows']}
    wide = {r['floor_hundreds']: r['count'] for r in load('bins-wide.json')['rows']}
    # The same test at amounts with no known limit: last $100 before a round thousand against the eight $100 ranges ending $200 below it.
    other_amounts = [dict(range=f'${k * 100:,}–${k * 100 + 99:,}.99', count=wide[k], ratio=round(wide[k] / (sum(wide[i] for i in range(k - 9, k - 1)) / 8), 1)) for k in (29, 39)]
    shift_months = load('limit-shift-months.json')
    def ratio(b):
        return b['2490_2499'] / (b['2300_2399'] / 10)
    o25_out = dict(o25, ratio_other=round(ratio(o25['bands']['other_agencies']), 1), ratio_dcps=round(ratio(o25['bands']['dcps']), 1))
    mon_all = load('monthly-counts.json')
    mon = mon_all['months']
    feb23 = mon_all['low_months_2019_2023']['202302']
    mon_others = sorted(v for k, v in mon.items() if k != '202412')
    assert sum(v for k, v in mon.items() if '202410' <= k <= '202509') == fy25n['layer_count']
    odca_abc = next(r for r in odca['rows'] if r['supplier'].startswith('ABC TECHNICAL'))
    portal_out = dict(source=portal['source'], rows=portal['supplier_rows'], contracts=len(portal['contracts']), agencies=len({c['agency'] for c in portal['contracts']}),
                      dcps=sum(1 for c in portal['contracts'] if 'DCPS' in c['agency']), c16077_results=portal['c16077_results'], council_catalog_hits=portal['council_catalog_hits'], list=portal['contracts'])
    od = {}
    for r in load('outside-dcps-near.json')['rows']:
        x = od.setdefault((r['merchant'], r['agency']), dict(merchant=r['merchant'], agency=r['agency'], near=0, charges=0))
        x['charges'] += r['count']
        if r['near']:
            x['near'] += r['count']
    outside = sorted(od.values(), key=lambda x: -x['near'])
    for x in outside:
        x['near_share'] = round(x['near'] / x['charges'], 3)
    blank = {'', 'PO', 'PO ISSUE', 'PO ISSUED', 'N/A', 'CW'}
    dd_rows = dd['rows']
    assert len({r['po'] for r in dd_rows}) == len(dd_rows)
    dd_near = [r for r in dd_rows if 9500 <= r['amount'] < 10000]
    abc_sup = next(r['orders'] for r in dsup['rows'] if r['supplier'].startswith('ABC TECHNICAL'))
    assert abc_sup == len(dd_near), 'DDOT supplier tally and ABC order list disagree'
    ddot = dict(orders=len(dd_rows), total=round(sum(r['amount'] for r in dd_rows), 2), near_10k=len(dd_near), near_10k_total=round(sum(r['amount'] for r in dd_near), 2),
                ddot_near_10k_all=sum(r['orders'] for r in dsup['rows']), next_suppliers=[r for r in dsup['rows'] if not r['supplier'].startswith(('ABC TECHNICAL', 'Individuals'))][:2],
                no_contract=sum(1 for r in dd_rows if r['contract'].strip().upper() in blank), titles_read=dd['titles_read'], titles_note=dd['titles_note'],
                jacket=next(dict(r, date=order_date(r['ordered_ms']).isoformat()) for r in dd_rows if r['po'] == 'PO695103'), suppliers=dsup['rows'], rows=dd_rows)
    shift, a26, c160, lowcat = load('limit-shift.json'), load('abc-2026.json'), load('contract-c16077.json'), load('dcps-low-limit-categories.json')
    c_rows = c160['rows']
    c16077 = dict(suppliers=c160['suppliers'], lines=sum(r['lines'] for r in c_rows), dcps_lines=sum(r['lines'] for r in c_rows if r['agency_code'] == 'GA0'), agencies=len(c_rows),
                  first=order_date(min(r['first_ms'] for r in c_rows)).isoformat(), last=order_date(max(r['last_ms'] for r in c_rows)).isoformat(), rows=c_rows, dcss_listing=c160['dcss_listing'])
    retrieved = max(x['retrieved'] for x in (yb, bins, merch, abc, same, share, dyear, cat, apass, hist, sdays, shift, a26))
    sh = {(r['period'], r['group'], r['band']): r['count'] for r in shift['rows']}
    shift_out = dict(split_date=shift['split_date'], split_reason=shift['split_reason'], periods=shift['periods'], bands=shift['bands'], rows=shift['rows'],
                     other_agencies_5000_to_10000_by_month=dict(rule=shift_months['rule'], months=shift_months['months']))
    for per in ('before', 'after'):
        for grp in ('other', 'dcps'):
            b5, b10 = sh[(per, grp, 'base5')] / 8, sh[(per, grp, 'base10')] / 8
            shift_out[f'{grp}_{per}'] = dict(near5_ratio=round(sh[(per, grp, 'near5')] / b5, 1) if b5 else None, near10=sh[(per, grp, 'near10')],
                                            over_9000=sh[(per, grp, 'base10')] + sh[(per, grp, 'near10')])
    ag = {}
    for r in shift_ag['rows']:
        d = ag.setdefault(r['agency'], dict(agency=r['agency'], before=0, after=0, after_near10=0))
        d[r['period']] += r['count']
        if r['period'] == 'after' and r['band'] == 'near10':
            d['after_near10'] += r['count']
    ag_rows = sorted(ag.values(), key=lambda d: -d['after'])
    others_ag = [d for d in ag_rows if d['agency'] != DCPS]
    dcps_ag = ag.get(DCPS, dict(before=0, after=0, after_near10=0))
    shift_out['by_agency_9000_9999'] = dict(rows=ag_rows, other_before=sum(d['before'] for d in others_ag), other_after=sum(d['after'] for d in others_ag),
                                          other_agencies_after=sum(1 for d in others_ag if d['after']), dcps_before=dcps_ag['before'], dcps_after=dcps_ag['after'], top=others_ag[:5])
    assert shift_out['by_agency_9000_9999']['other_after'] >= shift_out['other_after']['over_9000']
    a26_near = sum(r['count'] for r in a26['rows'] if r['near']); a26_n = sum(r['count'] for r in a26['rows'])
    abc_2026 = dict(charges=a26_n, total=round(sum(r['total'] for r in a26['rows']), 2), near=a26_near, near_share=round(a26_near / a26_n, 3), last_date=day(a26['last_transaction_ms']).isoformat())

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
    assert wide[49] == peak['count'] and all(wide[k] == b[k]['count'] for k in range(40, 48)), 'bins-wide.json and bins.json disagree'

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
    assert abc_dcps_n == sign['refund']['count'] + sign['charge']['count'], 'ABC yearly rows and charge/refund counts disagree'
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

    # DCPS sellers compared: share of each seller's DCPS charges that fall at $4,900-$4,999.99.
    seller_days = {r['merchant']: r['days'] for r in sdays['rows']}
    comparison = []
    for r in share['rows']:
        n = r['near'] + r['other']
        po_name = COMPARE.get(r['merchant'])
        groups = [g for g in four['groups'] if po_name and g['vendor'] == po_name]
        comparison.append(dict(merchant=r['merchant'], charges=n, total=round(r['near_total'] + r['other_total'], 2), near=r['near'],
                               near_share=round(r['near'] / n, 3), purchase_order_name=po_name, flagged_purchase_order_groups=len(groups),
                               same_day_days=seller_days[r['merchant']], same_day_per_100_charges=round(100 * seller_days[r['merchant']] / n, 1)))
    comparison.sort(key=lambda r: -r['near_share'])
    abc_row = next(r for r in comparison if r['merchant'] == 'ABC TECHNICAL SOLUTION')
    others = [r for r in comparison if r['merchant'] != 'ABC TECHNICAL SOLUTION' and r['charges'] >= 150]
    dcps_near = sum(r['near'] for r in dyear['rows'])
    dcps_charges = sum(r['near'] + r['other'] for r in dyear['rows'])
    assert abc_row['near'] == ad_near_check(merch)
    assert abc_row['same_day_days'] == days_n, 'seller tally and ABC same-day query disagree'
    # One company can appear under several descriptors; combine the obvious ones for the same-day comparison.
    families = {'Metropolitan (3 card names)': ['METROPOLITAN', 'METROPOLITAN OFFICE', 'METROPOLITAN OFFICE PR'], 'Total Office Products (2)': ['TOTAL OFFICE PRODUCTS,', 'TOTAL OFFICE PRODUCTS']}
    by_name = {r['merchant']: r for r in comparison}
    grouped = [dict(seller=k, days=sum(by_name[n]['same_day_days'] for n in v), charges=sum(by_name[n]['charges'] for n in v)) for k, v in families.items()]
    grouped += [dict(seller=display_name(r['merchant']), days=r['same_day_days'], charges=r['charges']) for r in comparison if not any(r['merchant'] in v for v in families.values())]
    for g in grouped:
        g['per_100'] = round(100 * g['days'] / g['charges'], 1)
    grouped.sort(key=lambda g: -g['days'])

    # What the same company sells to DCPS through purchase orders.
    po = apass['rows']
    assert len({r['po'] for r in po}) == len(po)
    po_total = sum(r['amount'] for r in po)
    po_band = [r for r in po if 9800 <= r['amount'] < 10000]
    po_contract = sum(1 for r in po if (r['contract'] or '').upper() == 'C16077')
    po_cw = sum(1 for r in po if (r['contract'] or '').upper().startswith('CW'))
    po_none = sum(1 for r in po if (r['contract'] or '').upper() in ('N/A', ''))
    over = [r for r in cat['rows'] if r['over_2500']]
    
    out = dict(
        retrieved=retrieved, title='DC purchase-card charges just under $5,000, 2022–2025',
        status='New check. Server-side aggregates of public card records; no split purchase, loss or misconduct established.',
        sources=dict(card_layer=LAYER, dcps_card_rules=DCPS_RULE, purchase_orders='data/dc-four-years.json', frozen_inputs='https://github.com/pranava0x0/sciencesleuth/tree/main/data/evidence/dc-card-limits'),
        queries={k: query_url(k) for k in QUERIES},
        citywide=dict(charges=card_n, total=round(card_total, 2), under_2500_charges=under_n, under_2500_share=round(under_n / card_n, 3), by_year=list(by_year.values()), layer=yb['layer_totals']),
        heaping=dict(bins=bins['rows'], baseline_range='$4,000–$4,799.99 ($100 bins)', baseline_mean=round(baseline, 1), peak_range='$4,900–$4,999.99', peak_count=peak['count'], peak_total=peak['total'], ratio=round(ratio, 1), same_test_at_other_amounts=other_amounts),
        near_limit_merchants=merch['rows'],
        abc=dict(card_name='ABC TECHNICAL SOLUTION', purchase_order_name='ABC TECHNICAL SOLUTIONS INC', all_agencies=dict(charges=abc_all_n, total=round(abc_all_total, 2), agencies=abc_agencies),
                 dcps=dict(charges=abc_dcps_n, total=round(abc_dcps_total, 2), refund_rows=sign['refund']['count'], refund_total=sign['refund']['total'], positive_charges=sign['charge']['count'], positive_total=sign['charge']['total'], by_year=dcps_years, peak_range_charges=abc_peak['count'], peak_share_citywide=round(abc_peak['count'] / peak['count'], 3)),
                 dcps_same_day=dict(rule='Two or more charges on one day, each at or below $5,000, together above $5,000', days=days_n, charges=days_charges, total=round(days_total, 2), share_of_dcps_total=round(days_total / abc_dcps_total, 3), largest=top_days, all_days=days, refunds=refund_check(days_n)),
                 purchase_order_groups=abc_pass),
        dcps_comparison=dict(note='Share of each seller descriptor\'s positive DCPS charges, 2022-2025, from $4,900 to $4,999.99. Purchase-order names are matched by name only.',
                             dcps_near_limit_charges=dcps_near, dcps_charges=dcps_charges, dcps_share_of_citywide_near=round(dcps_near / peak['count'], 3),
                             abc=abc_row, same_day_by_seller=grouped, others_min=min(r['near_share'] for r in others), others_max=max(r['near_share'] for r in others), rows=comparison, by_year=dyear['rows']),
        abc_purchase_orders_dcps=dict(orders=len(po), total=round(po_total, 2), near_10k_orders=len(po_band), near_10k_total=round(sum(r['amount'] for r in po_band), 2),
                                      contract_c16077_orders=po_contract, supply_schedule_orders=po_cw, no_contract_orders=po_none, rows=po,
                                      what_titles_describe='The 2022-2023 order titles read in the purchase-order layer mostly describe custodial and cleaning supplies for individual schools, with some IT equipment; the contract field most often reads C16077, which we have not identified.'),
        abc_card_category=dict(rows=cat['rows'], over_2500_charges=sum(r['count'] for r in over), over_2500_total=round(sum(r['total'] for r in over), 2),
                               note='Merchant category describes the seller as registered with the card network, not the item bought.'),
        audit_history=hist['items'],
        policy_history=hist.get('policy_history', []),
        limit_history=load('limit-history.json'),
        boundtree_same_day=load('boundtree-fems-same-day.json'),
        limit_shift=shift_out, abc_dcps_2026=abc_2026, contract_c16077=c16077, abc_purchase_orders_ddot=ddot, ocp_portal_abc=portal_out, fy25_count=fy25n, abc_po_near10k_agencies=abc10, repeat_agencies=rep_out, outside_dcps_2500=o25_out, monthly_counts=dict(months=mon, low_months_2019_2023=mon_all['low_months_2019_2023']), odca_fy25=dict(source=odca['source'], dashboard=odca['dashboard'], retrieved=odca['retrieved'], note=odca['note'], rows=odca['rows'], abc=odca_abc), outside_dcps_near=outside, dcps_low_limit_categories=lowcat['rows'],
        other_vendors=dict(card_names_with_no_rows=abc['names_with_no_rows'], purchase_order_groups=[g for g in pass_groups if g['vendor'] != 'ABC Technical Solutions']),
        limitations=[
            f"The public layer does not hold every card charge. It has only {mon['202412']} charges dated December 2024, against {mon_others[0]:,} to {mon_others[-1]:,} in every other month from October 2023 on, and only {feb23} dated February 2023. Those months are mostly missing, and several months in 2019 to 2021 are thin in the same way. The December gap lowers the counts for the year before the limit change by roughly a twelfth and does not change the comparison. The city purchasing office told the Council it processed {fy25n['ocp_stated_count']:,} card transactions in fiscal 2025; the layer has {fy25n['layer_count']:,} for the same 12 months.",
            'Some inputs are hand captures rather than scripted queries: the contracts portal search for the company, its fiscal 2025 payment total copied from the DC Auditor\'s published CSV, the purchasing office\'s stated fiscal 2025 transaction count, and the $2,500 counts and same-day groups outside DCPS, read from the map server in a browser. Both are saved with their source addresses in the frozen inputs.',
            'The public card layer has no cardholder, school, receipt or line-item field. Charges on one day may come from different cardholders or schools.',
            'Buying up to an approved limit is normal; a charge near $5,000 does not by itself indicate a divided purchase.',
            'DCPS describes a $5,000 limit for goods, $2,500 for services and $2,000 for construction. Other agencies and individual cards may have other limits.',
            'Merchant names are processor descriptors truncated to 22 characters; the card name ABC TECHNICAL SOLUTION and the purchase-order name ABC TECHNICAL SOLUTIONS INC are matched by name only.',
            'Year-band counts include refunds and other negative rows; the $100 bins and same-day screen count positive charges only.',
            f"ABC Technical Solution's DCPS counts by year include {sign['refund']['count']} refunds totaling {money(-sign['refund']['total'])}; its positive charges number {sign['charge']['count']} and total {money(sign['charge']['total'])}.",
            'Same-day counts per seller were tallied from a grouped server response; ABC Technical Solution\'s tally matches a separate query.',
            'Seller comparisons use card merchant names as reported; one company can appear under several names, and one name (such as METROPOLITAN) can cover more than one company.',
            'Dates are the layer\'s transaction dates. The layer is refreshed monthly and may revise earlier rows.',
        ],
        next_records=[
            'Card statements with cardholder and school for the largest same-day ABC groups',
            'Invoices or quotes showing whether each group was one requirement',
            'DCPS purchase-card reviews or exception approvals for these merchants',
            'Any DCPS or OCP contract or ordering agreement with ABC Technical Solutions, including what contract C16077 is',
            'Receipts showing whether the card charges above $2,500 bought goods or services, and whether any bought computers, which DCPS restricts on cards',
            'The signed OCP policy that raised citywide card limits (its plan lists the change; the effective date is not confirmed), and the scope of the DC Auditor\'s current card audit',
        ],
        reproduce='python3 scripts/dc_card_limits.py (frozen) or python3 scripts/dc_card_limits.py --fetch (live)',
    )
    write(DOCS / 'data/dc-card-limits.json', out)
    (DOCS / 'assets/dc-card-limits.svg').write_text(chart(bins['rows'], wide=True))
    (DOCS / 'assets/dc-card-limits-mobile.svg').write_text(chart(bins['rows'], wide=False))
    (DOCS / 'assets/dc-card-limits-sellers.svg').write_text(share_chart(comparison, wide=True))
    (DOCS / 'assets/dc-card-limits-sellers-mobile.svg').write_text(share_chart(comparison, wide=False))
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


def display_name(descriptor):
    # Card descriptors are cut at 22 characters; a cut word is shown with an ellipsis.
    cut = len(descriptor) >= 22
    words = [w for w in descriptor.replace('IN *', '').rstrip(', ').split() if w != 'INC']
    label = ' '.join(w if w in ('ABC', 'U.S.', '&') else w.capitalize() for w in words)
    return label + '…' if cut else label


def share_chart(rows, wide):
    rows = [r for r in rows if r['charges'] >= 150]
    w = 720 if wide else 420
    label_w = 230 if wide else 168
    row_h, top = 30, 70
    h = top + row_h * len(rows) + 46
    right = 70 if wide else 52
    mx = 0.25
    bars = []
    for i, r in enumerate(rows):
        y = top + i * row_h
        bw = (w - label_w - right) * r['near_share'] / mx
        hot = r['merchant'].startswith('ABC TECHNICAL')
        name = display_name(r['merchant'])
        bars.append(f'<text x="{label_w - 8}" y="{y + 19}" text-anchor="end" font-size="{13 if wide else 12}"{" font-weight=\"bold\"" if hot else ""}>{html.escape(name)}</text>'
                    f'<rect x="{label_w}" y="{y + 6}" width="{bw:.1f}" height="18" fill="{"#275441" if hot else "#a9bcb0"}"/>'
                    f'<text x="{label_w + bw + 6:.1f}" y="{y + 19}" font-size="12">{r["near_share"]:.0%}</text>')
    t1 = 'Share of each seller\'s DCPS charges at $4,900–$4,999.99'
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-labelledby="t2 d2">
<title id="t2">{t1}</title>
<desc id="d2">ABC Technical Solution has {rows[0]['near_share']:.0%} of its DCPS card charges in that range; the other large DCPS office and supply sellers have between {min(r['near_share'] for r in rows[1:]):.0%} and {max(r['near_share'] for r in rows[1:]):.0%}.</desc>
<rect width="{w}" height="{h}" fill="#fafbf9"/>
<g font-family="Arial, sans-serif" fill="#202822">
<text x="20" y="28" font-size="{17 if wide else 15}">{'Share of DCPS card charges at $4,900–$4,999.99' if not wide else t1}</text>
<text x="20" y="50" font-size="13" fill="#5b625d">Card merchant names with 150+ DCPS charges, 2022–2025</text>
{''.join(bars)}
<text x="20" y="{h - 14}" font-size="12" fill="#5b625d">Source: DC purchase card layer, server-side counts.</text>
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
    cmp_, apo, acat = d['dcps_comparison'], d['abc_purchase_orders_dcps'], d['abc_card_category']
    both_rows = ''.join(f'<tr><td>{e(r["merchant"])}</td><td>{r["near_share"]:.0%}</td><td>{e(r["purchase_order_name"] or "No confident match")}</td><td>{r["flagged_purchase_order_groups"] if r["purchase_order_name"] else "–"}</td></tr>' for r in cmp_['rows'])
    sd_rows = ''.join(f'<tr><td>{e(g["seller"])}</td><td>{g["days"]}</td><td>{g["per_100"]:.0f}</td></tr>' for g in cmp_['same_day_by_seller'] if g['charges'] >= 150)
    sd_top = cmp_['same_day_by_seller'][0]
    sd_abc = next(g for g in cmp_['same_day_by_seller'] if g['seller'].startswith('ABC Technical'))
    sd_rest = [g for g in cmp_['same_day_by_seller'] if g is not sd_abc and g['charges'] >= 150]
    ls, a26, cc = d['limit_shift'], d['abc_dcps_2026'], d['contract_c16077']
    lsa = ls['by_agency_9000_9999']
    dt = d['abc_purchase_orders_ddot']
    pt = d['ocp_portal_abc']
    o2 = d['outside_dcps_2500']
    rp = d['repeat_agencies']
    rp_rows = ''.join(f"<tr><td>{e(r['short'])}</td><td>{e(r['finding'])}{'' if r['verified_here'] else ' (not reopened here)'}</td><td>{r['near']}</td><td>{r['ratio']:.1f}</td></tr>" for r in rp['rows'])
    od_top = d['outside_dcps_near'][0]
    od_abc = next(x for x in d['outside_dcps_near'] if x['merchant'].startswith('ABC TECHNICAL'))
    od_name = 'Bound Tree Medical' if od_top['merchant'].startswith('BOUND TREE') else od_top['merchant'].title()
    sup_name = lambda n: {'TOTAL OFFICE PRODUCTS INC': 'Total Office Products', 'HBP Marketing LLC': 'HBP Marketing'}.get(n, re.sub(r',? (INC|LLC)\.?$', '', n, flags=re.I).title())
    nice = {'Office of the Mayor': 'the Mayor\'s office', 'Fire & Emergency Medical Services': 'Fire and EMS', 'Department of Health': 'the Health Department', 'Unknown New Agency': 'an agency the data calls "Unknown New Agency"', 'Board of Elections & Ethics': 'the Board of Elections'}
    tops = [f"{nice.get(t['agency'], t['agency'])} ({t['after']})" for t in lsa['top'][:4]]
    top_ag = ', '.join(tops[:-1]) + ' and ' + tops[-1]
    hist_items = ''.join(f'<li><a href="{e(h["url"])}">{e(h["publisher"])}, {e(h["date"][:4])}</a>: {e(h["finding"])}</li>' for h in d['audit_history'])
    pol = d.get('policy_history') or []
    pol_p = ''.join(f'<p>The <a href="{e(x["url"])}">Child and Family Services Agency\'s purchase card policy</a>, effective May 4, 2010, still set a $2,500 single purchase limit and told cardholders and approvers to avoid split purchases. We have not found when the citywide goods limit rose to $5,000; the next section looks for the change in the records.</p>' for x in pol if x['id'] == 'cfsa-2010-pcard-policy')
    bt_pre = [g for g in d['boundtree_same_day']['groups'] if g['date'] < '2025-10-29']
    bt_top = max(bt_pre, key=lambda g: g['total'])
    bt_html = (f', a medical supply seller. Before the move to $10,000, Fire and EMS had {len(bt_pre)} days when two or more Bound Tree charges together passed $5,000 while each stayed at or below it; the largest was three charges totaling ${bt_top["total"]:,.2f} on {long_date(date.fromisoformat(bt_top["date"]))}. The card file names no station or cardholder, and we have not seen the invoices.') if od_name == 'Bound Tree Medical' and bt_pre else '.'
    lh = d['limit_history']
    sm = d['limit_shift']['other_agencies_5000_to_10000_by_month']['months']
    yrs = d['repeat_agencies']['youth_rehabilitation']
    oa = hp['same_test_at_other_amounts']
    ly = {r['year']: r for r in lh['by_year']}
    pile25 = lambda yr: ly[yr]['n25'] / (ly[yr]['b25'] / 4)
    lm = lh['by_month']
    lh_docs = {x['id']: x for x in lh.get('documents', [])}
    pct = lambda r: 100 * r['over4000'] / (r['over4000'] + r['from2000to2499'])
    pre = [r for r in lm if r['year'] == 2014 and r['month'] <= 8]
    post = [r for r in lm if (r['year'] == 2014 and r['month'] >= 10) or (r['year'] == 2015 and r['month'] <= 6)]
    over4k = lambda yr: ly[yr]['b50'] + ly[yr]['n50']
    lh_html = (f'<details><summary>When did charges over $4,000 become common?</summary>'
      f'<p>In late 2014. From January to August 2014, charges from $4,000 to $4,999.99 were {min(r["over4000"] for r in pre)} to {max(r["over4000"] for r in pre)} a month, '
      f'{min(pct(r) for r in pre):.0f} to {max(pct(r) for r in pre):.0f} percent of the charges in that range and the $2,000 to $2,499.99 range combined. '
      f'September 2014 had {next(r["over4000"] for r in lm if r["year"] == 2014 and r["month"] == 9)}, and from October 2014 to June 2015 the monthly share stayed between '
      f'{min(pct(r) for r in post):.0f} and {max(pct(r) for r in post):.0f} percent. By year, charges from $4,000 to $4,999.99 went from {over4k(2013)} in 2013 to {over4k(2014)} in 2014, {over4k(2015)} in 2015 and {over4k(2016)} in 2016. '
      f'Over the same years the pile-up just under $2,500 shrank, from {pile25(2013):.1f} times a typical $100 range in 2013 to {pile25(2016):.1f} times in 2016.</p>'
      f'<p>This fits a higher single-purchase limit starting in September 2014, a month before fiscal year 2015 began. An internal audit by the CFO\'s office names the policy: OCP Policy No. 9000.02, effective 2 September 2014, under Mayor\'s Order 2014-067, which raised the card limit to $5,000 for goods and $2,500 for services (<a href="https://cfo.dc.gov/sites/default/files/dc/sites/ocfo/publication/attachments/Final%20Report%20OLG%20P-Card%20Audit.pdf">audit report 20-01-14, February 2021</a>, PDF p. 6). The same page dates the order 1 April 2014. This rests on the audit\'s statement: we have not found the text of the policy or the order. Earlier documents agree: OCP\'s chapter of the <a href="{e(lh_docs["ocp-budget-fy2014"]["url"])}">fiscal 2014 budget</a> describes the card as for purchases under $2,500, while the <a href="{e(lh_docs["ocp-budget-fy2015"]["url"])}">fiscal 2015 chapter</a> drops the figure, and OCP told the Council in <a href="{e(lh_docs["ocp-testimony-2015-03-18"]["url"])}">March 2015</a> that it had updated card policies "to reflect new limits" since 2009, without giving the new amounts. '
      f'The records have no charges in either range for July 2015 and only 13 for December 2015.</p></details>')
    dcps_po = [g for g in a['purchase_order_groups'] if g['agency'] == DCPS]
    ddot_po = [g for g in a['purchase_order_groups'] if g['agency'] != DCPS]
    return f'''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Did schools split purchases across card charges? — Science Sleuth</title><meta name="description" content="Public DC purchase-card records show charges piling up just below the $5,000 limit for goods, and one office-technology seller accounts for many of them."><link rel="stylesheet" href="style.css?v=7"><link rel="stylesheet" href="case.css"><link rel="stylesheet" href="dc-review.css?v=4"><link rel="stylesheet" href="navigation.css?v=1"></head><body>
<header class="site-header"><h1><a href="./">Science Sleuth</a></h1><details class="site-menu"><summary>Menu</summary><nav aria-label="Main menu"><a href="./">All investigations</a><a href="dc-review.html">DC spending</a><a href="./?category=science">Space & environment</a><a href="shredded.html">Document reconstruction</a><a href="ppp.html">Pandemic business loans</a><a href="federal.html">Federal contracts</a><a href="dc-archive.html">Search DC records</a></nav></details></header>
<main class="case">
<p class="category">DC spending · Government purchase cards</p>
<h2>Did schools split purchases across card charges?</h2>
<p>On 123 dates, DC Public Schools made multiple charges to ABC Technical Solution that together exceeded $5,000 while each charge stayed at or below it. The file does not identify the school, cardholder or items, so these groups are not established as single purchases. Receipts and approvals, not the amount histogram, would distinguish legitimate separate orders from avoided controls.</p>
<p>DC Public Schools (DCPS) lets cardholders buy goods for up to $5,000 per purchase. In public card records for 2022–2025, DCPS charges from $4,900 to $4,999.99 are {rp['rows'][0]['ratio']:.1f} times as common as a typical $100 range just below; across all agencies the figure is {hp['ratio']:.0f} times. One seller, ABC Technical Solution, has {ad['peak_range_charges']} of those {hp['peak_count']:,} charges at DCPS alone.</p>
<figure><picture><source media="(max-width: 600px)" srcset="assets/dc-card-limits-mobile.svg"><img src="assets/dc-card-limits.svg" alt="Bar chart of card charges in $100 ranges. Most ranges between $3,000 and $4,800 hold about 250 to 500 charges; $4,900 to $4,999.99 holds {hp['peak_count']:,}."></picture><figcaption>Smaller peaks at $2,000–$2,099 and $2,400–$2,599 sit at the DCPS limits for construction ($2,000) and services ($2,500); at DCPS, the merchant types most common from $2,400 to $2,500 are education and professional services. <a href="data/dc-card-limits.json">Counts</a> from the <a href="{LAYER}">city's card records</a>; limits from <a href="{DCPS_RULE}">DCPS</a>.</figcaption></figure>
<p><strong>New check.</strong> Purchase-order records do not promise to cover purchases under $2,500, and {c['under_2500_share']:.0%} of the {c['charges']:,} card charges in these years are below that amount. A charge near a limit is normal when someone spends up to an approved amount. It does not establish a split purchase.</p>
<h3>Does the pile-up follow the limit?</h3>
<p>It appears to. The city purchasing office's <a href="{OCP_PLAN}">fiscal 2026 performance plan</a> lists raising the citywide single-purchase card limit from $5,000 to $10,000 (page 12); its <a href="{OCP_PAR25}">fiscal 2025 performance report</a> still describes single purchases as under $5,000 (section 5.5). An OCP oversight attachment (<a href="{OCP_ATT18}">Attachment 18</a>, PDF p. 252) says the new policy “went into effect 10/29/2025”; the end-date column on the same row reads 10/29/26. It is the only source we have found for the date, and we have not seen the signed policy. We use that date as the dividing line, though the records change about a month later: agencies other than DCPS made {sm['202510']} charges above $5,000 and up to $10,000 in October 2025, {sm['202511']} in November and {sm['202512']} in December. In the year before the dividing line, agencies other than DCPS made {lsa['other_before']} charges between $9,000 and $9,999.99. In the 13 months after, {lsa['other_agencies_after']} agencies made {lsa['other_after']}, {ls['other_after']['near10']} of them from $9,900 to $9,999.99, and their spike under $5,000 shrank from {ls['other_before']['near5_ratio']:.1f} to {ls['other_after']['near5_ratio']:.1f} times the nearby ranges. No single agency drives the change; the most were at {top_ag}. DCPS, which publishes its own $5,000 goods limit, made {lsa['dcps_before']} charges between $9,000 and $9,999.99 before and {lsa['dcps_after']} after, and its spike under $5,000 held at {ls['dcps_after']['near5_ratio']:.0f} times.</p>
<p class="small">Periods: {ls['periods']['before'][0]} to {ls['periods']['before'][1]} and {ls['periods']['after'][0]} to {ls['periods']['after'][1]}. <a href="data/dc-card-limits.json">Counts</a>.</p>
<h3>How does one seller, ABC Technical Solution, appear at schools and DDOT?</h3>
<p>DCPS card spending with this seller grew from {money(first['total'])} in {first['year']} to {money(last['total'])} in {last['year']}. Its positive charges in 2026 came to {money(a26['total'])} through {long_date(datetime.fromisoformat(a26['last_date']).date())}, with {a26['near']} of {a26['charges']} charges just under $5,000.</p>
<div class="connection"><table><thead><tr><th>Year</th><th>Charges</th><th>Total</th><th>$4,900–$5,000</th></tr></thead><tbody>{year_rows}</tbody></table></div>
<p>On {sd['days']} days, DCPS made two or more charges with it that together passed $5,000 while each stayed at or below the limit: {sd['charges']} charges, {millions(sd['total'])}, or {sd['share_of_dcps_total']:.0%} of its DCPS card total. That pattern is common with school office suppliers, though: {e(sd_top['seller'].split(' (')[0])} had {sd_top['days']} such days. Relative to its number of charges, ABC has more ({sd_abc['per_100']:.0f} per 100 charges, against {min(g['per_100'] for g in sd_rest):.0f} to {max(g['per_100'] for g in sd_rest):.0f} for the others), but what sets it apart is how many single charges sit just under $5,000. Netting its {sd['refunds']['refunds']} DCPS refunds ({money(-sd['refunds']['refund_total'])}) changes little: refunds on the same day leave all {sd['refunds']['groups_after_same_day_netting']} groups above $5,000, and taking every refund in the following 14 days out of each group still leaves at least {sd['refunds']['minimum_groups']}.</p>
<p>Other large DCPS office and supply sellers have {cmp_['others_min']:.0%} to {cmp_['others_max']:.0%} of their DCPS card charges in that range. ABC Technical Solution has {cmp_['abc']['near_share']:.0%}. Across all DCPS cards the share is {cmp_['dcps_near_limit_charges'] / cmp_['dcps_charges']:.1%}.</p>
<figure><picture><source media="(max-width: 600px)" srcset="assets/dc-card-limits-sellers-mobile.svg"><img src="assets/dc-card-limits-sellers.svg" alt="Horizontal bars: ABC Technical Solution {cmp_['abc']['near_share']:.0%}; {len([r for r in cmp_['rows'] if r['charges'] >= 150]) - 1} other DCPS sellers between {cmp_['others_min']:.0%} and {cmp_['others_max']:.0%}."></picture><figcaption>Card merchant names as the bank reports them. <a href="data/dc-card-limits.json">Counts by seller</a>.</figcaption></figure>
<p>The same company appears in purchase-order records as ABC Technical Solutions Inc, where the site already flagged {len(a['purchase_order_groups'])} pairs or trios of orders each just under $10,000, the amount up to which <a href="dc.html">DC rules let buyers skip competing quotes</a>: {len(ddot_po)} at the District Department of Transportation and {len(dcps_po)} at DCPS. Several other DCPS office sellers show order groups near $10,000 too (listed under Other sellers below); on cards, ABC stands out.</p>
<p>What does it sell to schools? Its {apo['orders']} DCPS purchase orders in 2022–2025 ({millions(apo['total'])}) cite contract C16077 in {apo['contract_c16077_orders']} cases. That number appears in the order records only with this company: {cc['lines']} order lines from {long_date(datetime.fromisoformat(cc['first']).date())} on, {cc['dcps_lines']} of them at DCPS. We have not found its terms. The city purchasing office's <a href="{e(pt['source'])}">contracts portal</a> lists {pt['contracts']} contracts with the company, nearly all for Dell computers and other IT equipment at {pt['agencies']} agencies; {'none' if not pt['dcps'] else pt['dcps']} is for DCPS, and a search for C16077 finds nothing. DCPS contracts may simply not appear there. No Council contract filing names the company. The <a href="{e(d['odca_fy25']['dashboard'])}">DC Auditor's fiscal 2025 payment data</a> show {millions(d['odca_fy25']['abc']['cleared_usd'])} paid to the company that year across the city; card charges go through the card bank, so they are not part of that figure. It is not one of the company's <a href="{e(cc['dcss_listing']['url'])}">DC Supply Schedule</a> contracts, which in July 2022 covered industrial supplies and apparel (CW62372) and IT equipment and software (CW59406); the same list marks the company as a certified business enterprise, a DC local-business certification. {apo['supply_schedule_orders'] or 'None'} of the DCPS orders cite a schedule number, and {apo['no_contract_orders']} list no contract.</p>
<p>The 2022–2023 order titles we read mostly describe custodial or cleaning supplies for individual schools, with some IT equipment. {apo['near_10k_orders']} of the {apo['orders']} orders fall between $9,800 and $9,999.99.</p>
<p>The transportation department (DDOT) buys from the company by purchase order. Its {dt['orders']} orders in 2022–2025 total {millions(dt['total'])}. {dt['near_10k']} of them fall between $9,500 and $9,999.99, more than any other DDOT supplier ({dt['near_10k']} of DDOT's {dt['ddot_near_10k_all']} orders in that range; next are {e(sup_name(dt['next_suppliers'][0]['supplier']))} with {dt['next_suppliers'][0]['orders']} and {e(sup_name(dt['next_suppliers'][1]['supplier']))} with {dt['next_suppliers'][1]['orders']}). {dt['no_contract']} of the {dt['orders']} give no contract number, only entries such as "PO" or "N/A". The titles we read are mostly computers, printer supplies and software licences for its IT office, but a {long_date(datetime.fromisoformat(dt['jacket']['date']).date())} order for North Face soft-shell jackets ({money(dt['jacket']['amount'], True)}) cites C16077, and a 2026 order for fleece jackets printed with DDOT's name cites the contract number DDOT uses with the company for printer maintenance. Only two other agencies have five or more of its orders from $9,500 to $9,999.99: the Public Service Commission ({d['abc_po_near10k_agencies']['near_rows']['PSC'][0]} of {d['abc_po_near10k_agencies']['near_rows']['PSC'][1]}) and the employment services department ({d['abc_po_near10k_agencies']['near_rows']['DOES'][0]} of {d['abc_po_near10k_agencies']['near_rows']['DOES'][1]}).</p>
<p>Outside DCPS the card pattern is small. No seller has more than {od_top['near']} charges from $4,900 to $4,999.99 with any one agency; the most belong to {e(od_name)} at {e({'Fire & Emergency Medical Services': 'Fire and EMS'}.get(od_top['agency'], od_top['agency']))} ({od_top['near']} of its {od_top['charges']} charges). ABC Technical Solution itself has {od_abc['near']} of its {od_abc['charges']} card charges at DDOT in that range.</p>
<p>The card network files the company under computer maintenance and repair services. DCPS's card limit for services is $2,500, and {acat['over_2500_charges']} of these charges ({millions(acat['over_2500_total'])}) are above it. A merchant category describes the seller, not the item, so the order titles suggest goods; only receipts can show which limit applied, and whether any charge bought computers, which <a href="{DCPS_RULE}">DCPS's card rules</a> restrict or require prior approval for.</p>
<p><strong>What this does not show.</strong> The card file names no cardholder or school, so charges on one day may come from different schools buying separately. We have not seen an invoice or approval for any of these charges.</p>
<h3>Do agencies with earlier splitting findings still pile up under $5,000?</h3>
<p>Two of them do. Fire and EMS, where a 2004 inspector general audit (<a href="{FEMS_2004}">OIG No. 02-1-03MA</a>, PDF pp. 18–20) described split card purchases, has {rp['rows'][1]['near']} charges from $4,900 to $4,999.99 in 2022–2025, {rp['rows'][1]['ratio']:.1f} times a typical $100 range just below, more than DCPS's {rp['rows'][0]['ratio']:.1f}; {od_top['near']} of them are with {e(od_name)}{bt_html} The others have few charges in that range. A pile-up repeats the pattern, not the finding: it does not show that any of these charges was split.</p>
<div class="connection"><table><thead><tr><th>Agency</th><th>Earlier finding</th><th>$4,900–$4,999.99</th><th>Times typical</th></tr></thead><tbody>{rp_rows}</tbody></table></div>
<p class="small">Typical is the average of the eight $100 ranges from $4,000 to $4,799.99 for that agency. Youth Rehabilitation Services, where an agency table says the purchasing office approved dividing one electrical payment into four charges, has {yrs['near']} charges from $4,900 to $4,999.99 in these years, {yrs['ratio']:.1f} times typical. Citywide the figure is {hp['ratio']:.1f}.</p>
<h3>Do other agencies pile up under $2,500?</h3>
<p>Yes, about as much as DCPS. Outside DCPS, charges from $2,490 to $2,499.99 are {o2['ratio_other']:.1f} times as common as a typical $10 range in the $2,300s ({o2['bands']['other_agencies']['2490_2499']} charges); at DCPS the figure is {o2['ratio_dcps']:.1f}. Another {o2['bands']['other_agencies']['exactly_2500']} charges outside DCPS are exactly $2,500. No agency stands out: the most in that $10 range are at Fire and EMS ({o2['agencies_2490_2499_top'][0][1]}).</p>
<p>Outside DCPS, an agency made three or more charges of $2,000 to $2,500 with one seller on the same day {o2['same_day_groups']['groups']} times in 2022–2025. {o2['same_day_groups']['tenant_advocate_hotel_groups']} of those are hotel charges on the Office of the Tenant Advocate's cards; the office <a href="{e(o2['ota_program_source'])}">provides emergency housing</a> to tenants displaced by fires, floods or government closures. Most of the rest are registrations, memberships and travel. The largest, nine charges at the Attorney General's office, is a card-dispute rebill, not a purchase.</p>
<details><summary>Largest same-day groups and purchase orders</summary><div class="connection"><table><thead><tr><th>Date</th><th>Charges</th><th>Total</th><th>Largest</th></tr></thead><tbody>{day_rows}</tbody></table></div><p class="small">All {sd['days']} days are listed in the <a href="data/dc-card-limits.json">data file</a>. Outside DCPS, the seller had {a['all_agencies']['charges'] - ad['charges']} card charges with {a['all_agencies']['agencies'] - 1} other agencies.</p><div class="connection"><table><thead><tr><th>Order date</th><th>Agency</th><th>Purchase orders</th></tr></thead><tbody>{po_rows}</tbody></table></div><p class="small"><a href="dc-review.html#purchases">Order groups and payment checks</a></p></details>
<details><summary>Same-day groups by DCPS seller</summary><p>Days in 2022–2025 with two or more charges from one seller, each at or below $5,000, together above $5,000. Sellers with at least 150 DCPS charges; obvious variants of one name are combined.</p><div class="connection"><table><thead><tr><th>Seller</th><th>Days</th><th>Per 100 charges</th></tr></thead><tbody>{sd_rows}</tbody></table></div><p>One of these sellers has a court record. In September 2025 a federal jury found the owner of U.S. Office Solutions guilty of bribing DC Public Schools officials, who approved orders that were billed in full and only partly delivered (<a href="https://www.justice.gov/usao-dc/pr/former-district-columbia-public-schools-vendor-found-guilty-bribery-and-kickback-scheme">Justice Department</a>; <a href="https://oig.dc.gov/sites/default/files/Reports/DCOIG_Memo_SAR_20-00456-YM_Sentencing.pdf">sentencing memo, March 2026</a>). Those documents do not mention purchase cards or split charges, so the verdict does not explain the charges counted here.</p><p class="small">Schools buying from the same supplier on the same day would also produce these groups.</p></details>
<details><summary>Other sellers with many charges just under $5,000</summary><p>Merchant and agency pairs with at least 15 charges from $4,900 to $4,999.99. Laser Art Inc is the seller in the <a href="dc.html">ten-order, $99,997 example</a>.</p><div class="connection"><table><thead><tr><th>Card merchant name</th><th>Agency</th><th>Charges</th><th>Total</th></tr></thead><tbody>{merch_rows}</tbody></table></div><p>Several of these sellers also have purchase-order groups just under $10,000 that the <a href="dc-review.html#purchases">order screen</a> flagged. Names are matched by text only.</p><div class="connection"><table><thead><tr><th>Card merchant name</th><th>DCPS share near $5,000</th><th>Purchase-order name</th><th>Flagged order groups</th></tr></thead><tbody>{both_rows}</tbody></table></div><p class="small">{cmp_['dcps_share_of_citywide_near']:.0%} of all city card charges from $4,900 to $4,999.99 were made by DCPS.</p></details>
<details><summary>Bayne and MDM Office Systems</summary><p>Both companies are flagged for purchase-order groups in the <a href="dc-review.html#purchases">order screen</a>. Neither name appears in card records for 2022–2025, so this page adds nothing more on them.</p></details>
<details><summary>Have auditors found card splitting before?</summary><p>Yes, at DCPS, more than twenty years ago, when the limit was $2,500. Recent citywide audits flagged card review and approval, not splitting, and the DC Auditor has a card audit under way.</p><ul>{hist_items}</ul>{pol_p}<p class="small">These reports were read through a web reader; page numbers are the documents' printed pages.</p></details>{lh_html}
<details><summary>Records that would settle the question</summary><ul>{nxt}</ul></details>
<details><summary>Method, limits and sources</summary><p>All counts and sums were computed by the city's own map server from the <a href="{LAYER}">purchase card transactions layer</a>, which the Office of Contracting and Procurement publishes and refreshes monthly. No rows were downloaded one by one. The $5,000 goods limit is from <a href="{DCPS_RULE}">the DCPS purchase card page</a>. The baseline is the average of the eight $100 ranges from $4,000 to $4,799.99 ({hp['baseline_mean']:.0f} charges). The same comparison at amounts with no known limit shows no pile-up: charges from {oa[0]['range']} are {oa[0]['ratio']:.1f} times their baseline and charges from {oa[1]['range']} are {oa[1]['ratio']:.1f} times.</p><ul>{lim}</ul><p>This page was drafted with an AI assistant (Claude). Every figure on it is computed by the reproduction script from saved query results. Most of those results were first read from the server's responses in a browser on 19 December 2026 and transcribed, because that environment could not reach the city's server. On 20 December 2026 the script's --fetch run pulled the same queries from the live server and the counts and totals matched; the only differences were extra spaces in some names. Running the script with --fetch replaces the saved results with a live pull.</p><p>Exact queries:</p><ul class="small">{qs}</ul><p><a href="data/dc-card-limits.json">Results file</a> · <a href="{d['sources']['frozen_inputs']}">Frozen query results</a> · <a href="https://github.com/pranava0x0/sciencesleuth/blob/main/scripts/dc_card_limits.py">Reproduction code</a></p></details>
<p><a href="dc-review.html">← DC spending investigations</a></p>
</main><footer><a href="./">Science Sleuth</a><span>Data checked {checked}</span></footer><script src="navigation.js?v=1"></script></body></html>
'''


if __name__ == '__main__':
    if '--fetch' in sys.argv:
        fetch()
    build()
