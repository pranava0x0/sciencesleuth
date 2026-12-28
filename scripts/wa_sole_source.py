"""Washington state agency contracts: piles at the direct-buy limits, and sole-source and emergency contracts, fiscal years 2022-2025.

Builds docs/data/wa-sole-source.json, two chart SVGs and docs/wa-sole-source.html
from compact inputs kept in data/evidence/wa-sole-source/.

    python3 scripts/wa_sole_source.py            # rebuild outputs from the frozen inputs
    python3 scripts/wa_sole_source.py --freeze   # rebuild the frozen inputs from the raw downloads first

--freeze needs the four CSV files saved by scripts/wa_sole_source_fetch.py under
$SLEUTH_RAW/washington/ (default data/raw/new/washington/).

A pile of contracts at a purchasing limit, or a sole-source contract, is not evidence of
improper conduct. Sole source is lawful when only one supplier can do the work. Payee names
that do not look like organizations are withheld at freeze time. Python standard library only.
"""
import csv
import hashlib
import html
import json
import os
import re
import statistics
import sys
from collections import Counter, defaultdict
from datetime import datetime
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW = Path(os.environ.get('SLEUTH_RAW', ROOT / 'data/raw/new')) / 'washington'
EVID = ROOT / 'data/evidence/wa-sole-source'
DOCS = ROOT / 'docs'
YEARS = (2022, 2023, 2024, 2025)
START, END = '2021-07-01', '2025-07-01'      # contracts that started in fiscal years 2022-2025
LIMITS = (30_000, 40_000)                    # direct buy level 1 and level 2, March 2020 to August 2025
PLACEBOS = tuple(v for v in range(20_000, 80_000, 5_000) if v not in LIMITS)
WIDTH = 1_000                                # window and bin width in dollars
CAP = 150_000                                # amounts above this are not kept in the frozen histogram
BIN_LO, BIN_HI = 15_000, 60_000
NAMELESS = 'Individual or unclassified payee (name withheld)'
CLASSES = ('db', 'ss', 'ss_exempt', 'em', 'other')

U_DATA = 'https://data.wa.gov/d/'
U_RCW140 = 'https://app.leg.wa.gov/RCW/default.aspx?cite=39.26.140'
U_RCW125 = 'https://app.leg.wa.gov/RCW/default.aspx?cite=39.26.125'
U_RCW210 = 'https://app.leg.wa.gov/RCW/default.aspx?cite=39.26.210'
U_RCW010 = 'https://app.leg.wa.gov/RCW/default.aspx?cite=39.26.010'
U_DB = 'https://des.wa.gov/policies-legal/policies-laws-rules-search/direct-buy-procurementspurchases-des-125-03'
U_DBPDF_OLD = 'https://des.wa.gov/sites/default/files/policy-documents/Archived-POL-DES-125-03DirectBuy-2020-03-17-2025-08-31.pdf'
U_DBPDF_2022 = 'https://des.wa.gov/sites/default/files/policy-documents/ArchivedPolicy-DES-125-03DirectBuy20220318.pdf'
U_DBPDF_NEW = 'https://des.wa.gov/sites/default/files/policy-documents/POL-DES-125-03DirectBuy_0.pdf'
U_SS = 'https://des.wa.gov/policies-legal/policies-laws-rules-search/sole-source-contracts-des-140-00'
U_SSPDF = 'https://des.wa.gov/sites/default/files/policy-documents/Policy-DES-140-00SoleSource.pdf'
U_SSCD = 'https://des.wa.gov/purchase/washington-state-procurement-manual/access-sole-source-contracts-database'
U_POST = 'https://des.wa.gov/about/sole-source-and-emergency-purchases'
U_REPORT = 'https://des.wa.gov/policies-legal/policies-laws-rules-search/reporting-agency-contracts-des-210-01'

ORG_WORDS = set('''INC INCORPORATED LLC LLP LP LTD CORP CORPORATION CO COMPANY COMPANIES UNIVERSITY COLLEGE INSTITUTE SCHOOL SCHOOLS ASSOCIATION ASSOC ASSOCIATES
FOUNDATION SERVICES SERVICE SYSTEMS SYSTEM GROUP SOLUTIONS TECHNOLOGIES TECHNOLOGY TECH CENTER CENTRE COUNCIL COMMISSION DEPARTMENT DEPT STATE COUNTY CITY TRIBE TRIBAL
NATION HEALTH HOSPITAL MEDICAL CLINIC BANK PARTNERS PARTNERSHIP CONSULTING CONSULTANTS LABS LAB LABORATORY LABORATORIES SOFTWARE ENTERPRISES INDUSTRIES INTERNATIONAL
AGENCY AUTHORITY DISTRICT PORT SOCIETY NETWORK NORTHWEST WASHINGTON AMERICAN NATIONAL TRUST FUND BOARD OFFICE INSURANCE ENGINEERING CONSTRUCTION SUPPLY SUPPLIES
COMMUNICATIONS MEDIA DESIGN RESEARCH EDUCATION COMMUNITY ALLIANCE COALITION PROGRAM PROGRAMS PRESS PUBLISHING PUBLISHERS LIFESCIENCES SCIENCES SCIENTIFIC PHARMA
PHARMACY DIGITAL DATA CLOUD ANALYTICS MANAGEMENT RESOURCES HOLDINGS DEVELOPMENT SECURITY SAFETY ENERGY POWER ELECTRIC WATER EQUIPMENT MACHINERY PRODUCTS MEDICINE
LEARNING OF AND FOR THE'''.split())



def _stable(o, nd):
    """Round floats so results files match across platforms (float sums differ in the last digit)."""
    if isinstance(o, float):
        return round(o, nd)
    if isinstance(o, dict):
        return {k: _stable(v, nd) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_stable(v, nd) for v in o]
    return o

def cents(x):
    return Decimal(str(x)).quantize(Decimal('.01'))


def money(x, places=0):
    return f'${Decimal(str(x)):,.{places}f}'


def e(s):
    return html.escape(str(s))


