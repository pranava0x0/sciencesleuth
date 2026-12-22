"""Gaia DR4 transit candidates in the Kepler field that Kepler never flagged (standard library only).

Builds docs/data/gaia-dr4-transits.json and docs/gaia-dr4-transits.html from the frozen inputs in
data/evidence/gaia-dr4-transits/. The Kepler light-curve test is scripts/kepler_fold_check.js, run in a
browser on the MAST directory page; its output is kepler-check.json.

    python3 scripts/gaia_dr4_transits.py

A non-detection in Kepler data argues against the Gaia signal on that star; it does not say why Gaia saw it.
"""
import html
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EVID = ROOT / 'data/evidence/gaia-dr4-transits'
DOCS = ROOT / 'docs'
PAPER = 'https://arxiv.org/abs/2612.03385'
MAST_DIR = 'https://archive.stsci.edu/missions/kepler/lightcurves/0038/003850464/'
KOI_PAGE = 'https://exoplanetarchive.ipac.caltech.edu/cgi-bin/DisplayOverview/nph-DisplayOverview?objname=KOI-6930.01'
GAIA_ARCHIVE = 'https://gea.esac.esa.int/archive/'


def e(s):
    return html.escape(str(s), quote=True)


def analyze():
    src = json.loads((EVID / 'inputs.json').read_text())
    k = json.loads((EVID / 'kepler-check.json').read_text())['result']
    g, n = src['gaia'], src['nasa']
    tr = {r[0]: dict(zip(g['transit_fields'], r)) for r in g['transits']}
    ids = {r[1]: r[0] for r in g['transit_rows_without_known_system']}
    t951, t967 = tr[ids['Gaia-TROI-00951']], tr[ids['Gaia-TROI-00967']]
    depth = lambda mmag: 1 - 10 ** (-0.4 * mmag / 1000)
    koi = n['koi']['7886329']
    dr25 = n['dr25_tce']['7886329']
    ratio = t967['transit_period'] / dr25[0][1]
    assert abs(k['expected_depth_ppm'] - depth(t951['transit_depth_mmag']) * 1e6) < 1
    return dict(
        title='Do the Gaia DR4 transit candidates in the Kepler field show up in Kepler data?',
        retrieved=src['retrieved'], capture=src['capture'],
        box=dict(rows=g['box_rows'], transit_rows=g['box_transit_rows'], with_known_system=g['box_transit_rows_with_known_system'],
                 without=len(g['transit_rows_without_known_system']), kepler_targets=len(n['kepler_targets']), not_kepler_targets=n['not_kepler_targets']),
        troi_00951=dict(kepid=n['kepler_targets']['Gaia-TROI-00951']['kepid'], period=round(t951['transit_period'], 5), depth_mmag=round(t951['transit_depth_mmag'], 2),
                        depth_ppm=round(depth(t951['transit_depth_mmag']) * 1e6), duration_h=round(t951['transit_duration'] * 24, 1), gaia_points_in_transit=t951['num_in_transit'],
                        koi=None, tces=len(n['dr25_tce']['3850464']) + len(n['dr24_tce']['3850464']), quarters=len(k['quarters']), kepler_points=k['points'],
                        scatter_ppm=k['scatter_ppm'], deepest_box_ppm=k['deepest_box_ppm'], injected_recovered_ppm=k['injected_recovered_ppm']),
        troi_00967=dict(kepid=7886329, period=round(t967['transit_period'], 5), depth_mmag=round(t967['transit_depth_mmag'], 2), koi=koi['kepoi_name'],
                        koi_disposition=koi['disposition'], koi_period=koi['period'], koi_depth_ppm=koi['depth_ppm'], not_transit_like_flag=koi['fpflag_nt'],
                        dr25_period=dr25[0][1], dr25_depths=[t[2] for t in dr25], period_ratio=round(ratio, 3)),
        reproduce='python3 scripts/gaia_dr4_transits.py')


