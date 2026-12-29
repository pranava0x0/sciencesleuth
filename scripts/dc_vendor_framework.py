"""Which DC vendors look favored, and which have public money links to elected officials?

  python3 scripts/dc_vendor_framework.py fetch     # download the city's public layers (network)
  python3 scripts/dc_vendor_framework.py favor     # part 1: signs that a vendor keeps being chosen
  python3 scripts/dc_vendor_framework.py links     # part 2: gifts to campaigns, each graded by evidence
  python3 scripts/dc_vendor_framework.py compare   # do vendors with more signs give more often? (after both parts)

Everything is written under data/raw/ (gitignored), because part 2 names people. Nothing here writes
to docs/. A link is a public record that two names meet. It is not evidence of wrongdoing.

Privacy: address, phone and email columns are never requested. Owner rows are kept only for companies
that hold city orders or contracts. An individual donor is named only when the donor's name matches a
listed owner of the vendor AND the donor's stated employer is that vendor (or a longer or shorter form of
its name), or when officers.json lists that donor as an officer confirmed by hand. Other employees' gifts
are counted, not named. Standard library only.
"""
import argparse
import html
import json
import math
import re
import time
import urllib.parse
import urllib.request
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from dc_dates import order_time
from dc_vendor_profiles import NO_CONTRACT
from detectors.common import PO_LAYER

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / 'data/raw/new/vendor-framework'
BASE = 'https://maps2.dcgis.dc.gov/dcgis/rest/services/DCGIS_DATA/'
PAGE = 1000


def fiscal_years(today):
    """Fiscal 2022 up to the one that `today` falls in. DC's fiscal year starts on 1 October of the year before."""
    return [str(y) for y in range(2022, today.year + (today.month >= 10) + 1)]


YEARS = fiscal_years(date.today())
LAYERS = {
    'orders': (PO_LAYER, 'OBJECT_ID', 'FISCALYEAR IN (%s)' % ','.join(f"'{y}'" for y in YEARS),
               'PONUMBER,STATUS,CONTRACTNUMBER,SUPPLIER,POTOTAL,FISCALYEAR,AGENCY_ACRONYM,ORDEREDDATE,COMMODITYCODE,COMMODITYNAME'),
    'contracts': (BASE + 'Government_Operations/MapServer/37', 'OBJECTID', '1=1',
                  'CONTRACTNUMBER,SUPPLIER,TITLE,AGENCY_ACRONYM,AGENCY_NAME,AWARDDATE,STARTDATE,ENDDATE,CONTRACTAMOUNT,'
                  'PROCUREMENTMETHODDESCRIPTION,MARKETTYPE,CONTRACTTYPEDESCRIPTION,CURRENTOPTIONPERIOD,SOURCE'),
    'contributions': (BASE + 'Public_Service_WebMercator/MapServer/34', 'OBJECTID', "DATEOFRECEIPT >= TIMESTAMP '2018-01-01 00:00:00'",
                      'COMMITTEENAME,CANDIDATENAME,ELECTIONYEAR,CONTRIBUTORNAME,CONTRIBUTORTYPE,CONTRIBUTIONTYPE,EMPLOYER,AMOUNT,DATEOFRECEIPT'),
    'certified': (BASE + 'Business_Licensing_and_Grants_WebMercator/MapServer/33', 'OBJECTID', '1=1',
                  'BUSINESSNAME,PRINCIPALOWNER,PROPOSALPOINTS,CATEGORIES,STARTDATE,EXPIRATIONDATE'),
    'owners': (BASE + 'Business_Licensing_and_Grants_WebMercator/MapServer/2', 'OBJECTID', '1=1', 'NAME,BUSINESSNAME,STATUS'),
}

# Pay-to-play rule, DC Code 1-1163.34a and 1-1161.01(10C), as read on 28 December 2026: contracts sought and entered on
# or after this day count, a company is covered once contracts with overlapping periods total this much, and for goods,
# services and construction the ban lasts one year past the end of the contract. It covers the company and its senior
# officers, not owners as such, so check a grade B donor's role. City rules (27 DCMR 3901.3) extend it to council gifts
# when an agency's contract needs Council approval; the code's own wording on that point is unclear.
RULE_START = date(2022, 11, 9)
RULE_FLOOR = 250_000
RULE_TAIL_DAYS = 365
COUNCIL_FLOOR = 1_000_000   # in a 12-month period, DC Code 1-204.51
# Agencies outside the Mayor's line of authority, so a gift to the Mayor is not covered by their contracts. The rule names
# none; these are bodies the code sets up as independent (for example 1-603.01(13), 3-101, 6-623.01, 31-3171.02, 42-3531.02).
NOT_MAYORAL = {'OAG', 'OCFO', 'CFO', 'COUNCIL', 'DCC', 'UDC', 'DCPL', 'OIG', 'BOE', 'DCBOE', 'OCF', 'PSC', 'OPC', 'DCRB', 'DCHA', 'DCHFA', 'ODCA', 'OAH', 'BEGA', 'PCSB', 'DCPCSB', 'SBOE', 'CJCC', 'WMATA', 'DCWATER',
              'HBX', 'SCDC', 'DCOZ', 'OTA', 'ANC', 'PERB', 'OEA'}

