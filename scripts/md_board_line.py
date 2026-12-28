"""Maryland state payments just under the $200,000 Board of Public Works approval line, fiscal years 2019-2026.

Builds docs/data/md-board-line.json, two chart SVGs and docs/md-board-line.html
from compact inputs kept in data/evidence/md-board-line/.

    python3 scripts/md_board_line.py            # rebuild outputs from the frozen inputs
    python3 scripts/md_board_line.py --freeze   # rebuild the frozen inputs from local raw downloads first

--freeze needs the responses saved by scripts/md_board_line_fetch.py under
data/raw/new/maryland/ (set SLEUTH_RAW to read raw downloads from another checkout).

The state publishes annual totals paid to each vendor by each agency, not contract awards.
A total just under $200,000 is not evidence that Board review was avoided. Vendor names
that do not look like organizations are withheld; no person is named. Python standard library only.
"""
import html
import json
import os
import re
import sys
from collections import Counter, defaultdict
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW = Path(os.environ.get('SLEUTH_RAW', ROOT / 'data/raw/new')) / 'maryland'
EVID = ROOT / 'data/evidence/md-board-line'
DOCS = ROOT / 'docs'
DATASET = 'https://opendata.maryland.gov/d/7syw-q4cy'
BPW_CHART = 'https://procurement.maryland.gov/wp-content/uploads/sites/12/2024/04/DGS-OSP-BPW-Approval-Authority-Chart-Revised-10-17-2024.pdf'
COMAR_DELEG = 'https://regs.maryland.gov/us/md/exec/comar/21.02.01.04'
MDR_5317 = 'https://dsd.maryland.gov/MDRIssues/5317/Assembled.aspx'   # Maryland Register 53:17, notice 26-029-F
COMAR_DEF = 'https://regs.maryland.gov/us/md/exec/comar/21.05.07.01'
COMAR_SPLIT = 'https://regs.maryland.gov/us/md/exec/comar/21.05.07.05'
STATUTE = 'https://mgaleg.maryland.gov/2026RS/Statute_Web/gsf/13-109.pdf'
FNOTE_2023 = 'https://mgaleg.maryland.gov/2023RS/fnotes/bil_0003/hb0543.pdf'
CH161 = 'https://mgaleg.maryland.gov/2023RS/chapters_noln/Ch_161_hb0543T.pdf'
CH601 = 'https://mgaleg.maryland.gov/2025RS/chapters_noln/Ch_601_hb0500E.pdf'
BPW_SITE = 'https://bpw.maryland.gov/Pages/default.aspx'
EMMA_HELP = 'https://mdprocurement.freshdesk.com/support/solutions/articles/70000589263-viewing-awarded-contracts-vendor-'
DLS = 'https://dlslibrary.state.md.us/publications/Exec/MDGS/SF15-111_2025.pdf'
YEARS = list(range(2019, 2027))
LINE = 200_000
W = 10_000
ORG = re.compile(r'\b(LLC|INC|INCORPORATED|CORP|CORPORATION|CO|COMPANY|LTD|LP|COUNTY|CITY|TOWN|UNIVERSITY|COLLEGE|SCHOOL|SCHOOLS|ASSOCIATION|COUNCIL|COMMISSIONERS|COMMISSION|AUTHORITY|FOUNDATION|HOSPITAL|CENTER|SERVICES|SYSTEMS|PARTNERS|GROUP|BANK|COOPERATIVE|ELECTRIC|TRUST|TRUSTEES|AGENCY|INSTITUTE|SOCIETY|FUND|LIBRARY|APARTMENTS|MGT|ENTERPRISES|INDUSTRIES|SOLUTIONS|TECHNOLOGIES|ASSOCIATES|PROPERTIES)\b')
AGENCY_ALIAS = {
    'MARYLAND DEPARTMENT OF HEALTH, MDH': 'MARYLAND DEPARTMENT OF HEALTH',
    'STATE DEPARTMENT OF EDUCATION': 'MARYLAND STATE DEPARTMENT OF EDUCATION',
    'DEPARTMENT OF JUVENILE SERVICES-HQ': 'DEPARTMENT OF JUVENILE SERVICES',
}


def e(s):
    return html.escape(str(s))


def agency_name(a):
    return AGENCY_ALIAS.get(a, a)


def title_case(s):
    small = {'OF', 'AND', 'THE', 'FOR', 'IN'}
    keep = {'MD', 'MDH', 'MDOT', 'DNR', 'LLC', 'II', 'CMS', 'DHCD', 'ADM'}
    fix = lambda w: w if w in keep else (w.lower() if w in small else w.capitalize())
    return ' '.join('-'.join(fix(p) for p in w.split('-')) for w in s.replace('&', 'and').replace('- ', ' - ').split())


# ---------------------------------------------------------------- freeze

