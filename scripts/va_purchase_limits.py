"""Do Virginia state purchase orders pile up just under the state's procurement limits? Fiscal years 2022-2025.

Builds docs/data/va-purchase-limits.json, two chart SVGs and docs/va-purchase-limits.html
from compact inputs kept in data/evidence/va-purchase-limits/.

    python3 scripts/va_purchase_limits.py            # rebuild outputs from the frozen inputs
    python3 scripts/va_purchase_limits.py --freeze   # rebuild the frozen inputs from the raw eVA files first

--freeze needs the four eVA CSV files and the rule documents saved by
scripts/va_purchase_limits_fetch.py (default folder data/raw/new/virginia/ in the
main checkout; set SLEUTH_VA_RAW to use another). It loads about 7.4 million order
lines into a scratch SQLite file, which takes several minutes.

An amount just under a limit is not evidence of misconduct. No person is named, and
buyer and requester fields are not read. Python standard library only.
"""
import csv
import html
import json
import math
import os
import re
import sqlite3
import sys
from collections import Counter, defaultdict
from datetime import datetime
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW = Path(os.environ.get('SLEUTH_VA_RAW', ROOT / 'data/raw/new/virginia'))
EVID = ROOT / 'data/evidence/va-purchase-limits'
DOCS = ROOT / 'docs'
FY_FIRST, FY_LAST = 2022, 2025
WINDOW = ('2021-07-01', '2025-07-01')          # first order date, fiscal years 2022-2025
DATASETS = 'https://data.virginia.gov/dataset/eva-procurement-data-2024'
CATALOG = 'https://data.virginia.gov/organization/department-of-general-services'
CODE = 'https://law.lis.virginia.gov/vacode/title2.2/chapter43/section2.2-4303/'
APSPM_PAGE = 'https://dgs.virginia.gov/division-of-purchases-and-supply/procurement-manuals/'
MEMO2020 = 'https://www.co.rockbridge.va.us/DocumentCenter/View/2263/changesmemo-vppa-july-2020-final'
PIM37 = 'https://dgs.virginia.gov/globalassets/business-units/dps/documents/apspm/pim37-7-1-2020.pdf'
APSPM22 = 'https://dgs.virginia.gov/globalassets/business-units/dps/documents/apspm/apspm-2022.pdf'
APSPM25 = 'https://dgs.virginia.gov/globalassets/business-units/dps/documents/apspm/apspm_2025_pim45_final.pdf'
LIMITS = [10_000, 50_000, 80_000, 100_000, 200_000]
CONTROLS = [2_000, 3_000, 4_000, 5_000, 6_000, 7_000, 7_500, 8_000, 9_000, 12_000, 15_000, 20_000, 25_000, 30_000, 40_000, 60_000, 70_000, 75_000, 90_000, 150_000, 250_000, 300_000, 500_000]
SPLIT_X = [5_000, 8_000, 10_000, 12_000, 15_000, 20_000]
NB = 41                       # bins: 0-19 below (1% of the limit each), 20 exactly the limit, 21-40 above
UNDER, EXACT, OVER = 19, 20, 21
BASE_LO, BASE_HI = 10, 17     # 90% to 98% of the limit
BASE_UP_LO, BASE_UP_HI = 23, 30   # 102% to 110% of the limit
KINDS = ['fresh', 'contract', 'import']
KIND_LABEL = {'fresh': 'No contract number', 'contract': 'Against a contract', 'import': 'Imported orders'}
GROUPS = ['agency', 'highered']
SOURCE_FILES = ['eva2022.csv', 'eva2023.csv', 'eva2024.csv', 'eva2025.csv']


def e(s):
    return html.escape(str(s))


def money(x, places=0):
    return f'${Decimal(str(x)):,.{places}f}'


def fy_of(d):
    return int(d[:4]) + (1 if int(d[5:7]) >= 7 else 0)


def is_higher_ed(name):
    return any(k in name for k in ('University', 'College', 'Military Institute', 'Higher Education')) and 'State Council' not in name


def kind_of(ttype, contract):
    if ttype == '99':
        return 'import'
    return 'contract' if contract else 'fresh'


def bin_index(cents, limit):
    """Index 0-19: each 1% of the limit from 80% to 100%; 20: exactly the limit; 21-40: each 1% above, to 120%."""
    t = limit * 100
    if cents == t:
        return EXACT
    if cents < t:
        i = (100 * cents - 80 * t) // t
        return i if 0 <= i < 20 else None
    i = 21 + (100 * (cents - t)) // t
    return i if i < NB else None


# ---------------------------------------------------------------- freeze

def build_db(path):
    csv.field_size_limit(10 ** 9)
    if path.exists():
        path.unlink()
    db = sqlite3.connect(path)
    db.execute('create table r(ord,line,status,d,total real,ent,entname,vendor,ttype,pcat,otype,contract,ctype)')

    def iso(s):
        s = s.strip()
        if '/' in s:
            m, d, y = s.split('/')
            return f'{y}-{m}-{d}'
        return s[:10]

    counts = {}
    for name in SOURCE_FILES:
        with open(RAW / name, newline='', encoding='utf-8-sig') as f:
            rd = csv.reader(f)
            h = [c.replace('_', ' ') for c in next(rd)]
            ix = {c: i for i, c in enumerate(h)}
            need = ['Order #', 'Order Line Number', 'Order Status', 'Ordered Date', 'Line Total', 'Entity Code', 'Entity Description', 'Vendor Name',
                    'Procurement Transaction Type', 'PO Category', 'Order Type', 'Contract Number', 'Contract Type']
            cols = [ix[c] for c in need]
            buf = []
            n = 0
            for row in rd:
                n += 1
                try:
                    t = float(row[ix['Line Total']] or 0)
                except ValueError:
                    t = 0.0
                v = [row[i] for i in cols]
                v[3] = iso(v[3])
                v[4] = t
                v[7] = v[7].strip()
                v[11] = v[11].strip()
                buf.append(v)
                if len(buf) >= 200_000:
                    db.executemany('insert into r values(?,?,?,?,?,?,?,?,?,?,?,?,?)', buf)
                    buf = []
            db.executemany('insert into r values(?,?,?,?,?,?,?,?,?,?,?,?,?)', buf)
            counts[name] = n
        print('loaded', name, n, flush=True)
    db.commit()

    def base(o):
        m = re.fullmatch(r'(.+)-V(\d+)', o)
        return m.group(1) if m else o

    def ver(o):
        m = re.fullmatch(r'(.+)-V(\d+)', o)
        return int(m.group(2)) if m else 1

    db.create_function('basef', 1, base)
    db.create_function('verf', 1, ver)
    db.executescript('''
create index i on r(ord,line);
create table l as select * from (select *, row_number() over (partition by ord,line order by d desc, (status='Canceled') desc, rowid desc) rn from r) where rn=1;
create table o as select ord, basef(ord) base, verf(ord) ver, max(ent) ent, max(entname) entname, max(vendor) vendor, max(ttype) ttype, max(pcat) pcat, max(contract) contract, min(d) d,
  sum(case when status in ('Canceled','Denied') then 0 else total end) total from l group by ord;
create table b as select base, min(ver) v1, max(ver) vn, count(*) nver from o group by base;
create table f as select b.base, b.v1, b.nver, fin.ent, fin.entname, fin.vendor, fin.ttype, fin.pcat, fin.contract, fin.total ftotal, fst.total ototal, fst.d d
  from b join o fin on fin.base=b.base and fin.ver=b.vn join o fst on fst.base=b.base and fst.ver=b.v1 group by b.base;
''')
    db.commit()
    return db, counts