FAVOR = dict(
    min_total=1_000_000,         # vendors below this since fiscal 2022 are not scored
    share=0.25, share_usd=1_000_000, share_years=2,   # same rule as dc_supplier_years.py
    noncomp_share=0.5, noncomp_usd=500_000,           # half of contract value awarded without competition
    near=(90_000, 100_000), band=(50_000, 150_000), near_min=8, near_ratio=2.0,   # just under the $100,000 small-purchase limit
    repeat_contracts=5, repeat_years=4,
    category_share=0.5, category_usd=2_000_000, category_suppliers=5,
    nocontract_share=0.5, nocontract_usd=500_000)

# Committees whose names do not say the office, or say it misleadingly. Read from the city's own candidate field and
# campaign finance reports. 'independent', 'party' and 'other' are not affiliated with a Mayor, Attorney General or
# councilmember, so the pay-to-play test does not run on them.
OFFICES = {
    'DC PROUD 2019': 'mayor', 'DC PROUD 2023': 'exempt',   # the law exempts inaugural and transition committees organized in 2022
    'JANEESE FOR DC TRANSITION COMMITTEE': 'mayor', 'JANEESE FOR DC INAUGURAL COMMITTEE': 'mayor',
    'SPIVA FOR DC AG': 'attorney general', 'KARL RACINE 2018': 'attorney general',
    'KENYAN MCDUFFIE 2018': 'council', 'KENYAN MCDUFFIE 2022': 'council', 'FRIENDS OF ROBERT WHITE': 'council', 'DIONNE FOR DC': 'council',
    'MARCUS GOODWIN FOR DC': 'council', 'MARCUS GOODWIN FOR DC 2020': 'council', 'RE-ELECT BRANDON TODD 2020': 'council', 'ELISSA 2018': 'council',
    'VINCE GRAY 2020': 'council', 'ANITA BONDS 2018': 'council', 'CHEH 2018': 'council', 'ALLEN FOR DC': 'council',
    'COMMITTEE TO RE - ELECT ZACHARY PARKER 2026': 'council', 'RE-ELECT TRAYON WHITE 2024': 'council', "PHIL'S FUND FOR CITIZEN SERVICE": 'council',
    'RE-ELECT MURIEL BOWSER OUR MAYOR': 'mayor',
    'NEIGHBORS UNITED FOR WARD 6': 'independent', 'WARD 1 RESIDENTS FOR BRIANNE': 'independent', 'COMMITTEE TO RECALL CHARLES ALLEN': 'independent',
    'PAUL STRAUSS': 'other', 'PAUL STRAUSS COMMITTEE 2026': 'other', 'OYE 4 DC': 'other',
}
GOVERNMENT = re.compile(r'\b(GENERAL SERVICES? ADMINISTRATION|US TREASURY|DISTRICT OF COLUMBIA|DC WATER|WASHINGTON METROPOLITAN AREA TRANSIT|GOVERNMENT OF|COUNTY|STATE OF)\b')

LEGAL = {'INC', 'INCORPORATED', 'LLC', 'CORP', 'CORPORATION', 'CO', 'COMPANY', 'LTD', 'LIMITED', 'LP', 'LLP', 'PC', 'PLLC', 'THE', 'LC', 'PLC'}


TRADE_NAME = re.compile(r'\bD\s*[/.]?\s*B\s*[/.]?\s*A\b\.?|\bT/A\b')
NOT_A_NAME = {'NA', 'NO', 'CA', 'DC', 'US', 'MD', 'VA', 'IT', 'HR', 'PR', 'RN'}   # what people type in the employer box


def name_key(name):
    s = re.sub(r"[.'’]", '', html.unescape(name or '').upper()).replace('&', ' AND ')
    s = re.sub(r'\bL\s+L\s+C\b', 'LLC', re.sub(r'[^A-Z0-9]+', ' ', s))
    return ' '.join(w for w in s.split() if w not in LEGAL)


def name_parts(name):
    return [k for k in map(name_key, TRADE_NAME.split(html.unescape(name or '').upper())) if k]


def company_key(name):
    """'The Example Co., Inc.' -> 'EXAMPLE'. Only spelling and legal form are removed, never real words. The legal name
    stands for the vendor, so 'Example Inc d/b/a Other' and 'Example Inc' are one vendor."""
    return next(iter(name_parts(name)), '')