def pct(a, b, places=1):
    return f'{100 * a / b:.{places}f}%' if b else '—'


def parse_amount(s):
    s = (s or '').replace('$', '').replace(',', '').strip()
    neg = s.startswith('(') or s.startswith('-')
    s = s.strip('()-').strip()
    try:
        v = float(s)
    except ValueError:
        return None
    return -v if neg else v


def parse_day(s):
    s = (s or '').strip()
    m = re.match(r'(\d{4})-(\d\d)-(\d\d)', s)
    if m:
        y, mo, d = map(int, m.groups())
    else:
        m = re.match(r'(\d{1,2})/(\d{1,2})/(\d{4})$', s)
        if not m:
            return None
        mo, d, y = map(int, m.groups())
    if not (1990 <= y <= 2035 and 1 <= mo <= 12 and 1 <= d <= 31):
        return None
    return f'{y:04d}-{mo:02d}-{d:02d}'


def classify(t):
    """Procurement type text -> class. Emergency first, then sole source (filed or exempt), then direct buy."""
    t = (t or '').strip().lower().replace('–', '-')
    if 'emergency' in t:
        return 'em'
    if 'sole' in t:
        return 'ss_exempt' if 'exempt' in t else 'ss'
    if 'direct buy' in t or 'direct-buy' in t or 'non-competitive' in t or 'non competitive' in t or 'noncompetitive' in t:
        return 'db'
    return 'other'


def vendor_key(name):
    s = re.sub(r'[^A-Z0-9& ]', ' ', (name or '').upper())
    s = re.sub(r'\b(INC|LLC|LLP|LP|LTD|CORP|CORPORATION|CO|COMPANY|THE)\b', ' ', s)
    return re.sub(r'\s+', ' ', s).strip()


def is_org(name):
    words = set(re.sub(r'[^A-Z0-9& ]', ' ', (name or '').upper()).split())
    return bool(words & ORG_WORDS) or any(ch.isdigit() for ch in name or '')


def fiscal_year(day):
    return int(day[:4]) + (1 if day[5:7] >= '07' else 0)


def small_flag(r):
    return int(r['small_business'].strip().upper() in ('Y', 'YES') or r['veteran'].strip().upper() in ('Y', 'YES'))


def fnum(v):
    v = float(v)
    return int(v) if v == int(v) else round(v, 2)


# ---------------------------------------------------------------- freeze

def freeze():
    manifest = json.loads((RAW / 'manifest.json').read_text())
    families = defaultdict(list)
    per_year = {}
    for ds in manifest['datasets']:
        fy = ds['fiscal_year']
        n = 0
        for r in csv.DictReader(open(RAW / ds['file'], encoding='utf-8')):
            r['fy'] = fy
            r['a'] = parse_amount(r['cost_of_contract'])
            r['amend'] = (r.get('agency_contract_amendment') or '').strip().upper()
            code = r['agency_number_agency_name'].split(' - ')[0].strip()
            families[(code, r['agency_contract_no'].strip().upper())].append(r)
            n += 1
        per_year[fy] = n
    amounts = defaultdict(Counter)
    by_agency_limit = defaultdict(Counter)
    exact_vendor = Counter()
    exact_purpose = Counter()
    agencies = {}
    names = {}
    sole = []
    stats = Counter()
    purposes = {}
    for (code, num), rs in families.items():
        rs.sort(key=lambda r: r['fy'])
        names[code] = rs[-1]['agency_number_agency_name'].split(' - ', 1)[-1].strip()
        orig = [r for r in rs if r['amend'] in ('', num)] or rs
        r0 = orig[0]
        days = [d for d in (parse_day(r['contract_effective_start']) for r in rs) if d]
        start = min(days) if days else None
        classes = {classify(r['procurement_type']) for r in rs}
        fam_class = 'ss' if 'ss' in classes else 'em' if 'em' in classes else 'ss_exempt' if 'ss_exempt' in classes else 'other'
        peak = max((r['a'] or 0) for r in rs)
        ag = agencies.setdefault(code, Counter())
        ag['n'] += 1
        ag['usd'] += max(peak, 0)
        if fam_class != 'other':
            ag['n_' + fam_class] += 1
            ag['usd_' + fam_class] += max(peak, 0)
        # Part A: first-reported amount of contracts that started in fiscal years 2022-2025.
        first = r0['a']
        stats['families'] += 1
        if not start or not (START <= start < END):
            stats['start_outside_window_or_missing'] += 1
        elif not first or first <= 0:
            stats['no_positive_amount'] += 1
        elif first > CAP:
            stats['above_cap'] += 1
        else:
            c0 = classify(r0['procurement_type'])
            amounts[f'{c0}|{small_flag(r0)}'][fnum(first)] += 1
            stats['in_histogram'] += 1
            lim = by_agency_limit[code]
            lim['n'] += 1
            if c0 == 'db':
                lim['db'] += 1
            for L in LIMITS:
                if first == L:
                    lim[f'all{L}'] += 1
                    if c0 == 'db':
                        lim[f'db{L}'] += 1
                        exact_vendor[(code, r0['contractor_name_search_for'].strip(), L)] += 1
                        if L == 30_000:
                            exact_purpose[(code, re.sub(r'\s+', ' ', r0['purpose_of_the_contract']).strip()[:60])] += 1
        # Part B: every sole-source or emergency family.
        if fam_class in ('ss', 'em'):
            name = r0['contractor_name_search_for'].strip()
            shown = name if is_org(name) else NAMELESS
            sole.append([code, shown, vendor_key(name) if is_org(name) else 'x' + hashlib.sha1(vendor_key(name).encode()).hexdigest()[:8], fam_class, start or '',
                         fnum(first or 0), fnum(peak), len(rs), num])
            if peak >= 100_000:
                purposes[num + '|' + code] = re.sub(r'\s+', ' ', (r0['purpose_of_the_contract_1'] or r0['purpose_of_the_contract']))[:70].strip()
    EVID.mkdir(parents=True, exist_ok=True)
    w = lambda name, obj: (EVID / name).write_text(json.dumps(obj, separators=(',', ':'), ensure_ascii=False, sort_keys=True) + '\n')
    w('source.json', dict(
        retrieved=manifest['retrieved_utc'], datasets=manifest['datasets'],
        rule='One family per agency number and contract number across the four files. Part A keeps families whose earliest effective date falls from 1 July 2021 to 30 June 2025 and whose first-reported '
             'amount is from $0.01 to $150,000, with the class and flags of the first (original) row. Part B keeps every family any of whose rows says sole source or emergency.',
        class_rule='emergency if the type text contains "emergency"; sole source exempt if it contains "sole" and "exempt"; sole source if it contains "sole"; direct buy if it contains direct buy or non-competitive; otherwise other.',
        rows_per_year=per_year, families=dict(stats)))
    w('amounts.json', dict(note='Counts of contracts by class|flag (flag 1 = small business or veteran flag is Y) and first-reported amount in dollars.', counts={k: {str(a): n for a, n in sorted(v.items())} for k, v in sorted(amounts.items())}))
    w('agencies.json', dict(note='Per agency number: contract families (n) and their largest reported amount (usd, whole dollars) in total and by class; limit counts for part A.',
                            names=dict(sorted(names.items())), totals={c: {k: int(v) for k, v in sorted(a.items())} for c, a in sorted(agencies.items())},
                            limits={c: dict(sorted(a.items())) for c, a in sorted(by_agency_limit.items())},
                            exact_vendors=[[c, v, L, n] for (c, v, L), n in sorted(exact_vendor.items()) if is_org(v)],
                            exact_purposes=[[c, p, n] for (c, p), n in sorted(exact_purpose.items()) if n >= 3]))
    sole.sort(key=lambda x: (x[0], x[2], x[4], x[8]))
    w('sole-source.json', dict(note='Columns: agency number, payee, payee key, class (ss sole source, em emergency), earliest effective date, first-reported amount, largest reported amount, rows, contract number.',
                               rows=sole, purposes=dict(sorted(purposes.items()))))
    print('froze', len(families), 'families,', len(sole), 'sole-source/emergency families')


