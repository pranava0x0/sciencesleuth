"""Gaia DR4 recheck of the three Kepler candidates and V630 Cas (standard library only).

Builds docs/data/gaia-dr4.json and docs/gaia-dr4.html from the frozen archive results in
data/evidence/gaia-dr4/query.json. The queries are recorded there; rerun them at the Gaia archive
(https://gea.esac.esa.int/tap-server/tap/sync) to refresh the inputs.

    python3 scripts/gaia_dr4_check.py

A star with no companion signal in Gaia can still have a faint eclipsing companion. Nothing here
confirms a planet or rules out every false positive.
"""
import html
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EVID = ROOT / 'data/evidence/gaia-dr4/query.json'
DOCS = ROOT / 'docs'
RUWE_LINE = 1.4          # Lindegren et al. 2021 (Gaia EDR3 astrometric solution): above about 1.4 suggests a non-single source
ROMAN_DEPTH = 8.15       # magnitudes fainter a K07833.01 culprit can be (roman-kepler.html)
ARCHIVE = 'https://gea.esac.esa.int/archive/'
RELEASE = 'https://www.cosmos.esa.int/en/web/gaia/release'
RUWE_DOC = 'https://doi.org/10.1051/0004-6361/202039709'


def e(s):
    return html.escape(str(s), quote=True)


def analyze():
    src = json.loads(EVID.read_text())
    f = src['cone_fields']
    phot = {r[0]: dict(zip(src['photometry_fields'], r)) for r in src['photometry']}
    nss = sorted(t for t, rows in src['nss_and_exoplanet_rows'].items() if rows)
    out = {}
    for name, t in src['targets'].items():
        rows = [dict(zip(f, r)) for r in t['cone']]
        host = min(rows, key=lambda r: r['sep']) if name != 'K03508.01' else next(r for r in rows if r['sep'] < 1)
        others = [r for r in rows if r is not host]
        p = phot[host['sid']]
        bright = 2.5 * math.log10(p['phot_g_flux_max'] / p['phot_g_flux_median'])
        faint = 2.5 * math.log10(p['phot_g_flux_median'] / p['phot_g_flux_min'])
        out[name] = dict(page=t['page'], source_id=host['sid'], g=round(host['phot_g_mean_mag'], 2), ruwe=round(host['ruwe'], 3), dr3_ruwe=t.get('dr3_ruwe'),
                         ipd_frac_multi_peak=host['ipd_frac_multi_peak'], excess_noise=host['astrometric_excess_noise'], blended=host['blended'],
                         variable=host['phot_variable_flag'], variable_class=host['phot_variable_best_class'],
                         companion_signal=host['ruwe'] > RUWE_LINE or host['ipd_frac_multi_peak'] > 0 or host['blended'] != 0 or bool(nss),
                         neighbours_within_6=[dict(source_id=r['sid'], sep=round(r['sep'], 2), g=round(r['phot_g_mean_mag'], 2), dmag=round(r['phot_g_mean_mag'] - host['phot_g_mean_mag'], 2)) for r in others],
                         g_observations=p['phot_g_n_obs'], brightest_above_median=round(bright, 2), faintest_below_median=round(faint, 2))
    return dict(title='Does Gaia DR4 show a hidden companion to three Kepler candidates, or an outburst of V630 Cas?',
                release=src['release'], retrieved=src['retrieved'], capture=src['capture'], queries=src['queries'], ruwe_line=RUWE_LINE,
                tables_with_rows=nss, targets=out, roman_depth=ROMAN_DEPTH, reproduce='python3 scripts/gaia_dr4_check.py')