def company_keys(name):
    """Every name a record gives: both sides of 'doing business as'. Two-character names such as 3M count."""
    return {k for k in name_parts(name) if len(k) >= 2 and k not in NOT_A_NAME}


def compact(keys):
    """The same names without spaces, so 'Acme Paint' meets 'AcmePaint'. Short names are left out: they collide."""
    return {c for c in (k.replace(' ', '') for k in keys) if len(c) >= 8}


def person_key(name):
    """(first, last, middle initial or ''), or None if this is not clearly a person's name."""
    s = re.sub(r"[.'’]", '', (name or '').upper()).strip()
    if ',' in s:
        last, _, first = s.partition(',')
        if first.strip() in {'JR', 'SR', 'II', 'III', 'IV', 'ESQ', 'MD', 'PHD', 'CPA'} | LEGAL:
            s = last
        else:
            s = first + ' ' + last
    words = [w for w in re.sub(r'[^A-Z\- ]', ' ', s).split() if w not in {'MR', 'MRS', 'MS', 'DR', 'JR', 'SR', 'II', 'III', 'IV', 'ESQ', 'MD', 'PHD', 'CPA'}]
    if not 2 <= len(words) <= 4 or set(words) & LEGAL or len(words[0]) < 2 or len(words[-1]) < 2:
        return None
    return words[0], words[-1], words[1][0] if len(words) > 2 else ''


def same_person(a, b):
    return bool(a and b) and a[:2] == b[:2] and (not a[2] or not b[2] or a[2] == b[2])


def employer_match(employer, keys):
    """'exact', 'near' (one name starts with the other, two words or more) or ''."""
    ks = company_keys(employer)
    if ks & keys or compact(ks) & compact(keys):
        return 'exact'
    for a in ks:
        for b in keys:
            short, long = sorted((a, b), key=len)
            if len(short.split()) >= 2 and len(short) >= 10 and long.startswith(short + ' '):
                return 'near'
    return ''


def office(committee, extra=None):
    """Which office a committee is for, read from its name. Unclear names return '' and are listed for review."""
    c = (committee or '').upper()
    known = {**OFFICES, **(extra or {})}.get(' '.join(c.split()))
    if known:
        return known
    if re.search(r'\bIEC\b|INDEPENDENT EXP|\bPAC\b', c):
        return 'independent'
    if re.search(r'\b(FOR|4)\b.*\bSENAT(E|OR)\b', c):   # DC's shadow senators hold no contracting power
        return 'other'
    if re.search(r'\bATTORNEY GENERAL\b|\b(FOR|4) AG\b', c):
        return 'attorney general'
    if re.search(r'\bMAYOR(AL)?\b', c):
        return 'mayor'
    if re.search(r'\bBOARD OF ED|\bSBOE\b|STATE BOARD|SCHOOL BOARD', c):
        return 'school board'
    if re.search(r'\b(FOR|4)\b.*\b(COUNCIL|WARD|CHAIR(MAN|WOMAN)?|AT[- ]LARGE)\b', c):   # 'Democrats for Zed Ward 5'
        return 'council'
    if re.search(r'\bDEMOCRAT|\bREPUBLICAN|\bGREEN PARTY', c):
        return 'party'
    if re.search(r'\bCONSTITUENTS?\b|\bCITIZEN SERVICE', c):
        return 'council'
    if re.search(r'\bCOUNCIL|\bWARD\b|\bCHAIR(MAN|WOMAN)?\b|\bAT[- ]LARGE\b', c):
        return 'council'
    return ''


def day(ms):
    return datetime.fromtimestamp(ms / 1000, timezone.utc).date() if isinstance(ms, (int, float)) else None


def order_date(ms):
    """Order timestamps carry the Eastern offset twice (see dc_dates.py); the other layers don't."""
    return order_time(ms).date() if isinstance(ms, (int, float)) else None


def get(url, tries=4):
    for i in range(tries):
        try:
            with urllib.request.urlopen(url, timeout=120) as r:
                d = json.load(r)
            if 'error' in d:
                raise RuntimeError(d['error'])
            return d
        except Exception:
            if i == tries - 1:
                raise
            time.sleep(3 * (i + 1))


def pages(layer, oid, where, fields):
    """Every distinct row, walking by object id. The order layer repeats ids, so an id cut by a page end is read again."""
    last, seen_at_edge = -1, set()
    while True:
        q = layer + '/query?' + urllib.parse.urlencode({
            'where': f'({where}) AND {oid} > {last}', 'outFields': f'{oid},{fields}', 'orderByFields': oid,
            'resultRecordCount': PAGE, 'returnGeometry': 'false', 'f': 'json'})
        rows = [f['attributes'] for f in get(q)['features']]
        if not rows:
            return
        full = len(rows) >= PAGE
        top = rows[-1][oid]
        if full and rows[0][oid] == top:
            raise RuntimeError('One object id fills a whole page')
        for r in rows:
            if full and r[oid] == top:
                continue
            yield r
        last = top - 1 if full else top


