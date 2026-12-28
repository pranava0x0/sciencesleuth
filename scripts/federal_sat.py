"""Did the pile of federal contract awards just under $250,000 move to $350,000 when the simplified
acquisition threshold rose on 1 October 2025?

Builds docs/data/federal-sat.json, two chart SVGs and docs/federal-sat.html from compact inputs kept in
data/evidence/federal-sat/.

    python3 scripts/federal_sat.py            # rebuild outputs from the frozen inputs
    python3 scripts/federal_sat.py --freeze   # rebuild the frozen inputs from the saved downloads first

--freeze reads only the files saved by scripts/federal_sat_fetch.py (default folder
data/raw/new/federal-sat/; set SLEUTH_SAT_RAW to use another). Recipient fields are never
downloaded, and no person or company is named. Python standard library only.

Design, fixed before any count was looked at:
- Unit: new awards only, the base transaction (modification number 0) of award types A (BPA call),
  B (purchase order), C (delivery order) and D (definitive contract).
- Amount: federal_action_obligation of that base transaction. base_and_all_options_value is a
  second, reported measure.
- Bins: $2,500 ranges from $150,000 to $450,000 that include their upper edge, (L, L + 2,500].
  The threshold is "not exceeding" $250,000 (later $350,000), so an award of exactly T is inside.
- Just under T: (T - 2,500, T]. Baseline: the mean of the eight ranges from T - 25,000 to T - 5,000.
  Times the baseline = just under / baseline. Just over: (T, T + 2,500] / baseline.
- Before: action dates 1 October 2023 to 30 September 2025. After: 1 October 2025 to 31 August 2026
  (later months are left out because Defense Department awards are published after 90 days).
  Sensitivity: after, leaving out October and November 2025 (the funding lapse ran 1 October to
  11 November 2025).
- Test: change in times-the-baseline at $350,000 (after minus before) and at $250,000.
  The pile counts as moved only if the $350,000 change is above zero, the $250,000 change is below
  zero (both 95% bootstrap intervals exclude zero), and the $350,000 rise is larger than the change
  at each of $200,000, $300,000 and $400,000, where no rule changed.
- Intervals: 1,000 bootstrap draws of awarding sub-agency-months, separately in each period, seed 20261221.
- Placebo: the same ratio at every multiple of $10,000 from $180,000 to $440,000, in each period.
- First stage: share of new awards from $250,000.01 to $350,000 recorded as using simplified
  acquisition procedures (solicitation procedures code SP1), before and after.
"""
import csv
import datetime
import hashlib
import html
import io
import json
import math
import os
import random
import re
import sys
import zipfile
from collections import Counter, defaultdict
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW = Path(os.environ.get('SLEUTH_SAT_RAW', ROOT / 'data/raw/new/federal-sat'))
EVID = ROOT / 'data/evidence/federal-sat'
DOCS = ROOT / 'docs'
LO, HI, STEP = 150_000, 450_000, 2_500
NB = (HI - LO) // STEP                     # 120 bins
BEFORE = ('2023-10-01', '2025-09-30')
AFTER = ('2025-10-01', '2026-08-31')
LAPSE_MONTHS = ('2025-10', '2025-11')
OLD_T, NEW_T = 250_000, 350_000
ROUND_CONTROLS = [200_000, 300_000, 400_000]
PLACEBO = list(range(180_000, 440_001, 10_000))
TYPES = ['A', 'B', 'C', 'D']
KIND_LABEL = {'A': 'Orders under blanket purchase agreements (BPA calls)'}   # page wording; the data keep TYPE_LABEL
TYPE_LABEL = {'A': 'BPA calls', 'B': 'Purchase orders', 'C': 'Delivery orders', 'D': 'Definitive contracts'}
BANDS = [(150_000, 250_000), (250_000, 350_000), (350_000, 450_000)]
DRAWS, SEED = 1000, 20261221
FR_URL = 'https://www.federalregister.gov/documents/2025/08/27/2025-16412/federal-acquisition-regulation-inflation-adjustment-of-acquisition-related-thresholds'
FAR_2101 = 'https://www.acquisition.gov/far/2.101'
USC_1908 = 'https://uscode.house.gov/view.xhtml?req=granuleid:USC-prelim-title41-section1908&num=0&edition=prelim'
USC_134 = 'https://uscode.house.gov/view.xhtml?req=granuleid:USC-prelim-title41-section134&num=0&edition=prelim'
CRS_URL = 'https://www.everycrsreport.com/reports/R48765.html'
CARRIL_URL = 'https://econ-papers.upf.edu/papers/1765.pdf'
RFO_DOD = 'https://www.acquisition.gov/sites/default/files/page_file_uploads/DoD_RFO_Deviation_Part-13.pdf'
RFO_PAGE = 'https://www.acquisition.gov/far-overhaul/far-part-deviation-guide/far-overhaul-part-13'
API_DOC = 'https://api.usaspending.gov/docs/endpoints'


def e(s):
    return html.escape(str(s))


def to_cents(s):
    """Parse a dollar string such as '249999.50', '-0.01' or '2.5E+5' into integer cents; None if blank."""
    s = (s or '').strip()
    if not s:
        return None
    return int((Decimal(s) * 100).to_integral_value(ROUND_HALF_UP))


def bin_index(cents):
    """Index 0-119 of the $2,500 range (L, L + 2,500] holding the amount; None outside ($150,000, $450,000]."""
    if cents is None or cents <= LO * 100 or cents > HI * 100:
        return None
    return (cents - LO * 100 - 1) // (STEP * 100)


def under_bin(t):
    """Bin index of the range (T - 2,500, T]."""
    return (t - LO) // STEP - 1