def page(d):
    a, b, x = d['troi_00951'], d['troi_00967'], d['box']
    return f'''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{e(d['title'])} — Science Sleuth</title><meta name="description" content="Gaia DR4 lists six transit candidates in the Kepler field with no known planet. Two are Kepler targets: one is a known Kepler false positive, and the other shows no dip in four years of Kepler data."><link rel="stylesheet" href="style.css?v=7"><link rel="stylesheet" href="case.css"><style>.case table{{display:block;overflow-x:auto}}</style><link rel="stylesheet" href="navigation.css?v=1"></head><body><header class="site-header"><h1><a href="./">Science Sleuth</a></h1><details class="site-menu"><summary>Menu</summary><nav aria-label="Main menu"><a href="./">All investigations</a><a href="dc-review.html">DC spending</a><a href="./?category=science">Space &amp; environment</a><a href="shredded.html">Document reconstruction</a><a href="federal.html">Federal contracts</a><a href="dc-archive.html">Search DC records</a></nav></details></header><main class="case"><p class="category">Space · New check by this site</p>
<h2>{e(d['title'])}</h2>
<p>Not as planets. Gaia's fourth data release lists {x['without']} transit candidates in and around the Kepler field that are not known planets. Two of them are stars Kepler watched for four years. Kepler saw one dim at a different period and had already rejected it as a false positive. The other, Gaia-TROI-00951, shows no dip at all in Kepler's light curve, although Gaia reports a dip of about {a['depth_ppm']:,} parts per million that Kepler would have seen easily.</p>
<p><strong>New check.</strong> Gaia DR4 was published on 2 December 2026. The <a href="{PAPER}">Gaia team's paper on these candidates</a> checks them against the TESS satellite, not Kepler, and says it cannot give a false-positive rate. We found no other check of these two stars; that does not prove none exists.</p>
<h3>Gaia-TROI-00951 (KIC {a['kepid']})</h3>
<p>Gaia reports a {a['depth_mmag']} millimagnitude dip ({a['depth_ppm']:,} parts per million) every {a['period']} days, lasting {a['duration_h']} hours, from {a['gaia_points_in_transit']} measurements taken during dips. Kepler observed this 13th-magnitude star in all {a['quarters']} quarters from 2009 to 2013, and NASA's pipeline found no repeating signal on it at any period (no threshold-crossing event in the DR24 or DR25 searches) and no Kepler object of interest.</p>
<p>We folded Kepler's {a['kepler_points']:,} good measurements at every period within 0.01 days of Gaia's. The deepest dip of Gaia's length is {a['deepest_box_ppm']} parts per million, against point-to-point scatter of {a['scatter_ppm']}. When we add Gaia's dip to the same data, the search recovers it at {a['injected_recovered_ppm']:,} parts per million. So a dip of Gaia's size at Gaia's period was not there between 2009 and 2013.</p>
<h3>Gaia-TROI-00967 (KIC {b['kepid']})</h3>
<p>Gaia reports a {b['depth_mmag']} millimagnitude dip every {b['period']} days. Kepler listed this star as <a href="{KOI_PAGE}">{e(b['koi'])}</a> and later classed it as a false positive with the "not transit-like" flag. NASA's final search found two dips of nearly equal depth ({b['dr25_depths'][0]:,} and {b['dr25_depths'][1]:,} parts per million) every {b['dr25_period']} days, the pattern an eclipsing pair of stars produces (our reading; Kepler's flags record only that the signal is not transit-like). Gaia's period is {b['period_ratio']} times that; we have not established why the two periods differ.</p>
<p><strong>What this does not show.</strong> Kepler stopped observing this field in 2013, and the Gaia DR4 measurements run from mid-2014 to January 2020, so the two never overlap in time. Gaia's period could be an alias of a different true period; NASA's own search of the Kepler data covered all periods from about half a day to hundreds of days and found nothing on this star. Two readings remain: a false alarm in Gaia's sparse sampling ({a['gaia_points_in_transit']} measurements in dips), or eclipses that began after 2013, which would be unusual. This check cannot tell them apart. The other {len(x['not_kepler_targets'])} candidates are outside Kepler's detectors and were not tested.</p>
<details><summary>Method, limits and sources</summary><ul><li>Gaia candidates: <code>gaiadr4.gaia_exoplanet_candidates</code> in the box RA 279–302°, Dec 36–53° ({x['rows']} rows, {x['transit_rows']} transit candidates, {x['with_known_system']} with a known planet name). Transit parameters from <code>gaiadr4.vari_planetary_transit</code> (depth in millimagnitudes).</li><li>Kepler matches: NASA Exoplanet Archive KOI, Kepler stellar, TOI and planet tables within 5″, and the DR24 and DR25 threshold-crossing-event tables by Kepler ID.</li><li>Kepler test: long-cadence PDCSAP flux with no quality flags, each quarter divided by a running median over ±0.75 days, a box of Gaia's duration searched over periods within 0.01 days of Gaia's in steps of 0.00005 days, with an injected-signal control. Code: <a href="https://github.com/pranava0x0/sciencesleuth/blob/main/scripts/kepler_fold_check.js">kepler_fold_check.js</a>, run on the <a href="{MAST_DIR}">MAST light-curve directory</a>.</li><li>The archives are not reachable from our build machine, so the queries and the Kepler test were run in a browser and the outputs transcribed unchanged into the <a href="https://github.com/pranava0x0/sciencesleuth/tree/main/data/evidence/gaia-dr4-transits">frozen inputs</a>.</li></ul><p>This page was drafted with an AI assistant (Claude). Every figure on it is computed by the reproduction script from the frozen inputs.</p><p><a href="data/gaia-dr4-transits.json">Results file</a> · <a href="https://github.com/pranava0x0/sciencesleuth/blob/main/scripts/gaia_dr4_transits.py">Reproduction code</a> · <a href="{GAIA_ARCHIVE}">Gaia archive</a></p></details>
<p><a href="gaia-dr4.html">← Gaia DR4 check of three Kepler candidates</a> · <a href="./">All investigations</a></p>
</main><footer><a href="./">Science Sleuth</a><span>Data checked 22 December 2026</span></footer><script src="navigation.js?v=1"></script></body></html>
'''


def main():
    d = analyze()
    (DOCS / 'data/gaia-dr4-transits.json').write_text(json.dumps(d, indent=1) + '\n')
    (DOCS / 'gaia-dr4-transits.html').write_text(page(d))
    print(d['troi_00951']['deepest_box_ppm'], d['troi_00967']['period_ratio'])


if __name__ == '__main__':
    main()