def fetch(only=None):
    RAW.mkdir(parents=True, exist_ok=True)
    for name in only or LAYERS:
        layer, oid, where, fields = LAYERS[name]
        expected = get(layer + '/query?' + urllib.parse.urlencode({'where': where, 'returnCountOnly': 'true', 'f': 'json'}))['count']
        vendors = vendor_names() if name == 'owners' else None
        read = kept = 0
        with (RAW / f'{name}.part').open('w') as out:
            for r in pages(layer, oid, where, fields):
                read += 1
                if vendors is not None and not company_keys(r['BUSINESSNAME']) & vendors:
                    continue
                r.pop(oid)
                out.write(json.dumps(r, separators=(',', ':')) + '\n')
                kept += 1
        if read != expected:
            raise RuntimeError(f'{name}: read {read} rows, the layer reports {expected}')
        (RAW / f'{name}.part').rename(RAW / f'{name}.jsonl')
        (RAW / f'{name}.meta.json').write_text(json.dumps(dict(source=layer, where=where, retrieved=date.today().isoformat(), read=read, kept=kept)))
        print(name, 'read', read, 'kept', kept, flush=True)


def load(name):
    with (RAW / f'{name}.jsonl').open() as f:
        return [json.loads(line) for line in f]


def vendor_names():
    return {k for t in ('orders', 'contracts') for r in load(t) for k in company_keys(r['SUPPLIER'])}


def agencies(label):
    return {a for a in (label or '').split('/') if a}


def mayoral(label):
    """True or False, or None when the record names no agency. One agency outside the Mayor's line is enough for False."""
    return not agencies(label) & NOT_MAYORAL if agencies(label) else None


def together(values):
    """Every agency the rows name, in a fixed order, so the answer does not depend on which row comes first."""
    return '/'.join(sorted({(v or '').strip() for v in values} - {''}))


def clean_orders(rows):
    """One row per order number; no cancelled or zero orders. In the city's table an order repeats only when its agency
    code stands for several offices (14 for the Mayor's office), and nothing says which one placed it, so all are kept."""
    groups = defaultdict(list)
    for r in rows:
        groups[r['PONUMBER']].append(r)
    best = [dict(max(g, key=lambda r: (r['POTOTAL'] or 0, json.dumps(r, sort_keys=True, default=str))),
                 AGENCY_ACRONYM=together(r['AGENCY_ACRONYM'] for r in g)) for g in groups.values()]
    return [r for r in best if (r['POTOTAL'] or 0) > 0 and not (r['STATUS'] or '').lower().startswith('cancel') and company_key(r['SUPPLIER'])]


def yearly(row):
    """Dollars for each 12 months of one row's own term, or its whole amount when the term is a year or less or undated.
    An option year has its own row and amount, so a row must not be spread over the whole contract."""
    start, end = day(row['STARTDATE']) or day(row['AWARDDATE']), day(row['ENDDATE'])
    days = (end - start).days if start and end else 0
    return (row['CONTRACTAMOUNT'] or 0) / (days / 365.25 if days > 366 else 1)


def clean_contracts(rows):
    """One record per contract number and vendor. The table has a row per version and option period, so take the
    largest amount seen, the first award, the last end date, the usual method and every agency named, rather than adding
    rows that may repeat. A contract with no end date on any row keeps end=None."""
    groups = defaultdict(list)
    for r in rows:
        v, n = company_key(r['SUPPLIER']), (r['CONTRACTNUMBER'] or '').strip()
        if v and n:
            groups[n, v].append(r)

    def usual(g, field):
        seen = Counter(r[field] for r in g if r[field])
        return min(seen, key=lambda x: (-seen[x], x), default='')
    return [dict(number=n, vendor=v, name=usual(g, 'SUPPLIER'), names=sorted({r['SUPPLIER'] for r in g}), title=usual(g, 'TITLE'),
                 agency=together(r['AGENCY_ACRONYM'] for r in g), award=min(filter(None, (day(r['AWARDDATE']) or day(r['STARTDATE']) for r in g)), default=None),
                 end=max(filter(None, (day(r['ENDDATE']) for r in g)), default=None), amount=max(r['CONTRACTAMOUNT'] or 0 for r in g), year_usd=max(map(yearly, g)),
                 method=usual(g, 'PROCUREMENTMETHODDESCRIPTION'), market=usual(g, 'MARKETTYPE'), rows=len(g)) for (n, v), g in groups.items()]


