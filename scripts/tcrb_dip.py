#!/usr/bin/env python3
"""Do Harvard plates alone show T Coronae Borealis fading in the year before its February 1946 eruption?

A reproduction of a published result (Schaefer 2023, MNRAS; arXiv:2303.04933), using only the
DASCH DR7 automated plate photometry. Builds docs/data/tcrb-dip.json, two chart SVGs and
docs/tcrb-dip.html from the compact inputs kept in data/evidence/tcrb-dip/.

    python3 scripts/tcrb_dip_fetch.py          # save dated raw API responses (not committed)
    python3 scripts/tcrb_dip.py --freeze       # raw responses -> compact frozen inputs
    python3 scripts/tcrb_dip.py                # frozen inputs -> results, charts and page

Python standard library only. The design below was fixed before any T CrB or comparison-star
magnitude was read, and every setting is printed on the page.
"""
import csv
import hashlib
import html
import io
import json
import math
import os
import sys
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW = Path(os.environ.get('SLEUTH_RAW', ROOT / 'data/raw/new')) / 'tcrb-dip'
EVID = ROOT / 'data/evidence/tcrb-dip'
DOCS = ROOT / 'docs'
RETRIEVED = '2026-12-22'

# ---------------------------------------------------------------- design (fixed in advance)
RA, DEC = 239.87567, 25.92017        # T CrB, J2000 (the APASS position DASCH uses)
CATALOG_RADIUS = 2400                # arcsec; reference-catalogue search (the public API refuses 3600)
# Comparison stars: chosen from the APASS reference catalogue alone, before any lightcurve is read.
COMP_MAG = (10.0, 12.0)              # APASS B range; T CrB's published B in 1941-1946 spans 10.3-11.7
COMP_MIN_COLOR = 0.8                 # B-V at least this red (T CrB: 1.32 in the catalogue)
COMP_SEP = (120, 2400)               # arcsec from T CrB: no blends, same part of each plate
COMP_MIN_MATCHES = 1000              # catalogue entries with a long DASCH lightcurve
N_COMP = 8                           # nearest qualifying stars
# Amendment made from the catalogue alone, before any lightcurve was downloaded: the first rule
# also required v_flag = 0 within 1200 arcsec. DASCH sets that ad-hoc "uncertain magnitude" flag on
# 669 of the 688 catalogue stars there, which left no comparison star, so the flag requirement was
# dropped and the radius widened from 1200 to 2400 arcsec (the largest the public API accepts in
# round numbers tried: 3600 is refused). Four stars meet the amended rule, so four are used.
FIRST_RULE = dict(radius_arcsec=1200, v_flag=0, catalogue_stars=688, v_flag_set=669, qualifying=0)

ERUPTION_JD = 2431860.0              # 1946 eruption peak, 8 February 1946 (JD 2431860.0 = 1946.105, Schaefer 2023)
HALF = 113.7843                      # days; half the 227.5687-d orbit = one ellipsoidal cycle (Schaefer 2023)
END_GAP = 1.0                        # days; plates within a day of the peak are left out

# Windows are whole numbers of ellipsoidal cycles counted back from the eruption, so the
# orbital (ellipsoidal) modulation averages out within each 113.78-day bin.
WINDOWS = {
    'baseline': (10, 4),             # 1942-12-28 to 1944-11-10: Schaefer's slow-fading high state ("10.7 in 1944")
    'dip': (3, 0),                   # 1945-03-04 to the eruption: "about a year" (Schaefer 2023; Merc 2025; Luna 2026)
    'dip_six_months': (2, 0),        # 1945-06-25 to the eruption: Pei et al. 2026 "about six months" (sensitivity)
    'early_baseline': (18, 12),      # 1940-07-01 to 1942-05-15: before Schaefer's table start of the dip, 1942.5 (sensitivity)
}
MIN_PER_BIN = 3                      # accepted plates needed for a bin mean
MIN_DIP_PLATES = 5                   # fewer accepted plates in the dip window: no test
THRESHOLD = 0.30                     # mag; the fade must be at least this large ...
Z_ONE_SIDED = 1.645                  # ... at the one-sided 95% lower bound

# Quality cuts on each detection (DASCH DR7 lightcurve reduction guide; daschlab AFlags, 1-based bit numbers)
AFLAG_BITS = {7: 'high background', 12: 'large isophotal RMS', 13: 'large local smoothing RMS',
              14: 'close to the plate limit', 16: 'spatial bin with unmeasured drad', 26: 'suspected plate defect'}
STANDARD_AFLAGS = (7, 12, 13, 14, 16)  # the daschlab standard rejections; 26 is our addition
MAX_SEP = 15.0                       # arcsec between fitted and catalogue position (guide, step 4)
MAX_RMS = 0.5                        # mag; larger or missing calibration uncertainty is rejected
# Plate series by spatial resolution (daschlab series table): meteor series are rejected (guide, step 7),
# as are series exposed through red or yellow filters (guide, step 8). Series not in the table are rejected.
METEOR = {'ad', 'ai', 'al', 'bi', 'darnor', 'darsou', 'fa', 'ka', 'kb', 'ke', 'kf', 'kg', 'kge', 'kh', 'meteor', 'pz'}
NON_BLUE = {'dnr', 'dny', 'dsr', 'dsy'}
KNOWN = METEOR | NON_BLUE | {
    'a', 'ab', 'ac', 'aco', 'adh', 'ak', 'am', 'an', 'ax', 'ay', 'ayroe', 'b', 'bc', 'bm', 'bo', 'br', 'c', 'ca', 'ctio',
    'dnb', 'dsb', 'ee', 'er', 'h', 'hale', 'i', 'ir', 'j', 'jdar', 'kc', 'kd', 'lwla', 'm', 'ma', 'mb', 'mc', 'md',
    'me', 'mf', 'na', 'pas', 'poss', 'r', 'rb', 'rh', 'rl', 'ro', 's', 'sb', 'sh', 'x', 'y', 'yb'}
SPAN = (2429000.0, 2432200.0)        # 1940-01 to 1947-01: the rows frozen for the chart and the test


# ---------------------------------------------------------------- helpers shared with the fetch script

def read_csv_json(path):
    """DASCH API answers are JSON lists of CSV lines."""
    return list(csv.DictReader(io.StringIO('\n'.join(json.loads(Path(path).read_text())))))


def sep_arcsec(ra1, dec1, ra2, dec2):
    d = math.radians
    c = (math.sin(d(dec1)) * math.sin(d(dec2)) + math.cos(d(dec1)) * math.cos(d(dec2)) * math.cos(d(ra1 - ra2)))
    return math.degrees(math.acos(max(-1.0, min(1.0, c)))) * 3600


def find_target(rows):
    best = min(rows, key=lambda r: sep_arcsec(RA, DEC, float(r['ra_deg']), float(r['dec_deg'])))
    assert sep_arcsec(RA, DEC, float(best['ra_deg']), float(best['dec_deg'])) < 2, best
    return best


def comp_ok(r):
    try:
        mag, color = float(r['stdmag']), float(r['color'])
    except ValueError:
        return False
    s = sep_arcsec(RA, DEC, float(r['ra_deg']), float(r['dec_deg']))
    return (COMP_MAG[0] <= mag <= COMP_MAG[1] and color >= COMP_MIN_COLOR and COMP_SEP[0] <= s <= COMP_SEP[1]
            and r['mag_flag'] == '0' and r['class'] == '0'
            and int(r['num_matches'] or 0) >= COMP_MIN_MATCHES)


def choose_comparisons(rows):
    ok = [r for r in rows if comp_ok(r)]
    ok.sort(key=lambda r: (sep_arcsec(RA, DEC, float(r['ra_deg']), float(r['dec_deg'])), r['ref_number']))
    return ok[:N_COMP]


# ---------------------------------------------------------------- freeze: raw responses -> compact inputs