def base_bins(t):
    """Indices of the eight ranges from T - 25,000 to T - 5,000."""
    u = under_bin(t)
    return list(range(u - 9, u - 1))


def ratios(bins, t):
    """Just-under count, baseline mean, times the baseline, and just-over times the baseline."""
    u = under_bin(t)
    base = sum(bins[i] for i in base_bins(t)) / 8
    under, over = bins[u], bins[u + 1]
    return dict(under=under, over=over, base_mean=round(base, 2),
                ratio=round(under / base, 3) if base else None, over_ratio=round(over / base, 3) if base else None)


def period_of(date):
    if BEFORE[0] <= date <= BEFORE[1]:
        return 'before'
    if AFTER[0] <= date <= AFTER[1]:
        return 'after'
    return None


def sha256(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 22), b''):
            h.update(b)
    return h.hexdigest()


# ---------------------------------------------------------------- freeze

def rows_of(zpath):
    with zipfile.ZipFile(zpath) as z:
        for name in z.namelist():
            if 'PrimeTransactions' not in name or not name.endswith('.csv'):
                continue
            with z.open(name) as f:
                yield from csv.DictReader(io.TextIOWrapper(f, encoding='utf-8-sig', newline=''))


def rule_doc():
    t = (RAW / 'fr-2025-16412.xml').read_text(encoding='utf-8')
    t = re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', ' ', t)))
    meta = json.loads((RAW / 'fr-2025-16412.json').read_text())
    quotes = {}
    for key, pat in (('change', r'The simplified acquisition threshold \(SAT\) is increased from \$250,000 to \$350,000\.'),
                     ('definition', r'Simplified acquisition threshold means \$350,000, except for'),
                     ('micro', r'Micro-purchase threshold means \$15,000'),
                     ('effective', r'DATES: Effective: October 1, 2025\.'),
                     ('case', r'FAC 2025-06, FAR Case 2024-001'),
                     ('statute', r'Section 1908 requires an adjustment every five years'),
                     ('commercial', r'is increased from \$7\.5 million to \$9 million'),
                     ('fpds', r'another 5,150 \(2 percent\) contract actions')):
        m = re.search(pat, t)
        assert m, key
        quotes[key] = m.group(0)
    return dict(citation=meta['citation'], document_number=meta['document_number'], title=meta['title'],
                publication_date=meta['publication_date'], effective_on=meta['effective_on'], url=FR_URL, quotes=quotes)