def freeze():
    totals = json.loads((RAW / 'totals.json').read_text())
    view = json.loads((RAW / 'view.json').read_text())
    manifest = json.loads((RAW / 'manifest.json').read_text())
    bins = {}
    for y in YEARS:
        bins[str(y)] = {r['b']: int(r['n']) for r in json.loads((RAW / f'bins-{y}.json').read_text())}
    agencies, vendors, rows = [], [], []
    aidx, vidx = {}, {}
    for y in YEARS:
        for r in json.loads((RAW / f'band-{y}.json').read_text()):
            a, v = r['agency_name'].strip(), r['vendor_name'].strip()
            if a not in aidx:
                aidx[a] = len(agencies)
                agencies.append(a)
            if v not in vidx:
                vidx[v] = len(vendors)
                vendors.append(v if ORG.search(v.upper()) else None)
            rows.append([y, aidx[a], vidx[v], str(Decimal(r['amount']).quantize(Decimal('.01')))])
    EVID.mkdir(parents=True, exist_ok=True)
    (EVID / 'bins.json').write_text(json.dumps(dict(
        source=DATASET, rule='Count of records per $1,000 range (key = lower bound, dollars), for amounts above $0 and below $400,000, by fiscal year.', fiscal_years=bins)) + '\n')
    (EVID / 'band.json').write_text(json.dumps(dict(
        source=DATASET,
        rule='Every record from $150,000 to $250,000 for fiscal years 2019-2026. Row = [fiscal year, agency index, vendor index, amount]. Vendor names that do not look like organizations are null (withheld).',
        agencies=agencies, vendors=vendors, rows=rows), separators=(',', ':')) + '\n')
    scan = json.loads((RAW / 'agenda-scan.json').read_text())
    (EVID / 'agenda-scan.json').write_text(json.dumps(scan, indent=1) + '\n')
    (EVID / 'population.json').write_text(json.dumps(dict(
        source=DATASET, dataset_name=view['name'], rows_updated_epoch=view['rowsUpdatedAt'], retrieved=manifest['retrieved_utc'][:10],
        by_fiscal_year=[dict(fiscal_year=int(t['fiscal_year']), records=int(t['n']), total=t['total']) for t in totals if int(t['fiscal_year']) in YEARS],
        partial_fiscal_year_2027=next(dict(records=int(t['n']), total=t['total']) for t in totals if t['fiscal_year'] == '2027')), indent=1) + '\n')
    pairs = {y: json.loads((RAW / f'repeated-pairs-{y}.json').read_text()) for y in ('2019', '2025')}
    dates = {y: json.loads((RAW / f'placeholders-{y}.json').read_text()) for y in ('2025', '2026')}
    count = {t['fiscal_year']: int(t['n']) for t in totals}
    old = json.loads((EVID / 'row-structure.json').read_text())
    old.update(retrieved=manifest['retrieved_utc'][:10],
               repeated_pairs={y: dict(pairs=len(g), rows=sum(int(x['n']) for x in g), all_rows=count[y]) for y, g in pairs.items()},
               placeholders={y: [dict(fiscal_period=x['fiscal_period'], date=x['date'][:10], rows=int(x['n'])) for x in g] for y, g in dates.items()})
    (EVID / 'row-structure.json').write_text(json.dumps(old, indent=1) + '\n')
    print('froze', len(rows), 'rows,', sum(v is None for v in vendors), 'of', len(vendors), 'vendor names withheld')


# ---------------------------------------------------------------- analysis

def load():
    bins = json.loads((EVID / 'bins.json').read_text())['fiscal_years']
    band = json.loads((EVID / 'band.json').read_text())
    pop = json.loads((EVID / 'population.json').read_text())
    scan = json.loads((EVID / 'agenda-scan.json').read_text())
    rows = [dict(fy=r[0], agency=agency_name(band['agencies'][r[1]]), vendor_id=r[2], vendor=band['vendors'][r[2]], amount=Decimal(r[3])) for r in band['rows']]
    return bins, rows, pop, scan