KEEP_COLS = ('date_jd', 'series', 'plate_number', 'exposure_number', 'limiting_mag_local', 'magcal_magdep',
             'magcal_local_rms', 'aflags', 'reject_flag', 'ra_deg', 'dec_deg')


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def latest_raw():
    folders = sorted(p for p in RAW.iterdir() if p.is_dir() and (p / 'manifest.json').exists())
    if not folders:
        sys.exit('no raw folder under %s; run scripts/tcrb_dip_fetch.py first' % RAW)
    return folders[-1]


def compact_rows(rows):
    out = []
    for r in rows:
        if not r['date_jd'] or not SPAN[0] <= float(r['date_jd']) < SPAN[1]:
            continue
        out.append([r[c] for c in KEEP_COLS])
    out.sort(key=lambda x: (float(x[0]), x[1], x[2], x[3]))
    return out


def freeze():
    folder = latest_raw()
    manifest = json.loads((folder / 'manifest.json').read_text())
    for name, m in manifest.items():  # the frozen inputs are only as good as the saved responses
        assert sha256(folder / name) == m['sha256'], name
    cat = read_csv_json(folder / ('catalog-r%d.json' % CATALOG_RADIUS))
    target = find_target(cat)
    comps = choose_comparisons(cat)
    first = read_csv_json(folder / ('catalog-r%d.json' % FIRST_RULE['radius_arcsec']))
    assert len(first) == FIRST_RULE['catalogue_stars'] and sum(r['v_flag'] == '1' for r in first) == FIRST_RULE['v_flag_set']
    assert not [r for r in first if comp_ok(r) and r['v_flag'] == '0' and sep_arcsec(RA, DEC, float(r['ra_deg']), float(r['dec_deg'])) <= 1200]
    stars = []
    for role, r in [('target', target)] + [('comparison', c) for c in comps]:
        name = 'lc-target.json' if role == 'target' else 'lc-%s.json' % r['ref_number']
        rows = read_csv_json(folder / name)
        stars.append(dict(role=role, ref_text=r['ref_text'], ref_number=r['ref_number'], gsc_bin_index=r['gsc_bin_index'],
                          ra=float(r['ra_deg']), dec=float(r['dec_deg']), apass_b=float(r['stdmag']), apass_bv=float(r['color']),
                          sep_arcsec=round(sep_arcsec(RA, DEC, float(r['ra_deg']), float(r['dec_deg'])), 1),
                          dr7_rows=len(rows), dr7_detections=sum(1 for x in rows if x['magcal_magdep']),
                          columns=list(KEEP_COLS), rows=compact_rows(rows)))
    EVID.mkdir(parents=True, exist_ok=True)
    (EVID / 'lightcurves.json').write_text(json.dumps(stars, separators=(',', ':')) + '\n')
    qualifying = [r for r in cat if comp_ok(r)]
    neighbours = sorted([round(sep_arcsec(RA, DEC, float(r['ra_deg']), float(r['dec_deg'])), 1), r['ref_text'], float(r['stdmag'])]
                        for r in cat if r is not target and sep_arcsec(RA, DEC, float(r['ra_deg']), float(r['dec_deg'])) < 120)
    (EVID / 'sources.json').write_text(json.dumps(dict(
        raw_folder='data/raw/new/tcrb-dip/' + folder.name, manifest=manifest,
        catalogue=dict(radius_arcsec=CATALOG_RADIUS, stars=len(cat), qualifying=len(qualifying),
                       neighbours_within_120_arcsec=neighbours),
        first_rule=FIRST_RULE), indent=1, sort_keys=True) + '\n')
    print('froze', len(stars), 'lightcurves from', folder)


# ---------------------------------------------------------------- analysis (standard library, frozen inputs only)

def load_evidence():
    stars = json.loads((EVID / 'lightcurves.json').read_text())
    for s in stars:
        s['points'] = [dict(zip(s['columns'], r)) for r in s['rows']]
    return dict(stars=stars, sources=json.loads((EVID / 'sources.json').read_text()))


def plate_key(r):
    return (r['series'], r['plate_number'], r['exposure_number'])


def aflag_hits(aflags, bits):
    a = int(aflags or 0)
    return [b for b in bits if a & (1 << (b - 1))]


def judge(r, star, keep_close=False, keep_meteor=False):
    """Reasons a row is not used ([] means accepted). Non-detections are reported separately."""
    why = []
    s = r['series']
    if s not in KNOWN:
        why.append('series not in the plate-series table')
    elif s in METEOR and not keep_meteor:
        why.append('meteor-series plate (low resolution)')
    elif s in NON_BLUE:
        why.append('red or yellow series')
    if not r['magcal_magdep']:
        return why + ['not detected']
    bits = [b for b in AFLAG_BITS if not (keep_close and b == 14)]
    for b in aflag_hits(r['aflags'], bits):
        why.append('flag: ' + AFLAG_BITS[b])
    if int(r['reject_flag'] or 0):
        why.append('local calibration bin rejected')
    if not r['magcal_local_rms'] or float(r['magcal_local_rms']) > MAX_RMS:
        why.append('calibration uncertainty missing or above %.1f mag' % MAX_RMS)
    if not r['ra_deg'] or sep_arcsec(star['ra'], star['dec'], float(r['ra_deg']), float(r['dec_deg'])) > MAX_SEP:
        why.append('fitted position more than %g arcsec from the catalogue' % MAX_SEP)
    return why


def accepted(star, **kw):
    return {plate_key(r): (float(r['date_jd']), float(r['magcal_magdep'])) for r in star['points'] if not judge(r, star, **kw)}


def window_bounds(name):
    a, b = WINDOWS[name]
    return ERUPTION_JD - a * HALF, ERUPTION_JD - b * HALF - (END_GAP if b == 0 else 0)


def bin_of(jd):
    return int(math.floor((ERUPTION_JD - jd) / HALF))


def binned(points, name):
    """{bin: [mags]} for points (jd, mag) inside a window; bin 0 ends at the eruption."""
    lo, hi = window_bounds(name)
    out = {}
    for jd, m in points:
        if lo <= jd < hi:
            out.setdefault(bin_of(jd), []).append(m)
    return out


def mean(xs):
    return sum(xs) / len(xs)