# ---------------------------------------------------------------- analysis

def window(counter, lo, hi):
    """Sum of counts for amounts a with lo < a <= hi."""
    return sum(n for a, n in counter.items() if lo < a <= hi)


def analyze():
    src = json.loads((EVID / 'source.json').read_text())
    am = json.loads((EVID / 'amounts.json').read_text())['counts']
    ag = json.loads((EVID / 'agencies.json').read_text())
    so = json.loads((EVID / 'sole-source.json').read_text())
    allc, dbc, dbflag = Counter(), Counter(), {0: Counter(), 1: Counter()}
    for key, d in am.items():
        cl, fl = key.split('|')
        for a, n in d.items():
            allc[float(a)] += n
            if cl == 'db':
                dbc[float(a)] += n
                dbflag[int(fl)][float(a)] += n
    total = sum(allc.values())

    def row(counter, L):
        exact = counter.get(float(L), 0)
        under = window(counter, L - WIDTH, L)       # includes exactly L
        above = window(counter, L, L + WIDTH)
        return dict(amount=L, exact=exact, at_or_under=under, just_above=above, ratio=round(under / above, 1) if above else None)

    ladder_all = [row(allc, L) for L in range(20_000, 80_000, 5_000)]
    ladder_db = [row(dbc, L) for L in range(20_000, 80_000, 5_000)]
    plac = [r for r in ladder_all if r['amount'] in PLACEBOS]
    plac_db = [r for r in ladder_db if r['amount'] in PLACEBOS]
    lim = {r['amount']: r for r in ladder_all}
    limdb = {r['amount']: r for r in ladder_db}
    best_plac = max(plac, key=lambda r: r['ratio'] or 0)
    placebo = dict(values=list(PLACEBOS), median_ratio=round(statistics.median(r['ratio'] for r in plac), 1), max_ratio=best_plac['ratio'], max_at=best_plac['amount'],
                   median_exact=statistics.median(r['exact'] for r in plac), max_exact=max(r['exact'] for r in plac),
                   max_exact_at=max(plac, key=lambda r: r['exact'])['amount'], median_ratio_db=round(statistics.median(r['ratio'] for r in plac_db if r['ratio']), 1),
                   above_limit_ratio_beaten=sum(1 for r in plac if (r['ratio'] or 0) >= min(lim[L]['ratio'] for L in LIMITS)))
    bins = []
    for lo in range(BIN_LO, BIN_HI, WIDTH):
        bins.append(dict(lo=lo, hi=lo + WIDTH, all=window(allc, lo, lo + WIDTH), db=window(dbc, lo, lo + WIDTH)))
    # Flags on direct-buy contracts just above the level 1 limit.
    def flagged(lo, hi):
        f, n = window(dbflag[1], lo, hi), window(dbflag[0], lo, hi)
        return dict(flagged=f, not_flagged=n, total=f + n)
    flags = dict(up_to_30k=flagged(0, 30_000), from_30k_to_40k=flagged(30_000, 40_000), above_40k=flagged(40_000, CAP))
    # Agencies with the most direct-buy contracts at exactly the limits.
    names = ag['names']
    limits = ag['limits']
    top_ag = sorted(((c, v) for c, v in limits.items() if v.get('db30000', 0)), key=lambda x: (-x[1].get('db30000', 0), x[0]))[:6]
    top_agencies = [dict(code=c, agency=names[c], db_at_30000=v.get('db30000', 0), db_at_40000=v.get('db40000', 0), db_total=v.get('db', 0), n=v['n']) for c, v in top_ag]
    ex_vendors = defaultdict(Counter)
    for c, v, L, n in ag['exact_vendors']:
        ex_vendors[(c, L)][v] += n
    example_a = None
    if top_agencies:
        c = top_agencies[0]['code']
        ev = ex_vendors[(c, 30_000)]
        example_a = dict(top_agencies[0], vendors_at_30000=len(ev), top_vendors=[dict(vendor=v, contracts=n) for v, n in sorted(ev.items(), key=lambda x: (-x[1], x[0]))[:3]],
                         share_of_all_exact_30000=round(top_agencies[0]['db_at_30000'] / sum(v.get('db30000', 0) for v in limits.values()) * 100, 1),
                         share_of_own_direct_buys=round(top_agencies[0]['db_at_30000'] / max(top_agencies[0]['db_total'], 1) * 100, 1),
                         purposes=[dict(purpose=p, contracts=n) for c2, p, n in sorted((x for x in ag['exact_purposes'] if x[0] == c), key=lambda x: (-x[2], x[1]))[:3]])
    # ---- part B
    tot = ag['totals']
    usd = lambda k: sum(a.get(k, 0) for a in tot.values())
    all_usd, ss_usd, em_usd, ex_usd = usd('usd'), usd('usd_ss'), usd('usd_em'), usd('usd_ss_exempt')
    big = []
    for c, a in tot.items():
        if a['usd'] >= 50_000_000:
            s = a.get('usd_ss', 0) + a.get('usd_em', 0)
            big.append(dict(code=c, agency=names[c], total=a['usd'], sole_emergency=s, share=round(100 * s / a['usd'], 1), n_ss=a.get('n_ss', 0), n_em=a.get('n_em', 0), n=a['n'],
                            usd_em=a.get('usd_em', 0)))
    by_share = sorted(big, key=lambda r: (-r['share'], r['code']))
    by_usd = sorted(big, key=lambda r: (-r['sole_emergency'], r['code']))
    em_ag = sorted(((c, a) for c, a in tot.items() if a.get('n_em')), key=lambda x: (-x[1].get('usd_em', 0), x[0]))[:5]
    rows = [dict(code=r[0], payee=r[1], key=r[2], cls=r[3], start=r[4], first=r[5], peak=r[6], nrows=r[7], contract=r[8]) for r in so['rows']]
    ss_rows = [r for r in rows if r['cls'] == 'ss']
    em_rows = [r for r in rows if r['cls'] == 'em']
    pairs = defaultdict(list)
    for r in ss_rows:
        if r['start']:
            pairs[(r['code'], r['key'])].append(r)
    rep = []
    for (c, k), rs in pairs.items():
        fys = sorted({fiscal_year(r['start']) for r in rs if YEARS[0] <= fiscal_year(r['start']) <= YEARS[-1]})
        if len(fys) >= 3:
            rep.append(dict(code=c, agency=names[c], payee=rs[0]['payee'], key=k, years=fys, contracts=len(rs), total=sum(r['peak'] for r in rs), named=not k.startswith('x')))
    rep.sort(key=lambda r: (-r['total'], r['code'], r['key']))
    amend = [dict(code=r['code'], agency=names[r['code']], payee=r['payee'], contract=r['contract'], first=r['first'], peak=r['peak'], rows=r['nrows'], start=r['start'])
             for r in ss_rows if r['first'] > 0 and r['peak'] >= 2 * r['first'] and r['peak'] - r['first'] >= 100_000]
    amend.sort(key=lambda r: (-(r['peak'] - r['first']), r['contract']))
    purposes = so['purposes']
    for r in amend:
        r['purpose'] = purposes.get(r['contract'] + '|' + r['code'], '')
    for r in rep:
        r['purpose'] = next((purposes.get(x['contract'] + '|' + x['code'], '') for x in sorted(pairs[(r['code'], r['key'])], key=lambda x: -x['peak']) if purposes.get(x['contract'] + '|' + x['code'])), '')
    em_by_year = Counter(fiscal_year(r['start']) for r in em_rows if r['start'] and 2018 <= fiscal_year(r['start']) <= 2025)
    return dict(
        retrieved=src['retrieved'],
        title="Were Washington contracts divided to avoid competition?",
        status='New check of public records. No finding of improper purchasing.',
        sources=dict(datasets=[dict(fiscal_year=d['fiscal_year'], id=d['dataset'], url=d['url'], rows=d['rows'], rows_updated=d['rows_updated_utc'], sha256=d['sha256']) for d in src['datasets']],
                     sole_source_law=U_RCW140, exceptions_law=U_RCW125, reporting_law=U_RCW210, direct_buy_policy=U_DB, sole_source_policy=U_SS, sole_source_database=U_SSCD),
        population=dict(rows_per_year=src['rows_per_year'], rows=sum(src['rows_per_year'].values()), families=src['families'], histogram_contracts=total, histogram_direct_buy=sum(dbc.values())),
        heaping=dict(width=WIDTH, bins=bins, ladder_all=ladder_all, ladder_direct_buy=ladder_db, limits={str(L): lim[L] for L in LIMITS}, limits_direct_buy={str(L): limdb[L] for L in LIMITS},
                     placebo=placebo, flags=flags, top_agencies=top_agencies, example=example_a,
                     share_direct_buy_at_30000=round(100 * limdb[30_000]['exact'] / sum(dbc.values()), 1), share_direct_buy_at_25000=round(100 * limdb[25_000]['exact'] / sum(dbc.values()), 1)),
        sole_source=dict(
            totals=dict(all_usd=all_usd, ss_usd=ss_usd, em_usd=em_usd, ss_exempt_usd=ex_usd, families=sum(a['n'] for a in tot.values()), ss_families=sum(a.get('n_ss', 0) for a in tot.values()),
                        em_families=sum(a.get('n_em', 0) for a in tot.values()), ss_exempt_families=sum(a.get('n_ss_exempt', 0) for a in tot.values()),
                        share_ss=round(100 * ss_usd / all_usd, 1), share_em=round(100 * em_usd / all_usd, 2), share_both=round(100 * (ss_usd + em_usd) / all_usd, 1), agencies=len(tot)),
            agencies_over_50m=len(big), by_share=by_share[:8], by_dollars=by_usd[:8],
            emergency=dict(by_agency=[dict(agency=names[c], n=a.get('n_em', 0), usd=a.get('usd_em', 0)) for c, a in em_ag], by_start_year={str(k): v for k, v in sorted(em_by_year.items())}),
            repeat_pairs=dict(count=len(rep), named_count=sum(r['named'] for r in rep), total=sum(r['total'] for r in rep), top=[r for r in rep if r['named']][:10]),
            amendments=dict(count=len(amend), excess=sum(r['peak'] - r['first'] for r in amend), top=[r for r in amend if r['payee'] != NAMELESS][:8], withheld=sum(r['payee'] == NAMELESS for r in amend)),
            example=next((r for r in rep if r['named']), None)),
        limitations=[
            'The reports list contracts active in a fiscal year, as the agencies reported them. Agencies type the fields by hand: procurement type has dozens of spellings, and amounts are sometimes the total, the annual cost or the amount added by an amendment.',
            'A contract is counted once per agency number and contract number across the four years. Amounts for part A are the first-reported amount of the original row; dollars in part B are the largest amount reported on any row for that contract, never added together.',
            'Direct buy is a label the agency chooses. A contract labelled direct buy that is above the limit may be a mislabel, a small-business purchase, or a multi-year contract that restarted.',
            'The small-business and veteran flags in the reports are the agency’s entries. They may not match the legal test, so the flag check shows a question, not a violation.',
            'Fiscal year 2022 does not separate “sole source exempt from filing” from sole source; later years do. Shares from different years are not strictly comparable.',
            'The state’s Sole Source Contracts Database requires a login and its public posting list is not published as a file, so filings and justifications could not be checked.',
            'Payee names that do not look like organizations are withheld.',
        ],
        next_records=[
            'The filed justification and DES approval for the example sole-source contracts, from the Sole Source Contracts Database or a public records request to DES',
            'For direct buy contracts from $30,000.01 to $40,000: the agency’s record that the vendor met the small-business or veteran test',
            'The agency purchase documents that set each exactly-$30,000 amount, and whether later work was added by amendment',
        ],
        reproduce='python3 scripts/wa_sole_source.py',
    )