def analyze():
    bins, rows, pop, scan = load()
    tot1k = Counter()
    by_fy_1k = {int(y): Counter({int(k): n for k, n in b.items()}) for y, b in bins.items()}
    for c in by_fy_1k.values():
        tot1k.update(c)

    def range_count(lo, hi, years=None):
        """Records with amount in [lo, hi), from the $1,000 counts."""
        src = [by_fy_1k[y] for y in (years or YEARS)]
        return sum(c[k] for c in src for k in range(lo, hi, 1000))

    def ratio_at(x, years=None):
        below, a1, a2 = range_count(x - W, x, years), range_count(x - 2 * W, x - W, years), range_count(x + W, x + 2 * W, years)
        adj = (a1 + a2) / 2
        return dict(line=x, below=below, adjacent_below=a1, adjacent_above=a2, adjacent_mean=round(adj, 1), ratio=round(below / adj, 2) if adj else None)

    # headline $200,000 window, from the records themselves
    cnt = lambda lo, hi, rs=rows: sum(lo <= r['amount'] < hi for r in rs)
    near = [r for r in rows if 190_000 <= r['amount'] < LINE]
    exact = [r for r in rows if r['amount'] == LINE]
    above = [r for r in rows if LINE < r['amount'] < 210_000]
    hist = [dict(floor=lo, count=cnt(lo, lo + W) - (len(exact) if lo == LINE else 0), exact=len(exact) if lo == LINE else 0) for lo in range(100_000, 300_000, W)]
    # the 100k-150k and 250k-300k ranges come from the $1,000 counts (records file covers $150k-$250k only)
    for h in hist:
        if h['floor'] < 150_000 or h['floor'] >= 250_000:
            h['count'] = range_count(h['floor'], h['floor'] + W)
    band_bins = {lo: cnt(lo, lo + W) for lo in range(150_000, 250_000, W)}
    base_bins = [lo for lo in band_bins if lo not in (190_000, 200_000)]
    base_mean = sum(band_bins[lo] for lo in base_bins) / len(base_bins)
    adj_mean = (band_bins[180_000] + band_bins[210_000]) / 2
    round_counts = {f'{x:,}': sum(r['amount'] == x for r in rows) for x in (160_000, 170_000, 180_000, 190_000, 200_000, 210_000, 220_000, 230_000, 240_000)}

    by_year = []
    for y in YEARS:
        ry = [r for r in rows if r['fy'] == y]
        n = cnt(190_000, LINE, ry)
        adj = (cnt(180_000, 190_000, ry) + cnt(210_000, 220_000, ry)) / 2
        by_year.append(dict(fiscal_year=y, near=n, adjacent_mean=round(adj, 1), ratio=round(n / adj, 2), exactly_200k=sum(r['amount'] == LINE for r in ry), records=pop['by_fiscal_year'][y - 2019]['records']))

    # placebo: the same under-the-line ratio at every other $10,000 boundary
    placebo = [ratio_at(x) for x in range(60_000, 390_000, W)]
    r200 = next(p for p in placebo if p['line'] == LINE)
    higher = sum(1 for p in placebo if p['line'] != LINE and p['ratio'] > r200['ratio'])

    # small procurement lines: $50,000 until 1 October 2023, $100,000 after
    periods = [('Fiscal years 2019–2023', [2019, 2020, 2021, 2022, 2023]), ('Fiscal year 2024', [2024]), ('Fiscal years 2025–2026', [2025, 2026])]
    small = []
    for label, ys in periods:
        small.append(dict(period=label, fiscal_years=ys, at_50k=ratio_at(50_000, ys), at_100k=ratio_at(100_000, ys), at_200k=ratio_at(LINE, ys)))

    small_dev = round(max(abs(r[k]['ratio'] - 1) for r in small for k in ('at_50k', 'at_100k')), 2)

    # agencies and vendors
    band_by_agency = Counter(r['agency'] for r in rows)
    near_by_agency = Counter(r['agency'] for r in near)
    overall_share = len(near) / len(rows)
    agencies = [dict(agency=a, near=n, band=band_by_agency[a], share=round(n / band_by_agency[a], 3)) for a, n in near_by_agency.most_common(8)]
    near_vendor = Counter((r['vendor_id'], r['vendor']) for r in near)
    vendors_org = [dict(vendor=v, near=n) for (i, v), n in near_vendor.most_common() if v][:6]
    withheld_near = sum(1 for r in near if not r['vendor'])
    pairs = defaultdict(list)
    for r in rows:
        pairs[(r['agency'], r['vendor_id'], r['vendor'])].append(r)
    repeat = []
    for (a, i, v), rs in pairs.items():
        ny = sorted({r['fy'] for r in rs if 190_000 <= r['amount'] < LINE})
        if len(ny) >= 2:
            repeat.append((a, v, ny, sorted(rs, key=lambda r: r['fy'])))
    repeat3 = [x for x in repeat if len(x[2]) >= 3]
    repeat_out = sorted(((a, v, ny, rs) for a, v, ny, rs in repeat3 if v), key=lambda x: (-len(x[2]), x[0], x[1]))
    examples = []
    for a, v, ny, rs in repeat_out[:2]:
        series = [dict(fiscal_year=r['fy'], amount=str(r['amount'])) for r in rs]
        hits = {}
        for t in scan['terms']:
            if t.split()[0] in v.upper():
                hits = dict(term=t, matches=sum(m['matches'][t] for m in scan['meetings']))
        examples.append(dict(agency=a, vendor=v, years_just_under=ny, series=series, agenda_search=hits))
    agenda = dict(meetings=sum(m['characters'] > 0 for m in scan['meetings']), without_text=sum(m['characters'] == 0 for m in scan['meetings']), characters=sum(m['characters'] for m in scan['meetings']))

    return dict(
        retrieved=pop['retrieved'],
        title="Can Maryland payment records reveal purchases split to avoid review?",
        status='New check of public records. No finding that Board review was avoided.',
        sources=dict(dataset=DATASET, bpw_chart=BPW_CHART, comar_delegation=COMAR_DELEG, comar_delegation_notice=MDR_5317, comar_small_procurement=COMAR_DEF, statute=STATUTE, emma_help=EMMA_HELP, section_15_111_reports=DLS),
        population=dict(records_fy2019_2026=sum(p['records'] for p in pop['by_fiscal_year']), by_fiscal_year=pop['by_fiscal_year'], partial_fy2027=pop['partial_fiscal_year_2027'],
                        records_150k_to_250k=len(rows), records_under_400k=sum(tot1k.values())),
        thresholds=[
            dict(rule='Board of Public Works approval', amount=200_000, applies='Contracts above $200,000 by any method, counting the base amount plus all renewal options; construction and similar items may be delegated to the Department of General Services up to $200,000 under the Department’s own delegation.', in_force='2019–2025 (the Department of General Services chart updated 1 October 2025 still shows it)', source=BPW_CHART),
            dict(rule='Board delegation to agencies, current COMAR text', amount=500_000, applies='Several contract types for the Departments of General Services and Transportation, reverting to $200,000 as of 31 December 2030. Effective 31 August 2026 (Maryland Register 53:17, notice 26-029-F), after fiscal year 2026 ended, so it does not touch the payment years tested.', in_force='2026-08-31', source=COMAR_DELEG, notice=MDR_5317),
            dict(rule='Small procurement, general', amount_before=50_000, amount_after=100_000, changed='2023-10-01', source=STATUTE, note='Raised from $25,000 to $50,000 by Chapters 588 and 589 of 2017 and to $100,000 by Chapter 161 of 2023, effective 1 October 2023.'),
            dict(rule='Small procurement, construction by General Services or Transportation; Natural Resources capital and maintenance', amount_before=100_000, amount_after=200_000, changed='2023-10-01', source=FNOTE_2023),
        ],
        headline=dict(line=LINE, near_count=len(near), exactly_200k=len(exact), just_above_count=len(above),
                      adjacent_mean=round(adj_mean, 1), ratio_to_adjacent=round(len(near) / adj_mean, 2),
                      baseline_rule='Average of the eight $10,000 ranges from $150,000 to $189,999.99 and from $210,000 to $249,999.99', baseline_mean=round(base_mean, 1), ratio_to_baseline=round(len(near) / base_mean, 2),
                      share_exactly_200k_of_band=round(len(exact) / len(rows), 4), bins=hist, round_amount_counts=round_counts, by_year=by_year, placebo=placebo,
                      placebo_rank=dict(ratio_at_200k=r200['ratio'], boundaries_tested=len(placebo), boundaries_with_higher_ratio=higher),
                      exact_agencies=[dict(agency=a, count=n) for a, n in Counter(r['agency'] for r in exact).most_common(4)],
                      exact_vendors=[dict(vendor=v, count=n) for v, n in Counter(r['vendor'] for r in exact if r['vendor']).most_common(4)]),
        small_procurement=small, small_procurement_max_deviation=small_dev,
        agencies=dict(overall_share=round(overall_share, 3), top=agencies),
        vendors=dict(organizations=vendors_org, near_records_with_withheld_name=withheld_near),
        row_structure=json.loads((EVID / 'row-structure.json').read_text()),
        repeat_pairs=dict(pairs_two_or_more_years=len(repeat), pairs_three_or_more_years=len(repeat3),
                          top=[dict(agency=a, vendor=v, years_just_under=ny, amounts=[dict(fiscal_year=r['fy'], amount=str(r['amount'])) for r in rs]) for a, v, ny, rs in repeat_out[:6]]),
        examples=examples, agenda_scan=agenda,
        limitations=[
            'The file holds one record for each agency, vendor and fiscal year. It is a total of what the agency paid, not a contract award, so it has no award date, procurement method or contract number.',
            'The $200,000 line applies to a contract’s value over its whole term, base plus renewal options. A payment total can sit well below or above the contract’s value.',
            'Some purchases need no Board approval at any amount (General Services supplies, for example), and others need it at any amount (contracts funded by general obligation bonds).',
            'Payments to grant recipients, counties and housing owners are in the same file. Round grant amounts such as exactly $200,000 are common there.',
            'Fiscal year 2026 ran from July 2025 to June 2026. Fiscal year 2027 is incomplete and not used. The file’s title still says it ends in 2024.',
            'Vendor names that do not look like organizations are withheld from the frozen inputs and this page. Agency names are as typed in the file, with three renamed offices merged.',
            'The Board agenda search covers only the agendas posted on the Board’s home page, reads the text layer of each PDF, and looks for two vendor names. A missing name is not proof that no approval exists.',
        ],
        next_records=[
            'eMMA public contract records for the agency and vendor named in each example, which show the award amount, dates and options (the public list asks for a captcha, so it cannot be read by script)',
            'Board of Public Works agendas for 2019–2025, searched by vendor name',
            'The reports the Department of Legislative Services publishes on sole-source, emergency and expedited awards',
            'A public-records request to the Department of General Services or the Department of Budget and Management for the purchase-order register with order date, amount and procurement method',
        ],
        reproduce='python3 scripts/md_board_line.py',
    )


