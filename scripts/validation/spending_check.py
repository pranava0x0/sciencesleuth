"""Recompute the main numbers on the spending pages straight from the raw downloads of spending_fetch.py.

    python3 scripts/validation/spending_check.py RAWDIR OUT.json [part ...]

Written separately from the page builders: it shares no code with them and reads none of the saved evidence.
Output holds counts, sums and public order numbers only, no names of people. Standard library only.
"""
import collections
import csv
import datetime as dt
import io
import json
import re
import statistics
import sys
import zipfile
from pathlib import Path
from zoneinfo import ZoneInfo

csv.field_size_limit(10 ** 9)
NY, UTC = ZoneInfo('America/New_York'), dt.timezone.utc
C = collections.Counter


def money(rows, k='amt'):
    return round(sum(r[k] for r in rows), 2)


def top(counter, n=10):
    return [[str(k), v] for k, v in counter.most_common(n)]


# ------------------------------------------------------------------ DC purchase orders
def load_pass(raw):
    raws, best = [], {}
    for line in (raw / 'pass.jsonl').open():
        r = json.loads(line)
        raws.append(r)
    hours = {'as_published': C(), 'moved_back_once': C(), 'weekday_pub': C(), 'weekday_moved': C()}
    names = collections.defaultdict(C)
    for r in raws:
        if r['AGENCY_ACRONYM']:
            names[(r['PONUMBER'] or '').strip()][r['AGENCY_ACRONYM']] += 1
    conflicts = C()
    for r in raws:
        po = (r['PONUMBER'] or '').strip()
        if not po or r['ORDEREDDATE'] is None:
            conflicts['blank po or date'] += 1
            continue
        pub = dt.datetime.fromtimestamp(r['ORDEREDDATE'] / 1000, NY)
        moved = pub.replace(tzinfo=UTC).astimezone(NY)
        if po in best:
            b = best[po]
            if b['amt'] != (r['POTOTAL'] or 0):
                conflicts['po with two totals'] += 1
            if b['sup'] != (r['SUPPLIER'] or '').strip():
                conflicts['po with two suppliers'] += 1
            continue
        hours['as_published'][pub.hour] += 1
        hours['moved_back_once'][moved.hour] += 1
        hours['weekday_pub'][pub.weekday()] += 1
        hours['weekday_moved'][moved.weekday()] += 1
        ag = names[po].most_common(1)
        best[po] = dict(po=po, base=re.sub(r'-V\d+$', '', po), ver=int((re.search(r'-V(\d+)$', po) or [0, 1])[1]), amt=r['POTOTAL'] or 0,
                        st=(r['STATUS'] or '').strip(), sup=(r['SUPPLIER'] or '').strip(), ag=ag[0][0] if ag else '', code=r['AGENCYCODE'], title=(r['POTITLE'] or '').strip(),
                        con=(r['CONTRACTNUMBER'] or '').strip(), req=(r['REQUISTIONNUMBER'] or '').strip(), com=(r['COMMODITYNAME'] or '').strip(),
                        d=moved.date(), pubd=pub.date(), t=moved.isoformat(timespec='minutes'), agset=len(names[po]))
    return raws, list(best.values()), {k: dict(sorted(v.items())) for k, v in hours.items()}, dict(conflicts)


def fy(d):
    return d.year + (d.month >= 10)


def live(o):
    return o['amt'] > 0 and o['st'].lower() not in ('cancelled', 'canceled')


