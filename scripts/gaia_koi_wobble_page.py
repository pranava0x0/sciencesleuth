"""Build docs/gaia-koi-wobble.html and its charts from docs/data/gaia-koi-wobble.json (standard library only).

    python3 scripts/gaia_koi_wobble_page.py

The fit itself is scripts/gaia_koi_wobble.py. Nothing on the page confirms a planet or a star:
the two leads need spectra.
"""
import html
import datetime
import json
import math
import statistics
from pathlib import Path

from gaia_response_check import ACKNOWLEDGEMENT

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / 'docs'
DATA = DOCS / 'data/gaia-koi-wobble.json'
RECHECK = ROOT / 'data/evidence/gaia-koi-wobble/table_recheck.json'
LEADS = ('K00422.01',)
REPO = 'https://github.com/pranava0x0/sciencesleuth/blob/main/'
PRIOR_KOI = 'https://github.com/colinake/kepler-gaia-dr4'
PRIOR_TABBY = 'https://github.com/sulicny/tabby-gaia-dr4-prereg'
TABBY_PAPER = 'https://arxiv.org/abs/2607.20643'
KOI_TABLE = 'https://exoplanetarchive.ipac.caltech.edu/cgi-bin/TblView/nph-tblView?app=ExoTbls&config=cumulative'
GAIA = 'https://www.cosmos.esa.int/web/gaia/dr4'
DATALINK = 'https://www.cosmos.esa.int/web/gaia-users/archive/datalink-products'
SANTERNE = 'https://www.aanda.org/articles/aa/full_html/2016/03/aa27329-15/aa27329-15.html'


def e(s):
    return html.escape(str(s), quote=True)


def uas(mas):
    return round(mas * 1000)