def net_gifts(rows):
    """Gifts less any refund. A negative row takes money off the same donor's latest earlier gifts to the same committee.
    On 28 December 2026 the city's table had no negative row dated after 2015, so a recent refund may be missing from it."""
    rows = [dict(r) for r in rows]
    earlier = defaultdict(list)
    for r in sorted((r for r in rows if r['AMOUNT'] and r['DATEOFRECEIPT']), key=lambda r: (r['DATEOFRECEIPT'], r['AMOUNT'] < 0)):
        pile = earlier[' '.join((r['COMMITTEENAME'] or '').upper().split()), ' '.join((r['CONTRIBUTORNAME'] or '').upper().split())]
        if r['AMOUNT'] > 0:
            pile.append(r)
            continue
        back = -r['AMOUNT']
        while pile and back > 0:
            cut = min(back, pile[-1]['AMOUNT'])
            pile[-1]['AMOUNT'] -= cut; back -= cut
            if not pile[-1]['AMOUNT']:
                pile.pop()
    return [r for r in rows if (r['AMOUNT'] or 0) > 0]


def noncompetitive(method):
    """True, False, or None when the record does not say. Human Care Agreements are None: the city signs one with every
    provider that qualifies, so they are neither a bidding contest nor a favor to one company."""
    m = (method or '').lower()
    if not m or 'human care' in m:
        return None
    if re.search(r'sole|\b(non|not|no|without)\b[\s-]*(open |openly |full |full and open )?compet|noncompet|emergency|exempt|unsolicited', m):
        return True
    if re.search(r'compet|sealed|bid|proposal|quot|ifb|rfp|small purchase|schedule|gsa|cooperative', m):
        return False
    return None


def favor(orders, contracts, certified=(), p=FAVOR, unfinished=None):
    """Score each vendor on six signs. A fiscal year that is still running (`unfinished`) is left out of the yearly shares,
    because one early order can look like a large part of an agency's year."""
    agency_year, sup_agency_year = Counter(), Counter()
    cat, cat_sup = Counter(), Counter()
    v = defaultdict(lambda: dict(total=0.0, orders=0, years=set(), agencies=Counter(), near=0, band=0, nocon=0.0, names=Counter()))
    near = band = 0
    for r in orders:
        k, amt = company_key(r['SUPPLIER']), r['POTOTAL']
        ag, fy, x = (r['AGENCY_ACRONYM'] or '').strip(), str(r['FISCALYEAR']), v[k]
        x['total'] += amt; x['orders'] += 1; x['years'].add(fy); x['agencies'][ag] += amt; x['names'][' '.join(r['SUPPLIER'].split())] += 1
        if ag:
            agency_year[ag, fy] += amt; sup_agency_year[k, ag, fy] += amt
        c = (r.get('COMMODITYNAME') or '').strip()
        if c:
            cat[c] += amt; cat_sup[c, k] += amt
        if p['band'][0] <= amt <= p['band'][1]:
            band += 1; x['band'] += 1
            if p['near'][0] <= amt < p['near'][1]:
                near += 1; x['near'] += 1
        if (r['CONTRACTNUMBER'] or '').strip().upper() in NO_CONTRACT:
            x['nocon'] += amt
    usual = near / band if band else 0
    suppliers = Counter(c for c, _ in cat_sup)
    big_share, big_cat = defaultdict(lambda: defaultdict(list)), defaultdict(list)
    for (k, ag, fy), amt in sup_agency_year.items():
        s = amt / agency_year[ag, fy]
        if fy != unfinished and s >= p['share'] and amt >= p['share_usd']:
            big_share[k][ag].append((fy, round(s, 3)))
    for (c, k), amt in cat_sup.items():
        if suppliers[c] >= p['category_suppliers'] and amt >= p['category_usd'] and amt / cat[c] >= p['category_share']:
            big_cat[k].append((c, round(amt / cat[c], 3), round(amt), suppliers[c]))
    con = defaultdict(list)
    for c in contracts:
        con[c['vendor']].append(c)
    cbe = {key: r for r in certified for key in company_keys(r['BUSINESSNAME'])}
    out = []
    for k, x in v.items():
        if x['total'] < p['min_total'] or GOVERNMENT.search(k):
            continue
        mine = con.get(k, [])
        said = [c for c in mine if noncompetitive(c['method']) is not None]
        non = sum(c['amount'] for c in said if noncompetitive(c['method']))
        base = sum(c['amount'] for c in said)
        years = {c['award'].year for c in mine if c['award']}
        flags = {}
        steady = {a: y for a, y in big_share[k].items() if len(y) >= p['share_years']}
        if steady:
            flags['large share of one agency, repeatedly'] = steady
        if non >= p['noncomp_usd'] and non / base >= p['noncomp_share']:
            flags['most contract value awarded without open competition'] = dict(usd=round(non), share=round(non / base, 3), methods=dict(Counter(c['method'] for c in said if noncompetitive(c['method']))))
        if x['near'] >= p['near_min'] and x['near'] / x['band'] >= p['near_ratio'] * usual:
            flags['many orders just under $100,000'] = dict(orders=x['near'], of=x['band'], usual_share=round(usual, 3))
        if len(mine) >= p['repeat_contracts'] and len(years) >= p['repeat_years']:
            flags['keeps winning contracts'] = dict(contracts=len(mine), award_years=len(years))
        if big_cat[k]:
            flags['dominates a purchase category'] = big_cat[k]
        if x['nocon'] >= p['nocontract_usd'] and x['nocon'] / x['total'] >= p['nocontract_share']:
            flags['most order value cites no contract'] = dict(usd=round(x['nocon']), share=round(x['nocon'] / x['total'], 3))
        c = cbe.get(k)
        out.append(dict(key=k, name=x['names'].most_common(1)[0][0], total=round(x['total']), orders=x['orders'], years=len(x['years']),
                        agencies=[(a, round(t)) for a, t in x['agencies'].most_common(3)], signs=len(flags), flags=flags,
                        contracts=len(mine), method_known=len(said), service_agreements=sum('human care' in c['method'].lower() for c in mine), set_aside=sum('aside' in c['market'].lower() for c in mine),
                        certified_points=c['PROPOSALPOINTS'] if c else None))
    out.sort(key=lambda r: (-r['signs'], -r['total']))
    return out