def part_pass(raw, out):
    raws, orders, hours, conflicts = load_pass(raw)
    o = dict(rows=len(raws), distinct_po_versions=len(orders), hours=hours, conflicts=conflicts)
    bases = C(x['base'] for x in orders)
    o['bases_with_more_than_one_version'] = sum(v > 1 for v in bases.values())
    cal = [x for x in orders if 2022 <= x['d'].year <= 2025 and live(x)]
    o['cal2225_live'] = len(cal)
    o['cal2225_live_pubdate'] = sum(1 for x in orders if 2022 <= x['pubd'].year <= 2025 and live(x))
    # $1 million page
    near = [x for x in cal if 990000 <= x['amt'] < 1000000]
    bins = [sum(1 for x in cal if 800000 + i * 10000 <= x['amt'] < 810000 + i * 10000) for i in range(15)]
    o['million'] = dict(near=len(near), above=sum(1 for x in cal if 1000000 < x['amt'] <= 1010000), above_excl=sum(1 for x in cal if 1000000 < x['amt'] < 1010000),
                        exact=sum(1 for x in cal if x['amt'] == 1000000), base_mean=statistics.mean(bins), letter_titles=sum('letter contract' in x['title'].lower() for x in near),
                        amounts=top(C(x['amt'] for x in near), 5), agencies=top(C(x['ag'] for x in near), 5), moved_day=sum(x['d'] != x['pubd'] for x in near))
    samu = [x for x in orders if 'SAMU' in x['sup'].upper() and live(x)]
    o['samu'] = {str(y): dict(n=len(s), total=money(s), contracts=len({x['con'] for x in s}), max=max([x['amt'] for x in s] or [0]), cw119312=[sum(x['con'] == 'CW119312' for x in s), round(sum(x['amt'] for x in s if x['con'] == 'CW119312'), 2)])
                 for y in range(2023, 2028) for s in [[x for x in samu if fy(x['d']) == y]]}
    o['samu_equal'] = [[x['po'], x['con'], x['amt'], str(x['d'])] for x in samu if x['amt'] == 992874.51]
    # $100k page
    n100 = [x for x in cal if 99000 <= x['amt'] < 100000]
    nocon = lambda s: s.strip().upper() in ('', 'N/A', 'NA', 'N/S', 'NONE', 'TBD', 'SMALL PURCHASE', 'NULL', 'PO', '-')
    hasno = lambda s: bool(re.search(r'\d', s))
    g = collections.defaultdict(list)
    for x in n100:
        if nocon(x['con']):
            g[(x['sup'], x['ag'], fy(x['d']))].append(x)
    grp = {k: v for k, v in g.items() if len(v) > 1 and sum(x['amt'] for x in v) > 100000}
    o['k100'] = dict(exact=sum(x['amt'] == 100000 for x in cal), exact_with_number=sum(x['amt'] == 100000 and hasno(x['con']) for x in cal), near=len(n100),
                     above=sum(1 for x in cal if 100000 < x['amt'] <= 101000), base_mean=statistics.mean(sum(1 for x in cal if 90000 + i * 1000 <= x['amt'] < 91000 + i * 1000) for i in range(9)),
                     with_digit=sum(hasno(x['con']) for x in n100), none=sum(nocon(x['con']) for x in n100), amounts=top(C(x['amt'] for x in n100), 4), agencies=top(C(x['ag'] for x in n100), 6),
                     vendors=len({x['sup'] for x in n100}), n_agencies=len({x['ag'] for x in n100}), top_vendors=top(C(x['sup'] for x in n100), 6),
                     exact_agencies=top(C(x['ag'] for x in cal if x['amt'] == 100000), 3),
                     groups=[[k[0], k[1], k[2], [x['po'] for x in v], money(v)] for k, v in grp.items()])
    # wider look for related orders the page's band would miss: same agency, supplier, 30 days, similar title
    cs = [x for x in orders if 'CITYSCHOOLS' in x['sup'].upper().replace(' ', '') or 'CITYBRIDGE' in x['sup'].upper().replace(' ', '')]
    o['cityschools'] = [[x['po'], str(x['d']), x['amt'], x['con'], x['req'], x['title'], x['st']] for x in sorted(cs, key=lambda x: x['d'])]
    # ten school orders
    band = [r for r in raws if r['POTOTAL'] is not None and 7500 <= r['POTOTAL'] <= 12500]
    bandpo = {(r['PONUMBER'] or '').strip(): r['POTOTAL'] for r in band}
    hot = [x for x in orders if 9900 <= x['amt'] < 10000]
    la = [x for x in orders if 'LASER ART' in x['sup'].upper()]
    p7 = [x for x in orders if '7 POINTE' in x['sup'].upper() or 'SEVEN POINTE' in x['sup'].upper()]
    o['ten'] = dict(rows=len(band), versions=len(bandpo), near=len(hot), near_vendors=len({x['sup'] for x in hot}), laser_art=len(la), laser_art_above=sum(x['amt'] > 10000 for x in la), pointe=len(p7), pointe_above=sum(x['amt'] > 10000 for x in p7),
                    rk=[[x['po'], x['amt'], x['con'], x['st'], x['title'], str(x['d']), x['com']] for x in orders if x['req'].startswith('RK216601')],
                    c1652=top(C((x['con'], x['sup']) for x in orders if 'C1652' in x['con'].upper()), 12),
                    dunbar=[[x['po'], x['amt'], x['con'], x['req'], x['st'], x['title'], x['t']] for x in orders if x['base'] in ('PO688517', 'PO688518')])
    o['hardware'] = [[x['po'], x['amt'], x['con'], x['req'], x['st'], x['title'], x['t']] for x in orders if x['base'] in ('PO742898', 'PO742901', 'PO743068', 'PO743070', 'PO743072')]
    ann = [x for x in orders if "ANNIE" in x['sup'].upper() and live(x)]
    o['annies'] = {str(y): [len(s), money(s), sum(x['amt'] == 100000 for x in s)] for y in range(2019, 2028) for s in [[x for x in ann if fy(x['d']) == y]] if s}
    o['annies_fy26_fems'] = [[x['po'], str(x['d']), x['amt'], x['con'], x['title']] for x in sorted(ann, key=lambda x: x['d']) if fy(x['d']) >= 2026 and x['ag'] == 'FEMS']
    o['fems_exact_100k_by_vendor'] = top(C(x['sup'] for x in orders if x['ag'] == 'FEMS' and x['amt'] == 100000), 8)
    # year end
    w = [x for x in orders if live(x) and 2023 <= fy(x['d']) <= 2025]
    last = lambda x: x['d'].month == 9 and x['d'].day >= 17
    first = [x for x in w if x['ver'] == 1]
    per = {}
    for a in {x['ag'] for x in first}:
        ys = [[x for x in first if x['ag'] == a and fy(x['d']) == y] for y in (2023, 2024, 2025)]
        if a and min(map(len, ys)) >= 100:
            per[a] = [[sum(map(last, s)), len(s)] for s in ys]
    o['yearend'] = dict(orders=len(w), first=len(first), share_all=sum(map(last, w)) / len(w), share_first=sum(map(last, first)) / len(first), dollars_all=sum(x['amt'] for x in w if last(x)) / money(w),
                        dollars_first=sum(x['amt'] for x in first if last(x)) / money(first), september={y: sum(x['amt'] for x in w if fy(x['d']) == y and x['d'].month == 9) / sum(x['amt'] for x in w if fy(x['d']) == y) for y in (2023, 2024, 2025)},
                        agencies=sorted(([a, round(100 * sum(p[0] for p in v) / sum(p[1] for p in v), 2), v] for a, v in per.items()), key=lambda z: -z[1])[:10], n_agencies=len(per))
    # vendors, energy, detectors
    def vend(f, live_only=False):
        s = [x for x in orders if f(x['sup'].upper()) and 2022 <= x['d'].year <= 2025 and (live(x) or not live_only)]
        named = [x for x in s if x['ag']]
        return dict(n=len(s), total=money(s), live=sum(map(live, s)), agencies=len({x['ag'] for x in named}), named=len(named), top=top(C(x['ag'] for x in named), 4))
    o['vendors'] = dict(abc=vend(lambda s: s.startswith('ABC TECHNICAL')), bayne=vend(lambda s: s.startswith('BAYNE')), mdm=vend(lambda s: s.startswith('MDM OFFICE')), samu=vend(lambda s: 'SAMU' in s), usoffice=vend(lambda s: 'US OFFICE SOLUTIONS' in s or 'U.S. OFFICE SOLUTIONS' in s))
    abc = [x for x in orders if x['sup'].upper().startswith('ABC TECHNICAL') and 2022 <= x['d'].year <= 2025]
    dc, dd = [x for x in abc if x['code'] == 'GA0'], [x for x in abc if x['code'] == 'KA0']
    o['abc'] = dict(dcps=[len(dc), money(dc), sum(x['con'] == 'C16077' for x in dc), sum(9800 <= x['amt'] < 10000 for x in dc)], ddot=[len(dd), money(dd), sum(9500 <= x['amt'] < 10000 for x in dd)],
                    ddot_all_band=sum(x['code'] == 'KA0' and 9500 <= x['amt'] < 10000 and 2022 <= x['d'].year <= 2025 for x in orders))
    doee = [x for x in cal if x['ag'] == 'DOEE']
    ve = [x for x in orders if x['sup'].upper().startswith('VERMONT ENERGY')]
    o['veic'] = dict(orders=[[x['po'], x['amt'], x['con'], str(x['d'])] for x in sorted(ve, key=lambda x: x['po'])], cal=money([x for x in ve if x in cal]), doee=money(doee))
    big, small = [x for x in cal if x['amt'] >= 1e6], [x for x in cal if x['amt'] < 1e6]
    o['revisions'] = dict(big=len(big), big5=sum(x['ver'] >= 5 for x in big), small=len(small), small5=sum(x['ver'] >= 5 for x in small), v10=[[x['po'], x['sup'], x['amt'], x['con'], x['title'], x['com'], str(x['d'])] for x in big if x['ver'] >= 10])
    lab = [x for x in cal if any(k in x['title'].lower() for k in ('sole source', 'emergency', 'letter contract'))]
    o['labels'] = [len(lab), money(lab), top(C(x['ag'] for x in lab), 4)]
    pair, agt = C(), C()
    for x in cal:
        pair[(x['ag'], x['sup'])] += x['amt']
        agt[x['ag']] += x['amt']
    o['share'] = [[a, s, round(v), round(v / agt[a], 3)] for (a, s), v in pair.most_common(60) if v >= 75e6 and v / agt[a] >= .25]
    f26 = [x for x in orders if live(x) and 2022 <= fy(x['d']) <= 2026]
    o['fy2226'] = dict(n=len(f26), begin99=sum(1 for x in f26 if x['amt'] >= 10 and re.sub(r'[^0-9]', '', f"{x['amt']:.2f}").lstrip('0')[:2] == '99'))
    same = collections.defaultdict(list)
    for x in f26:
        if x['amt'] >= 5000:
            same[(x['ag'], x['sup'], x['d'], x['amt'])].append(x)
    dup = [v for v in same.values() if len(v) > 1]
    o['duplicates'] = [len(dup), sum(map(len, dup)), round(sum(money(v) for v in dup), 2)]
    ost = [x for x in f26 if x['sup'].upper().startswith('OST')]
    pat = collections.defaultdict(list)
    for x in ost:
        m = re.search(r'\b([A-Z]\d{3})\b', x['title'])
        if m:
            pat[(fy(x['d']), m[1], x['amt'], x['con'])].append(x)
    o['ost'] = [[*map(str, k), len(v), [x['title'][:90] for x in v[:4]]] for k, v in sorted(pat.items(), key=str) if len(v) > 1]
    o['groups'] = [[x['po'], x['amt'], x['con'], x['req'], x['title'], str(x['d'])] for x in orders if x['base'] in ('PO722484', 'PO722485', 'PO722492', 'PO709220', 'PO709221')]
    o['bayne_kramer'] = [[x['po'], x['amt'], x['req'], x['title'], str(x['d'])] for x in orders if x['sup'].upper().startswith('BAYNE') and 'KRAMER' in x['title'].upper()]
    ovl = [x for x in orders if any(k in x['sup'].upper() for k in ('VISION SECURITY',))]
    o['vision'] = dict(n=len(ovl), ids=[[x['po'], x['amt'], x['con'], str(x['d'])] for x in ovl if x['base'] in ('PO614749', 'PO656346')])
    o['selected'] = [[x['po'], x['amt'], x['st'], x['con'], x['req'], x['title'], str(x['d'])] for x in orders if x['base'] in ('PO665063', 'PO686077', 'PO481776', 'PO726151', 'PO632067', 'PO713764', 'PO721366', 'PO712365', 'PO695469', 'PO695489', 'PO695492', 'PO725378', 'PO725379', 'PO584810')]
    # Public Works orders that could explain the April 2023 dealer charges
    o['dpw_vehicles_2023'] = [[x['po'], str(x['d']), x['sup'], x['amt'], x['title'][:100]] for x in orders if x['ag'] == 'DPW' and dt.date(2022, 10, 1) <= x['d'] <= dt.date(2024, 3, 31) and (x['amt'] % 88300 == 0 or 'MASTER' in x['sup'].upper() or x['amt'] in (918320, 883000, 35320))]
    out['pass'] = o