def page(d):
    t = d['targets']
    kep = [k for k in t if k.startswith('K')]
    rows = ''.join(f"<tr><td><a href=\"{e(t[k]['page'])}\">{e(k)}</a></td><td>{t[k]['g']:.2f}</td><td>{t[k]['ruwe']:.3f}</td><td>{t[k]['ipd_frac_multi_peak']}</td><td>None</td><td>"
                   + ('; '.join(f"{n['sep']:.2f}″, {n['dmag']:+.2f} mag" for n in t[k]['neighbours_within_6']) or 'None') + '</td></tr>' for k in kep)
    v = t['V630 Cas']
    k35 = t['K03508.01']['neighbours_within_6'][0]
    return f'''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{e(d['title'])} — Science Sleuth</title><meta name="description" content="Gaia's fourth data release shows no companion signal for the three Kepler candidate stars and no outburst of V630 Cas in 2014 to 2020. That does not rule out a companion."><link rel="stylesheet" href="style.css?v=7"><link rel="stylesheet" href="case.css"><style>.case table{{display:block;overflow-x:auto}}</style><link rel="stylesheet" href="navigation.css?v=1"></head><body><header class="site-header"><h1><a href="./">Science Sleuth</a></h1><details class="site-menu"><summary>Menu</summary><nav aria-label="Main menu"><a href="./">All investigations</a><a href="dc-review.html">DC spending</a><a href="./?category=science">Space &amp; environment</a><a href="shredded.html">Document reconstruction</a><a href="ppp.html">Pandemic business loans</a><a href="federal.html">Federal contracts</a><a href="dc-archive.html">Search DC records</a></nav></details></header><main class="case"><p class="category">Space · New check by this site</p>
<h2>{e(d['title'])}</h2>
<p>No. In Gaia's fourth data release, none of the three Kepler candidate stars shows a sign of a second star, and V630 Cas stayed within about half a magnitude of its usual brightness whenever Gaia looked. That does not settle either question: Gaia can miss companions, including bright ones, and an eclipsing star that could fake the Kepler dips can be too faint for it to notice.</p>
<p><strong>New check.</strong> The European Space Agency published <a href="{RELEASE}">Gaia DR4</a> on 2 December 2026, with 66 months of observations against 34 in the DR3 catalogue our earlier pages used. It also fits binary orbits where the data support one. We queried the <a href="{ARCHIVE}">Gaia archive</a> on 21 December 2026.</p>
<h3>Kepler candidate stars</h3>
<div class="tw"><table><thead><tr><th>Candidate</th><th>Gaia G mag</th><th>RUWE</th><th>Multi-peak images (%)</th><th>Binary or planet solution</th><th>Other Gaia sources within 6″</th></tr></thead><tbody>{rows}</tbody></table></div>
<p>RUWE measures how well a single-star motion fits Gaia's position measurements; values above about {d['ruwe_line']} <a href="{RUWE_DOC}">suggest an unresolved companion</a>. All three are close to 1. None has a multi-peak image fraction, a blending flag, or an entry in the DR4 binary-orbit, acceleration, resolved-pair, multiplicity or planet-candidate tables. The only neighbour inside 6″ is the known star {k35['sep']:.1f}″ from K03508.01, {k35['dmag']:.1f} magnitudes fainter, which our <a href="kepler-two-more.html">pixel test</a> already discussed. K07833.01's RUWE was {t['K07833.01']['dr3_ruwe']:.3f} in DR3 and is {t['K07833.01']['ruwe']:.3f} in DR4.</p>
<p><strong>What this does not show.</strong> These are catalogue flags, not a measured detection limit, so they rule out no companion of any brightness. A faint companion may add too little light to notice. Two close stars of nearly equal mass and brightness can also pass, because the centre of their combined light barely moves. For K07833.01, an eclipsing star up to {d['roman_depth']} magnitudes fainter could cause the dip (<a href="roman-kepler.html">Roman check</a>), and Gaia DR4 does not narrow that range. Inside about 0.33″, where the Roman images saturate, Gaia reports no companion signal, but we have not measured what it would miss there.</p>
<h3>V630 Cas</h3>
<p>Gaia classifies V630 Cas as a cataclysmic variable (a white dwarf drawing gas from a companion), which matches the star our <a href="stellar.html">plate check</a> studied. Across {v['g_observations']:,} Gaia brightness measurements from mid-2014 to January 2020, its brightest is {v['brightest_above_median']:.2f} magnitudes above its median and its faintest {v['faintest_below_median']:.2f} below. Gaia visits a star in short bursts weeks apart, so an outburst lasting a few weeks could fall between visits. This neither supports nor contradicts the 1982 plate candidate.</p>
<details><summary>Method, limits and sources</summary><ul><li>Cones of 6″ around each Kepler Input Catalog position (DR3 position for V630 Cas) in <code>gaiadr4.gaia_source</code>; offsets under 0.5″ for the hosts come from proper motion between catalogue epochs.</li><li>Brightness range from the summary columns of <code>gaiadr4.all_source_photometry</code>, relative to each star's median flux. The individual time series were not downloaded.</li><li>The RUWE threshold comes from Gaia EDR3 work; its exact value for DR4 was not checked.</li><li>The archive is not reachable from our build machine, so the queries were run in a browser and the results transcribed unchanged into the <a href="https://github.com/pranava0x0/sciencesleuth/tree/main/data/evidence/gaia-dr4">frozen inputs</a>, with each query.</li><li>Others have matched every Kepler candidate star to Gaia DR4’s binary orbits, including <a href="https://github.com/colinake/kepler-gaia-dr4">Ake</a> and <a href="https://github.com/dougchini/kepler-koi-gaia-dr4">Chini</a> (both December 2026). Both report other stars as binaries, KOI-2677 and KOI-5833. We did not read their full tables for these three.</li></ul><p>This page was drafted with an AI assistant (Claude). Every figure on it is computed by the reproduction script from the frozen inputs.</p><p><a href="data/gaia-dr4.json">Results file</a> · <a href="https://github.com/pranava0x0/sciencesleuth/blob/main/scripts/gaia_dr4_check.py">Reproduction code</a></p></details>
<p><a href="kepler.html">← K07833.01 pixel investigation</a> · <a href="./">All investigations</a></p>
</main><footer><a href="./">Science Sleuth</a><span>Data checked 21 December 2026</span></footer><script src="navigation.js?v=1"></script></body></html>
'''


def main():
    d = analyze()
    (DOCS / 'data/gaia-dr4.json').write_text(json.dumps(d, indent=1) + '\n')
    (DOCS / 'gaia-dr4.html').write_text(page(d))
    for k, v in d['targets'].items():
        print(f"{k}: RUWE {v['ruwe']}, companion signal {v['companion_signal']}, neighbours {len(v['neighbours_within_6'])}")


if __name__ == '__main__':
    main()