def freeze():
    manifest = json.loads((RAW / 'manifest.json').read_text())
    EVID.mkdir(parents=True, exist_ok=True)
    seen = set()
    clusters = defaultdict(lambda: defaultdict(int))            # 'toptier|subtier|YYYY-MM' -> bin -> count
    by_type = {p: {k: {t: [0] * NB for t in TYPES} for k in ('obligation', 'options')} for p in ('before', 'after')}
    exact = {p: Counter() for p in ('before', 'after')}            # exact multiples of $5,000
    sol = {p: {f'{a}-{b}': {t: Counter() for t in TYPES} for a, b in BANDS} for p in ('before', 'after')}
    rows = Counter()
    for f in manifest['files']:
        if f['award_total_filter'] is None:
            continue
        for r in rows_of(RAW / f['file']):
            rows['transactions'] += 1
            key = r['contract_transaction_unique_key']
            if key in seen:
                rows['duplicate'] += 1
                continue
            seen.add(key)
            if r['modification_number'] != '0':
                continue
            rows['base'] += 1
            p = period_of(r['action_date'])
            t = r['award_type_code']
            if p is None or t not in TYPES:
                rows['outside'] += 1
                continue
            c = to_cents(r['federal_action_obligation'])
            o = to_cents(r['base_and_all_options_value'])
            i = bin_index(c)
            j = bin_index(o)
            if j is not None:
                by_type[p]['options'][t][j] += 1
            if i is None:
                continue
            rows['in_range'] += 1
            by_type[p]['obligation'][t][i] += 1
            clusters[f"{r['awarding_agency_name']}|{r['awarding_sub_agency_name']}|{r['action_date'][:7]}"][i] += 1
            if c % 500_000 == 0:
                exact[p][c // 100] += 1
            for a, b in BANDS:
                if a * 100 < c <= b * 100:
                    code = r['solicitation_procedures_code'] or 'blank'
                    sol[p][f'{a}-{b}'][t][code] += 1
                    if r['simplified_procedures_for_certain_commercial_items_code'] == 'Y':
                        sol[p][f'{a}-{b}'][t]['commercial_simplified'] += 1
    # months with no amount filter: how many base awards in range does the $50,000-$20 million award filter keep?
    check = {}
    for f in manifest['files']:
        if f['award_total_filter'] is not None:
            continue
        month = f['start'][:7]
        c = check.setdefault(month, dict(all_bins=[0] * NB, kept_bins=[0] * NB))
        for r in rows_of(RAW / f['file']):
            if r['modification_number'] == '0' and r['award_type_code'] in TYPES:
                i = bin_index(to_cents(r['federal_action_obligation']))
                if i is not None:
                    c['all_bins'][i] += 1
    for month, c in check.items():
        slug = f'{month}.zip'
        for r in rows_of(RAW / slug):
            if r['modification_number'] == '0' and r['award_type_code'] in TYPES:
                i = bin_index(to_cents(r['federal_action_obligation']))
                if i is not None:
                    c['kept_bins'][i] += 1

    def dump(name, obj):
        (EVID / name).write_text(json.dumps(obj, separators=(',', ':'), sort_keys=True) + '\n')

    dump('clusters.json', {k: {str(b): n for b, n in sorted(v.items())} for k, v in sorted(clusters.items())})
    dump('by-type.json', by_type)
    dump('exact.json', {p: {str(k): v for k, v in sorted(c.items())} for p, c in exact.items()})
    dump('solicitation.json', {p: {band: {t: dict(sorted(c.items())) for t, c in v.items()} for band, v in b.items()} for p, b in sol.items()})
    dump('filter-check.json', check)
    reqs = [json.loads(x) for x in (RAW / 'requests.jsonl').read_text().splitlines() if x.strip()]
    posts = [dict(url=x['url'], body=x['body'], status=x['status'], utc=x['utc']) for x in reqs if x['method'] == 'POST']
    population = dict(retrieved=manifest['retrieved_utc'][:10], api=manifest['api'], columns=manifest['columns'], files=manifest['files'],
                      rule_files=manifest['rule'], rows=dict(rows), requests=dict(total=len(reqs), by_status=dict(Counter(str(x['status']) for x in reqs))),
                      download_requests=posts)
    (EVID / 'population.json').write_text(json.dumps(population, indent=1, sort_keys=True) + '\n')
    (EVID / 'rule.json').write_text(json.dumps(rule_doc(), indent=1, sort_keys=True) + '\n')
    print('frozen', dict(rows))


# ---------------------------------------------------------------- analyze

def read(name):
    return json.loads((EVID / name).read_text())


def cluster_vectors(clusters, months=None):
    """Bin vectors per sub-agency-month, split by period."""
    out = {'before': [], 'after': []}
    for k, v in clusters.items():
        month = k.rsplit('|', 1)[1]
        if months is not None and month not in months:
            continue
        p = period_of(month + '-01')
        if p:
            vec = [0] * NB
            for b, n in v.items():
                vec[int(b)] = n
            out[p].append(vec)
    return out


def total(vecs):
    return [sum(x) for x in zip(*vecs)] if vecs else [0] * NB


def bootstrap(vecs_by_period, thresholds):
    """95% intervals for times-the-baseline at each threshold and period, and for the after-minus-before change."""
    rng = random.Random(SEED)
    need = sorted({i for t in thresholds for i in base_bins(t) + [under_bin(t)]})
    pos = {i: n for n, i in enumerate(need)}
    compact = {p: [[v[i] for i in need] for v in vecs] for p, vecs in vecs_by_period.items()}
    nonzero = {p: [n for n, v in enumerate(c) if any(v)] for p, c in compact.items()}
    draws = {p: [] for p in compact}
    for _ in range(DRAWS):
        for p, c in compact.items():
            counts = Counter(rng.choices(range(len(c)), k=len(c)))
            acc = [0] * len(need)
            for n in nonzero[p]:
                w = counts.get(n)
                if w:
                    row = c[n]
                    for k in range(len(need)):
                        acc[k] += w * row[k]
            res = {}
            for t in thresholds:
                base = sum(acc[pos[i]] for i in base_bins(t)) / 8
                res[t] = acc[pos[under_bin(t)]] / base if base else float('nan')
            draws[p].append(res)

    def ci(xs):
        xs = sorted(x for x in xs if not math.isnan(x))
        return [round(xs[int(0.025 * len(xs))], 3), round(xs[int(0.975 * len(xs)) - 1], 3)]

    out = {}
    for t in thresholds:
        out[str(t)] = dict(before=ci([d[t] for d in draws['before']]), after=ci([d[t] for d in draws['after']]),
                           change=ci([a[t] - b[t] for a, b in zip(draws['after'], draws['before'])]))
    return out


def analyze():
    clusters = read('clusters.json')
    by_type = read('by-type.json')
    exact = read('exact.json')
    sol = read('solicitation.json')
    check = read('filter-check.json')
    pop = read('population.json')
    rule = read('rule.json')
    vecs = cluster_vectors(clusters)
    bins = {p: total(v) for p, v in vecs.items()}
    for p in bins:   # clusters and type tables are two views of the same awards
        assert bins[p] == [sum(x) for x in zip(*by_type[p]['obligation'].values())], p
    months = {p: sorted({k.rsplit('|', 1)[1] for k in clusters if period_of(k.rsplit('|', 1)[1] + '-01') == p}) for p in ('before', 'after')}
    main_t = [OLD_T, NEW_T] + ROUND_CONTROLS
    boot = bootstrap(vecs, main_t)
    thresholds = []
    for t in main_t:
        b, a = ratios(bins['before'], t), ratios(bins['after'], t)
        thresholds.append(dict(amount=t, before=b, after=a, change=round(a['ratio'] - b['ratio'], 3), ci=boot[str(t)]))
    T = {x['amount']: x for x in thresholds}
    ctrl_change = max(T[c]['change'] for c in ROUND_CONTROLS)
    moved = dict(rise_at_new=T[NEW_T]['ci']['change'][0] > 0, fall_at_old=T[OLD_T]['ci']['change'][1] < 0,
                 above_controls=T[NEW_T]['change'] > ctrl_change)
    moved['all'] = all(moved.values())
    # sensitivity: leave out the funding-lapse months
    late = [m for m in months['after'] if m not in LAPSE_MONTHS]
    lv = cluster_vectors(clusters, set(months['before'] + late))
    lb = total(lv['after'])
    lapse = {str(t): ratios(lb, t) for t in main_t}
    lapse_boot = bootstrap(lv, [OLD_T, NEW_T])
    for t in (OLD_T, NEW_T):
        lapse[str(t)]['ci_after'] = lapse_boot[str(t)]['after']
    placebo = {p: [dict(amount=t, **ratios(bins[p], t)) for t in PLACEBO] for p in bins}
    pl_other = {p: sorted(x['ratio'] for x in placebo[p] if x['amount'] not in (OLD_T, NEW_T)) for p in placebo}
    types = []
    for t in TYPES:
        row = dict(type=t, label=TYPE_LABEL[t])
        for p in ('before', 'after'):
            vb = by_type[p]['obligation'][t]
            row[p] = {str(x): ratios(vb, x) for x in (OLD_T, NEW_T)}
            row[p]['awards'] = sum(vb)
        types.append(row)
    options = {p: {str(x): ratios([sum(v) for v in zip(*by_type[p]['options'].values())], x) for x in (OLD_T, NEW_T) + tuple(ROUND_CONTROLS)} for p in by_type}
    exact_t = {p: {str(x): exact[p].get(str(x), 0) for x in [OLD_T, NEW_T] + ROUND_CONTROLS} for p in exact}
    for x in thresholds:   # the same ratio leaving out awards of exactly the round amount
        for p in ('before', 'after'):
            n = x[p]['under'] - exact_t[p][str(x['amount'])]
            x[p]['exact'] = exact_t[p][str(x['amount'])]
            x[p]['ratio_not_exact'] = round(n / x[p]['base_mean'], 3)
    sp = {}
    for p in sol:
        sp[p] = {}
        for band, v in sol[p].items():
            allc = Counter()
            for c in v.values():
                allc.update(c)
            n = sum(x for k, x in allc.items() if k != 'commercial_simplified')
            sp[p][band] = dict(awards=n, sp1=allc.get('SP1', 0), share=round(allc.get('SP1', 0) / n, 4) if n else None,
                               commercial_simplified=allc.get('commercial_simplified', 0))
    fc = {}
    for m, c in check.items():
        a, k = c['all_bins'], c['kept_bins']
        fc[m] = dict(all=sum(a), kept=sum(k), share=round(sum(k) / sum(a), 4),
                     under_old=[a[under_bin(OLD_T)], k[under_bin(OLD_T)]], under_new=[a[under_bin(NEW_T)], k[under_bin(NEW_T)]])
    per_month = {p: round(sum(bins[p]) / len(months[p]), 1) for p in bins}
    return dict(
        title='Did the pile of federal contract awards just under $250,000 move to $350,000?',
        retrieved=pop['retrieved'], rule=rule,
        design=dict(bins=f'${STEP:,} ranges from ${LO:,} to ${HI:,}, upper edge included', just_under='(T − 2,500, T]',
                    baseline='mean of the eight ranges from T − 25,000 to T − 5,000', before=BEFORE, after=AFTER, lapse_months=LAPSE_MONTHS,
                    draws=DRAWS, seed=SEED, placebo=[PLACEBO[0], PLACEBO[-1], 10_000]),
        months=months, awards=dict(before=sum(bins['before']), after=sum(bins['after'])), per_month=per_month,
        clusters=dict(before=len(vecs['before']), after=len(vecs['after'])),
        bins=bins, thresholds=thresholds, moved=moved, control_change_max=ctrl_change,
        lapse_sensitivity=lapse, placebo=placebo,
        placebo_summary={p: dict(n=len(v), median=v[len(v) // 2], max=v[-1], min=v[0]) for p, v in pl_other.items()},
        types=types, options=options, exact=exact_t, solicitation=sp, filter_check=fc,
        population=dict(rows=pop['rows'], requests=pop['requests'], files=len(pop['files'])),
        reproduce='python3 scripts/federal_sat.py')


# ---------------------------------------------------------------- outputs

def money(x):
    return f'${x:,.0f}'


def x2(v):
    return f'{v:.2f}×' if v is not None else '—'


def chart(d, wide):
    # Mobile text is 15px in a 340px-wide drawing, so it renders at 12px or more on a 320px phone (280px of content).
    w, h = (720, 490) if wide else (340, 610)
    left, right, top = (52, 18, 92) if wide else (40, 10, 124)
    fs = 13 if wide else 15
    gap, bottom = (36, 60) if wide else (48, 96)
    ph = (h - top - bottom - gap) / 2
    bw = (w - left - right) / NB
    per = {p: [v / len(d['months'][p]) for v in d['bins'][p]] for p in ('before', 'after')}
    mx = max(max(v) for v in per.values()) * 1.15            # headroom for the bar labels
    step = 5 if mx <= 40 else 10 if mx <= 80 else 20 if mx <= 160 else 50
    top_tick = math.ceil(mx / step) * step
    under = {under_bin(OLD_T), under_bin(NEW_T)}
    red, dark, grey, muted = '#a3472a', '#275441', '#7a9083', '#5b625d'
    out = []
    labels = {'before': 'October 2023 – September 2025 (limit $250,000)', 'after': 'October 2025 – August 2026 (limit $350,000)'}
    if not wide:
        labels = {'before': 'Oct 2023–Sep 2025: limit $250k', 'after': 'Oct 2025–Aug 2026: limit $350k'}
    tags = ('limit in force', 'other limit') if wide else ('in force', 'other limit')
    halo = 'stroke="#fafbf9" stroke-width="4" paint-order="stroke" stroke-linejoin="round"'
    for n, p in enumerate(('before', 'after')):
        y0 = top + n * (ph + gap)
        y = lambda v: y0 + ph * (1 - v / top_tick)
        out.append(f'<text x="{left}" y="{y0 - 8:.1f}" font-size="{13 if wide else 15}" font-weight="bold">{labels[p]}</text>')
        for v in range(0, top_tick + 1, step * (2 if top_tick / step > 5 else 1)):
            out.append(f'<path d="M{left} {y(v):.1f}H{w - right}" stroke="#d4d7d2"/><text x="{left - 5}" y="{y(v) + 4:.1f}" text-anchor="end" font-size="{fs}">{v}</text>')
        thr = OLD_T if p == 'before' else NEW_T
        for i, v in enumerate(per[p]):
            if not v:
                continue
            lo = LO + i * STEP
            col = red if i == under_bin(thr) else dark if i in under else grey
            out.append(f'<rect x="{left + i * bw + 0.3:.1f}" y="{y(v):.1f}" width="{max(bw - 0.6, 0.8):.1f}" height="{y(0) - y(v):.1f}" fill="{col}"><title>${lo:,}.01–${lo + STEP:,}: {d["bins"][p][i]:,} awards, {v:.1f} a month</title></rect>')
        for t in (OLD_T, NEW_T):
            lx = left + ((t - LO) / STEP) * bw
            dash = '' if t == thr else ' stroke-dasharray="3 3"'
            out.append(f'<path d="M{lx:.1f} {y0}V{y0 + ph:.1f}" stroke="{red}"{dash}/>')
        for t in (OLD_T, NEW_T):   # name the two highlighted bars directly, so they do not depend on colour
            i = under_bin(t)
            cx = left + (i + 0.5) * bw
            tag, col = (tags[0], red) if t == thr else (tags[1], dark)
            out.append(f'<text x="{cx:.1f}" y="{y(per[p][i]) - 6:.1f}" font-size="{fs}" font-weight="bold" text-anchor="middle" fill="{col}" {halo}>{tag}</text>')
    yb = top + 2 * ph + gap
    ticks = range(LO, HI + 1, 50_000 if wide else 100_000)
    for t in ticks:
        lx = left + ((t - LO) / STEP) * bw
        anchor = 'start' if t == LO else 'end' if t == HI else 'middle'
        out.append(f'<text x="{lx:.1f}" y="{yb + fs + 5:.1f}" font-size="{fs}" text-anchor="{anchor}">${t // 1000}k</text>')
    if wide:
        head = [('New federal contract awards by amount, per month', 18, 24, '#202822'),
                ('Red bar: just under the limit in force. Dark bar: just under the other limit.', 13, 46, muted)]
        foot = ['Solid line: limit in force. Dashed line: the other limit. Bars: $2,500 ranges of first-action obligations.']
    else:
        head = [('New federal awards per month', 18, 24, '#202822'), ('$2,500 ranges', 15, 46, muted),
                ('Red bar: just under the limit in force.', 15, 70, muted), ('Dark bar: just under the other limit.', 15, 90, muted)]
        foot = ['Solid line: limit in force.', 'Dashed line: the other limit.']
    head_svg = ''.join(f'<text x="{left if wide else 8}" y="{yy}" font-size="{size}" fill="{col}">{text}</text>' for text, size, yy, col in head)
    foot_svg = ''.join(f'<text x="{left if wide else 8}" y="{h - 8 - (len(foot) - 1 - k) * 20}" font-size="{fs}" fill="{muted}">{text}</text>' for k, text in enumerate(foot))
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-labelledby="t d">
<title id="t">{head[0][0]}</title>
<desc id="d">Two bar charts of new federal contract awards per month in $2,500 ranges from $150,000 to $450,000, before and after the simplified acquisition threshold rose from $250,000 to $350,000 on 1 October 2025. In each chart the range just under the limit in force is labelled and drawn in red, and the range just under the other limit is labelled and drawn in dark green.</desc>
<rect width="{w}" height="{h}" fill="#fafbf9"/>
<g font-family="Arial, sans-serif" fill="#202822">
{head_svg}
{''.join(out)}
{foot_svg}
</g></svg>
'''


def table(head, body):
    return '<div class="connection"><table><thead><tr>' + ''.join(f'<th>{e(c)}</th>' for c in head) + '</tr></thead><tbody>' + ''.join('<tr>' + ''.join(f'<td>{c}</td>' for c in row) + '</tr>' for row in body) + '</tbody></table></div>'


def long_date(s):
    t = datetime.datetime.strptime(s, '%Y-%m-%d')
    return f'{t.day} {t.strftime("%B %Y")}'


def pct(v):
    return f'{100 * v:.1f}%'


def change(v):
    if round(v, 2) == 0:
        return '0.00'
    return f'{v:+.2f}'.replace('-', '−')


def ci(pair):
    return f'{pair[0]:.2f} to {pair[1]:.2f}'.replace('-', '−')


def page(d):
    n = lambda v: f'{v:,}'
    T = {x['amount']: x for x in d['thresholds']}
    old, new = T[OLD_T], T[NEW_T]
    ctrl = [T[c] for c in ROUND_CONTROLS]
    cmin, cmax = min(c['change'] for c in ctrl), max(c['change'] for c in ctrl)
    rule, q = d['rule'], d['rule']['quotes']
    ps, lapse = d['placebo_summary'], d['lapse_sensitivity']
    sp = d['solicitation']
    fc = d['filter_check']
    pop = d['population']
    mv = d['moved']
    nb, na = len(d['months']['before']), len(d['months']['after'])
    ctrl_after_max = max(c['after']['ratio'] for c in ctrl)
    if mv['all']:
        verdict = 'Partly.' if old['after']['ratio'] > ctrl_after_max else 'Yes.'
    elif mv['rise_at_new'] or mv['fall_at_old']:
        verdict = 'Not clearly.'
    else:
        verdict = 'No.'
    main_rows = []
    labels = {OLD_T: 'Old threshold', NEW_T: 'New threshold'}
    for x in [old, new] + ctrl:
        what = labels.get(x['amount'], 'No rule')
        main_rows.append([f'{money(x["amount"])}<br><span class="small">{what}</span>',
                          f'{x2(x["before"]["ratio"])} ({n(x["before"]["under"])})',
                          f'{x2(x["after"]["ratio"])} ({n(x["after"]["under"])})',
                          f'{change(x["change"])}<br><span class="small">{ci(x["ci"]["change"])}</span>'])
    type_rows = []
    for t in d['types']:
        type_rows.append([e(KIND_LABEL.get(t['type'], t['label'])), f'{x2(t["before"]["250000"]["ratio"])} → {x2(t["after"]["250000"]["ratio"])}',
                          f'{x2(t["before"]["350000"]["ratio"])} → {x2(t["after"]["350000"]["ratio"])}', f'{n(t["before"]["awards"])} / {n(t["after"]["awards"])}'])
    placebo_rows = []
    pb = {x['amount']: x for x in d['placebo']['before']}
    for x in d['placebo']['after']:
        a = x['amount']
        mark = ' (old threshold)' if a == OLD_T else ' (new threshold)' if a == NEW_T else ''
        placebo_rows.append([money(a) + mark, x2(pb[a]['ratio']), x2(x['ratio'])])
    exact_rows = [[money(t), n(d['exact']['before'][str(t)]), n(d['exact']['after'][str(t)]),
                   f'{x2(T[t]["before"]["ratio_not_exact"])} → {x2(T[t]["after"]["ratio_not_exact"])}'] for t in [OLD_T, NEW_T] + ROUND_CONTROLS]
    sol_rows = []
    for band, label in (('150000-250000', '$150,000.01–$250,000'), ('250000-350000', '$250,000.01–$350,000'), ('350000-450000', '$350,000.01–$450,000')):
        sol_rows.append([label, f'{pct(sp["before"][band]["share"])} of {n(sp["before"][band]["awards"])}', f'{pct(sp["after"][band]["share"])} of {n(sp["after"][band]["awards"])}'])
    opt = d['options']
    mid = sp['before']['250000-350000'], sp['after']['250000-350000']
    files = pop['files']
    # the sentences below state these comparisons; stop rather than publish them if new data disagree
    others = {p: max(x['ratio'] for x in d['placebo'][p] if x['amount'] not in (OLD_T, NEW_T)) for p in ('before', 'after')}
    assert old['before']['ratio'] > others['before'] and new['before']['ratio'] <= others['before']
    assert new['after']['ratio'] > old['after']['ratio'] > others['after']
    assert mid[1]['share'] - mid[0]['share'] > 0.05
    assert all(abs(sp['after'][b]['share'] - sp['before'][b]['share']) < 0.02 for b in ('150000-250000', '350000-450000'))
    assert ps['before']['median'] < 1.05 and ps['after']['median'] < 1.05        # "most multiples of $10,000 show no pile"
    ctrl_lo = {p: min(c[p]['ratio'] for c in ctrl) for p in ('before', 'after')}
    ctrl_hi = {p: max(c[p]['ratio'] for c in ctrl) for p in ('before', 'after')}
    pl_max = (f"{x2(ps['before']['max'])} in both periods" if x2(ps['before']['max']) == x2(ps['after']['max'])
              else f"{x2(ps['before']['max'])} before and {x2(ps['after']['max'])} after")
    # kept above the first h3 so that phone folding (navigation.js) leaves it open
    does_not_show = ('<p><strong>What this does not show.</strong> A pile just under a limit is what one expects when buyers size purchases to fit '
                     'the simpler process, and when vendors price to a buyer’s ceiling. It does not show that any contract was split, kept under '
                     'the limit to avoid competition, or improper. We did not look at individual awards, offices or vendors. Other rules changed at '
                     'the same time, so the move cannot be credited to the threshold alone (see limits below).</p>')
    head = '''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{title} — Science Sleuth</title><meta name="description" content="{desc}"><link rel="stylesheet" href="style.css?v=7"><link rel="stylesheet" href="case.css"><link rel="stylesheet" href="dc-review.css?v=4"><link rel="stylesheet" href="navigation.css?v=1"></head><body>
<header class="site-header"><h1><a href="./">Science Sleuth</a></h1><details class="site-menu"><summary>Menu</summary><nav aria-label="Main menu"><a href="./">All investigations</a><a href="dc-review.html">DC spending</a><a href="./?category=science">Space & environment</a><a href="shredded.html">Document reconstruction</a><a href="ppp.html">Pandemic business loans</a><a href="federal.html">Federal contracts</a><a href="dc-archive.html">Search DC records</a></nav></details></header>
<main class="case">
<p class="category">Federal spending · New contract awards</p>
'''.format(title=e(d['title']), desc=e(f'New federal contract awards just under the $250,000 limit fell from {x2(old["before"]["ratio"])} to {x2(old["after"]["ratio"])} the baseline after the limit rose to $350,000 on 1 October 2025; just under $350,000 they rose from {x2(new["before"]["ratio"])} to {x2(new["after"]["ratio"])}.'))
    body = f'''<h2>{e(d['title'])}</h2>
<p>{verdict} Before the limit for simplified buying (the simplified acquisition threshold) rose, {n(old['before']['under'])} new federal contract awards fell between $247,500.01 and $250,000 (October 2023 to September 2025): {old['before']['ratio']:.2f} times the average for the $2,500 ranges a little lower. In the {na} months after it rose to $350,000 on 1 October 2025, that range fell to {x2(old['after']['ratio'])} and the range just under $350,000 rose from {x2(new['before']['ratio'])} to {x2(new['after']['ratio'])}. At $200,000, $300,000 and $400,000, where no rule changed, the ratio moved by {change(cmin)} to {change(cmax)}. The old pile has not gone: {x2(old['after']['ratio'])} at $250,000 is still above every round amount without a rule.</p>
<figure><picture><source media="(max-width: 600px)" srcset="assets/federal-sat-mobile.svg"><img src="assets/federal-sat.svg" alt="Two bar charts of new federal contract awards per month in $2,500 ranges from $150,000 to $450,000. Before October 2025 the range just under $250,000 stands well above its neighbors. After, the range just under $350,000 stands out and the $250,000 spike is smaller."></picture><figcaption>Base awards (the first action on a contract or order), obligated amount, per month. <a href="data/federal-sat.json">Counts</a> from <a href="https://www.usaspending.gov/">USAspending</a>; the threshold change is in the <a href="{FR_URL}">Federal Register, 90 FR 41872</a>.</figcaption></figure>
<p>The simplified acquisition threshold is the amount up to which federal buyers may use simplified procedures, with fewer steps and less paperwork than a full competition. A rule published on {long_date(rule['publication_date'])} raised it from $250,000 to $350,000 in the Federal Acquisition Regulation, effective {long_date(rule['effective_on'])}, as part of the inflation adjustment required every five years by 41 U.S.C. 1908.</p>
<p><strong>Reproduction, not a new finding.</strong> A pile of contracts just under this threshold is a published result. Rodrigo Carril’s <a href="{CARRIL_URL}">working paper</a> (Universitat Pompeu Fabra, January 2021) found it at $100,000 and saw it follow the threshold to $150,000 after fiscal year 2011, with a transition year that showed spikes at both. This page repeats that check on the 2025 change with public data.</p>
{table(['Amount', 'Before', 'After', 'Change (95% interval)'], main_rows)}
<p class="small">Times the baseline, with the number of new awards in the range in brackets. The range is the $2,500 just under or at the amount (for example $247,500.01 to $250,000). The baseline is the average of the eight $2,500 ranges from $25,000 to $5,000 below. Before: October 2023 to September 2025 ({nb} months). After: October 2025 to August 2026 ({na} months). 95% intervals: {d['design']['draws']:,} bootstrap draws (recomputing the ratio after resampling agency-by-month groups with replacement).</p>
{does_not_show}
<h3>Checks that could have shown no move</h3>
<p><strong>Round amounts.</strong> Buyers like round numbers: $200,000, $300,000 and $400,000 run {x2(ctrl_lo['before'])} to {x2(ctrl_hi['before'])} before and {x2(ctrl_lo['after'])} to {x2(ctrl_hi['after'])} after, but most multiples of $10,000 show no pile (median {x2(ps['before']['median'])} before, {x2(ps['after']['median'])} after). Across the {ps['before']['n']} multiples of $10,000 from $180,000 to $440,000 other than the two thresholds, the maximum is {pl_max}. Before the change $350,000 looked like a round amount ({x2(new['before']['ratio'])}); after, it is above all of them (<a href="#placebo">see every amount</a>).</p>
<p><strong>Exact amounts.</strong> {n(old['before']['exact'])} awards were exactly $250,000 before and {n(new['after']['exact'])} exactly $350,000 after. Leaving exact amounts out, the $250,000 range goes from {x2(old['before']['ratio_not_exact'])} to {x2(old['after']['ratio_not_exact'])} and the $350,000 range from {x2(new['before']['ratio_not_exact'])} to {x2(new['after']['ratio_not_exact'])}.</p>
<p><strong>Recorded procedures.</strong> If buyers used the new room, awards from $250,000.01 to $350,000 should more often be recorded as simplified acquisitions. They were: {pct(mid[0]['share'])} before and {pct(mid[1]['share'])} after. Awards below $250,000 and above $350,000 changed little ({pct(sp['before']['150000-250000']['share'])} to {pct(sp['after']['150000-250000']['share'])}, and {pct(sp['before']['350000-450000']['share'])} to {pct(sp['after']['350000-450000']['share'])}).</p>
<p><strong>The government shutdown.</strong> The government shutdown (a lapse in funding) ran from 1 October to 11 November 2025, and most agencies shut down most activities (<a href="{CRS_URL}">Congressional Research Service</a>). Leaving out October and November 2025, the after ratios are {x2(lapse['250000']['ratio'])} at $250,000 and {x2(lapse['350000']['ratio'])} at $350,000.</p>
<p><strong>Potential value.</strong> Using the base award’s value with all options instead of the obligated amount gives {x2(opt['before']['250000']['ratio'])} → {x2(opt['after']['250000']['ratio'])} at $250,000 and {x2(opt['before']['350000']['ratio'])} → {x2(opt['after']['350000']['ratio'])} at $350,000.</p>
<details><summary>By kind of award</summary>{table(['Kind', 'Just under $250,000', 'Just under $350,000', 'New awards, before / after'], type_rows)}<p class="small">Times the baseline, before → after. Purchase orders and definitive contracts are awarded directly; delivery orders and BPA calls are placed under an existing contract or blanket purchase agreement (a standing arrangement to buy from a supplier), where other ordering rules apply. Small counts make the definitive-contract and BPA rows noisy.</p></details>
<details id="placebo"><summary>Every multiple of $10,000 from $180,000 to $440,000</summary>{table(['Amount', 'Before', 'After'], placebo_rows)}<p class="small">The same ratio at each amount. Before the change $250,000 was the largest; after, $350,000 is the largest and $250,000 the second.</p></details>
<details><summary>Exact round amounts</summary>{table(['Amount', 'Exactly, before', 'Exactly, after', 'Ratio without exact amounts'], exact_rows)}</details>
<details><summary>Awards recorded as simplified acquisitions</summary>{table(['Amount', 'Before', 'After'], sol_rows)}<p class="small">Share of new awards whose solicitation procedure is coded SP1 (simplified acquisition). Orders under existing contracts usually carry other codes, which keeps every share well under half.</p></details>
<details><summary>The rule and when it changed</summary><p>The final rule {e(rule['citation'])} (<a href="{FR_URL}">Federal Register document {e(rule['document_number'])}</a>; Federal Acquisition Circular {e(q['case'].removeprefix('FAC '))}), published {long_date(rule['publication_date'])}, states: “{e(q['change'])}” Its amended definition at FAR 2.101 reads “{e(q['definition'])}” followed by higher amounts for contingency operations and defense against attack, which this check does not separate. Effective date: {long_date(rule['effective_on'])}. The adjustment is required by 41 U.S.C. 1908; the threshold itself is defined at 41 U.S.C. 134 (not re-read for this page). The same rule raised the micro-purchase threshold from $10,000 to $15,000 and the ceiling for simplified procedures for certain commercial products and services from $7.5 million to $9 million.</p><p>The rule’s own estimate, from the Federal Procurement Data System, is that about 5,150 more contract actions a year (2 percent) would fall at or under the new threshold.</p></details>
<details><summary>Method, limits and sources</summary><p>The design (amount ranges, baseline, periods, the test and the controls) was written into <a href="https://github.com/pranava0x0/sciencesleuth/blob/main/scripts/federal_sat.py">the analysis script</a> before any count was computed.</p><ul>
<li>Data: USAspending prime transaction downloads (<code>/api/v2/download/transactions/</code>, no key), one per calendar month from October 2023 to August 2026, contract types A to D, plus the four half-month checks below: {files} downloads and {n(pop['requests']['total'])} requests, each logged with its URL and body in the frozen inputs. Recipient fields were not requested.</li>
<li>Narrowing: a full month holds about half a million contract transactions, mostly modifications. To keep the volume reasonable, each month was requested only for awards whose current total obligation is $50,000 to $20 million, the award-total filter the API offers. An award whose total later grew past $20 million or fell under $50,000 is missing. For March 2024 and March 2026 we also downloaded every transaction: the filter kept {pct(fc['2024-03']['share'])} and {pct(fc['2026-03']['share'])} of base awards from $150,000.01 to $450,000, {fc['2024-03']['under_old'][1]} of {fc['2024-03']['under_old'][0]} and {fc['2026-03']['under_old'][1]} of {fc['2026-03']['under_old'][0]} just under $250,000, and {fc['2024-03']['under_new'][1]} of {fc['2024-03']['under_new'][0]} and {fc['2026-03']['under_new'][1]} of {fc['2026-03']['under_new'][0]} just under $350,000.</li>
<li>Unit: new awards only, the transaction with modification number 0. Award types: orders under blanket purchase agreements (BPA calls, A), purchase orders (B), delivery orders (C), definitive contracts (D). Amount: the obligation on that first action, in $2,500 ranges that include their upper edge, from $150,000.01 to $450,000. {n(d['awards']['before'])} awards before and {n(d['awards']['after'])} after fall in that span.</li>
<li>Test: the change in times-the-baseline at $350,000 and at $250,000. The pile counts as moved only if the first rises and the second falls with 95% intervals that exclude zero, and the rise at $350,000 is larger than the change at $200,000, $300,000 and $400,000. {'All three held.' if mv['all'] else 'Not all three held.'}</li>
<li>Intervals resample agency-by-month groups (all new awards from one awarding sub-agency, for example one military department, in one month) with replacement, separately in each period: {n(d['clusters']['before'])} before and {n(d['clusters']['after'])} after, {d['design']['draws']:,} draws, seed {d['design']['seed']}.</li>
<li>Periods: the after period stops at August 2026 because Defense Department awards are published about 90 days after they are made. Eleven months is short; Carril found that fiscal year 2011, the first under the $150,000 threshold, was a transition year.</li>
<li>Other changes in the same window: the 2025 government shutdown; the micro-purchase and commercial-procedure changes in the same rule; and the rewrite of the Federal Acquisition Regulation under Executive Order 14275, which agencies adopted by class deviation at different dates (the <a href="{RFO_DOD}">Defense Department’s Part 13 deviation</a> took effect on 1 February 2026; <a href="{RFO_PAGE}">model text</a>). We did not test whether those changes affect awards near $250,000 or $350,000.</li>
<li>Agencies can apply higher thresholds for contingency operations; those awards are counted with the rest. USAspending data are agency reports and change as agencies correct them; the counts describe the downloads of {long_date(d['retrieved'])}.</li>
</ul><p>This page was drafted with an AI assistant (Claude). Every figure on it is computed by the reproduction script from the frozen inputs, not typed by hand.</p><p><a href="data/federal-sat.json">Results file</a> · <a href="https://github.com/pranava0x0/sciencesleuth/tree/main/data/evidence/federal-sat">Frozen inputs</a> · <a href="https://github.com/pranava0x0/sciencesleuth/blob/main/scripts/federal_sat.py">Reproduction code</a> · <a href="https://github.com/pranava0x0/sciencesleuth/blob/main/scripts/federal_sat_fetch.py">Download code</a></p></details>
<p><a href="./">← All investigations</a></p>
</main><footer><a href="./">Science Sleuth</a><span>Data checked {long_date(d['retrieved'])}</span></footer><script src="navigation.js?v=1"></script></body></html>
'''
    return head + body


def main():
    if '--freeze' in sys.argv:
        freeze()
    d = analyze()
    (DOCS / 'data/federal-sat.json').write_text(json.dumps(d, indent=1, ensure_ascii=False) + '\n')
    (DOCS / 'assets/federal-sat.svg').write_text(chart(d, True))
    (DOCS / 'assets/federal-sat-mobile.svg').write_text(chart(d, False))
    (DOCS / 'federal-sat.html').write_text(page(d))
    for x in d['thresholds']:
        print(x['amount'], 'before', x['before']['under'], x['before']['ratio'], 'after', x['after']['under'], x['after']['ratio'], 'change', x['change'], x['ci'])
    print('moved', d['moved'])


if __name__ == '__main__':
    main()