# ------------------------------------------------------------------ DC cards
def part_cards(raw, out):
    R = [json.loads(x) for x in (raw / 'cards.jsonl').open()]
    for r in R:
        r['d'] = dt.datetime.fromtimestamp(r['TRANSACTION_DATE'] / 1000, UTC).date() if r['TRANSACTION_DATE'] is not None else None
        r['amt'] = r['TRANSACTION_AMOUNT'] or 0
        r['v'] = (r['VENDOR_NAME'] or '').strip()
        r['a'] = re.sub(r'\s+', ' ', r['AGENCY'] or '').strip()
        r['m'] = re.sub(r'\s+', ' ', r['MCC_DESCRIPTION'] or '').strip()
    S = [r for r in R if r['d'] and 2022 <= r['d'].year <= 2025]
    DCPS = 'District of Columbia Public Schools'
    ratio = lambda rows, n: sum(4900 <= r['amt'] < 5000 for r in rows) / (sum(4000 <= r['amt'] < 4800 for r in rows) / 8 or 1)
    sch, oth = [r for r in S if r['a'] == DCPS], [r for r in S if r['a'] != DCPS]
    o = dict(rows=len(R), dates=[str(min(r['d'] for r in R if r['d'])), str(max(r['d'] for r in R if r['d']))], n2225=len(S), below2500=sum(r['amt'] < 2500 for r in S) / len(S),
             near=sum(4900 <= r['amt'] < 5000 for r in S), ratio_all=ratio(S, 0), near_dcps=sum(4900 <= r['amt'] < 5000 for r in sch), ratio_dcps=ratio(sch, 0),
             agencies=[[a, n, round(ratio([r for r in S if r['a'] == a], 0), 2)] for a, n in C(r['a'] for r in S if 4900 <= r['amt'] < 5000).most_common(12)],
             duplicates_exact=sum(v - 1 for v in C((r['d'], r['a'], r['v'], r['amt'], r['m']) for r in S).values() if v > 1))
    abc = [r for r in sch if r['v'].startswith('ABC TECHNICAL') and r['amt'] > 0]
    def days(rows):
        g = collections.defaultdict(list)
        for r in rows:
            if r['amt'] > 0:
                g[r['d']].append(r['amt'])
        return {k: v for k, v in g.items() if len(v) > 1 and sum(v) > 5000 and max(v) <= 5000}
    gd = days(abc)
    allabc = [r for r in sch if r['v'].startswith('ABC TECHNICAL')]
    o['abc'] = dict(charges=len(abc), total=money(abc), near=sum(4900 <= r['amt'] < 5000 for r in abc), refunds=[sum(r['amt'] < 0 for r in allabc), round(sum(r['amt'] for r in allabc if r['amt'] < 0), 2)],
                    days=len(gd), day_charges=sum(map(len, gd.values())), day_total=round(sum(map(sum, gd.values())), 2), by_year={y: [sum(r['d'].year == y for r in allabc), round(sum(r['amt'] for r in allabc if r['d'].year == y), 2)] for y in range(2022, 2026)},
                    all_agencies=[len([r for r in S if r['v'].startswith('ABC TECHNICAL')]), money([r for r in S if r['v'].startswith('ABC TECHNICAL')])], largest=sorted([[str(k), len(v), round(sum(v), 2)] for k, v in gd.items()], key=lambda z: -z[2])[:6])
    sel = collections.defaultdict(list)
    for r in sch:
        sel[r['v']].append(r)
    o['sellers'] = [[k, len(v), sum(4900 <= r['amt'] < 5000 for r in v), len(days(v)), money(v)] for k, v in sorted(sel.items(), key=lambda z: -sum(4900 <= r['amt'] < 5000 for r in z[1]))[:16]]
    o['us_office'] = {y: [n, t] for y in range(2015, 2027) for u in [[r for r in R if r['d'] and r['d'].year == y and re.search(r'U\.? ?S\.? OFFICE SOL', r['v'])]] for n, t in [(len(u), money(u))] if n}
    B, A = dt.date(2024, 10, 29), dt.date(2025, 10, 29)
    o['shift'] = {k: dict(before=sum(f(r) and B <= r['d'] < A and 9000 <= r['amt'] < 10000 for r in R if r['d']), after=sum(f(r) and A <= r['d'] < dt.date(2026, 12, 1) and 9000 <= r['amt'] < 10000 for r in R if r['d']),
                          near10=sum(f(r) and A <= r['d'] < dt.date(2026, 12, 1) and 9900 <= r['amt'] < 10000 for r in R if r['d'])) for k, f in (('other', lambda r: r['a'] != DCPS), ('dcps', lambda r: r['a'] == DCPS))}
    lim = lambda d: 2500 if d < dt.date(2014, 9, 2) else 5000 if d < A else 10000
    o['cap'] = {y: [sum(r['amt'] > lim(r['d']) for r in rs), round(sum(r['amt'] for r in rs if r['amt'] > lim(r['d'])), 2), len(rs), round(sum(r['amt'] for r in rs), 2)] for y in range(2009, 2027) for rs in [[r for r in R if r['d'] and r['d'].year == y]]}
    over = [r for r in S if r['amt'] > 10000]
    o['over10k'] = dict(n=len(over), total=money(over), band5_10=[sum(5000 < r['amt'] <= 10000 for r in S), round(sum(r['amt'] for r in S if 5000 < r['amt'] <= 10000), 2)], pairs=[[a, v, n, round(t, 2)] for (a, v), (n, t) in sorted(((k, (len(g), money(g))) for k, g in _by(over, lambda r: (r['a'], r['v'])).items()), key=lambda z: -z[1][1])[:8]])
    keys = [k for k in R[0] if k not in ('d', 'amt', 'v', 'a', 'm')]
    o['fields'] = keys
    o['masters'] = [{k: r[k] for k in keys} | {'d': str(r['d'])} for r in R if r['v'].upper().startswith('MASTERS') and r['a'].endswith('Public Works')]
    o['mint'] = [[r['OBJECTID'], str(r['d']), r['amt'], r['v'], r['m']] for r in R if 'MINT' in r['v'].upper() and 'Police' in r['a'] and abs(r['amt']) > 300]
    idn = _by([r for r in S if r['amt'] >= 2000], lambda r: (r['a'], r['v'], r['d'], r['amt']))
    five = {k: v for k, v in idn.items() if len(v) >= 5}
    o['identical5'] = [len(five), [[k[0], k[1], str(k[2]), len(v), k[3]] for k, v in sorted(five.items(), key=lambda z: -len(z[1]) * z[0][3])[:12]]]
    three = [(k, v) for k, v in _by([r for r in S if 0 < r['amt'] <= 5000 and r['d'] < A], lambda r: (r['a'], r['v'], r['d'])).items() if len(v) >= 3 and money(v) >= 20000]
    o['split_groups'] = [len(three), [[k[0], k[1], str(k[2]), len(v), money(v)] for k, v in sorted(three, key=lambda z: -money(z[1]))[:60]]]
    food = [r for r in S if re.match(r'CATERERS|EATING.*PLACES|FAST.*FOOD|BAKERIES|GROCERY.*STORES', r['m'].upper())]
    o['food'] = [len(food), money(food)]
    o['mr_electrical'] = [[str(r['d']), r['amt'], r['v'], r['a']] for r in R if 'MR ELECTRICAL' in r['v'].upper()]
    o['edconnective'] = [[str(k[0]), k[1], len(v)] for k, v in _by([r for r in R if 'EDCONNECTIVE' in r['v'].upper() and r['d']], lambda r: (r['d'], r['amt'])).items()]
    o['months_thin'] = {m: n for m, n in sorted(C(f"{r['d']:%Y-%m}" for r in S).items()) if n < 1000}
    out['cards'] = o