def median(xs):
    xs = sorted(xs)
    n = len(xs)
    return xs[n // 2] if n % 2 else (xs[n // 2 - 1] + xs[n // 2]) / 2


def robust_sd(xs):
    m = median(xs)
    return 1.4826 * median([abs(x - m) for x in xs])


def level(points, name):
    bins = {k: v for k, v in binned(points, name).items() if len(v) >= MIN_PER_BIN}
    if not bins:
        return None
    lo, hi = window_bounds(name)
    dates = [jd for jd, _ in points if lo <= jd < hi and bin_of(jd) in bins]  # only the plates that enter the average
    return dict(first_plate=jd_date(min(dates)).isoformat(), last_plate=jd_date(max(dates)).isoformat(), level=mean([mean(v) for v in bins.values()]), bins=len(bins), plates=sum(len(v) for v in bins.values()),
                plates_in_window=sum(len(v) for v in binned(points, name).values()), counts=[len(bins[k]) for k in sorted(bins)])


def level_var(lv_counts, sigma):
    k = len(lv_counts)
    return sigma ** 2 * sum(1 / n for n in lv_counts) / k ** 2


def within_bin_scatter(points, names):
    res = []
    for name in names:
        for v in binned(points, name).values():
            if len(v) >= MIN_PER_BIN:
                m = mean(v)
                res += [x - m for x in v]
    return robust_sd(res) if len(res) >= 5 else None


def compare(stars, dip='dip', base='baseline', **kw):
    target = stars[0]
    tacc = accepted(target, **kw)
    tpts = list(tacc.values())
    d, b = level(tpts, dip), level(tpts, base)
    comps = []
    for c in stars[1:]:
        cacc = accepted(c, **kw)
        same = [cacc[k] for k in tacc if k in cacc]  # the comparison star on T CrB's own accepted plates
        cd, cb = level(same, dip), level(same, base)
        comps.append(dict(ref_text=c['ref_text'], apass_b=c['apass_b'], apass_bv=c['apass_bv'], sep_arcmin=round(c['sep_arcsec'] / 60, 1),
                          shared_plates=len(same), delta=(cd['level'] - cb['level']) if cd and cb else None,
                          dip_plates=cd['plates'] if cd else 0, base_plates=cb['plates'] if cb else 0,
                          scatter=within_bin_scatter(same, (dip, base))))
    out = dict(dip_window=dip, baseline_window=base, dip=d, baseline=b, comparisons=comps,
               accepted_plates=len(tacc))
    if not d or not b:
        out.update(delta=None, verdict='no test: a window has no bin with %d plates' % MIN_PER_BIN)
        return out
    cdel = [c['delta'] for c in comps if c['delta'] is not None]
    cscat = [c['scatter'] for c in comps if c['scatter'] is not None]
    tscat = within_bin_scatter(tpts, (dip, base))
    sigma_point = max([median(cscat)] + ([tscat] if tscat else []))
    sigma = math.sqrt(level_var(d['counts'], sigma_point) + level_var(b['counts'], sigma_point))
    delta = d['level'] - b['level']
    cmed = median(cdel)
    spread = math.sqrt(sum((x - mean(cdel)) ** 2 for x in cdel) / (len(cdel) - 1)) if len(cdel) > 1 else 0.0
    sigma_diff = math.sqrt(sigma ** 2 + spread ** 2 / len(cdel))
    lower, lower_diff = delta - Z_ONE_SIDED * sigma, (delta - cmed) - Z_ONE_SIDED * sigma_diff
    enough = d['plates'] >= MIN_DIP_PLATES and d['bins'] >= 2 and b['bins'] >= 3
    if not enough:
        verdict = 'no test: too few plates'
    elif lower >= THRESHOLD and lower_diff >= THRESHOLD:
        verdict = 'fade'
    elif delta + Z_ONE_SIDED * sigma < THRESHOLD:
        verdict = 'no fade'
    else:
        verdict = 'inconclusive'
    out.update(delta=delta, sigma=sigma, sigma_point=sigma_point, target_scatter=tscat, comparison_scatter_median=median(cscat),
               lower95=lower, comparison_delta_median=cmed, comparison_delta_max_abs=max(abs(x) for x in cdel),
               comparisons_at_threshold=sum(abs(x) >= THRESHOLD for x in cdel),
               differential=delta - cmed, sigma_differential=sigma_diff, lower95_differential=lower_diff, verdict=verdict)
    return out


def upper_limits(star, base_level):
    """Non-detections on usable series, by window: how many plates were deep enough to have shown the star."""
    out = {}
    for name in ('baseline', 'dip'):
        lo, hi = window_bounds(name)
        rows = [r for r in star['points'] if lo <= float(r['date_jd']) < hi and not r['magcal_magdep']
                and judge(r, star) == ['not detected'] and r['limiting_mag_local']]
        deep = [r for r in rows if float(r['limiting_mag_local']) > base_level]
        out[name] = dict(non_detections=len(rows), deeper_than_baseline_level=len(deep),
                         deepest_limit=max((float(r['limiting_mag_local']) for r in rows), default=None))
    return out


def rejection_counts(star, name):
    lo, hi = window_bounds(name)
    counts, total = {}, 0
    for r in star['points']:
        if lo <= float(r['date_jd']) < hi:
            total += 1
            why = judge(r, star)
            for w in why[:1]:
                counts[w] = counts.get(w, 0) + 1
    return dict(rows=total, accepted=total - sum(counts.values()), first_reason=dict(sorted(counts.items(), key=lambda x: -x[1])))


def jd_date(jd):
    return date(2000, 1, 1) + timedelta(days=jd - 2451544.5)


def jd_year(jd):
    d = jd_date(jd)
    start = date(d.year, 1, 1)
    return d.year + (d - start).days / (date(d.year + 1, 1, 1) - start).days


def bin_table(stars):
    target = stars[0]
    tacc = accepted(target)
    comp_acc = [accepted(c) for c in stars[1:]]
    # each comparison star's own baseline level on T CrB's plates, so a bin value is its change since then
    comp_base = [level([ca[k] for k in tacc if k in ca], 'baseline') for ca in comp_acc]
    out = []
    for k in range(18, -1, -1):
        lo, hi = ERUPTION_JD - (k + 1) * HALF, ERUPTION_JD - k * HALF - (END_GAP if k == 0 else 0)
        keys = [key for key, (jd, _) in tacc.items() if lo <= jd < hi]
        if not keys:
            out.append(dict(bin=k, start=jd_date(lo).isoformat(), end=jd_date(hi).isoformat(), plates=0))
            continue
        mags = [tacc[key][1] for key in keys]
        changes = []
        for ca, cb in zip(comp_acc, comp_base):
            vals = [ca[key][1] for key in keys if key in ca]
            if vals and cb:
                changes.append(mean(vals) - cb['level'])
        out.append(dict(bin=k, start=jd_date(lo).isoformat(), end=jd_date(hi).isoformat(), plates=len(mags),
                        mean=mean(mags), first_plate=jd_date(min(tacc[key][0] for key in keys)).isoformat(), mid_jd=(lo + hi) / 2, used=len(mags) >= MIN_PER_BIN,
                        comparison_change_median=median(changes) if changes else None))
    return out


PUBLISHED = dict(
    schaefer_1944_b=10.7, schaefer_1941_b=10.3, schaefer_dip_b=11.7, schaefer_fade=1.0, schaefer_dasch_error=0.35,
    schaefer_hand_error=0.15, schaefer_dasch_count=354, schaefer_table_dip=(1942.5, 1946.103))


def results(ev):
    stars = ev['stars']
    target = stars[0]
    main = compare(stars)
    sens = dict(six_months=compare(stars, dip='dip_six_months'),
                early_baseline=compare(stars, base='early_baseline'),
                keep_close_to_limit=compare(stars, keep_close=True),
                keep_meteor_plates=compare(stars, keep_meteor=True))
    bins = bin_table(stars)
    last = next(b for b in bins if b['bin'] == 0)
    pub = dict(PUBLISHED)
    cmp = dict(baseline_minus_1944=main['baseline']['level'] - pub['schaefer_1944_b'],
               last_bin_minus_dip_b=(last['mean'] - pub['schaefer_dip_b']) if last['plates'] else None,
               delta_minus_published_fade=main['delta'] - pub['schaefer_fade'])
    return dict(main=main, sensitivity=sens, bins=bins, published=pub, published_comparison=cmp,
                upper_limits=upper_limits(target, main['baseline']['level']),
                rejections={n: rejection_counts(target, n) for n in ('baseline', 'dip')},
                windows={n: dict(start=jd_date(window_bounds(n)[0]).isoformat(), end=jd_date(window_bounds(n)[1]).isoformat(),
                                 half_orbits=WINDOWS[n][0] - WINDOWS[n][1]) for n in WINDOWS},
                target=dict(ref_text=target['ref_text'], apass_b=target['apass_b'], apass_bv=target['apass_bv'],
                            dr7_rows=target['dr7_rows'], dr7_detections=target['dr7_detections']),
                comparison_stars=[dict(ref_text=c['ref_text'], apass_b=c['apass_b'], apass_bv=c['apass_bv'],
                                       sep_arcmin=round(c['sep_arcsec'] / 60, 1)) for c in stars[1:]])


# ---------------------------------------------------------------- chart (dependency-free SVG)

C_INK, C_GREY, C_GREEN, C_RUST, C_BG, C_LINE = '#202822', '#5b625d', '#275441', '#a3472a', '#fafbf9', '#d4d7d2'
C_DOT, C_BASE, C_DIP = '#8a948c', '#e2ebe5', '#f4e4dc'


def year_jd(y):
    d = date(int(y), 1, 1) + timedelta(days=(y - int(y)) * 365.25)
    return 2451544.5 + (d - date(2000, 1, 1)).days


def chart(res, ev, wide):
    # The phone chart is 280 units wide so its text renders at 12px or more in the 280px column of a 320px phone.
    w, h = (720, 520) if wide else (280, 606)
    left, right, top = (58, 18, 78) if wide else (40, 8, 72)
    up_h, gap, low_h = (250, 46, 64) if wide else (300, 50, 64)
    x0, x1 = year_jd(1940.0), year_jd(1946.3)
    m0, m1 = 9.4, 12.0
    c0, c1 = -0.4, 0.4
    px = lambda jd: left + (jd - x0) / (x1 - x0) * (w - left - right)
    py = lambda m: top + (m - m0) / (m1 - m0) * up_h
    lt = top + up_h + gap
    pc = lambda c: lt + (c - c0) / (c1 - c0) * low_h
    main = res['main']
    g = []
    for name, fill in (('baseline', C_BASE), ('dip', C_DIP)):
        lo, hi = window_bounds(name)
        g.append('<rect x="%.1f" y="%d" width="%.1f" height="%d" fill="%s"/>' % (px(lo), top, px(hi) - px(lo), up_h, fill))
        g.append('<rect x="%.1f" y="%.1f" width="%.1f" height="%d" fill="%s"/>' % (px(lo), lt, px(hi) - px(lo), low_h, fill))
    lo, hi = window_bounds('baseline')
    g.append('<text x="%.1f" y="%d" font-size="12" fill="%s" text-anchor="middle">Baseline</text>' % ((px(lo) + px(hi)) / 2, top - 6, C_GREEN))
    lo, hi = window_bounds('dip')
    g.append('<text x="%.1f" y="%d" font-size="12" fill="%s" text-anchor="middle">Dip</text>' % ((px(lo) + px(hi)) / 2, top - 6, C_RUST))
    for m in (9.5, 10.0, 10.5, 11.0, 11.5, 12.0):
        g.append('<path d="M%d %.1fH%d" stroke="%s"/><text x="%d" y="%.1f" text-anchor="end" font-size="12">%.1f</text>'
                 % (left, py(m), w - right, C_LINE, left - 5, py(m) + 4, m))
    for c in (-0.4, 0.0, 0.4):
        g.append('<path d="M%d %.1fH%d" stroke="%s"%s/><text x="%d" y="%.1f" text-anchor="end" font-size="12">%s</text>'
                 % (left, pc(c), w - right, C_GREY if c == 0 else C_LINE, '' if c == 0 else '', left - 5, pc(c) + 4, signed(c, 1)))
    for y in range(1940, 1947):
        if not wide and not y % 2:      # odd years on phones, so 1940 does not run into the +0.4 label
            continue
        g.append('<text x="%.1f" y="%.1f" text-anchor="middle" font-size="12">%d</text>' % (px(year_jd(y)), lt + low_h + (22 if wide else 18), y))
        g.append('<path d="M%.1f %dV%.1f" stroke="%s"/>' % (px(year_jd(y)), lt + low_h, lt + low_h + 5, C_GREY))
    # eruption
    ex = px(ERUPTION_JD)
    g.append('<path d="M%.1f %dV%.1f" stroke="%s" stroke-width="1.5"/>' % (ex, top, lt + low_h, C_INK))
    g.append('<text x="%.1f" y="%d" font-size="12" text-anchor="end">Eruption, 8 Feb 1946</text>' % (ex - 4, top + up_h - 8))
    # plates
    star = ev['stars'][0]
    acc = accepted(star)
    for jd, m in sorted(acc.values()):
        if x0 <= jd < ERUPTION_JD - END_GAP and m0 <= m <= m1:
            g.append('<circle cx="%.1f" cy="%.1f" r="2.3" fill="%s" fill-opacity="0.75"/>' % (px(jd), py(m), C_DOT))
    # window levels and threshold
    for name, col in (('baseline', C_GREEN), ('dip', C_RUST)):
        lo, hi = window_bounds(name)
        lv = main[name]['level']
        g.append('<path d="M%.1f %.1fH%.1f" stroke="%s" stroke-width="2"/>' % (px(lo), py(lv), px(hi), col))
    lo, hi = window_bounds('dip')
    thr = main['baseline']['level'] + THRESHOLD
    g.append('<path d="M%.1f %.1fH%.1f" stroke="%s" stroke-dasharray="4 3"/>' % (px(lo), py(thr), px(hi), C_RUST))
    # bin means and comparison change
    pts = []
    for b in res['bins']:
        if not b['plates']:
            continue
        x, y = px(b['mid_jd']), py(b['mean'])
        t = '%s to %s: %d plates, mean B %.2f' % (b['start'], b['end'], b['plates'], b['mean'])
        st = 'fill="%s"' % C_GREEN if b['used'] else 'fill="%s" stroke="%s" stroke-width="1.5"' % (C_BG, C_GREEN)
        g.append('<rect x="%.1f" y="%.1f" width="9" height="9" %s><title>%s</title></rect>' % (x - 4.5, y - 4.5, st, html.escape(t)))
        if b['used'] and b['comparison_change_median'] is not None:
            pts.append((x, pc(max(c0, min(c1, b['comparison_change_median']))), b))
    if pts:
        g.append('<path d="M%s" fill="none" stroke="%s" stroke-width="1.2"/>' % ('L'.join('%.1f %.1f' % (x, y) for x, y, _ in pts), C_GREY))
        for x, y, b in pts:
            g.append('<circle cx="%.1f" cy="%.1f" r="3.5" fill="%s"><title>%s</title></circle>'
                     % (x, y, C_GREY, html.escape('%s to %s: comparison stars %+.2f mag' % (b['start'], b['end'], b['comparison_change_median']))))
    g.append('<text x="%d" y="%.1f" font-size="12" fill="%s">%s</text>' % (left, lt - 8, C_GREY,
             'Comparison stars on the same plates: change from their baseline (mag)' if wide else 'Comparison stars, change (mag)'))
    # legend
    ly = lt + low_h + 50
    items = ([('square', 'Average of a 114-day bin (hollow: fewer than %d plates)' % MIN_PER_BIN)] if wide else
             [('square', '114-day average'), ('hollow', '114-day average, under %d plates' % MIN_PER_BIN)]) + \
        [('dot', 'One plate'), ('dash', 'Baseline + %.2f mag' % THRESHOLD)]
    lg = []
    if wide:
        xs = [left, left + 360, left + 460]
        for (kind, text), xx in zip(items, xs):
            lg.append(legend_mark(kind, xx + 6, ly - 4) + '<text x="%d" y="%d" font-size="12">%s</text>' % (xx + 18, ly, html.escape(text)))
    else:
        for i, (kind, text) in enumerate(items):
            lg.append(legend_mark(kind, 10, ly - 6 + i * 17) + '<text x="%d" y="%d" font-size="12">%s</text>' % (22, ly - 2 + i * 17, html.escape(text)))
    t1 = 'T Coronae Borealis on Harvard plates, 1940–1946'
    t2 = ('Automated blue magnitudes (DASCH); fainter plots lower. Fade: %.2f ± %.2f mag' % (main['delta'], main['sigma'])) if wide \
        else 'DASCH blue magnitude; fainter plots lower'
    desc = ('Blue magnitude of T Coronae Borealis on %d usable Harvard plates from 1940 to the February 1946 eruption, with 114-day averages. '
            'The average is %.2f on the baseline plates (%s to %s) and %.2f on the dip plates (%s to %s), '
            '%.2f magnitudes fainter. Comparison stars on the same plates change by at most %.2f.'
            % (sum(1 for jd, _ in acc.values() if x0 <= jd < ERUPTION_JD - END_GAP), main['baseline']['level'],
               short_date(main['baseline']['first_plate']), short_date(main['baseline']['last_plate']), main['dip']['level'],
               short_date(main['dip']['first_plate']), short_date(main['dip']['last_plate']), main['delta'], main['comparison_delta_max_abs']))
    return ('<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="0 0 %d %d" role="img" aria-labelledby="t d">\n'
            '<title id="t">%s</title>\n<desc id="d">%s</desc>\n<rect width="%d" height="%d" fill="%s"/>\n'
            '<g font-family="Arial, sans-serif" fill="%s">\n<text x="%d" y="28" font-size="%d">%s</text>\n'
            '<text x="%d" y="50" font-size="%d" fill="%s">%s</text>\n%s\n'
            '%s%s\n</g>\n</svg>\n') % (w, h, w, h, html.escape(t1), html.escape(desc), w, h, C_BG, C_INK, left if wide else 4, 19 if wide else 15,
                                     html.escape(t1 if wide else 'T CrB on Harvard plates, 1940–46'), left if wide else 4, 13 if wide else 12, C_GREY, html.escape(t2),
                                     ''.join(g),
                                     # phones: the subtitle names the axis; a rotated label would sit on the tick labels
                                     '<text transform="translate(14 %.1f) rotate(-90)" text-anchor="middle" font-size="13">Blue magnitude</text>\n' % (top + up_h / 2) if wide else '',
                                     ''.join(lg))


def legend_mark(kind, x, y):
    if kind == 'square':
        return '<rect x="%.1f" y="%.1f" width="9" height="9" fill="%s"/>' % (x - 4.5, y - 4.5, C_GREEN)
    if kind == 'hollow':
        return '<rect x="%.1f" y="%.1f" width="9" height="9" fill="%s" stroke="%s" stroke-width="1.5"/>' % (x - 4.5, y - 4.5, C_BG, C_GREEN)
    if kind == 'dot':
        return '<circle cx="%.1f" cy="%.1f" r="2.5" fill="%s"/>' % (x, y, C_DOT)
    return '<path d="M%.1f %.1fH%.1f" stroke="%s" stroke-dasharray="4 3"/>' % (x - 7, y, x + 7, C_RUST)


# ---------------------------------------------------------------- page

MONTHS = 'January February March April May June July August September October November December'.split()
VERDICT = {'fade': 'Passes', 'no fade': 'Fails', 'inconclusive': 'Inconclusive', 'no test: too few plates': 'No test'}
LINKS = dict(
    schaefer='https://arxiv.org/abs/2303.04933', merc='https://arxiv.org/abs/2504.20592',
    pei='https://arxiv.org/abs/2607.15245', luna='https://arxiv.org/abs/2601.16190',
    dasch='https://dasch.cfa.harvard.edu/dr7/', guide='https://dasch.cfa.harvard.edu/dr7/reduce-lightcurve/',
    api='https://dasch.cfa.harvard.edu/dr7/web-apis/', cite='https://dasch.cfa.harvard.edu/citing/',
    grindlay='https://doi.org/10.1017/S1743921312000166', ki='https://dasch.cfa.harvard.edu/dr7/ki/')
ACKNOWLEDGEMENT = ('This work has made use of data provided by Digital Access to a Sky Century @ Harvard (DASCH), which has been '
                   'partially supported by NSF grants AST-0407380, AST-0909073, and AST-1313370. Work on DASCH Data Release 7 '
                   'received support from the Smithsonian American Women’s History Initiative Pool.')


def long_date(iso):
    y, m, d = (int(x) for x in iso.split('-'))
    return '%d %s %d' % (d, MONTHS[m - 1], y)


def short_date(iso):
    y, m, d = (int(x) for x in iso.split('-'))
    return '%s %d' % (MONTHS[m - 1][:3], y)


def f2(x):
    return '%.2f' % x


def signed(x, nd=2):
    """Signed number with a true minus sign; values that round to zero print unsigned."""
    x = round(x, nd)
    return '%.*f' % (nd, 0) if x == 0 else ('%+.*f' % (nd, x)).replace('-', '−')


def sens_row(label, r):
    v = VERDICT.get(r['verdict'], r['verdict'])
    if r.get('delta') is None:
        return '<tr><td>%s</td><td>–</td><td>–</td><td>–</td><td>%s</td></tr>' % (label, v)
    return ('<tr><td>%s</td><td>%d / %d</td><td class="nowrap">%s ± %.2f</td><td>%.2f</td><td class="nowrap">%s</td></tr>'
            % (label, r['dip']['plates'], r['baseline']['plates'], signed(r['delta']), r['sigma'], r['comparison_delta_max_abs'], v))


def page(res, ev):
    m, s, w, pub, pc = res['main'], res['sensitivity'], res['windows'], res['published'], res['published_comparison']
    src = ev['sources']
    bins = res['bins']
    used = [b for b in bins if b.get('used')]
    in_year = lambda y: [b for b in used if y <= jd_year(b['mid_jd']) < y + 1]
    b41, b44 = in_year(1941), in_year(1944)
    last = next(b for b in bins if b['bin'] == 0)
    comps = m['comparisons']
    cmin, cmax = min(c['delta'] for c in comps), max(c['delta'] for c in comps)
    six = s['six_months']
    title = 'Do Harvard plates alone show T Coronae Borealis fading before its 1946 eruption?'
    desc = ('T Coronae Borealis was %.2f magnitudes fainter on Harvard plates from %s to %s than in 1943–44, before its February 1946 eruption. '
            'A reproduction of a published result.' % (m['delta'], short_date(m['dip']['first_plate']), short_date(m['dip']['last_plate'])))
    late = ('' if last.get('used') or not last['plates'] else
            'Only %d usable plate%s from the last 114 days before the eruption on 8 February 1946, too few to enter the average; it reads %s. '
            % (last['plates'], ' (%s) comes' % long_date(last['first_plate']) if last['plates'] == 1 else 's come', f2(last['mean'])))
    ratio = 10 ** (-0.4 * m['delta'])        # brightness ratio for a fade of delta magnitudes
    as_bright = 'about half as bright' if 0.4 <= ratio <= 0.6 else 'about %.0f%% as bright' % (100 * ratio)
    answer = ('<p>Yes. Astronomers measure brightness in magnitudes, where larger means fainter. On %d usable Harvard plates from %s to %s, '
              'T Coronae Borealis averaged blue magnitude %s. '
              'On %d plates from %s to %s it averaged %s. The difference is a fade of %s magnitudes (± %s): the star was %s. %s'
              'Before reading the data we required the fade to be at least %.2f magnitudes even at the low end of its 95%% range; that low end is %s. '
              'Four comparison stars measured on the same plates changed by %s to %s magnitudes over the same windows, so the fade '
              'is not a change in how the plates were calibrated. Published hand measurements put the fade at about one magnitude.</p>'
              % (m['dip']['plates'], long_date(m['dip']['first_plate']), long_date(m['dip']['last_plate']), f2(m['dip']['level']), m['baseline']['plates'],
                 long_date(m['baseline']['first_plate']), long_date(m['baseline']['last_plate']), f2(m['baseline']['level']), f2(m['delta']),
                 f2(m['sigma']), as_bright, late, THRESHOLD, f2(m['lower95']), signed(cmin), signed(cmax)))
    subject = ('<p>T Coronae Borealis (T CrB) is a recurrent nova: a white dwarf drawing gas from a red giant, which erupted in 1866 and '
               'again in February 1946. Before the 1946 eruption it faded for about a year. Astronomers now compare that fade with the star’s '
               'fading since 2023, to judge whether the next eruption is near. Harvard College Observatory photographed this part of the sky '
               'on glass plates throughout the 1940s, and its Digital Access to a Sky Century @ Harvard (DASCH) project has measured the '
               'star on each scanned plate by machine.</p>')
    repro = ('<p><strong>Reproduction, not a new finding.</strong> The fade before the 1946 eruption is published. '
             '<a href="%(schaefer)s">Schaefer (2023)</a> measured T CrB by hand on 896 Harvard plates and other archives, and reports '
             'that Leslie Peltier noticed the fade in 1945. <a href="%(merc)s">Merc and others (2025)</a> and <a href="%(pei)s">Pei and others '
             '(2026)</a> compare it with the fading since 2023. We repeated only the 1945 measurement, using the archive’s automated '
             'measurements alone and rules written down before reading them. We did not repeat the 2023 comparison.</p>' % LINKS)
    summary_rows = [
        ('Baseline: plates used, %s to %s' % (long_date(m['baseline']['first_plate']), long_date(m['baseline']['last_plate'])), m['baseline']['plates'], m['baseline']['bins'], f2(m['baseline']['level'])),
        ('Dip: plates used, %s to %s' % (long_date(m['dip']['first_plate']), long_date(m['dip']['last_plate'])), m['dip']['plates'], m['dip']['bins'], f2(m['dip']['level'])),
    ]
    tbl = ''.join('<tr><td>%s</td><td>%d</td><td>%d</td><td>%s</td></tr>' % r for r in summary_rows)
    tbl += '<tr><td><strong>Fade (dip minus baseline)</strong></td><td></td><td></td><td><strong>%s ± %s</strong></td></tr>' % (f2(m['delta']), f2(m['sigma']))
    tbl += '<tr><td>Same, minus the comparison stars’ median change</td><td></td><td></td><td>%s ± %s</td></tr>' % (f2(m['differential']), f2(m['sigma_differential']))
    comp_rows = ''.join('<tr><td>Star %d</td><td>%.2f</td><td>%.2f</td><td>%.1f′</td><td>%d / %d</td><td>%s</td></tr>'
                        % (i, c['apass_b'], c['apass_bv'], c['sep_arcmin'], c['dip_plates'], c['base_plates'], signed(c['delta']))
                        for i, c in enumerate(comps, 1))
    comp_ids = '; '.join('star %d is %s' % (i, html.escape(c['ref_text'])) for i, c in enumerate(comps, 1))
    yr = lambda bs: ', '.join('%s (%s–%s, %d plates)' % (f2(b['mean']), short_date(b['start']), short_date(b['end']), b['plates']) for b in bs)
    pub_rows = [
        ('High state in 1941', 'B = %.1f' % pub['schaefer_1941_b'], yr(b41)),
        ('High state in 1944', 'B = %.1f' % pub['schaefer_1944_b'], yr(b44)),
        ('Bottom of the dip, “just before” the eruption', 'B = %.1f' % pub['schaefer_dip_b'],
         '%s average of %d plates, %s–%s%s' % (f2(m['dip']['level']), m['dip']['plates'], short_date(m['dip']['first_plate']), short_date(m['dip']['last_plate']),
                                              ('; %d plate%s after that, at %s' % (last['plates'], '' if last['plates'] == 1 else 's', f2(last['mean'])))
                                              if last['plates'] and not last.get('used') else '')),
        ('Size of the fade', 'about %.1f (10.7 to 11.7)' % pub['schaefer_fade'], '%s ± %s' % (f2(m['delta']), f2(m['sigma']))),
        ('Start of the dip', '“Around the start of 1945” (Fig. 4); 1942.5 in his table of states', 'Not estimated; the dip window starts %s' % long_date(w['dip']['start'])),
        ('Error of one automated DASCH measurement of T CrB', '%.2f (hand measurements %.2f)' % (pub['schaefer_dasch_error'], pub['schaefer_hand_error']),
         '%s scatter within 114-day bins (includes the star’s own flicker); comparison stars %s' % (f2(m['target_scatter']), f2(m['comparison_scatter_median']))),
    ]
    pub_tbl = ''.join('<tr><td>%s</td><td>%s</td><td>%s</td></tr>' % (a, html.escape(b), html.escape(c)) for a, b, c in pub_rows)
    sens = ''.join([
        sens_row('Main test: dip from %s, baseline %s–%s' % (short_date(w['dip']['start']), short_date(w['baseline']['start']), short_date(w['baseline']['end'])), m),
        sens_row('Dip of about six months (Pei and others): from %s' % short_date(w['dip_six_months']['start']), six),
        sens_row('Earlier baseline, %s–%s, before Schaefer’s table start of the dip (1942.5)' % (short_date(w['early_baseline']['start']), short_date(w['early_baseline']['end'])), s['early_baseline']),
        sens_row('Keeping plates flagged “close to the plate limit”', s['keep_close_to_limit']),
        sens_row('Including low-resolution meteor-camera plates', s['keep_meteor_plates']),
    ])
    six_note = ('The six-month window holds %d usable plates, %d of them in one 114-day bin, which is under the %d-plate minimum, so the rule gives no test. '
                'Those %d plates average %s magnitudes fainter than the baseline.'
                % (six['dip']['plates_in_window'], six['dip']['plates'], MIN_DIP_PLATES, six['dip']['plates'], f2(six['delta'])))
    bin_rows = ''.join('<tr><td>%s – %s</td><td>%d</td><td>%s</td><td>%s</td></tr>'
                       % (b['start'], b['end'], b['plates'], f2(b['mean']) if b['plates'] else '–',
                          signed(b['comparison_change_median']) if b.get('comparison_change_median') is not None else '–')
                       for b in bins)
    rej = res['rejections']
    rej_txt = '; '.join('%s: %d rows; %d passed the cuts, and %d of those lie in bins with at least %d plates (rejected: %s)'
                        % (n, r['rows'], r['accepted'], m[n]['plates'], MIN_PER_BIN, ', '.join('%s %d' % (k, v) for k, v in r['first_reason'].items()))
                        for n, r in rej.items())
    ul = res['upper_limits']
    neigh = src['catalogue']['neighbours_within_120_arcsec']
    aflags = ', '.join('%d (%s)' % (b, AFLAG_BITS[b]) for b in sorted(AFLAG_BITS))
    man = src['manifest']
    files = ''.join('<li><code>%s</code>: POST <code>%s</code>, %s bytes, SHA-256 <code>%s…</code></li>' % (html.escape(n), html.escape(v['url']), '{:,}'.format(v['bytes']), v['sha256'][:16])
                    for n, v in sorted(man.items()))
    fr = FIRST_RULE
    method = f'''<details><summary>How the check works</summary>
<p>The rules below were written into the analysis script before any T CrB or comparison-star magnitude was read. One rule was changed before any lightcurve was downloaded (comparison stars, below).</p>
<p><strong>Data.</strong> DASCH Data Release 7 through its public web API (no key): the reference-catalogue search and the lightcurve of T CrB ({html.escape(res['target']['ref_text'])}; {res['target']['dr7_rows']:,} plate rows in all years, {res['target']['dr7_detections']:,} with a calibrated magnitude) and of each comparison star. Magnitudes are DASCH’s <code>magcal_magdep</code>, calibrated against the APASS catalogue, which for Harvard’s blue-sensitive plates is close to the Johnson B band. No AAVSO data are used.</p>
<p><strong>Quality cuts.</strong> A detection is used only if none of these DASCH quality flags is set: {aflags}. The first five are the standard rejections of the DASCH reduction guide; the suspected-defect flag is ours. Also rejected: a rejected local calibration bin, a calibration uncertainty above {MAX_RMS} magnitudes, and a fitted position more than {MAX_SEP:g} arcseconds from the catalogue position. Plates from meteor cameras (900 arcseconds per millimetre or coarser) are rejected, as the guide advises, and so are red and yellow series. In the two windows: {html.escape(rej_txt)}.</p>
<p><strong>Upper limits.</strong> A plate that does not detect the star gives only a limiting magnitude. Limits are not averaged in. On usable plates there are {ul['baseline']['non_detections']} non-detections in the baseline window and {ul['dip']['non_detections']} in the dip window. Rejecting detections flagged close to the plate limit removes faint measurements, which would make a fade look smaller, not larger; keeping them is one of the sensitivity checks.</p>
<p><strong>Orbit.</strong> T CrB’s red giant is distorted by the white dwarf, so its brightness rises and falls twice in each 227.57-day orbit (ellipsoidal modulation). As in Schaefer (2023), measurements are averaged in bins of half the orbit, {HALF} days, counted back from the eruption peak (JD {ERUPTION_JD}, 8 February 1946). Each window is a whole number of bins. A bin needs {MIN_PER_BIN} usable plates; a window’s level is the plain average of its bins.</p>
<p><strong>Windows.</strong> Dip: the {WINDOWS['dip'][0]} bins before the eruption, {long_date(w['dip']['start'])} to {long_date(w['dip']['end'])}. This follows the “about a year” of Schaefer (2023), Merc and others (2025) and <a href="{LINKS['luna']}">Luna and others (2026)</a>. Pei and others (2026) describe the dip as about six months; that reading is a sensitivity check using the last {WINDOWS['dip_six_months'][0]} bins (one orbit, {long_date(w['dip_six_months']['start'])} onward). Baseline: {WINDOWS['baseline'][0] - WINDOWS['baseline'][1]} bins, {long_date(w['baseline']['start'])} to {long_date(w['baseline']['end'])}, during the slowly fading high state Schaefer describes for 1941–1944. The bin between the two windows ({short_date(w['baseline']['end'])}–{short_date(w['dip']['start'])}) is left out because Schaefer dates the start of the fade only to around the start of 1945. Plates within {END_GAP:g} day of the eruption peak are left out.</p>
<p><strong>Test.</strong> Fade = dip level minus baseline level, in magnitudes (positive is fainter). Its uncertainty uses the larger of two scatters within bins: T CrB’s own and the median of the comparison stars’. The fade counts if its one-sided 95% lower bound (fade minus {Z_ONE_SIDED} standard errors) is at least {THRESHOLD:.2f} magnitudes, both as measured and after subtracting the comparison stars’ median change, and the dip window has at least {MIN_DIP_PLATES} usable plates in at least two bins. Null: no fade of at least {THRESHOLD:.2f} magnitudes. The {THRESHOLD:.2f} figure was set as a fade clearly larger than one automated DASCH measurement’s typical error (about 0.15 magnitudes per the DASCH guide) and well under the published fade of about one magnitude.</p>
<p><strong>Comparison stars.</strong> Chosen from the catalogue alone: APASS B between {COMP_MAG[0]:g} and {COMP_MAG[1]:g} (T CrB’s published range in 1941–1946), B−V of at least {COMP_MIN_COLOR} (T CrB is red), {COMP_SEP[0] // 60} to {COMP_SEP[1] // 60} arcminutes from T CrB, classed as a star, no catalogue magnitude note, and at least {COMP_MIN_MATCHES:,} DASCH measurements; the nearest {N_COMP}. Each is measured on T CrB’s own usable plates only, with the same bins. The first version of the rule also required DASCH’s “uncertain magnitude” flag to be clear within {fr['radius_arcsec'] // 60} arcminutes. That flag is set on {fr['v_flag_set']} of the {fr['catalogue_stars']} catalogue stars there, so no star qualified; the flag requirement was dropped and the search widened to {CATALOG_RADIUS // 60} arcminutes, the most the public API accepts. {src['catalogue']['qualifying']} stars qualify, so {len(comps)} are used; in the table above, {comp_ids}.</p>
<p><strong>Blends.</strong> The nearest catalogue stars to T CrB are {neigh[0][0]:g} and {neigh[1][0]:g} arcseconds away, at B {neigh[0][2]:.2f} and {neigh[1][2]:.2f}, far fainter than T CrB, so the DASCH “source splitting” problem should not move its measurements.</p>
<p><strong>Files.</strong> Raw responses were saved on {RETRIEVED} with their request URLs and checksums (not published; rerun the download script to recreate them):</p><ul>{files}</ul>
<p><a href="data/tcrb-dip.json">Results file</a> · <a href="https://github.com/pranava0x0/sciencesleuth/tree/main/data/evidence/tcrb-dip">Frozen inputs</a> · <a href="https://github.com/pranava0x0/sciencesleuth/blob/main/scripts/tcrb_dip.py">Analysis code</a> · <a href="https://github.com/pranava0x0/sciencesleuth/blob/main/scripts/tcrb_dip_fetch.py">Download code</a> · <a href="{LINKS['guide']}">DASCH reduction guide</a> · <a href="{LINKS['api']}">DASCH web API</a></p>
<p>This page was drafted with an AI assistant (Claude). Every figure on it is computed by the reproduction script from the frozen inputs, not typed by hand.</p></details>'''
    limits = f'''<details><summary>Limits</summary><ul>
<li>The dip window holds {m['dip']['plates']} usable plates in {m['dip']['bins']} bins; the last bin before the eruption, {short_date(last['start'])} to {short_date(last['end'])}, has {last['plates']} (below the {MIN_PER_BIN}-plate minimum), so the bottom of the dip is poorly sampled. T CrB is close to the Sun in the sky from about October to December each year, which leaves gaps.</li>
<li>Uneven plate dates within a bin mean the orbital modulation does not cancel exactly.</li>
<li>Most plates in these years are from low-resolution meteor cameras and are rejected; including them gives a similar fade (sensitivity table).</li>
<li>The comparison stars are bluer (B−V {min(c['apass_bv'] for c in comps):.2f}–{max(c['apass_bv'] for c in comps):.2f}) than T CrB (1.32). A change in plate colour response would affect T CrB more than them. Only {len(comps)} stars met the rule.</li>
<li>DASCH’s own list of <a href="{LINKS['ki']}">known issues</a> (missing points, undetected defects, wrong astrometric solutions) applies; plate images were not inspected.</li></ul></details>'''
    not_shown = ('<p><strong>What this does not show.</strong> These are the same Harvard plates Schaefer measured by hand, so this repeats his '
                 'measurement with a different method, not on independent plates; Sonneberg and Bamberg plates, which he also used, are not in DASCH. '
                 'Nothing here bears on the cause of the dip, on the comparison with the fading since 2023, or on when T CrB will erupt next.</p>')
    preds = f'''<details><summary>Published predictions and the star’s status (theirs, not ours)</summary>
<p>We make no prediction. The following are quoted from papers opened on 22 December 2026, with their dates.</p><ul>
<li><a href="{LINKS['schaefer']}">Schaefer</a> (arXiv, 8 March 2023) predicted the eruption for 2025.5 ± 1.3.</li>
<li><a href="{LINKS['merc']}">Merc and others</a> (arXiv, 29 April 2025) found that the 2023 decline in blue light matches the pre-1946 decline when shifted by 77.8 years, but that in visual light it did not reach the deep 1946 minimum, and concluded that the 2023 dip does not reliably predict the timing.</li>
<li><a href="{LINKS['pei']}">Pei and others</a> (arXiv, 16 July 2026) work from no eruption by 11 July 2026. They give an eruption around December 2026 as plausible if the decline seen in 2026 is the true analogue of the pre-1946 dip, and an earliest date near May 2029 if the star stays below its 2014–2023 high state.</li></ul>
<p>Status: the newest source we opened, Pei and others, reports no eruption as of 11 July 2026. We did not check the star’s brightness after that date.</p></details>'''
    bins_html = f'''<details><summary>Measurements by 114-day bin, 1940–1946</summary><div class="wide-table"><table><thead><tr><th>Bin</th><th>Usable plates</th><th>Mean B</th><th>Comparison stars, change</th></tr></thead><tbody>{bin_rows}</tbody></table></div><p class="sm">Bins with fewer than {MIN_PER_BIN} plates are listed but not used. Comparison-star change is the median, over the {len(comps)} stars, of each star’s mean on those plates minus its own baseline level.</p></details>'''
    ack = f'''<details><summary>Sources and acknowledgement</summary><p>Data: <a href="{LINKS['dasch']}">DASCH Data Release 7</a>, Harvard College Observatory. Principal citation: Grindlay and others (2012), “Opening the 100-Year Window for Time-Domain Astronomy”, <a href="{LINKS['grindlay']}">doi:10.1017/S1743921312000166</a>. Acknowledgement, in the wording DASCH asks for:</p><blockquote>{html.escape(ACKNOWLEDGEMENT)}</blockquote>
<p>Papers opened on 22 December 2026: B. E. Schaefer, “The B &amp; V light curves for recurrent nova T CrB from 1842–2022…”, MNRAS (2023), <a href="{LINKS['schaefer']}">arXiv:2303.04933</a>; J. Merc and others, “Is the symbiotic recurrent nova T CrB late?” (2025), <a href="{LINKS['merc']}">arXiv:2504.20592</a>; S. Pei and others, “When will T Coronae Borealis next erupt as a nova?” (2026), <a href="{LINKS['pei']}">arXiv:2607.15245</a>; G. J. M. Luna and others, “Evolution of the recent high-accretion state of the recurrent nova T CrB” (2026), <a href="{LINKS['luna']}">arXiv:2601.16190</a>.</p></details>'''
    html_out = f'''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{html.escape(title)} — Science Sleuth</title><meta name="description" content="{html.escape(desc)}"><link rel="stylesheet" href="style.css?v=7"><link rel="stylesheet" href="case.css"><link rel="stylesheet" href="navigation.css?v=1"><style>.case>figure{{max-width:720px}}.case table{{max-width:780px}}.case td:last-child{{overflow-wrap:anywhere}}.sm{{font-size:12px;color:#5b625d}}.wide-table{{overflow:auto}}.case blockquote{{margin:8px 0;padding-left:12px;border-left:3px solid #d4d7d2;font:inherit;font-size:15px;max-width:720px}}.case code{{overflow-wrap:anywhere}}.case td.nowrap{{white-space:nowrap;overflow-wrap:normal}}@media(max-width:600px){{.case .wide-table table{{font-size:13px}}.case .wide-table th,.case .wide-table td{{padding:8px 4px}}}}</style></head><body>
<header class="site-header"><h1><a href="./">Science Sleuth</a></h1><details class="site-menu"><summary>Menu</summary><nav aria-label="Main menu"><a href="./">All investigations</a><a href="dc-review.html">DC spending</a><a href="./?category=science">Space &amp; environment</a><a href="shredded.html">Document reconstruction</a><a href="ppp.html">Pandemic business loans</a><a href="federal.html">Federal contracts</a><a href="dc-archive.html">Search DC records</a></nav></details></header>
<main class="case"><p class="category">Space · Stellar outbursts</p><h2>{html.escape(title)}</h2>
{answer}
<figure><picture><source media="(max-width: 600px)" srcset="assets/tcrb-dip-mobile.svg"><img src="assets/tcrb-dip.svg" alt="Light curve of T Coronae Borealis on Harvard plates, 1940 to 1946. 114-day averages sit near magnitude 10.5 in 1943 and 1944 and near 11.3 from March to October 1945; the comparison-star line stays near zero."></picture><figcaption>Larger magnitudes are fainter, so the fade runs downward. Shaded: the baseline and dip windows, set before the data were read. <a href="data/tcrb-dip.json">Every figure</a>.</figcaption></figure>
{subject}
{repro}
<table><thead><tr><th>Window</th><th>Plates</th><th>Bins</th><th>Mean blue magnitude</th></tr></thead><tbody>{tbl}</tbody></table>
{not_shown}
<h3>How do the comparison stars behave on the same plates?</h3>
<p class="sm">B is a star’s blue magnitude in the APASS catalogue; B−V, its blue minus visual magnitude, measures colour (larger is redder). Distance from T CrB is in arcminutes (′). Change is each star’s dip-window mean minus its baseline mean, in magnitudes.</p>
<div class="wide-table"><table><thead><tr><th>Star</th><th>B</th><th>B−V</th><th>From T CrB</th><th>Plates, dip / base</th><th>Change</th></tr></thead><tbody>{comp_rows}</tbody></table></div>
<h3>How does this compare with the published measurements?</h3>
<div class="wide-table"><table><thead><tr><th></th><th>Schaefer (2023), hand measurements</th><th>DASCH automated measurements (this check)</th></tr></thead><tbody>{pub_tbl}</tbody></table></div>
<p>The automated measurements give a fade about {abs(pc['delta_minus_published_fade']):.1f} magnitudes smaller than the published one: the baseline sits {abs(pc['baseline_minus_1944']):.2f} brighter than Schaefer’s 1944 value and the dip {abs(pc['last_bin_minus_dip_b']):.1f} brighter than his 11.7. Schaefer found the automated DASCH magnitudes for this star noisier than hand measurements (0.35 against 0.15 magnitudes); why the levels differ was not examined.</p>
<details><summary>Sensitivity checks</summary><div class="wide-table"><table><thead><tr><th>Version</th><th>Plates, dip / base</th><th>Fade (mag)</th><th>Largest change, comparison stars</th><th>Result</th></tr></thead><tbody>{sens}</tbody></table></div><p class="sm">“Passes” means the low end of the fade’s 95% range is at least {THRESHOLD:.2f} magnitudes. {six_note} The six-month reading follows Pei and others (2026); the main test follows the “about a year” of Schaefer (2023).</p></details>
{bins_html}
{method}
{limits}
{preds}
{ack}
<p><a href="./">← All investigations</a></p>
</main><footer><a href="./">Science Sleuth</a><span>Data checked {long_date(RETRIEVED)}</span></footer><script src="navigation.js?v=1"></script></body></html>
'''
    return html_out


def _stable(o, nd):
    if isinstance(o, float):
        return round(o, nd)
    if isinstance(o, dict):
        return {k: _stable(v, nd) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_stable(v, nd) for v in o]
    return o


def build():
    ev = load_evidence()
    res = results(ev)
    out = dict(title='Do Harvard plates alone show T Coronae Borealis fading before its 1946 eruption?',
               reproduction_of='Schaefer 2023, MNRAS, arXiv:2303.04933', retrieved=RETRIEVED,
               settings=dict(eruption_jd=ERUPTION_JD, half_orbit_days=HALF, end_gap_days=END_GAP, windows_half_orbits_before_eruption=WINDOWS,
                             min_per_bin=MIN_PER_BIN, min_dip_plates=MIN_DIP_PLATES, threshold_mag=THRESHOLD, z_one_sided=Z_ONE_SIDED,
                             aflag_bits_rejected=AFLAG_BITS, max_sep_arcsec=MAX_SEP, max_rms_mag=MAX_RMS, meteor_series=sorted(METEOR),
                             non_blue_series=sorted(NON_BLUE), comparison_rule=dict(apass_b=COMP_MAG, min_b_v=COMP_MIN_COLOR, sep_arcsec=COMP_SEP,
                             min_matches=COMP_MIN_MATCHES, n=N_COMP, catalogue_radius_arcsec=CATALOG_RADIUS), first_rule=FIRST_RULE),
               acknowledgement=ACKNOWLEDGEMENT, links=LINKS, **res,
               input_sha256={p.name: sha256(p) for p in sorted(EVID.iterdir())})
    (DOCS / 'data/tcrb-dip.json').write_text(json.dumps(_stable(out, 6), indent=1, sort_keys=True) + '\n')
    (DOCS / 'assets/tcrb-dip.svg').write_text(chart(res, ev, True))
    (DOCS / 'assets/tcrb-dip-mobile.svg').write_text(chart(res, ev, False))
    (DOCS / 'tcrb-dip.html').write_text(page(res, ev))
    m = res['main']
    print('fade %.3f ± %.3f (lower95 %.3f), comparison max |change| %.3f, verdict %s'
          % (m['delta'], m['sigma'], m['lower95'], m['comparison_delta_max_abs'], m['verdict']))


if __name__ == '__main__':
    if '--freeze' in sys.argv:
        freeze()
    build()