def rule_window(contracts, gift_day, kind, unnamed=False):
    """Contracts that made the company 'covered' toward this office on the day of the gift, or [] if under the floor.

    Only contracts that ran at the same time are added up. The ban also covers the bidding period, which the table does not
    date, so this misses earlier gifts. The council test uses contracts above $1 million in all; doubts() says
    which of them may not pass that in 12 months. A contract with no end date counts as still running. One with no agency
    on record counts toward the Mayor only with unnamed=True."""
    if kind not in {'mayor', 'council', 'attorney general'}:
        return []
    hit = []
    for c in contracts:
        if not c['award'] or c['award'] < RULE_START or gift_day < c['award']:
            continue
        if c['end'] and gift_day > c['end'] + timedelta(days=RULE_TAIL_DAYS):
            continue
        if kind == 'mayor' and not (mayoral(c['agency']) or unnamed and not c['agency']) or kind == 'attorney general' and 'OAG' not in agencies(c['agency']):
            continue
        if kind == 'council' and c['amount'] <= COUNCIL_FLOOR:
            continue
        hit.append(c)
    groups = [[c for c in hit if c['award'] <= d['award'] and (not c['end'] or c['end'] >= d['award'])] for d in hit]
    best = max(groups, key=lambda g: sum(c['amount'] for c in g), default=[])
    return best if sum(c['amount'] for c in best) >= RULE_FLOOR else []


def doubts(contracts, kind):
    """What to look up by hand, contract by contract, before calling a gift covered."""
    out = []
    for c in contracts:
        if c['award'] < RULE_START + timedelta(days=365):
            out.append(f"{c['number']}: awarded in the first year of the rule, so exempt if it was advertised before 9 November 2022")
        if kind == 'council' and c['year_usd'] <= COUNCIL_FLOOR:
            out.append(f"{c['number']}: may not pass $1 million in 12 months, so may not have needed Council approval")
    return out


def rule_orders(rows, gift_day, kind):
    """Weaker sign than rule_window: the vendor's orders in the year before the gift, from agencies under the Mayor.
    Building contracts are mostly missing from the contract table, so orders are the only trace of them. An order can sit
    under a contract signed before the rule began, which is exempt, so this only says where to look."""
    if kind != 'mayor' or gift_day < RULE_START:
        return None
    hit = [(a, c) for d, a, ag, c in rows if mayoral(ag) and max(RULE_START, gift_day - timedelta(days=365)) <= d <= gift_day]
    usd = round(sum(a for a, _ in hit))
    return dict(orders=len(hit), usd=usd, contracts=sorted({c for _, c in hit if c})[:8]) if usd >= RULE_FLOOR else None