def _by(rows, key):
    g = collections.defaultdict(list)
    for r in rows:
        g[key(r)].append(r)
    return g


# ------------------------------------------------------------------ DC contract list and payments
def num(s):
    s = str(s or '').replace('$', '').replace(' ', '').replace(',', '')
    m = re.search(r'-?(\d+\.?\d*|\.\d+)(e[+-]?\d+)?', s, re.I)
    v = float(m[0]) if m else 0.0
    return -v if s.startswith('(') and s.endswith(')') else v  # accounting style: (9,999.99) is negative


def usdate(s):
    m = re.match(r'(\d+)/(\d+)/(\d{4})', s or '')
    return dt.date(int(m[3]), int(m[1]), int(m[2])) if m else None


def part_contracts(raw, out):
    res = json.loads((raw / 'contracts.json').read_text())['results']
    a = [num(x.get('contractAmount')) for x in res]
    o = dict(periods=len(res), contracts=len({x['contractNumber'] for x in res}), near990=sum(990000 <= v < 1e6 for v in a), near900=sum(900000 <= v < 1e6 for v in a), exact=sum(v == 1e6 for v in a), above10=sum(1e6 < v <= 1010000 for v in a),
             base=statistics.mean(sum(800000 + i * 10000 <= v < 810000 + i * 10000 for v in a) for i in range(15)), amounts=top(C(v for v in a if 900000 <= v < 1e6), 6), near950_1m=sum(950000 <= v < 1e6 for v in a), around={f'{k}k': sum(k * 1000 <= v < (k + 50) * 1000 for v in a) for k in range(300, 2000, 50)})
    s = [x for x in res if 'SAMU' in (x.get('vendor') or '').upper()]
    o['samu'] = [[x['contractNumber'], x.get('currentOptionPeriod'), num(x.get('contractAmount')), str(usdate(x.get('startDate'))), str(usdate(x.get('endDate'))), x.get('title')] for x in s]
    for k in ('ANNIE', 'LASER ART', 'POINTE', 'MASTERS', 'ABC TECHNICAL', 'FORT MYER', 'CITYBRIDGE', 'CITYSCHOOLS', 'BAYNE'):
        o['list ' + k] = [[x['contractNumber'], x.get('currentOptionPeriod'), num(x.get('contractAmount')), str(usdate(x.get('startDate'))), str(usdate(x.get('endDate'))), (x.get('title') or '')[:90], x.get('agencyNames')] for x in res if k in (x.get('vendor') or '').upper()][:40]
    o['bpa_0029'] = [[x['contractNumber'], x.get('title')] for x in res if '26-0029' in x['contractNumber'] or 'C14711' in x['contractNumber']]
    out['contracts'] = o