# ---------------------------------------------------------------- outputs

def chart(d, wide):
    bins = d['heaping']['bins']
    w, h = (720, 420) if wide else (420, 470)
    left, right, top, bottom = (58, 20, 78, 66) if wide else (46, 12, 100, 74)
    mx = max(b['all'] for b in bins)
    step = 250 if wide else 500
    top_tick = (mx // step + 1) * step
    bw = (w - left - right) / len(bins)
    y = lambda v: top + (h - top - bottom) * (1 - v / top_tick)
    x_of = lambda amount: left + (amount - BIN_LO) / WIDTH * bw
    bars = []
    for i, b in enumerate(bins):
        x = left + i * bw + 0.5
        yb, ya = y(b['db']), y(b['all'])
        tip = f'${b["lo"] + 0.01:,.2f}–${b["hi"]:,}: {b["all"]:,} contracts, {b["db"]:,} labelled direct buy'
        bars.append(f'<rect x="{x:.1f}" y="{yb:.1f}" width="{bw - 1:.1f}" height="{h - bottom - yb:.1f}" fill="#275441"><title>{tip}</title></rect>')
        if b['all'] > b['db']:
            bars.append(f'<rect x="{x:.1f}" y="{ya:.1f}" width="{bw - 1:.1f}" height="{yb - ya:.1f}" fill="#a9bcb0"><title>{tip}</title></rect>')
    ticks = ''.join(f'<path d="M{left} {y(v):.1f}H{w - right}" stroke="#d4d7d2"/><text x="{left - 6}" y="{y(v) + 4:.1f}" text-anchor="end" font-size="12">{v:,}</text>' for v in range(0, top_tick + 1, step))
    marks = (20_000, 30_000, 40_000, 50_000, 60_000) if wide else (20_000, 30_000, 40_000, 50_000, 60_000)
    xt = ''.join(f'<text x="{x_of(k):.1f}" y="{h - bottom + 18}" font-size="12" text-anchor="{"end" if k == 60_000 else "middle"}">${k // 1000}k</text>' for k in marks)
    lines = ''.join(f'<path d="M{x_of(L):.1f} {top - 6}V{h - bottom}" stroke="#a3472a" stroke-dasharray="4 3"/>' for L in LIMITS)
    l30, l40 = d['heaping']['limits']['30000'], d['heaping']['limits']['40000']
    t30 = f'Up to $30,000: {l30["at_or_under"]:,}'
    t40 = f'Up to $40,000: {l40["at_or_under"]:,}'
    notes = (f'<text x="{x_of(30_000) - 6:.1f}" y="{top - 12}" text-anchor="end" font-size="{14 if wide else 12}" font-weight="bold">{t30}</text>'
             f'<text x="{x_of(40_000) + 6:.1f}" y="{top - 12}" text-anchor="start" font-size="{14 if wide else 12}" font-weight="bold">{t40}</text>')
    t1, t2 = 'State contracts by first-reported amount, started 2022–2025', 'Each bar is a $1,000 range; round amounts fall in the bar that ends at them'
    if wide:
        legend = (f'<rect x="{left}" y="{h - 30}" width="10" height="10" fill="#275441"/><text x="{left + 15}" y="{h - 21}" font-size="12">Labelled direct buy</text>'
                  f'<rect x="{left + 140}" y="{h - 30}" width="10" height="10" fill="#a9bcb0"/><text x="{left + 155}" y="{h - 21}" font-size="12">Other types</text>'
                  f'<text x="{left}" y="{h - 8}" font-size="12" fill="#5b625d">Dashed lines: direct buy limits, $30,000 and $40,000 (small or veteran-owned business).</text>')
    else:
        legend = (f'<rect x="{left}" y="{h - 42}" width="10" height="10" fill="#275441"/><text x="{left + 15}" y="{h - 33}" font-size="12">Labelled direct buy</text>'
                  f'<rect x="{left + 140}" y="{h - 42}" width="10" height="10" fill="#a9bcb0"/><text x="{left + 155}" y="{h - 33}" font-size="12">Other types</text>'
                  f'<text x="{left}" y="{h - 22}" font-size="12" fill="#5b625d">Dashed lines: direct buy limits, $30,000 and</text>'
                  f'<text x="{left}" y="{h - 8}" font-size="12" fill="#5b625d">$40,000 (small or veteran-owned business).</text>')
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-labelledby="t d">
<title id="t">{t1}</title>
<desc id="d">Counts of Washington state contracts in $1,000 ranges from $15,000 to $60,000. The ranges ending at $30,000 and $40,000 hold {l30["at_or_under"]:,} and {l40["at_or_under"]:,} contracts, several times their neighbors, and most are labelled direct buy. The range just above each limit is nearly empty.</desc>
<rect width="{w}" height="{h}" fill="#fafbf9"/>
<g font-family="Arial, sans-serif" fill="#202822">
<text x="{left}" y="26" font-size="{19 if wide else 16}">{t1 if wide else 'Contracts by first amount, 2022–2025'}</text>
<text x="{left}" y="{46 if wide else 44}" font-size="{13 if wide else 12}" fill="#5b625d">{t2 if wide else 'Each bar is a $1,000 range ending at its right edge'}</text>
{ticks}
{''.join(bars)}
{lines}
{notes}
{xt}
{legend}
</g></svg>
'''


def table(head, body, cls='connection'):
    return f'<div class="{cls}"><table><thead><tr>' + ''.join(f'<th>{e(c)}</th>' for c in head) + '</tr></thead><tbody>' + ''.join('<tr>' + ''.join(f'<td>{c}</td>' for c in row) + '</tr>' for row in body) + '</tbody></table></div>'


def long_date(s):
    t = datetime.strptime(s, '%Y-%m-%d')
    return f'{t.day} {t.strftime("%B %Y")}'


def millions(x, places=1):
    return f'${Decimal(x) / 1_000_000:,.{places}f} million'


def page(d):
    hp, sb = d['heaping'], d['sole_source']
    l30, l40 = hp['limits']['30000'], hp['limits']['40000']
    d30, d40 = hp['limits_direct_buy']['30000'], hp['limits_direct_buy']['40000']
    pl, fl, ex, tt = hp['placebo'], hp['flags'], hp['example'], sb['totals']
    ladder = {r['amount']: r for r in hp['ladder_all']}
    ladder_db = {r['amount']: r for r in hp['ladder_direct_buy']}
    ds = d['sources']['datasets']
    n = lambda x: f'{x:,}'
    ratio = lambda r: '—' if r['ratio'] is None else f'{r["ratio"]:.1f}'

    main_rows = [[money(r['amount']) + (' (limit)' if r['amount'] in LIMITS else ''), n(r['at_or_under']), n(r['just_above']), ratio(r)] for r in hp['ladder_all'] if r['amount'] in (25_000, 30_000, 35_000, 40_000, 45_000, 50_000)]
    main_tab = table(['Amount', 'Up to it', 'Just above', 'Ratio'], main_rows)
    full_tab = table(['Amount', 'Exactly this', 'Within $1,000 up to it', 'Within $1,000 above', 'Ratio', 'Direct buy only: ratio'],
                     [[money(r['amount']) + (' (limit)' if r['amount'] in LIMITS else ''), n(r['exact']), n(r['at_or_under']), n(r['just_above']), ratio(r), ratio(ladder_db[r['amount']])] for r in hp['ladder_all']])
    flag_tab = table(['Direct buy contracts', 'Flagged small or veteran', 'Not flagged'],
                     [['Up to $30,000', n(fl['up_to_30k']['flagged']), n(fl['up_to_30k']['not_flagged'])],
                      ['$30,000.01 to $40,000', n(fl['from_30k_to_40k']['flagged']), n(fl['from_30k_to_40k']['not_flagged'])],
                      ['Above $40,000', n(fl['above_40k']['flagged']), n(fl['above_40k']['not_flagged'])]])
    ag_tab = table(['Agency', 'Direct buys at exactly $30,000', 'Share of its direct buys'],
                   [[e(a['agency']), n(a['db_at_30000']), pct(a['db_at_30000'], a['db_total'])] for a in hp['top_agencies']])
    share_tab = table(['Agency', 'Share of dollars', 'Sole source and emergency'],
                      [[e(r['agency']), f'{r["share"]:.1f}%', millions(r['sole_emergency'])] for r in sb['by_share'][:6]])
    usd_tab = table(['Agency', 'Sole source and emergency', 'Share of dollars'],
                    [[e(r['agency']), millions(r['sole_emergency']), f'{r["share"]:.1f}%'] for r in sb['by_dollars'][:6]])
    rp = sb['repeat_pairs']
    rep_tab = table(['Payee', 'Agency', 'Fiscal years', 'Contracts'],
                    [[e(r['payee']), e(r['agency']), ', '.join(str(y) for y in r['years']), n(r['contracts'])] for r in rp['top'][:8]])
    am = sb['amendments']
    am_tab = table(['Payee', 'Agency', 'First amount', 'Largest amount'],
                   [[e(r['payee']), e(r['agency']), money(r['first']), money(r['peak'])] for r in am['top'][:6]])
    em = sb['emergency']
    em_tab = table(['Agency', 'Emergency contracts', 'Largest amounts'], [[e(r['agency']), n(r['n']), millions(r['usd'])] for r in em['by_agency']])
    src_list = ''.join(f'<li><a href="{x["url"]}">Fiscal year {x["fiscal_year"]}</a>: {x["rows"]:,} rows, last updated {long_date(x["rows_updated"])}</li>' for x in ds)
    checked = long_date(d['retrieved'])
    exa = ''
    if ex:
        tv = ', '.join(f'{e(v["vendor"])} ({v["contracts"]})' for v in ex['top_vendors'])
        pu = '; '.join(f'“{e(x["purpose"])}” ({x["contracts"]})' for x in ex['purposes'])
        exa = (f'<h3>One agency with many contracts at exactly $30,000</h3>'
               f'<p>{e(ex["agency"])} has {n(ex["db_at_30000"])} direct buy contracts of exactly $30,000, {ex["share_of_all_exact_30000"]:.0f}% of all such contracts statewide and {ex["share_of_own_direct_buys"]:.0f}% of its own direct buys in the histogram. '
               f'They go to {n(ex["vendors_at_30000"])} different organizations; the most frequent are {tv}. The most common purpose codes are {pu}. Without the purchase files we cannot tell why the amount was set at the limit.</p>')
    ss_ex = sb['example']
    ex_b = ''
    if ss_ex:
        ex_b = (f'<p>The largest repeat pair is {e(ss_ex["payee"])} and {e(ss_ex["agency"])}: {n(ss_ex["contracts"])} sole-source contracts starting in fiscal years {", ".join(str(y) for y in ss_ex["years"])}, '
                f'with a largest-amount total of {millions(ss_ex["total"])}.' + (f' The purpose field of the largest reads “{e(ss_ex["purpose"])}”.' if ss_ex['purpose'] else '') + '</p>')
    head = '''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{title} — Science Sleuth</title><meta name="description" content="Many contracts stop at the direct-buy limits, but the report does not establish a divided project or an improper award. The unresolved questions concern related scopes, repeat awards, amendments and the approvals for them. No contract file was obtained for the examples below."><link rel="stylesheet" href="style.css?v=7"><link rel="stylesheet" href="case.css"><link rel="stylesheet" href="dc-review.css?v=4"><link rel="stylesheet" href="navigation.css?v=1"></head><body>
<header class="site-header"><h1><a href="./">Science Sleuth</a></h1><details class="site-menu"><summary>Menu</summary><nav aria-label="Main menu"><a href="./">All investigations</a><a href="dc-review.html">DC spending</a><a href="./?category=science">Space & environment</a><a href="shredded.html">Document reconstruction</a><a href="ppp.html">Pandemic business loans</a><a href="federal.html">Federal contracts</a><a href="dc-archive.html">Search DC records</a></nav></details></header>
<main class="case">
<p class="category">Washington spending · State agency contracts</p>
'''.format(title=e(d['title']))
    body = f'''<h2>{e(d['title'])}</h2>
<p>Many contracts stop at the direct-buy limits, but the report does not establish a divided project or an improper award. The unresolved questions concern related scopes, repeat awards, amendments and the approvals for them. No contract file was obtained for the examples below.</p>
<p>Washington state agencies may buy up to $30,000 of goods or services without competition, or up to $40,000 from a small or veteran-owned business. This is called a direct buy. In the state’s contract reports, {n(l30['exact'])} contracts that started in fiscal years 2022–2025 cost exactly $30,000 and {n(l40['exact'])} exactly $40,000. Only {n(l30['just_above'])} cost between $30,000.01 and $31,000. At the ten other multiples of $5,000 from $20,000 to $75,000, contracts at or just under the amount outnumber those just above it by {pl['median_ratio']:.1f} to 1 at the median; at $30,000 the ratio is {l30['ratio']:.1f} to 1.</p>
<figure><picture><source media="(max-width: 600px)" srcset="assets/wa-sole-source-mobile.svg"><img src="assets/wa-sole-source.svg" alt="Bar chart of Washington state contracts in $1,000 ranges from $15,000 to $60,000. The ranges ending at $30,000 and $40,000 hold {n(l30['at_or_under'])} and {n(l40['at_or_under'])} contracts, far above their neighbors; the ranges just above hold {n(l30['just_above'])} and {n(l40['just_above'])}."></picture><figcaption>{n(d['population']['histogram_contracts'])} contracts of up to $150,000 that started in fiscal years 2022–2025. <a href="data/wa-sole-source.json">Counts</a> from the state’s <a href="{U_DATA}{ds[-1]['id']}">agency contract reports</a>; the limits are in <a href="{U_DB}">DES policy 125-03</a>.</figcaption></figure>
<p><strong>New check.</strong> Most of this has an ordinary explanation. A limit is a ceiling, and an agency that needs about $28,000 of work may simply write the contract for the full $30,000. Round numbers are common anyway, so the table repeats the count at amounts that are not limits. The highest of those ten is {money(pl['max_at'])} at {pl['max_ratio']:.1f} to 1, against {l30['ratio']:.1f} at $30,000 and {l40['ratio']:.1f} at $40,000. Among contracts labelled direct buy, {d30['exact']:,} are exactly $30,000, against {ladder_db[25_000]['exact']:,} at $25,000.</p>
{main_tab}
{exa}
<p><strong>What this does not show.</strong> A pile at a limit does not show that a purchase was split, steered or improper. We have not read any contract. The reports give the first amount an agency typed, not what was paid. Sole-source contracts, the other check on this page, are lawful when only one supplier can do the work; the state requires DES approval and public notice, and we could not see those filings.</p>
<details><summary>Sole-source and emergency contracts: share of dollars, repeat payees, amendments</summary>
<p>Across the four reports, {n(tt['families'])} contracts list a largest amount of ${Decimal(tt['all_usd']) / 1_000_000_000:,.1f} billion. Contracts labelled sole source hold {millions(tt['ss_usd'], 0)} ({tt['share_ss']:.1f}%), emergency contracts {millions(tt['em_usd'], 0)} ({tt['share_em']:.1f}%), and contracts labelled “sole source exempt from filing” {millions(tt['ss_exempt_usd'], 0)}. The sole-source label covers {n(tt['ss_families'])} contracts and the emergency label {n(tt['em_families'])}. Among the {sb['agencies_over_50m']} agencies with at least $50 million in contracts, the highest shares are:</p>
{share_tab}
<p>The largest sums are:</p>
{usd_tab}
<p>Emergency contracts by agency, largest first:</p>
{em_tab}
<p>{n(rp['count'])} payee-and-agency pairs received sole-source contracts that started in at least three of the four fiscal years ({n(rp['named_count'])} with an organization name shown here). Repeat sole-source awards can reflect a product only one company sells, such as software or equipment support. The largest:</p>
{rep_tab}
{ex_b}
<p>{n(am['count'])} sole-source contracts report a later amount at least twice the first and at least $100,000 higher, a total of {millions(am['excess'], 0)} more than their first amounts. Agencies enter either the new total or only the added amount, so this list is a set of questions for the contract files. The largest increases:</p>
{am_tab}
</details>
<details><summary>Direct buy contracts above $30,000 and the small-business flag</summary><p>Contracts above $30,000 may be direct buys only when the vendor is a Washington small business or a certified veteran-owned business. In the reports, {n(fl['from_30k_to_40k']['total'])} direct buy contracts are from $30,000.01 to $40,000, and {n(fl['from_30k_to_40k']['not_flagged'])} of them ({pct(fl['from_30k_to_40k']['not_flagged'], fl['from_30k_to_40k']['total'], 0)}) carry no small-business or veteran flag. The flag columns record certification entries, which may not match the legal test, so this is a question for the agencies’ files.</p>{flag_tab}</details>
<details><summary>Agencies with the most direct buys at exactly $30,000</summary>{ag_tab}</details>
<details><summary>All round-number comparisons</summary><p>Each row counts contracts whose first-reported amount is up to the figure (within $1,000 below, including exactly the figure), and those within $1,000 above it. The ratio divides the first count by the second. $30,000 and $40,000 are the direct buy limits; the others are placebos.</p>{full_tab}</details>
<details><summary>Rules and dates</summary><ul>
<li>Sole source contracts must be submitted to DES and made available for public inspection at least 15 working days before the proposed start, with documented justification, and DES must approve them before they bind the state or work begins (<a href="{U_RCW140}">RCW 39.26.140</a>, as amended in 2024). The earlier DES policy set 10 working days (<a href="{U_SS}">DES-140-00</a>).</li>
<li>Sole source is one of the listed exceptions to competitive solicitation, as are emergency contracts and direct buy purchases designated by the DES director (<a href="{U_RCW125}">RCW 39.26.125</a>).</li>
<li>The statute has no dollar exemption. The DES <a href="{U_SSCD}">Sole Source Contracts Database page</a> says sole-source and emergency contracts at or below the direct buy thresholds meet direct buy requirements and need not be filed. We could not confirm from the policy text or archived pages when that wording began. DES policy also exempts listed kinds of contract from filing, such as software support bought from the owner (<a href="{U_SSPDF}">policy</a>).</li>
<li>Direct buy limits: $30,000, or $40,000 from a small or veteran-owned business, from March 2020 through 31 August 2025. The archived policies give two start dates: 16 March 2020 (<a href="{U_DBPDF_2022}">2022 copy</a>, p. 1) and an original effective date of 9 March 2020 (<a href="{U_DBPDF_OLD}">archived policy</a>, p. 1). These limits cover all of fiscal years 2022 to 2025, so the counts do not depend on the day. From 1 September 2025, $40,000, $50,000 for such businesses, and $100,000 when an agency invites quotes from at least three of them (<a href="{U_DBPDF_NEW}">current policy</a>). Our contracts all started before the change.</li>
<li>Agencies must report contracts annually to DES, which publishes the list (<a href="{U_RCW210}">RCW 39.26.210</a>, <a href="{U_REPORT}">DES-210-01</a>). Purchase orders and some direct buys without a statement of work are not reported.</li>
</ul></details>
<details><summary>Records that would settle the question</summary><ul>{''.join(f'<li>{e(x)}</li>' for x in d['next_records'])}</ul></details>
<details><summary>Method, limits and sources</summary><p>The four reports ({d['population']['rows']:,} rows) are on <a href="https://data.wa.gov/">data.wa.gov</a>:</p><ul>{src_list}</ul><p>A contract is one agency number and contract number across all years. Part A keeps contracts whose earliest effective date is from 1 July 2021 to 30 June 2025, using the first-reported amount from $0.01 to $150,000 ({n(d['population']['histogram_contracts'])} contracts; {n(d['population']['histogram_direct_buy'])} labelled direct buy). Ranges are $1,000 wide and include their upper edge, so a contract of exactly $30,000 falls in the range ending at $30,000. The ratio compares contracts up to a figure with those within $1,000 above it, and is repeated at the ten other multiples of $5,000 from $20,000 to $75,000. Part B uses each contract’s largest reported amount, never summed, and counts a contract as sole source or emergency if any of its rows says so.</p><ul>{''.join(f'<li>{e(x)}</li>' for x in d['limitations'])}</ul><p>This page was drafted with an AI assistant (Claude). Every figure on it is computed by the reproduction script from the frozen inputs, not typed by hand.</p><p><a href="data/wa-sole-source.json">Results file</a> · <a href="https://github.com/pranava0x0/sciencesleuth/tree/main/data/evidence/wa-sole-source">Frozen inputs</a> · <a href="https://github.com/pranava0x0/sciencesleuth/blob/main/scripts/wa_sole_source.py">Reproduction code</a></p></details>
<p><a href="./">← All investigations</a></p>
</main><footer><a href="./">Science Sleuth</a><span>Data checked {checked}</span></footer><script src="navigation.js?v=1"></script></body></html>
'''
    return head + body


def main():
    if '--freeze' in sys.argv:
        freeze()
    d = analyze()
    (DOCS / 'data/wa-sole-source.json').write_text(json.dumps(_stable(d, 2), indent=1, ensure_ascii=False) + '\n')
    (DOCS / 'assets/wa-sole-source.svg').write_text(chart(d, True))
    (DOCS / 'assets/wa-sole-source-mobile.svg').write_text(chart(d, False))
    (DOCS / 'wa-sole-source.html').write_text(page(d))
    hp = d['heaping']
    print(d['title'])
    print('30k', hp['limits']['30000'], '40k', hp['limits']['40000'])
    print('placebo', hp['placebo'])
    print('flags', hp['flags'])
    print('example A', hp['example'])
    print('totals', d['sole_source']['totals'])
    print('repeat', d['sole_source']['repeat_pairs']['count'], d['sole_source']['example'])
    print('amend', d['sole_source']['amendments']['count'])


if __name__ == '__main__':
    main()