def statute_check():
    t = (RAW / 'code-2.2-4303.html').read_text(encoding='utf-8', errors='replace')
    t = re.sub(r'<script.*?</script>|<style.*?</style>', '', t, flags=re.S)
    t = re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', ' ', t)))
    i = t.index('G. A public body may establish purchase procedures')
    g = t[i:t.index('H. Upon a determination', i)].strip()
    for needle in ('$200,000', '$300,000', '$25,000', '$80,000'):
        assert needle in g, needle
    hist = re.search(r'(1982, c\. 647.*?2024, cc\. 438 , 544 \.)', t).group(1)
    return re.sub(r' ([,.])', r'\1', g), re.sub(r' ([,.])', r'\1', hist)


def thresholds_doc():
    g, hist = statute_check()
    return dict(
        checked='2026-12-20',
        statute=dict(
            citation='Code of Virginia § 2.2-4303(G)', url=CODE, text_g=g, history=hist,
            goods_and_nonprofessional_services=200_000, nontransportation_construction=300_000, transportation_construction=25_000, professional_services=80_000,
            note='Text read from the Code of Virginia on 20 December 2026. A public body may adopt written small-purchase procedures without sealed bids or competitive negotiation up to these amounts.'),
        statute_history=[
            dict(date='2020-07-01', change='Small-purchase ceiling raised from $100,000 to $200,000.', source='Department of General Services memorandum, 5 July 2020', url=MEMO2020, page='1',
                 quote='Increased small purchases threshold from $100,000 to $200,000.'),
            dict(date='2023-07-01', change='2022 c. 360 (HB 964): state public bodies must give bidders the option to submit bids or proposals through eVA, effective 1 July 2023. An electronic-submission change.',
                 source='Virginia LIS bill summary, HB 964 (2022)', url='https://legacylis.virginia.gov/cgi-bin/legp604.exe?221+sum+HB964', page='', quote='option to submit bids or proposals'),
            dict(date='2024-07-01', change="2024 c. 544 (HB 1116): the non-transportation construction small-purchase limit in subsection G.1 rose from $200,000 to $300,000. 1 July 2024 is Virginia's default effective date; the summary does not state one. The goods and services $200,000 ceiling did not change.",
                 source='Virginia LIS bill summary and chapter text, HB 1116 (2024)', url='https://legacylis.virginia.gov/cgi-bin/legp604.exe?241+sum+HB1116', chapter_url='https://legacylis.virginia.gov/cgi-bin/legp604.exe?241+ful+CHAP0544', page='', quote='Current law places the limit at $200,000.'),
            dict(date='2025-01-01', change='2024 c. 438 (HB 311): local public bodies must offer electronic submission, effective 1 January 2025. An electronic-submission change.',
                 source='Virginia LIS bill summary, HB 311 (2024)', url='https://legacylis.virginia.gov/cgi-bin/legp604.exe?241+sum+HB311', page='', quote=''),
        ],
        apspm=[
            dict(id='single_quote', amount=10_000, label='Single quotation',
                 rule='Goods or nonprofessional services estimated at up to and including $10,000 may be bought with one written or oral quotation.',
                 quote='Single Quotation. (Up to and including $10,000)', section='APSPM 5.3', pdf_page={'2022-11': 107, '2025-07': 107}),
            dict(id='posting', amount=10_000, label='Public posting and informal solicitation',
                 rule='Small purchases expected to exceed $10,000 need a public notice in eVA, and an informal solicitation (for example a Quick Quote) up to $100,000.',
                 quote='Small purchases that are expected to exceed $10,000 shall require the posting of a public notice in eVA.', section='APSPM 5 (General), 5.6', pdf_page={'2022-11': 106, '2025-07': 106}),
            dict(id='small_purchase', amount=100_000, label='Small-purchase ceiling in the state manual',
                 rule='The manual sets small-purchase procedures for goods, printing, nonprofessional services and non-transportation construction at up to and including $100,000, with small-business set-asides. Above that, sealed bids or competitive negotiation.',
                 quote='up to and including $100,000 shall be set-aside exclusively for award to DSBSD-certified small business', section='APSPM 5.1', pdf_page={'2022-11': 106, '2025-07': 106}),
            dict(id='professional', amount=80_000, label='Professional services',
                 rule='The small-purchase threshold for professional services is $80,000; $10,000 and under is set aside for micro businesses.',
                 quote='The small purchase threshold for the procurement of professional services is $80,000.', section='APSPM 14.6.f', pdf_page={'2022-11': 90, '2025-07': 90}),
            dict(id='delegation', amount=50_000, label='Delegated authority for goods',
                 rule='Agencies may buy goods themselves up to a delegated limit; above it, requisitions go to the Department of General Services. The November 2022 edition says $50,000 (agencies could ask for $100,000). The July 2025 edition says $100,000. We did not establish the date of the change.',
                 quote='The general delegation threshold for the purchase of goods including printing is up to and including $50,000.', section='APSPM 1.5.a', pdf_page={'2022-11': 17, '2025-07': 17}),
            dict(id='splitting', amount=None, label='Order splitting',
                 rule='The manual lists "order splitting to avoid bidding" among the signs of procurement fraud for buyers to watch for.',
                 quote='Order splitting to avoid bidding ($27,000 house repair in under $10,000 increments).', section='APSPM 4 (red flags)', pdf_page={'2022-11': 105, '2025-07': 105}),
            dict(id='pim37', amount=100_000, label='Small purchases raised to $100,000 (PIM 98-037)',
                 rule='The 1 July 2020 update raised the exception to competitive requirements to $100,000. The $10,000 and $100,000 tiers already appear in that update.',
                 quote='Raises the exception to competitive requirement to $100,000', section='PIM 98-037 summary', pdf_page={'pim37-2020-07': 37}),
        ],
        apspm_files=[
            dict(key='pim37-2020-07', title='Procurement Information Memorandum 98-037, effective 1 July 2020', url=PIM37),
            dict(key='2022-11', title='Agency Procurement and Surplus Property Manual, includes PIM 98-041, effective 1 November 2022', url=APSPM22),
            dict(key='2025-07', title='Agency Procurement and Surplus Property Manual, includes PIM 98-045, effective 7 July 2025', url=APSPM25),
        ],
        pdf_note='Quotes and page numbers were read with a PDF text extractor (not part of this standard-library pipeline) from the files listed in the frozen population.json; page numbers are PDF pages. The statute text above is checked by the script on every freeze.',
    )