def part_payments(raw, out):
    o = {}
    for p in sorted((raw / 'pay').glob('*.json')):
        d = json.loads(p.read_text())
        rows = d['results'] if isinstance(d, dict) else d
        v = {}
        for x in rows:
            v[(x.get('poNumber'), x.get('voucherNumber'))] = num(x.get('voucherAmount'))
        if p.stem.startswith('supplier'):
            g = C()
            for (po, _), amt in v.items():
                g[po] += amt
            o[p.stem] = dict(rows=len(rows), vouchers=len(v), total=round(sum(v.values()), 2), by_po={k: round(t, 2) for k, t in g.most_common(60)})
        else:
            o[p.stem] = dict(rows=len(rows), vouchers=len(v), total=round(sum(v.values()), 2), payments=sorted({(x.get('voucherNumber'), x.get('paymentDate'), x.get('voucherAmount')) for x in rows})[:25])
    out['payments'] = o


# ------------------------------------------------------------------ states
def part_md(raw, out):
    rows = list(csv.DictReader((raw / 'md.csv').open(encoding='utf-8-sig')))
    col = {re.sub(r'[\W_]', '', k).lower(): k for k in rows[0]}
    fyk, amk = next(v for k, v in col.items() if 'fiscalyear' in k), next(v for k, v in col.items() if 'amount' in k)
    ak, vk = next(v for k, v in col.items() if 'agency' in k), next(v for k, v in col.items() if 'vendor' in k or 'payee' in k)
    R = [(int(num(r[fyk])), num(r[amk]), r[ak], r[vk]) for r in rows if 2019 <= num(r[fyk]) <= 2026]
    cnt = lambda a, b, ys=range(2019, 2027): sum(a <= x[1] < b and x[0] in ys for x in R)
    rat = lambda L, w, ys: [cnt(L - w, L, ys), round(cnt(L - w, L, ys) / ((cnt(L - 2 * w, L - w, ys) + cnt(L, L + w, ys) - 0) / 2), 3)]
    o = dict(columns=list(rows[0]), all_rows=len(rows), n=len(R), under=cnt(190000, 200000), exact=sum(x[1] == 200000 for x in R), below=cnt(180000, 190000), above_excl_exact=sum(200000 < x[1] < 210000 for x in R), above_incl=cnt(200000, 210000),
             by_year={y: [sum(x[0] == y for x in R), cnt(190000, 200000, [y]), cnt(180000, 190000, [y]), sum(200000 < x[1] < 210000 and x[0] == y for x in R)] for y in range(2019, 2027)},
             smaller={L: {k: [cnt(L - L // 20, L, ys), cnt(L - L // 10, L - L // 20, ys), sum(L < x[1] < L + L // 20 and x[0] in ys for x in R)] for k, ys in (('19-23', range(2019, 2024)), ('24', [2024]), ('25-26', [2025, 2026]))} for L in (50000, 100000, 200000)},
             exact_agencies=top(C(x[2] for x in R if x[1] == 200000), 4), pairs2=sum(v >= 2 for v in C((a, b) for a, b in {((x[2], x[3]), x[0]) for x in R if 190000 <= x[1] < 200000} and [(k, 0) for k, y in {((x[2], x[3]), x[0]) for x in R if 190000 <= x[1] < 200000}]).values()))
    out['md'] = o


def part_wa(raw, out):
    fam, n = collections.defaultdict(list), {}
    for y in range(2022, 2026):
        for i, r in enumerate(csv.DictReader((raw / f'wa{y}.csv').open(encoding='utf-8-sig'))):
            n[y] = i + 1
            agency = re.match(r'\s*(\w+)', r['agency_number_agency_name'] or '')
            fam[(agency[1] if agency else '', (r['agency_contract_no'] or '').strip().upper())].append((y, (r.get('agency_contract_amendment') or '').strip().upper() not in ('', (r['agency_contract_no'] or '').strip().upper()), i, r))

    def day(s):
        for f in ('%m/%d/%Y', '%Y-%m-%d'):
            try:
                d = dt.datetime.strptime((s or '')[:10], f).date()
                return d if d.year >= 1990 else None  # 1899 and the like are placeholders
            except ValueError:
                pass
    P, big, exact_all = [], C(), C()
    for key, rs in fam.items():
        rs.sort(key=lambda x: (x[1], x[0], x[2]))  # original row before its amendments, then oldest report
        t = ' '.join((r['procurement_type'] or '').lower() for *_, r in rs)
        cl = 'emergency' if 'emergency' in t else 'exempt' if 'sole' in t and 'exempt' in t else 'sole' if 'sole' in t else 'other'
        mx = max(num(r['cost_of_contract']) for *_, r in rs)
        big[cl] += mx
        big['all'] += mx
        big['n_' + cl] += 1
        ds = [d for *_, r in rs for d in [day(r['contract_effective_start'])] if d]
        first = num(rs[0][3]['cost_of_contract'])
        if ds and dt.date(2021, 7, 1) <= min(ds) <= dt.date(2025, 6, 30) and 0 < first <= 150000:
            P.append((first, (rs[0][3]['procurement_type'] or '').lower(), key[0]))
    o = dict(rows=n, families=len(fam))
    direct = lambda t: 'direct buy' in t or 'non-competitive' in t or 'noncompetitive' in t
    o['hist'] = len(P)
    o['direct'] = sum(direct(t) for _, t, _ in P)
    o['round'] = {L: [sum(a == L for a, _, _ in P), sum(L - 1000 < a <= L for a, _, _ in P), sum(L < a <= L + 1000 for a, _, _ in P), sum(a == L and direct(t) for a, t, _ in P)] for L in range(20000, 80000, 5000)}
    o['direct_exact30_agency'] = top(C(k for a, t, k in P if a == 30000 and direct(t)), 3)
    o['dollars'] = {k: round(v) for k, v in big.items()}
    out['wa'] = o


def part_va(raw, out):
    import sqlite3
    db = sqlite3.connect(raw / 'va-check.db')
    # user_version is set only after every year is in, so an interrupted import is rebuilt, not reused
    if db.execute('pragma user_version').fetchone()[0] != 1:
        db.execute('drop table if exists r')
        db.execute('create table r(o,l,st,d,t real,e,en,v,tt,c)')
        for y in range(2022, 2026):
            with (raw / f'va{y}.csv').open(newline='', encoding='utf-8-sig') as f:
                rd = csv.reader(f)
                h = [x.replace('_', ' ').strip().lower() for x in next(rd)]
                ix = [h.index(k) for k in ('order #', 'order line number', 'order status', 'ordered date', 'line total', 'entity code', 'entity description', 'vendor name', 'procurement transaction type', 'contract number')]
                def rec():
                    for r in rd:
                        v = [r[i].strip() for i in ix]
                        m = re.match(r'(\d+)/(\d+)/(\d{4})', v[3])
                        v[3] = f'{m[3]}-{int(m[1]):02d}-{int(m[2]):02d}' if m else v[3][:10]
                        v[4] = num(v[4])
                        yield v
                db.executemany('insert into r values(?,?,?,?,?,?,?,?,?,?)', rec())
            print('va', y, flush=True)
        db.execute('pragma user_version = 1')
        db.commit()
    # one copy of each line (latest file wins), then lines summed to order versions
    lines = {}
    orders = collections.defaultdict(lambda: [0.0, '9999', '', '', '', '', ''])
    n = 0
    db.execute('create index if not exists i on r(o,l,d)')
    prev = None
    for o_, l, st, d, t, e, en, v, tt, c in db.execute('select * from r order by o,l,d,rowid'):
        n += 1
        if prev and (prev[0], prev[1]) != (o_, l):
            _va(orders, prev)
        prev = (o_, l, st, d, t, e, en, v, tt, c)
    _va(orders, prev)
    base = collections.defaultdict(dict)
    for k, v in orders.items():
        m = re.fullmatch(r'(.+)-V(\d+)', k)
        base[m[1] if m else k][int(m[2]) if m else 1] = v
    F = []
    for b, vs in base.items():
        hi, lo = vs[max(vs)], vs[min(vs)]
        if min(vs) != 1 or hi[0] <= 0 or not hi[2].startswith('A') or not '2021-07-01' <= lo[1] < '2025-07-01':
            continue
        F.append((round(hi[0], 2), hi[3], hi[4], hi[5], hi[6], lo[1], len(vs), b, round(lo[0], 2)))
    kind = lambda x: 'import' if x[3] == '99' else 'contract' if x[4] else 'fresh'
    fr = [x for x in F if kind(x) == 'fresh']
    def pile(rs, L):
        nb = [sum(L * (90 + i) / 100 <= x[0] < L * (91 + i) / 100 for x in rs) for i in range(9)]
        near = sum(L * .99 <= x[0] < L for x in rs)
        return [near, round(statistics.mean(nb[:8]) if L else 0, 1), round(statistics.mean(nb), 1), sum(L < x[0] <= L * 1.01 for x in rs), sum(x[0] == L for x in rs)]
    o = dict(rows=n, orders=len(base), state=len(F), kinds=dict(C(map(kind, F))), limits={L: pile(fr, L) for L in (5000, 8000, 10000, 12000, 25000, 50000, 80000, 100000, 200000, 250000)},
             contract=pile([x for x in F if kind(x) == 'contract'], 10000), imported=pile([x for x in F if kind(x) == 'import'], 10000))
    mm = [x for x in F if 'NORFOLK STATE' in x[1].upper() and 'MONARCH' in x[2].upper()]
    o['monarch'] = dict(n=len(mm), total=round(sum(x[0] for x in mm), 2), near=sum(9900 <= x[0] < 10000 for x in mm), first=min([x[5] for x in mm] or ['']), last=max([x[5] for x in mm] or ['']), above=sum(x[0] > 10000 for x in mm))
    dv = [x for x in fr if 'VETERANS SERVICES' in x[1].upper() and 9900 <= x[0] < 10000]
    o['dvs'] = dict(n=len(dv), amounts=top(C(x[0] for x in dv), 4), vendors=len({x[2] for x in dv}), years=dict(C(int(x[5][:4]) + (x[5][5:7] >= '07') for x in dv)))
    g = collections.defaultdict(list)
    for x in fr:
        if x[8] > 0:
            g[(x[1], x[2], x[5])].append(x[8])
    multi = [v for v in g.values() if len(v) > 1]
    o['same_day'] = {L: [sum(max(v) <= L for v in multi), sum(max(v) <= L < sum(v) for v in multi)] for L in (5000, 8000, 10000, 12000, 15000, 20000)}
    o['agencies'] = top(C(x[1] for x in fr if 9900 <= x[0] < 10000), 6)
    out['va'] = o


def _va(orders, r):
    k, _, st, d, t, e, en, v, tt, c = r
    x = orders[k]
    if st not in ('Canceled', 'Denied'):
        x[0] += t
    x[1] = min(x[1], d or '9999')
    x[2], x[3], x[4], x[5], x[6] = max(x[2], e), max(x[3], en), max(x[4], v), max(x[5], tt), max(x[6], c)


# ------------------------------------------------------------------ federal
def part_ppp(raw, out):
    norm = lambda s: re.sub(r'[^A-Z0-9]', '', (s or '').upper())
    g, n, care, cbl = collections.defaultdict(list), 0, [], []
    for r in csv.DictReader((raw / 'ppp.csv').open(encoding='latin-1')):
        n += 1
        if r['LoanNumber'] == '8883208709':
            cbl = [r['CurrentApprovalAmount'], r['JobsReported'], r['LoanStatus'], r['ProcessingMethod'], r['DateApproved']]
        if 'CARECAR' in norm(r['BorrowerName']):
            care.append([r[k] for k in ('LoanNumber', 'DateApproved', 'ProcessingMethod', 'CurrentApprovalAmount', 'ForgivenessAmount', 'JobsReported', 'BusinessType', 'NAICSCode', 'ServicingLenderName', 'OriginatingLender', 'BorrowerState', 'LoanStatus', 'UndisbursedAmount')])
        if r['ProcessingMethod'] != 'PPP' or not r['DateApproved'].endswith('2020') or num(r['ForgivenessAmount']) < num(r['CurrentApprovalAmount']):
            continue
        g[(norm(r['BorrowerName']), norm(r['BorrowerAddress']), r['BorrowerZip'][:5])].append(r)
    G = [v for v in g.values() if len({r['LoanNumber'] for r in v}) > 1 and not any(r['FranchiseName'].strip() or r['NAICSCode'].startswith('72') for r in v)]
    M = [v for v in G if len({r['OriginatingLender'] for r in v}) > 1]
    M2 = [v for v in G if len({r['ServicingLenderName'] for r in v}) > 1]
    f = lambda M: [len(M), sum(map(len, M)), round(sum(num(r['CurrentApprovalAmount']) for v in M for r in v), 2)]
    out['ppp'] = dict(rows=n, matched=f(G), diff_originating=f(M), diff_servicing=f(M2), carecar=care, cbl=cbl)


def usa(p):
    z = zipfile.ZipFile(p)
    for name in z.namelist():
        if 'Contracts_PrimeTransactions' in name and name.endswith('.csv'):
            yield from csv.DictReader(io.TextIOWrapper(z.open(name), encoding='utf-8-sig'))


def part_epa(raw, out):
    n, base = 0, []
    for y in range(2022, 2026):
        for r in usa(raw / f'epa{y}.zip'):
            n += 1
            if r['modification_number'] == '0':
                base.append(r)
    nc = lambda r: r['extent_competed'].upper() in ('NOT COMPETED', 'NOT COMPETED UNDER SAP')
    g = _by(base, lambda r: (r['awarding_office_code'], r['product_or_service_code'], r['award_type']))
    T = [(k, v) for k, v in g.items() if any('THERMO ELECTRON' in r['recipient_name'].upper() for r in v)]
    o = dict(transactions=n, base=len(base), cohorts=[])
    for k, v in sorted(T, key=lambda z: -len(z[1]))[:5]:
        t = [r for r in v if 'THERMO ELECTRON' in r['recipient_name'].upper()]
        o['cohorts'].append([k, v[0]['awarding_office_name'], len(v), len(t), sum(map(nc, t)), len(v) - len(t), sum(nc(r) for r in v if r not in t), round(sum(num(r['federal_action_obligation']) for r in t), 2)])
    out['epa'] = o


def part_federal(raw, out):
    o = {}
    for p in sorted(raw.glob('fed*.zip')):
        c = C()
        for r in usa(p):
            c['rows'] += 1
            if r['modification_number'] != '0':
                continue
            a = num(r['federal_action_obligation'])
            c['base'] += 1
            for L in (200000, 250000, 300000, 350000, 400000):
                c[f'near{L}'] += L - 2500 < a <= L
                c[f'base{L}'] += L - 25000 < a <= L - 5000
        o[p.stem] = dict(c)
    out['federal'] = o


if __name__ == '__main__':
    raw, dest = Path(sys.argv[1]), Path(sys.argv[2])
    out = json.loads(dest.read_text()) if dest.exists() else {}
    for part in sys.argv[3:] or 'contracts payments pass cards md wa ppp epa federal va'.split():
        try:
            globals()['part_' + part](raw, out)
            print(part, 'ok', flush=True)
        except Exception as e:
            import traceback
            out[part + '_error'] = traceback.format_exc()[-1500:]
            print(part, 'FAILED', repr(e)[:200], flush=True)
        dest.write_text(json.dumps(out, indent=1, default=str))