def links(orders, contracts, contributions, owners, certified, offices=None, officers=None):
    """Gifts tied to each vendor, by grade:
      A  the company itself gave (same name after removing legal form)
      B  a listed owner gave and stated this company as employer (named)
      C  people who stated this company as employer gave (counted, never named)
         An officer confirmed by hand (officers.json: {vendor key: [names]}) is graded B whatever employer they state,
         marked 'confirmed officer', because officers sometimes state another employer or none.
      D  someone with a listed owner's name gave with another or no employer (counted, never named; may be a stranger)
    """
    keys, total, placed = defaultdict(set), Counter(), defaultdict(list)
    for r in orders:
        k = company_key(r['SUPPLIER']); total[k] += r['POTOTAL']; keys[k] |= company_keys(r['SUPPLIER']) | {k}
        d = order_date(r.get('ORDEREDDATE'))
        if d:
            placed[k].append((d, r['POTOTAL'], (r['AGENCY_ACRONYM'] or '').strip(), (r['CONTRACTNUMBER'] or '').strip()))
    con = defaultdict(list)
    for c in contracts:
        con[c['vendor']].append(c); keys[c['vendor']] |= {k for n in c['names'] for k in company_keys(n)} | {c['vendor']}
    by_alias = defaultdict(set)
    for v, ks in keys.items():
        for k in ks:
            by_alias[k].add(v)
    squeezed = defaultdict(set)
    for v, ks in keys.items():
        for k in compact(ks):
            squeezed[k].add(v)

    def named(text):
        ks = company_keys(text)
        return {v for k in ks for v in by_alias.get(k, ())} | {v for k in compact(ks) for v in squeezed.get(k, ())}
    own = defaultdict(set)
    for r in owners:
        pk = person_key(r['NAME'])
        for k in company_keys(r['BUSINESSNAME']):
            for v in by_alias.get(k, ()):
                if pk:
                    own[v].add(pk)
    for r in certified:
        for part in re.split(r'[;/]| AND | & ', (r['PRINCIPALOWNER'] or '').upper()):
            pk = person_key(part)
            for k in company_keys(r['BUSINESSNAME']):
                for v in by_alias.get(k, ()):
                    if pk:
                        own[v].add(pk)
    confirmed = defaultdict(set)
    for v, names in (officers or {}).items():   # a key may give the trade name too, as in 'EXAMPLE T A OTHER'
        confirmed[company_key(re.sub(r'\bT A\b', 'T/A', v))] |= {person_key(n) for n in names} - {None}
    for v, ps in confirmed.items():
        own[v] |= ps
    owner_of = defaultdict(set)
    for v, ps in own.items():
        for q in ps:
            owner_of[q[:2]].add(v)
    prefix = defaultdict(set)
    for k, vs in by_alias.items():
        if len(k.split()) >= 2:
            prefix[' '.join(k.split()[:2])] |= vs
    out = defaultdict(list)
    for g in net_gifts(contributions):
        amt, when = g['AMOUNT'] or 0, day(g['DATEOFRECEIPT'])
        if not when:
            continue
        kind = (g['CONTRIBUTORTYPE'] or '').lower()
        rec = dict(committee=' '.join((g['COMMITTEENAME'] or '').split()), candidate=g['CANDIDATENAME'], year=g['ELECTIONYEAR'], amount=amt, date=when.isoformat())
        rec['office'] = office(rec['committee'], offices)
        pk = person_key(g['CONTRIBUTORNAME'])
        if 'individual' not in kind and 'candidate' not in kind:
            hits = named(g['CONTRIBUTORNAME'])
            if not kind.strip():   # type left blank: an owner whose company carries the same name is a person, not the company
                hits = {v for v in hits if not any(same_person(pk, q) for q in own.get(v, ()))}
            for v in hits:
                out[v].append(dict(rec, grade='A', donor=g['CONTRIBUTORNAME'], type=g['CONTRIBUTORTYPE']))
            if hits or kind.strip():
                continue
        cand = named(g['EMPLOYER'])
        for k in company_keys(g['EMPLOYER']):
            if len(k.split()) >= 2:
                cand |= prefix.get(' '.join(k.split()[:2]), set())
        matched = set()
        for v in cand:
            m = employer_match(g['EMPLOYER'], keys[v])
            if not m:
                continue
            matched.add(v)
            if any(same_person(pk, q) for q in own.get(v, ())):
                out[v].append(dict(rec, grade='B', donor=g['CONTRIBUTORNAME'], employer=g['EMPLOYER'], employer_match=m))
            elif m == 'exact':
                out[v].append(dict(rec, grade='C'))
        if pk:
            for v in owner_of.get(pk[:2], set()) - matched:
                if any(same_person(pk, q) for q in confirmed.get(v, ())):
                    out[v].append(dict(rec, grade='B', donor=g['CONTRIBUTORNAME'], employer=g['EMPLOYER'], employer_match='confirmed officer'))
                elif any(same_person(pk, q) for q in own[v]):
                    out[v].append(dict(rec, grade='D'))
    res = []
    for v, gs in out.items():
        grades = {x: [g for g in gs if g['grade'] == x] for x in 'ABCD'}
        for g in grades['A'] + grades['B']:
            mine, when = con.get(v, []), date.fromisoformat(g['date'])
            hit = rule_window(mine, when, g['office'])
            g['covered_by'] = [(c['number'], round(c['amount']), c['award'].isoformat(), c['end'].isoformat() if c['end'] else 'no end date', c['agency']) for c in hit]
            g['check'] = doubts(hit, g['office'])
            g['agency_not_recorded'] = [] if hit else [c['number'] for c in rule_window(mine, when, g['office'], unnamed=True)]   # look these up by hand
            g['recent_orders'] = rule_orders(placed.get(v, []), when, g['office'])
        shown = grades['A'] + grades['B']
        res.append(dict(key=v, orders_total=round(total[v]), contracts=len(con.get(v, [])),
                        sums={x: dict(gifts=len(y), usd=round(sum(g['amount'] for g in y), 2)) for x, y in grades.items()},
                        by_recipient=Counter({c: round(sum(g['amount'] for g in shown if g['committee'] == c), 2) for c in {g['committee'] for g in shown}}).most_common(),
                        named=sorted(shown, key=lambda g: g['date']), rule_checks=sum(bool(g['covered_by']) for g in shown),
                        unnamed_checks=sum(bool(g['agency_not_recorded']) for g in shown), order_checks=sum(bool(g['recent_orders']) and not g['covered_by'] for g in shown)))
    res.sort(key=lambda r: (-r['rule_checks'], -r['order_checks'], -(r['sums']['A']['usd'] + r['sums']['B']['usd']), r['key']))
    return res