def chart(t, wide):
    """Position shift along the fitted direction against orbital phase, with the fitted sine curve."""
    W, H = (720, 400) if wide else (360, 330)
    fs = 14 if wide else 12
    L, R, T, B = (64, 16, 18, 48) if wide else (50, 8, 14, 42)
    pts = t['detail']['folded_points']
    amp = t['fit']['amp_mas'] * 1000
    top = max(250, math.ceil(amp * 2.6 / 50) * 50)
    x = lambda ph: L + ph * (W - L - R)
    y = lambda v: T + (top - v) / (2 * top) * (H - T - B)
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" font-family="system-ui,sans-serif" font-size="{fs}">',
           f'<rect width="{W}" height="{H}" fill="#fff"/>']
    for v in range(-top, top + 1, top // 2 if wide else top):
        out.append(f'<line x1="{L}" x2="{W - R}" y1="{y(v):.1f}" y2="{y(v):.1f}" stroke="{"#888" if v == 0 else "#e3e3e3"}"/>'
                   f'<text x="{L - 6}" y="{y(v) + 4:.1f}" text-anchor="end" fill="#444">{v:+d}</text>')
    for ph, lab in ((0, 'transit'), (0.25, '¼'), (0.5, '½'), (0.75, '¾'), (1, 'transit')):
        out.append(f'<text x="{x(ph):.1f}" y="{H - B + 18}" text-anchor="{"start" if ph == 0 else "end" if ph == 1 else "middle"}" fill="#444">{lab}</text>')
    out.append(f'<text x="{(L + W - R) / 2:.1f}" y="{H - 6}" text-anchor="middle" fill="#222">Fraction of the {t["period"]:.0f}-day orbit since a transit</text>')
    out.append(f'<text transform="translate({14 if wide else 12},{(T + H - B) / 2:.1f}) rotate(-90)" text-anchor="middle" fill="#222">Shift (microarcseconds)</text>')
    for ph, v, err in pts:
        v, err = v * 1000, err * 1000
        lo, hi = max(-top, v - err), min(top, v + err)
        if abs(v) <= top:
            out.append(f'<line x1="{x(ph):.1f}" x2="{x(ph):.1f}" y1="{y(lo):.1f}" y2="{y(hi):.1f}" stroke="#9db4c8"/><circle cx="{x(ph):.1f}" cy="{y(v):.1f}" r="{3 if wide else 2.5}" fill="#1f5f8b"/>')
    curve = ' '.join(f'{x(i / 100):.1f},{y(amp * math.sin(2 * math.pi * i / 100)):.1f}' for i in range(101))
    out.append(f'<polyline points="{curve}" fill="none" stroke="#b3401f" stroke-width="2"/>')
    out.append(f'<text x="{x(0.02):.1f}" y="{y(-top * 0.86):.1f}" fill="#b3401f">Curve: fitted wobble, {amp:.0f} microarcseconds</text></svg>')
    return '\n'.join(out) + '\n'


READINGS = {
    'K00422.01': 'Unconfirmed mass estimate. No match in four rechecked tables.',
    'K03811.01': 'Known eclipsing pair of stars (two sets of spectral lines, 2016). The fit recovers its motion. Four tables rechecked.',
    'K01375.01': 'Not reliable: Gaia resolves a second star within 2″, and such pairs give false passes.',
    'K01096.01': 'Gaia lists a longer orbit (about 1,830 days); the shift mostly follows that, not the transit period.',
    'K01192.01': 'Gaia lists a steady acceleration; the shift is not tied to the transit period.',
}
PH8 = 'https://arxiv.org/abs/1512.02559'
OPENORBIT = 'https://arxiv.org/abs/2612.30798'
CHINI = 'https://github.com/dougchini/kepler-koi-gaia-dr4'
NICHHER = 'https://github.com/nichher/koi-gaia-dr4'
HUNT = 'https://github.com/Ekeichi/gaia-companion-hunt'
SOPHIE = 'https://arxiv.org/abs/1511.00643'


def verdict(t):
    return READINGS.get(t['name'], 'Gaia already lists an orbit near this period.')


def page(d):
    T = {t['name']: t for t in d['targets']}
    usable = [t for t in d['targets'] if t.get('usable')]      # candidates without usable Gaia data have no fit and are listed apart
    untested = sorted(t['name'] for t in d['targets'] if not t.get('usable'))
    det = sorted((t for t in usable if t['detected']), key=lambda t: -t['free_phase']['S'])
    quiet = [t for t in usable if not t['detected']]
    limits = sorted(t['mass95_mjup'] for t in quiet if t['mass95_mjup'])
    med = statistics.median(limits)
    below13 = [t for t in quiet if t['mass95_mjup'] and t['mass95_mjup'] < 13]
    below80 = sum(1 for m in limits if m < 80)
    a, b, k = T['K00422.01'], T['K05805.01'], T['K03811.01']
    da, dk, ts = a['detail'], k['detail'], a['transit_shape']
    msun = f"{ts['mass_msun']:.1f}"
    when = datetime.date.fromisoformat(ts['next_transits_utc'][0])
    next_transit = f"{when.day} {when.strftime('%B %Y')}"
    n, c = d['n_tested'], d['control']
    thr = 0.01 / (2 * n)
    words = ['no', 'one', 'two', 'three', 'four', 'five', 'six', 'seven', 'eight', 'nine', 'ten', 'eleven', 'twelve']
    n_det, n_listed = words[len(det)], words[sum(1 for t in det if t['gaia_lists_motion'])]
    failed = d.get('gaia_tables_failed')
    if d.get('gaia_tables_unchecked'):
        table_note = ('<strong>These Gaia tables could not be checked in this run, so “not listed by Gaia” is unverified for every candidate:</strong> '
                      + e(', '.join(d['gaia_tables_unchecked'])) + '.' + (' Failures: ' + e('; '.join(failed)) + '.' if failed else ''))
    elif failed is None:
        table_note = ('The saved copy of the 22 December download does not record whether any request to Gaia’s orbit tables failed. '
                      'The <a href="' + REPO + 'data/evidence/gaia-koi-wobble/table_recheck.json">22 December recheck</a> '
                      'is a manual transcription; the original responses were not preserved. '
                      'In the <a href="' + REPO + 'data/evidence/gaia-koi-wobble/table_recheck_capture.json">25 December archive check</a>, '
                      'nss_two_body_orbit and nss_non_linear_spectro returned valid responses for the three passing stars and two controls. '
                      'Neither table returned a row for those three stars; the orbit table returned the known-orbit control. '
                      'Requests to nss_acceleration_astro and gaia_exoplanet_candidates returned HTTP 503 on both attempts. '
                      'The <a href="' + REPO + 'data/evidence/gaia-dr4/response-check.json">26 December responses</a> '
                      'include the expected acceleration for K01192.01. The planet-candidate table returned no matches. '
                      'Across both dates, none of the four tables returned a row for K00422.01, K01375.01 or K03811.01. '
                      'The 26 December orbit request failed, so that comparison uses the 25 December result. '
                      'Coverage for the other 121 stars remains unverified.')
    elif failed:
        table_note = 'Requests to these Gaia tables failed, so “not listed by Gaia” is unverified for them: ' + e('; '.join(failed)) + '.'
    else:
        table_note = 'Every request to Gaia’s orbit tables succeeded.'

    def mass(t):
        return f"{t['mass_fit_mjup']:.0f} ± {t['detail']['mass_error_mjup']:.0f}" if t.get('mass_fit_mjup') else 'no reliable distance'

    def which(t):
        return 'both' if t['detected_circular'] and t['detected_free_phase'] else 'transit-timed' if t['detected_circular'] else 'free timing'

    rows = ''.join(
        f"<tr><td>{e(t['name'])}{' (' + e(t['kepler_name']) + ')' if t['kepler_name'] else ''}</td><td>{t['period']:.1f}</td><td>{which(t)}</td>"
        f"<td>{t['detail']['best_scan_period']:.0f} ({t['detail']['scan_period_range'][0]:.0f} to {t['detail']['scan_period_range'][1]:.0f})</td>"
        f"<td>{uas(t['detail']['free_semi_major_mas'])}</td><td>{e(verdict(t))}</td></tr>" for t in det)
    all_rows = ''.join(
        f"<tr><td>{e(t['name'])}{' (' + e(t['kepler_name']) + ')' if t['kepler_name'] else ''}</td><td>{t['period']:.1f}</td><td>{t['radius_earth'] or ''}</td>"
        f"<td>{uas(t['fit']['amp_mas'])} ± {uas(t['fit']['sigma_mas'])}</td><td>{t['star_mass_used']:.2f}{'' if t['star_mass_source'] == 'gaia' else ' (' + t['star_mass_source'] + ')'}</td>"
        f"<td>{'%.2f' % t['star_radius_gaia'] if t['star_radius_gaia'] else 'n/a'}</td><td>{'%.0f' % t['mass95_mjup'] if t['mass95_mjup'] else 'n/a'}</td></tr>"
        for t in sorted(quiet, key=lambda t: t['name']))
    tested = [t for t in usable]
    n_gaia_mass = sum(1 for t in tested if t['star_mass_source'] == 'gaia')
    off_mass = sum(1 for t in tested if t['star_mass_gaia'] and t['star_mass_kepler_table'] and abs(t['star_mass_gaia'] / t['star_mass_kepler_table'] - 1) > 0.3)
    off_radius = sum(1 for t in tested if t['star_radius_gaia'] and t['star_radius_kepler_table'] and abs(t['star_radius_gaia'] / t['star_radius_kepler_table'] - 1) > 0.3)
    old_limits = [t['mass95_mjup_kepler_table_star'] for t in quiet if t['mass95_mjup_kepler_table_star']]
    biggest = max(abs(t['mass95_mjup'] / t['mass95_mjup_kepler_table_star'] - 1) for t in quiet if t['mass95_mjup'])
    regrown = sorted((t for t in quiet if t.get('radius_earth_gaia_star') and t['radius_earth_gaia_star'] > 22 >= t['radius_earth']), key=lambda t: t['name'])
    regrown_text = ', '.join(f"{e(t['name'])} ({t['radius_earth']:.1f} to {t['radius_earth_gaia_star']:.1f})" for t in regrown)
    low = ', '.join(f"{e(t['name'])} (below {t['mass95_mjup']:.0f})" for t in sorted(below13, key=lambda t: t['mass95_mjup']))
    by = d['boyajian']['fits']
    by5 = [f for f in by if f['period'] > 1000]
    by776 = next(f for f in by if f['period'] < 1000)
    if c['total_passes']:
        control_text = (f"In {c['runs_with_any_pass']} of the {c['runs']} runs at least one star passed ({c['total_passes']} passes in all, "
                        f"from {e(', '.join(sorted(c['passes_by_star'])))}).")
    else:
        control_text = f"No star passed in any of the {c['runs']} runs ({c['runs'] * c['quiet_stars']:,} scrambled star-and-period pairs, two fits each)."
    desc = (f"Gaia DR4 position measurements show the star of Kepler candidate K00422.01 shifting in step with its 809-day transits, as a small star "
            f"of about {msun} solar masses on a stretched orbit would make it. Unconfirmed; spectra would settle it.")
    untested_text = (f'<p>Not tested, for lack of usable Gaia measurements: {e(", ".join(untested))}. These are not counted as showing no wobble.</p>\n' if untested else '')
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{e(d['page_title'])} — Science Sleuth</title><meta name="description" content="{e(desc)}"><link rel="stylesheet" href="style.css?v=7"><link rel="stylesheet" href="case.css"><style>.case table{{display:block;overflow-x:auto}}</style><link rel="stylesheet" href="navigation.css?v=1"></head><body><header class="site-header"><h1><a href="./">Science Sleuth</a></h1><details class="site-menu"><summary>Menu</summary><nav aria-label="Main menu"><a href="./">All investigations</a><a href="dc-review.html">DC spending</a><a href="./?category=science">Space &amp; environment</a><a href="shredded.html">Document reconstruction</a><a href="ppp.html">Pandemic business loans</a><a href="federal.html">Federal contracts</a><a href="dc-archive.html">Search DC records</a></nav></details></header><main class="case"><p class="category">Space · Planet candidates</p>
<h2>{e(d['page_title'])}</h2>
<p>Probably. The Kepler telescope found planet candidates by the dip in light when something crosses a star. A dip gives the size of the crossing body, not its mass, and the smallest stars are not much wider than Jupiter. The Gaia telescope measures star positions, and its measurements show the star of candidate K00422.01 shifting back and forth in step with Kepler’s {a['period']:.0f}-day transits. The transit is too brief for a circular orbit, so the orbit must be stretched (eccentricity about {ts['eccentricity']:.2f}). On that orbit the shift is {uas(ts['size_mas'])} ± {uas(ts['sigma_mas'])} microarcseconds, and a companion of about {msun} times the Sun’s mass ({ts['mass_range_msun'][0]:.2f} to {ts['mass_range_msun'][1]:.2f}) would pull the star that far. That is a small red star, not a planet.</p>
<p><strong>What is new and what is not.</strong> K00422.01 was already doubted: a <a href="{PH8}">2015 paper</a> listed it among likely false positives because the dip seemed to come from slightly off the star, though NASA’s later vetting found no significant offset and still lists it as a candidate. Kepler saw only two transits. We found no published mass. The mass estimate here is new, it is our own, and it is not confirmed. A few spectra of the star taken around the next transit would settle it.</p>
<figure><picture><source media="(max-width:600px)" srcset="assets/gaia-koi-wobble-mobile.svg"><img src="assets/gaia-koi-wobble.svg" width="720" height="400" alt="Position shift of the star of K00422.01 against the phase of the 809-day orbit. The points follow a sine curve of about 108 microarcseconds that crosses zero at the transit."></picture><figcaption>K00422.01’s star: each point is one Gaia visit, after removing the star’s steady motion and parallax. Only the {da['n_points_used']} of {a['fit']['n']} visits whose scan direction sees at least half of the shift are drawn. Bars are one standard error. The curve is the simpler circular-orbit fit ({uas(a['fit']['amp_mas'])} ± {uas(a['fit']['sigma_mas'])} microarcseconds); the stretched orbit fits better.</figcaption></figure>
<h3>How the test works, and who did what first</h3>
<p>Gaia’s fourth data release (<a href="{GAIA}">DR4</a>, 2 December 2026) includes orbits for stars whose wobble Gaia detected without outside help. By mid-December <a href="{PRIOR_KOI}">an independent project</a> had matched every Kepler candidate against those orbits and reported that K02677.01 and K05833.01 are small stars, with K05850.01 unresolved. <a href="{CHINI}">A second project</a> reported the same two independently. Those results are theirs. <a href="{NICHHER}">A third</a>, posted on 22 December, argues that 19 candidates whose stars have Gaia orbits at other periods could not survive as planets; three of them (K06526.01, K07750.01 and K08046.01) are in our sample, where none shows a wobble at its own transit period.</p>
<p>This check fits wobbles at the Kepler transit periods; Gaia catalogue coverage remains incomplete. DR4 also publishes the individual position measurements. For a transiting candidate the period and the time of crossing are already known and the orbit is seen edge-on, so little is left to fit. We ran two fits on {n} candidates: one that assumes a circular orbit timed by the transit (two unknowns), and one that keeps the period but leaves the timing free (four unknowns), which also catches stretched orbits. The sample is every candidate in NASA’s <a href="{KOI_TABLE}">Kepler table</a> with a period of {d['selection']['period_days'][0]:.0f} to {d['selection']['period_days'][1]:.0f} days and a radius of at least {d['selection']['radius_min_earth']:.0f} Earth radii, plus K05850.01, which is smaller.</p>
<h3>{n_det.capitalize()} stars pass; one is a new lead</h3>
<div class="tw"><table><thead><tr><th>Candidate</th><th>Transit period (days)</th><th>Fit that passes</th><th>Best period with period left free (range)</th><th>Wobble size (microarcseconds)</th><th>Reading</th></tr></thead><tbody>{rows}</tbody></table></div>
<p>A star passes if the chance of so large a shift from noise alone is below 1 in {round(1 / thr):,} in either fit (0.01 shared across the {n} candidates and the two fits). {n_listed.capitalize()} of the {n_det} are in Gaia’s own orbit or acceleration tables, including all three from the earlier project.</p>
<p>K03811.01 is a useful test of the method. The four rechecked tables returned no entry for it, yet the free-timing fit finds a wobble whose best period is {dk['best_scan_period']:.0f} days against Kepler’s {k['period']:.1f}, along a straight line as an edge-on orbit requires. It is not a discovery: <a href="{SOPHIE}">spectra published in 2016</a> showed two sets of lines and classed it as a pair of eclipsing stars. NASA’s table still lists it as a candidate.</p>
<h3>Why K00422.01 holds up</h3>
<ul><li><strong>Timing.</strong> With the timing left free, the fit puts {uas(abs(da['free_phase_terms'][1]))} microarcseconds in the part tied to the transit and {uas(abs(da['free_phase_terms'][2]))} and {uas(abs(da['free_phase_terms'][3]))} (each ± {uas(da['free_phase_errors'][2])}) in the part that should be empty for a circular, edge-on orbit.</li>
<li><strong>Period.</strong> With the period left free, the best fit is at {da['best_scan_period']:.0f} days. Gaia watched for only 2.3 orbits, so anything from {da['scan_period_range'][0]:.0f} to {da['scan_period_range'][1]:.0f} fits about as well.</li>
<li><strong>Not a longer orbit.</strong> Allowing a steady acceleration leaves the result unchanged (statistic {da['S_with_acceleration']:.1f} against {a['fit']['S']:.1f}).</li>
<li><strong>Both halves.</strong> The first and second halves of the Gaia data give shifts of {uas(math.hypot(*da['half_fits'][0]))} and {uas(math.hypot(*da['half_fits'][1]))} microarcseconds in the same direction.</li>
<li><strong>Size.</strong> Kepler’s 1.6% dip means the companion is {ts['companion_radius_rsun'] / ts['star_radius']:.3f} times as wide as its star. The star is about {ts['star_radius']:.2f} times the Sun’s width (the Kepler table’s 1.05 is too small for a star this luminous), which makes the companion {ts['companion_radius_rsun']:.2f} of the Sun’s width, or {ts['companion_radius_rsun'] * 109.1:.0f} Earths. A red star of {msun} solar masses is about that wide; a planet is not.</li>
<li><strong>Orbit shape, from two independent sources.</strong> The transit lasts 8.3 hours. On a circular {a['period']:.0f}-day orbit that would need a star {ts['density_circular_solar'] / ts['density_star_solar']:.0f} times denser than this one, so the companion must cross while moving fast, near the close point of a stretched orbit with an eccentricity of at least {ts['eccentricity']:.2f} ({ts['eccentricity_range'][0]:.2f} to {ts['eccentricity_range'][1]:.2f}). Gaia’s positions, fitted over all orbit shapes without using the transit’s length, prefer an eccentricity of {da['eccentric']['eccentricity']:.2f} with the close point at the transit. With the shape fixed from the transit, the chance value is 1 in {round(1 / ts['p_value'] / 1e6):,} million.</li>
<li><strong>Scrambled periods.</strong> See the next section: no scrambled fit on a quiet star scored as high as this one.</li></ul>
<h3>How often the rule fires by accident</h3>
<p>We changed the detection rule after the first run (details below), so we tested the final rule on stars that should show nothing. The {c['quiet_stars']} stars that do not pass and are not in Gaia’s motion tables were each given another candidate’s period and a random timing, {c['runs']} times over. {control_text} The strongest scrambled fit scored {c['strongest_circular_S']:.1f} on the transit-timed fit.</p>
<p>K00422.01 scores {a['fit']['S']:.1f}, above every scrambled fit. <strong>K05805.01 does not pass.</strong> It scores {b['fit']['S']:.1f}, inside the range of the scrambled fits: a shift of {uas(b['fit']['amp_mas'])} ± {uas(b['fit']['sigma_mas'])} microarcseconds at its {b['period']:.0f}-day period, with a chance value of 1 in {round(1 / b['fit']['p_value']):,}. An earlier version of this page counted it as a weak pass; the corrected test below removes it.</p>
<h3>What would test this</h3>
<p>A companion this heavy makes K00422.01’s star move toward and away from us with a swing of about {ts['rv_semi_amplitude_kms']:.0f} kilometres per second ({ts['rv_range_kms'][0]:.0f} to {ts['rv_range_kms'][1]:.0f}). On a stretched orbit most of that change happens in the months around the transit. The next transit is due about {next_transit}, so spectra from spring to autumn 2027 are the test. A planet as heavy as Jupiter would move the star by less than a hundredth as much. The star is near magnitude 14.7, within reach of many spectrographs. Gaia’s own velocity for the star (−13.4 ± 3.0 kilometres per second, averaged over years) is too coarse to show it. Radial-velocity surveys have already shown that <a href="{SANTERNE}">about half of Kepler’s giant candidates with periods under 400 days</a> are stars or other false positives; K00422.01 lies beyond that survey’s period range.</p>
<h3>The other {len(quiet)} candidates</h3>
<p>None passes. The typical upper limit on a dark companion is {med:.0f} Jupiter masses, and {below80} of {len(limits)} limits fall below 80, roughly where stars begin. So for about half of these candidates Gaia cannot rule out even a small star, and for most of the rest it rules out only stars. Only {len(below13)} limits fall below 13, the usual line between planets and brown dwarfs: {low}. These limits assume a circular orbit; K03811.01 and K00422.01 show that a stretched orbit can hide from that fit or change the mass. The limits use Gaia’s own estimate of each star’s mass, not the Kepler table’s: the two differ by more than 30% for {off_mass} of the {len(tested)} stars, and the switch moved the typical limit from {statistics.median(old_limits):.0f} to {med:.0f} Jupiter masses and no single limit by more than {biggest * 100:.0f}%. {len(quiet) - len(limits)} stars have no reliable Gaia distance and get no limit.</p>
{untested_text}<details><summary>All {len(quiet)} limits</summary><div class="tw"><table><thead><tr><th>Candidate</th><th>Period (days)</th><th>Radius (Earths)</th><th>Fitted shift (microarcseconds)</th><th>Star mass used (Suns)</th><th>Star radius, Gaia (Suns)</th><th>95% mass limit (Jupiters)</th></tr></thead><tbody>{all_rows}</tbody></table></div></details>
<h3>Check against a published result: Boyajian’s star</h3>
<p>A <a href="{TABBY_PAPER}">2026 paper</a> proposed a companion of about 9 Jupiter masses around Boyajian’s star from one transit and a set of velocities. On 7 December <a href="{PRIOR_TABBY}">a pre-registered test</a> of Gaia DR4 found no wobble and set limits of {d['boyajian']['published_limit_mjup'][0]} to {d['boyajian']['published_limit_mjup'][1]} Jupiter masses. Our code, run on the same star, also finds no wobble, with limits of {min(f['mass95_mjup'] for f in by5):.1f} to {max(f['mass95_mjup'] for f in by5):.1f} at the same five periods. Ours are higher because we use a more cautious definition of the limit. At the {by776['period']:.0f}-day period <a href="https://arxiv.org/abs/2609.02726">proposed separately</a>, which that test did not cover, our limit is {by776['mass95_mjup']:.1f}.</p>
<details><summary>Method, limits and sources</summary><ul>
<li><strong>The detection rule changed three times after the first run.</strong> The plan was to judge each transit-timed fit against fits of every star with the other candidates’ periods, with the free-timing fit as a secondary check. Real binaries fit many wrong periods, which stretched that comparison (its top 0.1% reaches {d['null']['quantiles']['0.999']:.0f} where noise alone gives {d['null']['chi2_quantiles']['0.999']:.1f}), so we switched to the chance value from the fit itself. After K03811.01 turned up in the scrambled-period test, we let the free-timing fit count as a pass too. Last, an automated code review of this work pointed out two errors in the chance value, and we corrected both: the noise level is estimated from the same measurements, so the score is now judged against an F distribution (which allows for that) and not chi-squared, and the 0.01 allowance is now shared across both fits. K00422.01’s chance value rose from about 1 in 34 million to 1 in {round(1 / a['fit']['p_value']):,}, still well past the line. K05805.01, which had passed narrowly, no longer does. The sample and both models were fixed before any data were read.</li>
<li>{table_note}</li>
<li>For K00422.01 the misfit over {da['chi2']['n']} visits is {da['chi2']['no_orbit']:.0f} with no orbit, {da['chi2']['circular_at_transit']:.0f} for a circular orbit and {da['chi2']['eccentric_at_transit']:.0f} for the best stretched orbit. The mass range combines the error on the shift with the ranges of the star’s radius and mass; it does not allow for a close point away from the transit, which would need a still more stretched orbit.</li>
<li>Masses assume the companion gives off no light. For K03811.01, whose companion is known to shine, that assumption fails and no mass is quoted.</li>
<li>Star masses are Gaia DR4’s (its FLAME estimate, available for all {n_gaia_mass} stars; <a href="{REPO}data/evidence/gaia-koi-wobble/gaia_star_parameters.json">values</a>). For K00422.01 we use {ts['star_mass']} solar masses and {ts['star_radius']} solar radii with ranges that span Gaia’s two estimates and two other catalogues (<a href="{REPO}data/evidence/gaia-koi-wobble/k00422_star.json">sources</a>). Gaia’s values are model estimates for single stars and were not checked against spectra.</li>
<li>Star sizes: the Kepler table’s radius differs from Gaia’s by more than 30% for {off_radius} of the {len(tested)} stars, mostly because the star is a giant or subgiant. A candidate’s size scales with its star’s, so the table sizes used to pick this sample are unreliable for those stars. Among the candidates with no wobble, Gaia’s radius would lift these from planet size to more than 22 Earths (table size to corrected size): {regrown_text}. We did not refit their transits, and a wider star does not by itself show what is crossing it.</li>
<li><strong>Corrected on 22 December 2026.</strong> The first version of this page gave 0.12 solar masses on a circular orbit, a companion 0.13 of the Sun’s width, and a velocity swing of 2.4 kilometres per second. A separate validation check in this project, working from the Kepler light curves, found that the star is larger than the Kepler table says, that Kepler saw two transits and not the four the table lists, and that the transit is too short for a circular orbit. We checked each point with our own calculation and agree. That check also found no second dip half an orbit later in the Kepler data (none is expected on this orbit) and found the dip centred on the star.</li>
<li>Each Gaia visit is the weighted mean of the detector readings Gaia itself used. Extra noise is added until the fit’s scatter matches its errors.</li>
<li>Each star is the brightest Gaia source within {d['selection']['match_radius_arcsec']:.0f}″ of the Kepler position. K00422.01 has one Gaia source there and a goodness-of-fit value (RUWE) of {a['gaia']['ruwe']:.2f}, so a single-star model already fits it well; the wobble is small.</li>
<li>Literature search for K00422.01 (also KOI-422, KIC 9214713), 22 December 2026: the Planet Hunters long-period paper (found), the SOPHIE survey of giant candidates under 400 days and its appendix (absent, as expected from its period cut), one long-term velocity survey of cool giant candidates (absent from the text we could read), the earlier Gaia DR4 project’s result files (absent), and web searches. We also looked the star up in two independent searches of the same Gaia measurements that did not use transit times: the <a href="{OPENORBIT}">OpenOrbit catalogue</a> of 4.1 million orbits (18 December 2026) and the candidate lists of the <a href="{HUNT}">gaia-companion-hunt</a> project (19 December). Neither lists K00422.01’s star, K03811.01’s or K01375.01’s, while OpenOrbit does list K05833.01’s with a 442-day orbit that matches ours (<a href="{REPO}data/evidence/gaia-koi-wobble/prior_catalogue_check.json">record</a>). A wobble this small can fall below the threshold of a search that does not know the period in advance, so their silence neither supports nor contradicts ours. This was not a full review, and velocities may sit in an observing archive we did not search.</li>
<li>We did not ourselves examine the Kepler light curves; the transit duration and depth are NASA’s table values.</li></ul>
<p>Data: NASA Exoplanet Archive <a href="{KOI_TABLE}">Kepler candidate table</a>; Gaia DR4 <a href="{DATALINK}">epoch astrometry</a>, retrieved {e(d['retrieved'])}. <a href="data/gaia-koi-wobble.json">All fit results</a> · <a href="{REPO}data/evidence/gaia-koi-wobble/normal_points.json">Gaia measurements used</a> · <a href="{REPO}scripts/gaia_koi_wobble.py">Fit code</a> · <a href="{REPO}scripts/gaia_koi_wobble_fetch.py">Download code</a></p>{ACKNOWLEDGEMENT}</details>
<p><a href="gaia-dr4.html">← Gaia DR4 check of three Kepler candidates</a> · <a href="./">All investigations</a></p>
</main><footer><a href="./">Science Sleuth</a><span>Original analysis 22 December 2026 · Archive check 26 December 2026</span></footer><script src="navigation.js?v=1"></script></body></html>
"""


def main():
    d = json.loads(DATA.read_text())
    d['page_title'] = 'Is the Kepler planet candidate K00422.01 a small star?'
    T = {t['name']: t for t in d['targets']}
    (DOCS / 'assets/gaia-koi-wobble.svg').write_text(chart(T[LEADS[0]], True))
    (DOCS / 'assets/gaia-koi-wobble-mobile.svg').write_text(chart(T[LEADS[0]], False))
    (DOCS / 'gaia-koi-wobble.html').write_text(page(d))
    print('wrote docs/gaia-koi-wobble.html')


if __name__ == '__main__':
    main()