def freeze():
    db, counts = build_db(RAW / 'eva.sqlite')
    rows = db.execute("select base,v1,nver,ent,entname,vendor,ttype,pcat,contract,ftotal,ototal,d from f where ent like 'A%'").fetchall()
    manifest = json.loads((RAW / 'manifest.json').read_text())
    total_bases = db.execute('select count(*) from b').fetchone()[0]
    total_orders = db.execute('select count(distinct ord) from r').fetchone()[0]
    names = defaultdict(Counter)
    keep = []
    excl = Counter()
    for (base, v1, nver, ent, entname, vendor, ttype, pcat, contract, ftotal, ototal, d) in rows:
        names[ent][entname] += 1
        if not (WINDOW[0] <= d < WINDOW[1]):
            excl['first order date outside fiscal years 2022-2025'] += 1
            continue
        if v1 != 1:
            excl['first version not in the files (order began before July 2021)'] += 1
            continue
        if round(ftotal * 100) <= 0:
            excl['zero or cancelled total'] += 1
            continue
        keep.append((base, ent, vendor, ttype, pcat, contract, round(ftotal * 100), round(ototal * 100), d, nver))
    ent_name = {k: v.most_common(1)[0][0] for k, v in names.items()}
    ent_group = {k: ('highered' if is_higher_ed(n) else 'agency') for k, n in ent_name.items()}
    print('kept', len(keep), dict(excl), flush=True)

    # --- histograms around each limit and each control amount
    def blank():
        return [0] * NB
    wins = {}
    for X in LIMITS + CONTROLS:
        w = defaultdict(blank)
        for (base, ent, vendor, ttype, pcat, contract, fc, oc, d, nver) in keep:
            i = bin_index(fc, X)
            if i is None:
                continue
            g, k, fy = ent_group[ent], kind_of(ttype, contract), fy_of(d)
            w[f'{g}/{k}/{fy}'][i] += 1
            if X in LIMITS:
                j = bin_index(oc, X) if oc > 0 else None
                if j is not None:
                    w[f'orig/{g}/{k}'][j] += 1
                if ttype in ('40', '42'):
                    w['prof/all'][i] += 1
        wins[str(X)] = {k: v for k, v in sorted(w.items())}

    # --- entities and vendors at the $10,000 limit (orders with no contract number)
    ent_bins = defaultdict(blank)
    ent_orders = Counter()
    pair = defaultdict(lambda: dict(bins=blank(), orders=0, dollars=0, first='9', last='0'))
    cat = defaultdict(lambda: [0, 0])
    typ = defaultdict(lambda: [0, 0])
    for (base, ent, vendor, ttype, pcat, contract, fc, oc, d, nver) in keep:
        if kind_of(ttype, contract) != 'fresh':
            continue
        ent_orders[ent] += 1
        p = pair[(ent, vendor.upper())]
        p['orders'] += 1
        p['dollars'] += fc
        p['first'] = min(p['first'], d)
        p['last'] = max(p['last'], d)
        i = bin_index(fc, 10_000)
        if i is None:
            continue
        ent_bins[ent][i] += 1
        p['bins'][i] += 1
        slot = 0 if i == UNDER else 1 if BASE_LO <= i <= BASE_HI else None
        if slot is not None:
            cat[pcat][slot] += 1
            typ[ttype][slot] += 1
    entities = [dict(code=c, name=ent_name[c], group=ent_group[c], fresh_orders=ent_orders[c], bins=ent_bins[c]) for c in sorted(ent_bins)]
    pairs = []
    for (ent, vendor), p in pair.items():
        if p['bins'][UNDER] >= 6:
            pairs.append(dict(entity=ent, vendor=vendor, under=p['bins'][UNDER], base=sum(p['bins'][BASE_LO:BASE_HI + 1]), orders=p['orders'], dollars=round(p['dollars']) // 100, first=p['first'], last=p['last']))
    pairs.sort(key=lambda r: (-r['under'], r['entity'], r['vendor']))
    pairs = pairs[:40]

    # --- same-day, same-agency, same-vendor orders (original amounts, no contract number)
    grp = defaultdict(list)
    for (base, ent, vendor, ttype, pcat, contract, fc, oc, d, nver) in keep:
        if kind_of(ttype, contract) == 'fresh' and oc > 0 and vendor:
            grp[(ent, vendor.upper(), d)].append(oc)
    split = {}
    for X in SPLIT_X:
        cx = X * 100
        n1 = n2 = cross = near2 = 0
        for v in grp.values():
            u = [a for a in v if a <= cx]
            if u:
                n1 += 1
            if len(u) >= 2:
                n2 += 1
                if sum(u) > cx:
                    cross += 1
                if sum(1 for a in u if a >= 0.9 * cx) >= 2:
                    near2 += 1
        split[str(X)] = dict(groups=n1, multi=n2, crossing=cross, two_near=near2)
    cx = 10_000 * 100
    examples = []
    for (ent, vendor, d), v in grp.items():
        u = sorted((a for a in v if a <= cx), reverse=True)
        if len(u) >= 2 and len(u) <= 5 and sum(1 for a in u if a >= 0.9 * cx) >= 2 and sum(u) > cx:
            examples.append(dict(entity=ent, vendor=vendor, date=d, amounts=[a / 100 for a in u]))
    examples.sort(key=lambda r: (-sum(r['amounts']), r['entity'], r['vendor'], r['date']))
    split_examples = examples[:10]
    split_small_groups = len(examples)

    # --- the two examples
    def pick(ent, vendor_up):
        out = []
        for (base, e_, vendor, ttype, pcat, contract, fc, oc, d, nver) in keep:
            if e_ == ent and vendor.upper() == vendor_up:
                out.append(dict(order=base, date=d, original=oc / 100, final=fc / 100, versions=nver, category=pcat, type=ttype, contract=contract))
        return sorted(out, key=lambda r: (r['date'], r['order']))

    dvs = [(base, ent, vendor, ttype, pcat, contract, fc, oc, d) for (base, ent, vendor, ttype, pcat, contract, fc, oc, d, nver) in keep
           if ent == 'A912' and kind_of(ttype, contract) == 'fresh' and 9_900_00 <= fc < 10_000_00]
    dvs_amounts = Counter(fc / 100 for (_, _, _, _, _, _, fc, _, _) in dvs)
    dvs_vendors = Counter(v.upper() for (_, _, v, _, _, _, _, _, _) in dvs)
    dvs_all = [(ttype, pcat) for (base, ent, vendor, ttype, pcat, contract, fc, oc, d, nver) in keep if ent == 'A912']
    example = dict(
        dvs=dict(entity='A912', name=ent_name['A912'], orders_just_under=len(dvs), distinct_vendors_just_under=len(dvs_vendors),
                 amounts=sorted(dvs_amounts.items(), key=lambda kv: (-kv[1], kv[0]))[:6],
                 types=sorted(Counter(t for (_, _, _, t, _, _, _, _, _) in dvs).items()), categories=sorted(Counter(c for (_, _, _, _, c, _, _, _, _) in dvs).items()),
                 by_year=sorted(Counter(fy_of(d) for (_, _, _, _, _, _, _, _, d) in dvs).items()),
                 all_orders=len(dvs_all), company=pick('A912', 'CLINICAL & FORENSIC CONSULTATION PLC')),
        monarch=dict(entity='A213', name=ent_name['A213'], vendor='MONARCH MOVERS', orders=pick('A213', 'MONARCH MOVERS')))

    retrieved = manifest['retrieved_utc'][:10]
    EVID.mkdir(parents=True, exist_ok=True)

    def dump(name, obj):
        (EVID / name).write_text(json.dumps(obj, separators=(',', ':'), ensure_ascii=False, sort_keys=False) + '\n')

    dump('population.json', dict(
        retrieved=retrieved, window=WINDOW, fiscal_years=[FY_FIRST, FY_LAST], rows_by_file=counts, distinct_order_numbers=total_orders, orders_after_versions=total_bases,
        state_orders_in_window=len(keep), excluded=dict(excl), kinds_rule='Imported orders: procurement transaction type 99. Against a contract: a contract number is present. No contract number: all others.',
        entity_group_rule='Higher education: entity name contains University, College, Military Institute or Higher Education (not State Council). Everything else with an entity code starting "A" is an agency.',
        sources=[dict(file=r['file'], url=r['url'], bytes=r['bytes'], sha256=r['sha256']) for r in manifest['files']],
        note='Entity codes starting with "L" (local governments) are excluded.'))
    dump('thresholds.json', thresholds_doc())
    dump('bins.json', dict(layout='Index 0-19: each 1% of the limit from 80% to 100% (index 19 = 99% up to the limit). 20: exactly the limit. 21-40: each 1% above (21 = above the limit up to 101%). Keys are group/kind/fiscal-year of the first order; orig/ uses the first version amount; prof/all is professional services only.', limits=LIMITS, controls=CONTROLS, windows=wins))
    dump('detail.json', dict(entities=entities, names={k: ent_name[k] for k in sorted(ent_name)}, pairs=pairs, categories={k: v for k, v in sorted(cat.items())}, types={k: v for k, v in sorted(typ.items())},
                             split=split, split_examples=split_examples, split_small_groups=split_small_groups, example=example))
    print('froze', len(keep), 'orders')


# ---------------------------------------------------------------- analysis

def load():
    r = lambda n: json.loads((EVID / n).read_text())
    return r('population.json'), r('thresholds.json'), r('bins.json'), r('detail.json')


def merged(win, groups=GROUPS, kinds=KINDS, fys=None, orig=False):
    out = [0] * NB
    for g in groups:
        for k in kinds:
            if orig:
                keys = [f'orig/{g}/{k}']
            else:
                keys = [f'{g}/{k}/{y}' for y in (fys or range(FY_FIRST, FY_LAST + 1))]
            for key in keys:
                for i, v in enumerate(win.get(key, [0] * NB)):
                    out[i] += v
    return out


def measure(b):
    base_mean = sum(b[BASE_LO:BASE_HI + 1]) / (BASE_HI - BASE_LO + 1)
    up_mean = sum(b[BASE_UP_LO:BASE_UP_HI + 1]) / (BASE_UP_HI - BASE_UP_LO + 1)
    under, exact, over = b[UNDER], b[EXACT], b[OVER]
    return dict(under=under, exact=exact, over=over, base_mean=round(base_mean, 1), above_mean=round(up_mean, 1),
                ratio=round(under / base_mean, 2) if base_mean else None, over_ratio=round(over / base_mean, 2) if base_mean else None,
                excess=round(under - base_mean, 1))


def analyze():
    pop, thr, bins, det = load()
    W = bins['windows']
    out_limits = []
    for X in LIMITS:
        w = W[str(X)]
        out_limits.append(dict(limit=X, **measure(merged(w, kinds=['fresh'])), all_orders=measure(merged(w)), fresh_orig=measure(merged(w, kinds=['fresh'], orig=True)),
                               professional_only=measure(w['prof/all'])))
    fresh10 = merged(W['10000'], kinds=['fresh'])
    all10 = merged(W['10000'])
    kinds10 = {k: dict(label=KIND_LABEL[k], **measure(merged(W['10000'], kinds=[k]))) for k in KINDS}
    groups10 = {g: dict(**measure(merged(W['10000'], groups=[g], kinds=['fresh']))) for g in GROUPS}
    years10 = {str(y): measure(merged(W['10000'], kinds=['fresh'], fys=[y])) for y in range(FY_FIRST, FY_LAST + 1)}
    ctrl = []
    for X in CONTROLS:
        m = measure(merged(W[str(X)], kinds=['fresh']))
        ctrl.append(dict(amount=X, under=m['under'], base_mean=m['base_mean'], ratio=m['ratio'], over_ratio=m['over_ratio']))
    rs = sorted(c['ratio'] for c in ctrl if c['ratio'] is not None)
    ctrl_summary = dict(n=len(rs), min=rs[0], median=rs[len(rs) // 2], max=rs[-1], highest=[c['amount'] for c in sorted(ctrl, key=lambda c: -c['ratio'])[:3]])
    ents = []
    for r in det['entities']:
        b = r['bins']
        m = measure(b)
        ents.append(dict(code=r['code'], name=r['name'], group=r['group'], fresh_orders=r['fresh_orders'], under=m['under'], base_mean=m['base_mean'], excess=m['excess'], ratio=m['ratio'], over=m['over']))
    ents_top = sorted(ents, key=lambda r: (-r['excess'], r['code']))[:12]
    dvs = det['example']['dvs']
    dvs_ent = next(r for r in ents if r['code'] == 'A912')
    mm = det['example']['monarch']['orders']
    mm_under = [o for o in mm if 9_900 <= o['final'] < 10_000]
    mm_days = Counter(o['date'] for o in mm)
    mm_fy = Counter(fy_of(o['date']) for o in mm)
    mm_total = round(sum(o['final'] for o in mm), 2)
    mm_ent = next(r for r in ents if r['code'] == 'A213')
    split = {k: dict(v, rate=round(v['crossing'] / v['multi'], 4), near_rate=round(v['two_near'] / v['multi'], 4)) for k, v in det['split'].items()}
    cats = det['categories']
    cat_rows = []
    groupmap = {'R01': 'Routine', 'X02': 'Exempt from fees', 'VR1': 'Technology routine', 'S01': 'Sole source', 'VS1': 'Sole source', 'E01': 'Emergency', 'EE2': 'Emergency', 'VE1': 'Emergency', 'P01': 'Proprietary', 'VP1': 'Proprietary'}
    agg = defaultdict(lambda: [0, 0])
    for k, (u, b) in cats.items():
        agg[groupmap.get(k, 'Other')][0] += u
        agg[groupmap.get(k, 'Other')][1] += b
    for k in ('Routine', 'Exempt from fees', 'Technology routine', 'Sole source', 'Emergency', 'Proprietary', 'Other'):
        u, b = agg.get(k, [0, 0])
        cat_rows.append(dict(category=k, under=u, base_mean=round(b / 8, 1)))
    tdesc = {'10': 'Equipment', '15': 'Equipment, technology', '20': 'Supplies', '25': 'Supplies, technology', '30': 'Nonprofessional services', '35': 'Nonprofessional services, technology', '40': 'Professional services', '42': 'Professional services', '45': 'Printing', '50': 'Construction', '55': 'Construction', '85': 'Non-procurement or other'}
    tagg = defaultdict(lambda: [0, 0])
    for k, (u, b) in det['types'].items():
        n = tdesc.get(k, 'Other')
        n = {'Equipment, technology': 'Equipment', 'Supplies, technology': 'Supplies', 'Nonprofessional services, technology': 'Nonprofessional services'}.get(n, n)
        tagg[n][0] += u
        tagg[n][1] += b
    type_rows = [dict(type=k, under=v[0], base_mean=round(v[1] / 8, 1), ratio=round(v[0] / (v[1] / 8), 2) if v[1] else None) for k, v in sorted(tagg.items(), key=lambda kv: -kv[1][0])]
    m10 = out_limits[0]
    cliff = round(m10['over'] / m10['base_mean'], 2)
    return dict(
        retrieved=pop['retrieved'],
        title="Were Virginia purchases split to stay below $10,000?",
        status='New check of public records. A count near a limit does not show misconduct.',
        sources=dict(dataset=DATASETS, statute=CODE, manual_2022=APSPM22, manual_2025=APSPM25, pim37=PIM37, memo_2020=MEMO2020),
        population=dict(rows_by_file=pop['rows_by_file'], rows=sum(pop['rows_by_file'].values()), distinct_order_numbers=pop['distinct_order_numbers'], orders_after_versions=pop['orders_after_versions'],
                        state_orders=pop['state_orders_in_window'], excluded=pop['excluded'], window=pop['window']),
        thresholds=thr, limits=out_limits, fresh_bins_10000=fresh10, all_bins_10000=all10,
        bins_10000_by_kind={k: merged(W['10000'], kinds=[k]) for k in KINDS},
        kinds=kinds10, groups=groups10, years=years10, controls=ctrl, control_summary=ctrl_summary,
        entities_names=det['names'], entities_top=ents_top, pairs=det['pairs'], categories=cat_rows, types=type_rows,
        split=split, split_examples=det['split_examples'], split_small_groups=det['split_small_groups'],
        cliff=cliff,
        dvs=dict(name=dvs['name'], orders_just_under=dvs['orders_just_under'], distinct_vendors=dvs['distinct_vendors_just_under'], amounts=dvs['amounts'], all_orders=dvs['all_orders'],
                 types=dvs['types'], categories=dvs['categories'], by_year=dvs['by_year'], entity=dvs_ent, company_orders=dvs['company'],
                 company_total=round(sum(o['final'] for o in dvs['company']), 2)),
        monarch=dict(name=det['example']['monarch']['name'], vendor='Monarch Movers', orders=len(mm), total=mm_total, just_under=len(mm_under), by_fiscal_year=dict(sorted(mm_fy.items())),
                     same_day_dates=sum(1 for v in mm_days.values() if v > 1), first=min(o['date'] for o in mm), last=max(o['date'] for o in mm),
                     entity=mm_ent, rows=mm),
        limitations=[
            'The data are purchase orders, not payments. A final amount can differ from the amount paid, and an order can be cancelled after it appears.',
            'eVA lists order lines. We sum the lines of each order number, keep the latest version of an order, and drop cancelled and denied lines. Orders amended after the fiscal year files were cut may show an older total.',
            'Universities and colleges have their own purchasing manuals. We checked the state agency manual only, so we cannot say which limit a given university applied.',
            'An order with a contract number may be a release against a larger contract that was competed. Orders with no contract number can still be covered by quotes we cannot see.',
            'Quotes, solicitations, justifications and contracts are not in the open data. A single order cannot show whether a buyer had a choice.',
            'Vendor names are as typed in eVA. Agency and vendor lists show counts, not conduct.',
        ],
        next_records=[
            'Norfolk State University: the quotes or solicitations behind each Monarch Movers order, and any term contract or small-business set-aside for moving services',
            'Department for Veterans Services: the program rule that sets a yearly counseling authorization, and whether $9,995 is a rate-table amount',
            'Whether any other agency sets an internal cap at $9,995 or $9,999 for single-quote buying',
            'A list of eVA public postings (Virginia Business Opportunities) over $10,000 for the same buyers and vendors',
        ],
        reproduce='python3 scripts/va_purchase_limits.py')


# ---------------------------------------------------------------- outputs

def chart(d, wide):
    sets = [d['bins_10000_by_kind'][k] for k in ('contract', 'import', 'fresh')]
    cols = ['#d4d7d2', '#a9bcb0', '#275441']
    labels = ['Against a contract', 'Imported', 'No contract number']
    w, h = (720, 420) if wide else (420, 470)
    left, right, top, bottom = (58, 20, 100, 62) if wide else (46, 14, 112, 92)
    totals = [sum(s[i] for s in sets) for i in range(NB)]
    mx = max(totals)
    step = 500
    top_tick = (mx // step + 1) * step
    bw = (w - left - right) / NB
    y = lambda v: top + (h - top - bottom) * (1 - v / top_tick)
    bars = []
    for i in range(NB):
        base = 0
        for s, c in zip(sets, cols):
            v = s[i]
            if v:
                lo = (80 + i) * 100 if i < EXACT else None
                if i < EXACT:
                    rng = f'${(8000 + i * 100):,}–${(8000 + i * 100 + 99):,}.99'
                elif i == EXACT:
                    rng = 'exactly $10,000'
                else:
                    rng = f'${10000 + (i - 21) * 100:,}.01–${10000 + (i - 20) * 100:,}'
                bars.append(f'<rect x="{left + i * bw + 0.5:.1f}" y="{y(base + v):.1f}" width="{bw - 1:.1f}" height="{y(base) - y(base + v):.1f}" fill="{c}"><title>{rng}: {v:,} orders</title></rect>')
            base += v
    ticks = ''.join(f'<path d="M{left} {y(v):.1f}H{w - right}" stroke="#d4d7d2"/><text x="{left - 6}" y="{y(v) + 4:.1f}" text-anchor="end" font-size="12">{v:,}</text>' for v in range(0, top_tick + 1, step))
    xs = {0: '$8,000', 10: '$9,000', 20: '$10,000', 30: '$11,000', 40: '$12,000'} if wide else {0: '$8,000', 20: '$10,000', 40: '$12,000'}
    xt = ''.join(f'<text x="{left + (i + 0.5) * bw:.1f}" y="{h - bottom + 18}" font-size="12" text-anchor="{"start" if i == 0 else "end" if i == 40 else "middle"}">{t}</text>' for i, t in xs.items())
    lx = left + (EXACT + 0.5) * bw
    line = f'<path d="M{lx:.1f} {top - 8}V{h - bottom}" stroke="#a3472a" stroke-dasharray="4 3"/>'
    u = totals[UNDER]
    px = left + (UNDER + 0.5) * bw
    f_u = sets[2][UNDER]
    note = (f'<path d="M{px:.1f} {top - 10}V{y(u) - 3:.1f}" stroke="#275441"/>'
            f'<text x="{px + 6:.1f}" y="{top - 30}" text-anchor="end" font-size="14" font-weight="bold">{u:,} orders at $9,900–$9,999.99</text>'
            f'<text x="{px + 6:.1f}" y="{top - 14}" text-anchor="end" font-size="12" fill="#275441">{f_u:,} of them have no contract number</text>')
    t1, t2 = 'State purchase orders by amount, fiscal years 2022–2025', 'Each bar is a $100 range from $8,000 to $12,000; the dashed bar is exactly $10,000'
    if not wide:
        t1, t2 = 'State purchase orders by amount', 'FY2022–2025. Each bar is a $100 range; dashed bar = $10,000'
    lg = []
    lxp = left
    for c, t in zip(reversed(cols), reversed(labels)):
        pass
    leg_items = list(zip(reversed(cols), reversed(labels)))
    if wide:
        x0 = left
        for c, t in leg_items:
            lg.append(f'<rect x="{x0}" y="{h - 26}" width="12" height="12" fill="{c}"/><text x="{x0 + 17}" y="{h - 16}" font-size="12" fill="#5b625d">{t}</text>')
            x0 += 17 + 7 * len(t) + 22
        lg.append(f'<text x="{left}" y="{h - 4}" font-size="12" fill="#5b625d">Dashed line: the $10,000 single-quote limit in the state purchasing manual.</text>')
    else:
        for n, (c, t) in enumerate(leg_items):
            lg.append(f'<rect x="{left}" y="{h - 62 + n * 16}" width="12" height="12" fill="{c}"/><text x="{left + 17}" y="{h - 52 + n * 16}" font-size="12" fill="#5b625d">{t}</text>')
        lg.append(f'<text x="{left}" y="{h - 6}" font-size="12" fill="#5b625d">Dashed line: $10,000 single-quote limit.</text>')
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-labelledby="t d">
<title id="t">{t1}</title>
<desc id="d">Counts of Virginia state purchase orders in $100 ranges from $8,000 to $12,000. The range from $9,900 to $9,999.99 holds {u:,} orders, more than twice its neighbors. Counts drop by about half above $10,000.</desc>
<rect width="{w}" height="{h}" fill="#fafbf9"/>
<g font-family="Arial, sans-serif" fill="#202822">
<text x="{left}" y="28" font-size="{19 if wide else 17}">{t1}</text>
<text x="{left}" y="48" font-size="13" fill="#5b625d">{t2}</text>
{ticks}
{''.join(bars)}
{line}
{note}
{xt}
{''.join(lg)}
</g></svg>
'''


def table(head, body):
    return '<div class="connection"><table><thead><tr>' + ''.join(f'<th>{e(c)}</th>' for c in head) + '</tr></thead><tbody>' + ''.join('<tr>' + ''.join(f'<td>{c}</td>' for c in row) + '</tr>' for row in body) + '</tbody></table></div>'


def long_date(s):
    t = datetime.strptime(s, '%Y-%m-%d')
    return f'{t.day} {t.strftime("%B %Y")}'


def x1(v):
    return f'{v:.1f}×'.replace('.0×', '×') if v is not None else '—'


def page(d):
    L = {m['limit']: m for m in d['limits']}
    m10 = L[10_000]
    ks, gs, ys = d['kinds'], d['groups'], d['years']
    thr = d['thresholds']
    cs = d['control_summary']
    pop = d['population']
    sp = d['split']
    dvs, mon = d['dvs'], d['monarch']
    allm = m10['all_orders']
    n = lambda v: f'{v:,}'
    ap = {a['id']: a for a in thr['apspm']}
    files = {f['key']: f for f in thr['apspm_files']}

    def pg(a, key):
        return a['pdf_page'][key]

    limits_rows = [
        ['$10,000', 'Single quote ends; public posting starts', n(L[10_000]['under']), f'{x1(L[10_000]["ratio"])} (above: {x1(L[10_000]["over_ratio"])})'],
        ['$50,000', 'Agency buying authority for goods (to 2022 edition)', n(L[50_000]['under']), f'{x1(L[50_000]["ratio"])} (above: {x1(L[50_000]["over_ratio"])})'],
        ['$80,000', 'Professional services only, small purchases', n(L[80_000]['professional_only']['under']), f'{x1(L[80_000]["professional_only"]["ratio"])} (above: {x1(L[80_000]["professional_only"]["over_ratio"])})'],
        ['$100,000', 'Small-purchase ceiling in the state manual', n(L[100_000]['under']), f'{x1(L[100_000]["ratio"])} (above: {x1(L[100_000]["over_ratio"])})'],
        ['$200,000', 'Small-purchase ceiling in state law', n(L[200_000]['under']), f'{x1(L[200_000]["ratio"])} (above: {x1(L[200_000]["over_ratio"])})'],
    ]
    kind_rows = [[ks[k]['label'], n(ks[k]['under']), f'{ks[k]["base_mean"]:,.0f}', x1(ks[k]['ratio'])] for k in KINDS]
    ent_rows = [[e(r['name']), n(r['under']), f'{r["base_mean"]:,.1f}', x1(r['ratio']) if r['base_mean'] >= 1 else 'few below'] for r in d['entities_top']]
    year_rows = [[f'FY{y}', n(v['under']), f'{v["base_mean"]:,.0f}', x1(v['ratio'])] for y, v in ys.items()]
    group_rows = [['State agencies', n(gs['agency']['under']), f'{gs["agency"]["base_mean"]:,.0f}', x1(gs['agency']['ratio'])],
                  ['Universities and colleges', n(gs['highered']['under']), f'{gs["highered"]["base_mean"]:,.0f}', x1(gs['highered']['ratio'])]]
    code = {'agency': 'agency', 'highered': 'university'}
    pair_rows = [[e(d['entities_names'].get(p['entity'], p['entity'])), e(p['vendor'].title()), n(p['under']), f'{p["base"] / 8:,.1f}', n(p['orders'])] for p in d['pairs'][:20]]
    cat_rows = [[e(r['category']), n(r['under']), f'{r["base_mean"]:,.1f}'] for r in d['categories']]
    type_rows = [[e(r['type']), n(r['under']), f'{r["base_mean"]:,.0f}', x1(r['ratio'])] for r in d['types'][:8]]
    ctrl_rows = [[money(c['amount']), n(c['under']), f'{c["base_mean"]:,.1f}', x1(c['ratio'])] for c in d['controls']]
    split_rows = [[money(int(k)), n(v['multi']), n(v['crossing']), f'{100 * v["rate"]:.1f}%'] for k, v in sp.items()]
    near_rows = [[money(int(k)), n(v['two_near']), f'{100 * v["near_rate"]:.2f}%'] for k, v in sp.items()]
    mon_rows = table(['Ordered', 'Order', 'Amount', 'Versions'], [[o['date'], e(o['order']), money(o['final'], 2), o['versions']] for o in mon['rows']])
    dv_company = table(['Ordered', 'Order', 'Amount'], [[o['date'], e(o['order']), money(o['final'], 2)] for o in dvs['company_orders']])
    split_ex = table(['Date', 'Agency', 'Vendor', 'Orders that day'],
                     [[x['date'], e(d['entities_names'].get(x['entity'], x['entity'])), e(x['vendor'].title()),
                       ', '.join(money(a, 2) for a in x['amounts'])] for x in d['split_examples']])
    dvs_types = dict(dvs['types'])
    dvs_prof = dvs_types.get('40', 0) + dvs_types.get('42', 0)
    dvs_year = dict(dvs['by_year'])
    mon_years = (datetime.strptime(mon['last'], '%Y-%m-%d') - datetime.strptime(mon['first'], '%Y-%m-%d')).days / 365.25
    s10 = sp['10000']
    s12, s8 = sp['12000'], sp['8000']
    top_amt = dvs['amounts'][:2]
    head = '''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{title} — Science Sleuth</title><meta name="description" content="The amount screen does not establish that a project was divided to avoid competition. Repeated orders need to be linked to the same requirement, then checked against the applicable purchasing route, quotes and approvals. Some groups below look like standard annual payments to different providers; the underlying purchase files remain missing."><link rel="stylesheet" href="style.css?v=7"><link rel="stylesheet" href="case.css"><link rel="stylesheet" href="dc-review.css?v=4"><link rel="stylesheet" href="navigation.css?v=1"></head><body>
<header class="site-header"><h1><a href="./">Science Sleuth</a></h1><details class="site-menu"><summary>Menu</summary><nav aria-label="Main menu"><a href="./">All investigations</a><a href="dc-review.html">DC spending</a><a href="./?category=science">Space & environment</a><a href="shredded.html">Document reconstruction</a><a href="ppp.html">Pandemic business loans</a><a href="federal.html">Federal contracts</a><a href="dc-archive.html">Search DC records</a></nav></details></header>
<main class="case">
<p class="category">Virginia spending · State purchase orders</p>
'''.format(title=e(d['title']))
    body = f'''<h2>{e(d['title'])}</h2>
<p>The amount screen does not establish that a project was divided to avoid competition. Repeated orders need to be linked to the same requirement, then checked against the applicable purchasing route, quotes and approvals. Some groups below look like standard annual payments to different providers; the underlying purchase files remain missing.</p>
<p>Orders do cluster just below $10,000, the amount up to which Virginia state buyers may use a single quote; that alone does not show splitting. In eVA, the state's electronic procurement system, {n(m10['under'])} orders with no contract number came in between $9,900 and $9,999.99 in fiscal years 2022–2025. That is {x1(m10['ratio'])} the average of the $100 ranges just below ({m10['base_mean']:,.0f} orders), and {x1(m10['under'] / m10['over'])} the number just above $10,000. The $50,000, $80,000 and $200,000 limits show none to speak of. $100,000 shows a small rise ({x1(L[100_000]['ratio'])}), no larger than at some round amounts that are not limits.</p>
<figure><picture><source media="(max-width: 600px)" srcset="assets/va-purchase-limits-mobile.svg"><img src="assets/va-purchase-limits.svg" alt="Stacked bar chart of Virginia state purchase orders in $100 ranges from $8,000 to $12,000. The range $9,900 to $9,999.99 holds {n(d['fresh_bins_10000'][UNDER])} orders with no contract number, about {x1(m10['ratio'])} the ranges just below it. Counts fall by about half above $10,000."></picture><figcaption>State agencies and universities, orders first placed July 2021 to June 2025, latest order amount. <a href="data/va-purchase-limits.json">Counts</a> from the <a href="{DATASETS}">eVA procurement data</a>; the limit is in the <a href="{APSPM25}#page={pg(ap['single_quote'], '2025-07')}">state purchasing manual, section 5.3</a>.</figcaption></figure>
<p><strong>New check.</strong> No audit of this pattern was found. Several ordinary reasons produce amounts just under a limit. A buyer may size a job to fit the quick process. A vendor may quote to the buyer’s budget. A program may set a fixed yearly amount. Orders against an existing contract are a different case, so we count them apart: they show {x1(ks['contract']['ratio'])} the neighbors, close to flat. Orders with no contract number show {x1(ks['fresh']['ratio'])}. Amounts near a limit establish nothing alone.</p>
{table(['Limit', 'What it is', 'Orders just under', 'Times the neighbors'], limits_rows)}
<p class="small">“Just under” is the 1% below the limit ({money(9900)}–{money(9999.99, 2)} for the first row), orders with no contract number. Neighbors are the average of the eight 1% ranges from 90% to 98% of the limit. “Above” is the 1% above the limit. Round amounts that are not limits give {x1(cs['min'])} to {x1(cs['max'])}, median {x1(cs['median'])} (<a href="#controls">controls</a>).</p>
<h3>Where the extra orders are</h3>
<p>The extra orders are mostly ordinary purchases of supplies and services with no contract number, from both agencies and universities. Imported orders (a transaction type eVA uses for orders brought in from agencies’ own systems) also show it. Sole-source and emergency orders are too few to matter: {n(next(r for r in d['categories'] if r['category'] == 'Sole source')['under'])} sole-source and {n(next(r for r in d['categories'] if r['category'] == 'Emergency')['under'])} emergency orders sit just under $10,000.</p>
{table(['Order kind', 'Just under', 'Average neighbor', 'Times'], kind_rows)}
<h3>Two examples</h3>
<p><strong>Department for Veterans Services.</strong> {dvs['orders_just_under']} of its orders with no contract number were between $9,900 and $9,999.99, where neighboring ranges average {dvs['entity']['base_mean']:,.1f}. {dvs['amounts'][0][1] + dvs['amounts'][1][1]} of them are exactly {money(dvs['amounts'][0][0])} or {money(dvs['amounts'][1][0])}, and {dvs_prof} are professional-services orders, placed with {dvs['distinct_vendors']} different providers. The order text reads “yearly counseling services” and “behavioral health payments on behalf of veteran.” That looks like a standard yearly amount, not a pile built order by order. It stopped: {dvs_year.get(2024, 0)} such orders in fiscal year 2024, {dvs_year.get(2025, 0)} in 2025. The department’s <a href="https://rga.lis.virginia.gov/Published/2024/RD907/PDF">2024 annual report</a> (page 45) says a mental-health partnership with Cabana, a digital service, began in July 2024; we cannot say whether the two are connected. We found no public document that sets the amount.</p>
<p><strong>Norfolk State University and Monarch Movers.</strong> The university placed {mon['orders']} orders with this moving company from {long_date(mon['first'])} to {long_date(mon['last'])}, worth {money(mon['total'])} together, about {money(mon['total'] / mon_years)} a year. {mon['just_under']} of them are between $9,900 and $9,999.99. Each order lists its job, such as “Project #274; remove and discard furniture,” with hourly crews and trucks. The state manual tells buyers to estimate the total need, not order by order, and lists splitting to avoid bidding as a warning sign. The open data cannot show whether the university collected competing quotes or held a contract for this work, and we found no public record that says so.</p>
<p>Splitting one purchase into several same-day orders would leave a trace, so we looked. Same-day orders from one vendor to one agency, each at or under $10,000 but together over it, happen {n(s10['crossing'])} times. That is {100 * s10['rate']:.1f}% of same-day groups with two or more orders, against {100 * s8['rate']:.1f}% at $8,000 and {100 * s12['rate']:.1f}% at $12,000: a smooth decline, no jump at $10,000. This test found no sign of same-day splitting.</p>
<p><strong>What this does not show.</strong> It does not show that anyone avoided competition. We cannot see quotes, justifications or solicitations. A fixed program amount, a vendor’s price list or an agency budget cap can all produce these amounts. Universities may follow their own purchasing manuals. No finding or audit about these buyers or vendors was located.</p>
<details><summary>Same-day orders from one vendor</summary><p>Groups of same-day, same-agency, same-vendor orders with no contract number, using each order’s first amount. “Crossing” means every order is at or under the limit but the day’s total is over it.</p>{table(['Limit', 'Groups with 2+ orders', 'Crossing', 'Share'], split_rows)}<p>Groups where at least two orders each fall in the top 10% below the limit:</p>{table(['Limit', 'Groups', 'Share of multi-order groups'], near_rows)}<p>At $10,000 there are {n(sp['10000']['two_near'])} such groups. {n(d['split_small_groups'])} of them have five orders or fewer that day, and together they total over $10,000. The ten with the largest totals:</p>{split_ex}</details>
<details><summary>By fiscal year and by kind of buyer</summary>{table(['Fiscal year', 'Just under', 'Average neighbor', 'Times'], year_rows)}{table(['Buyer', 'Just under', 'Average neighbor', 'Times'], group_rows)}<p class="small">Orders with no contract number. Fiscal years run July to June and use the date of the first version of the order.</p></details>
<details><summary>Agencies with the most extra orders just under $10,000</summary>{table(['Agency or university', 'Just under', 'Average neighbor', 'Times'], ent_rows)}<p class="small">Extra orders are the count just under minus the neighbor average. Large buyers lead because they place the most orders.</p></details>
<details><summary>Buyer and vendor pairs with the most orders just under $10,000</summary>{table(['Buyer', 'Vendor', 'Just under', 'Average neighbor', 'All orders'], pair_rows)}<p class="small">Orders with no contract number, pairs with at least six orders from $9,900 to $9,999.99. A repeat vendor can be a regular supplier. Counts do not show conduct.</p></details>
<details><summary>Order types and purchase categories</summary>{table(['Type of purchase', 'Just under', 'Average neighbor', 'Times'], type_rows)}{table(['Order category', 'Just under', 'Average neighbor'], cat_rows)}<p class="small">Orders with no contract number, from $9,900 to $9,999.99 and the eight neighboring ranges, by the order’s purchase category and procurement transaction type.</p></details>
<details id="controls"><summary>Round amounts that are not limits</summary><p>The same measure at other round amounts shows how much a round number alone does. Two of them, $5,000 and $25,000, are the highest; we did not check whether any buyer treats them as limits.</p>{table(['Amount', 'Just under', 'Average neighbor', 'Times'], ctrl_rows)}</details>
<details><summary>All {mon['orders']} Monarch Movers orders at Norfolk State University</summary>{mon_rows}<p class="small">Latest amount for each order. “Versions” counts amendments; the first version is the original order.</p></details>
<details><summary>Department for Veterans Services orders to one counseling company</summary><p>One company, Clinical &amp; Forensic Consultation PLC, accounts for {len(dvs['company_orders'])} orders, {money(dvs['company_total'])} in all. Its orders read “yearly counseling services.”</p>{dv_company}</details>
<details><summary>The rules and when they changed</summary><p>State law lets a public body adopt written small-purchase procedures, with no sealed bids or competitive negotiation, for goods and non-professional services up to $200,000, non-transportation construction up to $300,000 ($200,000 until 30 June 2024; <a href="{thr['statute_history'][2]['chapter_url']}">2024 c. 544</a>) and transportation construction up to $25,000. Professional services can use the procedures up to $80,000 (<a href="{CODE}">Code of Virginia § 2.2-4303(G)</a>, read {long_date(thr['checked'])}). The ceiling was $100,000 before {long_date(thr['statute_history'][0]['date'])}, when it rose to $200,000 (<a href="{MEMO2020}">Department of General Services memo, page 1</a>). That is before this period, so the $200,000 figure held throughout fiscal years 2022–2025.</p><p>The state agency manual, the Agency Procurement and Surplus Property Manual (APSPM), is stricter. It is the source of the $10,000 and $100,000 lines. We read the {e(files['2022-11']['title'].split(',')[0])} in two editions: <a href="{APSPM22}">November 2022</a> and <a href="{APSPM25}">July 2025</a>, and the <a href="{PIM37}">1 July 2020 update</a>. The same $10,000, $100,000 and $80,000 figures appear in all three. We did not read each intermediate update.</p><ul>{''.join(f'<li><strong>{e(a["label"])}.</strong> {e(a["rule"])} “{e(a["quote"])}” ({e(a["section"])}, PDF page {e(a["pdf_page"].get("2025-07", a["pdf_page"].get("pim37-2020-07")))} of the 2025 edition{"; same page in the 2022 edition" if "2022-11" in a["pdf_page"] else ""}).</li>' for a in thr['apspm'])}</ul><p>The statute's other amendments in this period, <a href="{thr['statute_history'][1]['url']}">2022 c. 360</a> and <a href="{thr['statute_history'][3]['url']}">2024 c. 438</a>, add electronic bid submission. None of the three changes the $200,000 goods and services ceiling or any $10,000 figure: the $10,000 single quotation is set in the state manual, not the statute. {e(thr['pdf_note'])}</p></details>
<details><summary>Method, limits and sources</summary><p>The data are the four fiscal-year files of <a href="{DATASETS}">eVA Procurement Data</a> on data.virginia.gov (2022 to 2025): {pop['rows']:,} order lines and {pop['distinct_order_numbers']:,} order numbers. Fiscal year 2022 starts in July 2021. eVA lists one row per order line, so we sum lines. Amended orders appear as separate versions marked “-V2”, “-V3”; we group them under one order and use the latest version, and drop orders whose first version is not in the files. Within a version, if a line appears again as cancelled we keep the later row. We keep {pop['state_orders']:,} orders with a positive total and a first date from July 2021 to June 2025, for state agencies and universities only (entity codes starting with A; local governments are excluded). Buyer and requester name fields are never read.</p><p>Orders are sorted into three kinds: imported orders (transaction type 99), orders against a contract (a contract number is present), and all others. “Just under” is the 1% below a limit, counted in bins of 1% of the limit. The comparison is the average of the eight bins from 90% to 98% of the limit. This slightly understates the pile-up, because counts fall as amounts rise. A sensitivity check using each order’s first amount gives {x1(m10['fresh_orig']['ratio'])} instead of {x1(m10['ratio'])}.</p><ul>{''.join(f'<li>{e(x)}</li>' for x in d['limitations'])}</ul><p>Records that would settle the question:</p><ul>{''.join(f'<li>{e(x)}</li>' for x in d['next_records'])}</ul><p>This page was drafted with an AI assistant (Claude). Every figure on it is computed by the reproduction script from the frozen inputs, not typed by hand.</p><p><a href="data/va-purchase-limits.json">Results file</a> · <a href="https://github.com/pranava0x0/sciencesleuth/tree/main/data/evidence/va-purchase-limits">Frozen inputs</a> · <a href="https://github.com/pranava0x0/sciencesleuth/blob/main/scripts/va_purchase_limits.py">Reproduction code</a> · <a href="https://github.com/pranava0x0/sciencesleuth/blob/main/scripts/va_purchase_limits_fetch.py">Download code</a></p></details>
<p><a href="./">← All investigations</a></p>
</main><footer><a href="./">Science Sleuth</a><span>Data checked {long_date(d['retrieved'])}</span></footer><script src="navigation.js?v=1"></script></body></html>
'''
    return head + body


def main():
    if '--freeze' in sys.argv:
        freeze()
    d = analyze()
    (DOCS / 'data/va-purchase-limits.json').write_text(json.dumps(d, indent=1, ensure_ascii=False) + '\n')
    (DOCS / 'assets/va-purchase-limits.svg').write_text(chart(d, True))
    (DOCS / 'assets/va-purchase-limits-mobile.svg').write_text(chart(d, False))
    (DOCS / 'va-purchase-limits.html').write_text(page(d))
    m = d['limits'][0]
    print(f"{m['under']} orders just under $10,000; {m['exact']} exact; {m['over']} just over; ratio {m['ratio']}")
    for x in d['limits']:
        print(x['limit'], x['under'], x['base_mean'], x['ratio'], x['over_ratio'], 'prof', x['professional_only']['ratio'])
    print('controls', d['control_summary'])


if __name__ == '__main__':
    main()