# ---------------------------------------------------------------- outputs

def nice_step(mx):
    for s in (100, 200, 250, 500, 1000):
        if mx / s <= 6:
            return s
    return 1000


def chart(d, wide):
    h_ = d['headline']
    rows = h_['bins']
    w, h = (720, 420) if wide else (420, 470)
    left, right, top, bottom = (58, 20, 88, 62) if wide else (46, 14, 100, 70)
    mx = max(r['count'] + r['exact'] for r in rows)
    step = nice_step(mx)
    top_tick = (mx // step + 1) * step
    bw = (w - left - right) / len(rows)
    y = lambda v: top + (h - top - bottom) * (1 - v / top_tick)
    lo0 = rows[0]['floor']
    bars = []
    for i, r in enumerate(rows):
        hot = r['floor'] == 190_000
        x = left + i * bw + 1
        bars.append(f'<rect x="{x:.1f}" y="{y(r["count"]):.1f}" width="{bw - 2:.1f}" height="{h - bottom - y(r["count"]):.1f}" fill="{"#275441" if hot else "#a9bcb0"}"><title>${r["floor"]:,}–${r["floor"] + W - 1:,}.99: {r["count"] + r["exact"]:,} records</title></rect>')
        if r['exact']:
            bars.append(f'<rect x="{x:.1f}" y="{y(r["count"] + r["exact"]):.1f}" width="{bw - 2:.1f}" height="{y(r["count"]) - y(r["count"] + r["exact"]):.1f}" fill="#a3472a"><title>Exactly $200,000: {r["exact"]:,} records</title></rect>')
    peak = next(r for r in rows if r['floor'] == 190_000)
    ex = next(r for r in rows if r['exact'])
    px = left + (190_000 - lo0) / W * bw + bw / 2
    ticks = ''.join(f'<path d="M{left} {y(v):.1f}H{w - right}" stroke="#d4d7d2"/><text x="{left - 6}" y="{y(v) + 4:.1f}" text-anchor="end" font-size="12">{v:,}</text>' for v in range(0, top_tick + 1, step))
    marks = (100_000, 150_000, 200_000, 250_000, 300_000) if wide else (100_000, 200_000, 300_000)
    xt = ''.join(f'<text x="{left + (m - lo0) / W * bw:.1f}" y="{h - bottom + 18}" font-size="12" text-anchor="{"start" if m == lo0 else "end" if m == 300_000 else "middle"}">${m // 1000},000</text>' for m in marks)
    lx = left + (LINE - lo0) / W * bw
    line = f'<path d="M{lx:.1f} {top}V{h - bottom}" stroke="#a3472a" stroke-dasharray="4 3"/>'
    label_y = top - 14
    note = (f'<path d="M{px:.1f} {label_y + 4:.1f}V{y(peak["count"]) - 3:.1f}" stroke="#275441"/>'
            f'<text x="{px + 6:.1f}" y="{label_y:.1f}" text-anchor="end" font-size="14" font-weight="bold">$190,000–$199,999.99: {peak["count"]:,}</text>')
    ex_note = (f'<text x="{lx + bw + 4:.1f}" y="{y(ex["count"] + ex["exact"]) - 6:.1f}" font-size="12" fill="#a3472a">{ex["exact"]:,} exactly $200,000</text>' if wide else
               f'<text x="{lx + bw + 4:.1f}" y="{y(ex["count"] + ex["exact"]) - 6:.1f}" font-size="11" fill="#a3472a">{ex["exact"]:,} exactly</text>')
    t1, t2 = 'State payments by amount, fiscal years 2019–2026', '$10,000 ranges from $100,000 to $299,999.99; one record = one agency, vendor and year'
    if not wide:
        t1, t2 = 'State payments, fiscal years 2019–2026', '$10,000 ranges, $100,000 to $299,999.99'
    lt = ['Dashed line: contracts above $200,000 need Board of', 'Public Works approval. Red: exactly $200,000.']
    legend = (f'<text x="{left}" y="{h - 12}" font-size="12" fill="#5b625d">{lt[0]} {lt[1]}</text>' if wide else
              f'<text x="{left}" y="{h - 28}" font-size="12" fill="#5b625d">{lt[0]}</text><text x="{left}" y="{h - 12}" font-size="12" fill="#5b625d">{lt[1]}</text>')
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-labelledby="t d">
<title id="t">{t1}</title>
<desc id="d">Counts of Maryland state payment records in $10,000 ranges. The range from $190,000 to $199,999.99 has {peak["count"]} records, in line with its neighbors. The range from $200,000 has {ex["count"] + ex["exact"]}, of which {ex["exact"]} are exactly $200,000.</desc>
<rect width="{w}" height="{h}" fill="#fafbf9"/>
<g font-family="Arial, sans-serif" fill="#202822">
<text x="{left}" y="28" font-size="{19 if wide else 17}">{t1}</text>
<text x="{left}" y="48" font-size="13" fill="#5b625d">{t2}</text>
{ticks}
{''.join(bars)}
{line}
{note}
{ex_note}
{xt}
{legend}
</g></svg>
'''


def table(head, body):
    return '<div class="connection"><table><thead><tr>' + ''.join(f'<th>{e(c)}</th>' for c in head) + '</tr></thead><tbody>' + ''.join('<tr>' + ''.join(f'<td>{c}</td>' for c in row) + '</tr>' for row in body) + '</tbody></table></div>'


def long_date(s):
    from datetime import datetime
    t = datetime.strptime(s, '%Y-%m-%d')
    return f'{t.day} {t.strftime("%B %Y")}'


def money(x, places=0):
    return f'${Decimal(str(x)):,.{places}f}'


def page(d):
    hd, sp = d['headline'], d['small_procurement']
    ag, rp, rs = d['agencies'], d['repeat_pairs'], d['row_structure']['repeated_pairs']
    n = lambda x: f'{x:,}'
    pl = hd['placebo_rank']
    link = lambda u, t: f'<a href="{u}">{t}</a>'
    by_year = table(['Fiscal year', 'Just under $200,000', 'Neighbors’ average', 'Ratio', 'Exactly $200,000'],
                    [[r['fiscal_year'], r['near'], f'{r["adjacent_mean"]:.1f}', f'{r["ratio"]:.2f}', r['exactly_200k']] for r in hd['by_year']])
    small = table(['Period', 'Under $50,000 (ratio)', 'Under $100,000 (ratio)', 'Under $200,000 (ratio)'],
                  [[e(r['period']), f'{r["at_50k"]["below"]:,} ({r["at_50k"]["ratio"]:.2f})', f'{r["at_100k"]["below"]:,} ({r["at_100k"]["ratio"]:.2f})', f'{r["at_200k"]["below"]:,} ({r["at_200k"]["ratio"]:.2f})'] for r in sp])
    thr = table(['Rule', 'Amount', 'Source'],
                [['Board of Public Works approval of a contract', 'Above $200,000, 2019–2025', link(BPW_CHART, 'Department of General Services chart') + ' · ' + link(COMAR_DELEG, 'COMAR 21.02.01.04')],
                 ['Board delegation in current regulation text', '$500,000 for several General Services and Transportation contract types from 31 August 2026, reverting to $200,000 on 31 December 2030', link(COMAR_DELEG, 'COMAR 21.02.01.04') + ' · ' + link(MDR_5317, 'Maryland Register 53:17')],
                 ['Small procurement, general', '$50,000 until 30 September 2023; $100,000 from 1 October 2023', link(STATUTE, '§ 13-109') + ' · ' + link(FNOTE_2023, 'fiscal note') + ' · ' + link(COMAR_DEF, 'COMAR 21.05.07.01')],
                 ['Small procurement, construction by General Services or Transportation; Natural Resources capital and maintenance', '$100,000 until 30 September 2023; $200,000 from 1 October 2023', link(FNOTE_2023, 'fiscal note') + ' · ' + link(CH161, 'Chapter 161 of 2023')],
                 ['Splitting a purchase to stay in small procurement', 'Prohibited', link(COMAR_SPLIT, 'COMAR 21.05.07.05') + ' · ' + link(STATUTE, '§ 13-109(c)')]])
    agencies_t = table(['Agency', 'Just under', 'Share of its records'],
                       [[e(title_case(a['agency'])), a['near'], f'{a["share"] * 100:.1f}%'] for a in ag['top']])
    rep = table(['Agency and vendor', 'Years just under', 'Amounts by year'],
                [[e(title_case(r['agency'])) + '<br>' + e(title_case(r['vendor'])), len(r['years_just_under']), ', '.join(f'{a["fiscal_year"]}: {money(a["amount"])}' for a in r['amounts'])] for r in rp['top']])
    ex_html = ''
    for x in d['examples']:
        s = ', '.join(f'{a["fiscal_year"]}: {money(a["amount"], 2)}' for a in x['series'])
        ah = x['agenda_search']
        ex_html += (f'<p><strong>{e(title_case(x["agency"]))}, {e(title_case(x["vendor"]))}.</strong> Totals in range, by fiscal year: {s}. '
                    f'The total is just under $200,000 in {len(x["years_just_under"])} of the {len(x["series"])} years. ')
        ex_html += (f'No Board agenda in our search names “{e(ah["term"].title())}”.' if ah and ah['matches'] == 0 else
                    f'The search found “{e(ah["term"].title())}” {ah["matches"]} times in the Board agendas.' if ah else '')
        ex_html += '</p>'
    ag_scan = d['agenda_scan']
    exact_ag = ', '.join(f'{e(title_case(a["agency"]))} ({a["count"]})' for a in hd['exact_agencies'][:3])
    exact_vn = ', '.join(f'{e(title_case(a["vendor"]))} ({a["count"]})' for a in hd['exact_vendors'][:3])
    rc = hd['round_amount_counts']
    checked = long_date(d['retrieved'])
    head = '''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{title} — Science Sleuth</title><meta name="description" content="These records cannot answer the question: they combine an agency’s payments to a vendor across a whole year and contain no award dates or project identifiers. The absence of a pile-up below $200,000 does not clear individual purchases. The distribution check below is background, not a finding about compliance."><link rel="stylesheet" href="style.css?v=7"><link rel="stylesheet" href="case.css"><link rel="stylesheet" href="dc-review.css?v=4"><link rel="stylesheet" href="navigation.css?v=1"></head><body>
<header class="site-header"><h1><a href="./">Science Sleuth</a></h1><details class="site-menu"><summary>Menu</summary><nav aria-label="Main menu"><a href="./">All investigations</a><a href="dc-review.html">DC spending</a><a href="./?category=science">Space & environment</a><a href="shredded.html">Document reconstruction</a><a href="ppp.html">Pandemic business loans</a><a href="federal.html">Federal contracts</a><a href="dc-archive.html">Search DC records</a></nav></details></header>
<main class="case">
<p class="category">Maryland spending · State contracts</p>
'''.format(title=e(d['title']))
    body = f'''<h2>{e(d['title'])}</h2>
<p>These records cannot answer the question: they combine an agency’s payments to a vendor across a whole year and contain no award dates or project identifiers. The absence of a pile-up below $200,000 does not clear individual purchases. The distribution check below is background, not a finding about compliance.</p>
<p>In Maryland, a state contract above $200,000 generally needs approval by the Board of Public Works (the Governor, the Comptroller and the Treasurer). We looked for a pile-up just below that amount in {n(d['population']['records_fy2019_2026'])} payment records for fiscal years 2019–2026. We found no unusual one. {n(hd['near_count'])} records fall between $190,000 and $199,999.99, {hd['ratio_to_adjacent']:.2f} times the average of the $180,000–$189,999.99 and $210,000–$219,999.99 ranges. The state does not publish contract awards as open data, so this tests payment totals, which is a weaker question.</p>
<figure><picture><source media="(max-width: 600px)" srcset="assets/md-board-line-mobile.svg"><img src="assets/md-board-line.svg" alt="Bar chart of Maryland state payment records in $10,000 ranges from $100,000 to $300,000. Counts fall steadily; the range from $190,000 to $199,999.99 holds {n(hd['near_count'])}, level with its neighbors. A red segment marks {hd['exactly_200k']} records of exactly $200,000."></picture><figcaption>Each record is usually the total one agency paid one vendor in one fiscal year; a few pairs have more than one row. <a href="data/md-board-line.json">Counts</a> from the <a href="{DATASET}">state payments file</a>; the line is from the {link(BPW_CHART, 'Department of General Services approval chart')}.</figcaption></figure>
<p><strong>New check.</strong> A pile-up below a review line can have ordinary causes: an agency caps a first purchase, a price list is set to fit a limit, or a grant is awarded in a round amount. Here the counts fall smoothly across $200,000. The only spike is at exactly $200,000 ({n(hd['exactly_200k'])} records, {hd['share_exactly_200k_of_band'] * 100:.1f}% of records from $150,000 to $250,000). It comes mostly from grant-type payments by {exact_ag}, such as {exact_vn}. Round grant amounts are the likely reason. Just above the line, from $200,000.01 to $209,999.99, there are {n(hd['just_above_count'])} records. We repeated the comparison at {pl['boundaries_tested']} other $10,000 boundaries from $60,000 to $389,999.99. {pl['boundaries_with_higher_ratio']} of them show a bigger relative pile-up than the {pl['ratio_at_200k']:.2f} at $200,000, so that figure is within the usual spread.</p>
<p><strong>What this does not show.</strong> A payment total is not a contract. One $200,000 contract paid over several years looks like several small totals, and several small contracts paid in one year can look like one large total. We could not test whether one agency made repeated awards to one vendor within 12 months that together passed $200,000, because the file has no award dates. The file is not strictly one row per agency and vendor per year: {rs['2019']['pairs']} pairs appear on two or more rows in fiscal year 2019 ({rs['2019']['rows']} of {n(rs['2019']['all_rows'])} rows) and {rs['2025']['pairs']} in fiscal year 2025 ({rs['2025']['rows']} of {n(rs['2025']['all_rows'])} rows). In fiscal years 2025 and 2026 the Fiscal Period and Date columns hold the same placeholder on every row (period 1, 1 January), so they give no timing within the year ({link(DATASET, 'state payments file')}, grouped on {long_date(d['row_structure']['retrieved'])}). Nothing here shows any purchase avoided Board review, and the null result does not clear any particular contract.</p>
<details><summary>Thresholds and when they changed</summary><p>The Board approval line was $200,000 for the whole period. Small procurement, the quick buying method for low-value purchases, was $50,000 until 30 September 2023 and $100,000 from 1 October 2023. A 2025 law (Chapter 601 of 2025, effective 1 October 2025) changed other thresholds but the Department of General Services chart updated that day still shows $200,000 for the Board. The regulation as now posted gives agencies more room, up to $500,000 for some contract types, reverting to $200,000 on 31 December 2030 ({link(COMAR_DELEG, 'COMAR 21.02.01.04')}). That change took effect on 31 August 2026 ({link(MDR_5317, 'Maryland Register 53:17')}, notice 26-029-F), after fiscal year 2026 ended on 30 June 2026, so it does not touch the payment years tested. Some purchases need no Board approval at any amount, such as General Services supplies, and contracts funded with general obligation bonds need it at any amount.</p>{thr}</details>
<details><summary>Did the pile-up move when small procurement doubled?</summary><p>Counts of records just under each limit, with the ratio to the two neighboring ranges. The small procurement limit rose from $50,000 to $100,000 on 1 October 2023, which falls inside fiscal year 2024.</p>{small}<p class="small">A ratio near 1 means no pile-up. Every ratio under $50,000 and $100,000 is within {d['small_procurement_max_deviation']:.2f} of 1, before and after the change, so the data shows no sign of purchases moving to the new limit.</p></details>
<details><summary>By fiscal year</summary>{by_year}</details>
<details><summary>Agencies and vendors with records just under $200,000</summary><p>Across all agencies, {hd['near_count'] / (d['population']['records_150k_to_250k']) * 100:.1f}% of records from $150,000 to $250,000 sit in the $190,000 range. Agencies with the most records there:</p>{agencies_t}<p class="small">Agency names are as typed in the file; three renamed offices are merged. {n(d['vendors']['near_records_with_withheld_name'])} of the {n(hd['near_count'])} records are for payees whose names do not look like organizations and are withheld.</p></details>
<details><summary>Same agency and vendor just under $200,000 in several years</summary><p>{n(rp['pairs_two_or_more_years'])} agency–vendor pairs have a total just under $200,000 in two or more fiscal years, and {n(rp['pairs_three_or_more_years'])} in three or more. Totals persist from year to year (rent, utilities and standing service contracts), so repeats are expected. Pairs with the most years:</p>{rep}<p class="small">Years outside $150,000–$250,000 are not in the file extract and are left out.</p></details>
<details><summary>Two examples checked as far as public records allow</summary>{ex_html}<p>Both are organizations paid similar amounts year after year, which is common for rent and standing service contracts. The file does not say what either was paid for. We searched the text of {ag_scan['meetings']} Board agendas posted for 2026 for each name ({ag_scan['without_text']} more agenda had no readable text). We could not search agendas for 2019–2025 or read the eMMA award pages, which ask for a captcha. So we do not know the contract value, the approval path or the procurement method for either.</p></details>
<details><summary>Records that would settle the question</summary><ul>{''.join(f'<li>{e(x)}</li>' for x in d['next_records'])}</ul></details>
<details><summary>Method, limits and sources</summary><p>We looked for a contract-level file first and found none: searches of the Maryland open data portal’s catalog turned up no dataset of contract or purchase-order amounts, and its eMaryland Marketplace bid files stop at fiscal year 2019 and carry no dollar amounts. eMMA, the state’s current purchasing system, shows awarded contracts to the public one at a time behind a captcha ({link(EMMA_HELP, 'help article')}). We used the {link(DATASET, 'State of Maryland Payments Data')} file, queried with its Socrata interface for fiscal years 2019–2026 ({n(d['population']['records_fy2019_2026'])} records, {n(d['population']['records_under_400k'])} of them under $400,000). The just-under range is $190,000 to $199,999.99. The neighbor average is the mean of the ranges $180,000–$189,999.99 and $210,000–$219,999.99. The wider baseline is the mean of the eight ranges from $150,000 to $249,999.99 outside the just-under range and the $200,000 range, {hd['baseline_mean']:.1f} records, giving a ratio of {hd['ratio_to_baseline']:.2f}. Records of exactly $200,000 are counted apart. The boundary comparison repeats the same ratio at every $10,000 step.</p><ul>{''.join(f'<li>{e(x)}</li>' for x in d['limitations'])}</ul><p>This page was drafted with an AI assistant (Claude). Every figure on it is computed by the reproduction script from the frozen inputs, not typed by hand.</p><p><a href="data/md-board-line.json">Results file</a> · <a href="https://github.com/pranava0x0/sciencesleuth/tree/main/data/evidence/md-board-line">Frozen inputs</a> · <a href="https://github.com/pranava0x0/sciencesleuth/blob/main/scripts/md_board_line.py">Reproduction code</a></p></details>
<p><a href="./">← All investigations</a></p>
</main><footer><a href="./">Science Sleuth</a><span>Data checked {checked}</span></footer><script src="navigation.js?v=1"></script></body></html>
'''
    return head + body


def main():
    if '--freeze' in sys.argv:
        freeze()
    d = analyze()
    (DOCS / 'data/md-board-line.json').write_text(json.dumps(d, indent=1, ensure_ascii=False) + '\n')
    (DOCS / 'assets/md-board-line.svg').write_text(chart(d, True))
    (DOCS / 'assets/md-board-line-mobile.svg').write_text(chart(d, False))
    (DOCS / 'md-board-line.html').write_text(page(d))
    h = d['headline']
    print(f"{h['near_count']} just under $200k; {h['exactly_200k']} exact; {h['just_above_count']} just above; ratio to neighbors {h['ratio_to_adjacent']}, to baseline {h['ratio_to_baseline']}")
    print('placebo', h['placebo_rank'])
    print('repeat', d['repeat_pairs']['pairs_two_or_more_years'], d['repeat_pairs']['pairs_three_or_more_years'])


if __name__ == '__main__':
    main()