BANDS = (1_000_000, 5_000_000, 20_000_000)


def compare(scored, linked):
    """Do vendors with two or more signs give more often than the rest, among vendors of similar size?

    A vendor counts as giving if it has any grade A or B gift. Mantel-Haenszel odds ratio over three bands of order
    value, with a continuity-corrected chi-square test."""
    gave = {r['key'] for r in linked if r['named']}
    table = {b: [[0, 0], [0, 0]] for b in BANDS}   # band -> [2+ signs, 0-1 signs] x [gave, did not]
    for r in scored:
        band = max((b for b in BANDS if r['total'] >= b), default=BANDS[0])
        table[band][r['signs'] < 2][r['key'] not in gave] += 1
    top = bottom = seen = expected = spread = 0.0
    for (a, b), (c, d) in table.values():
        n = a + b + c + d
        if n < 2:
            continue
        top += a * d / n; bottom += b * c / n
        seen += a; expected += (a + b) * (a + c) / n
        spread += (a + b) * (c + d) * (a + c) * (b + d) / (n * n * (n - 1))
    chi = max(abs(seen - expected) - 0.5, 0) ** 2 / spread if spread else 0.0
    return dict(bands={str(b): dict(signs=t[0], few_signs=t[1]) for b, t in table.items()},
                odds_ratio=round(top / bottom, 3) if bottom else None, p=round(math.erfc(math.sqrt(chi / 2)), 4))


def save(name, body):
    (RAW / name).write_text(json.dumps(body, indent=1, default=str) + '\n')


def main():
    a = argparse.ArgumentParser()
    a.add_argument('step', choices=['fetch', 'favor', 'links', 'compare'])
    a.add_argument('--only', nargs='*', choices=list(LAYERS))
    a = a.parse_args()
    if a.step == 'fetch':
        return fetch(a.only)
    if a.step == 'compare':
        out = compare(*(json.loads((RAW / f'{x}.json').read_text()) for x in ('favor', 'links')))
        save('compare.json', out)
        return print(json.dumps(out))
    orders, contracts, certified = clean_orders(load('orders')), clean_contracts(load('contracts')), load('certified')
    if a.step == 'favor':
        rows = favor(orders, contracts, certified, unfinished=YEARS[-1])
        save('favor.json', rows)
        print(len(rows), 'vendors scored;', dict(sorted(Counter(r['signs'] for r in rows).items(), reverse=True)))
    else:
        f = RAW / 'offices.json'
        gifts = load('contributions')
        offices = json.loads(f.read_text()) if f.exists() else None
        rows = links(orders, contracts, gifts, load('owners'), certified, offices, json.loads(o.read_text()) if (o := RAW / 'officers.json').exists() else None)
        save('links.json', rows)
        unclear = Counter()
        for g in gifts:
            if not office(g['COMMITTEENAME'], offices):
                unclear[g['COMMITTEENAME']] += g['AMOUNT'] or 0
        save('unclear-offices.json', unclear.most_common())
        print(len(rows), 'vendors with any gift;', sum(bool(r['named']) for r in rows), 'with a grade A or B gift;', sum(bool(r['rule_checks']) for r in rows), 'to check against the pay-to-play rule by contract,', sum(bool(r['order_checks']) for r in rows), 'with recent orders to look at;', len(unclear), 'committees with no clear office')


if __name__ == '__main__':
    main()
