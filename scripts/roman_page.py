"""Build docs/roman-kepler.html from docs/data/roman-kepler-field.json (standard library only)."""
import html
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / 'docs/data/roman-kepler-field.json'
OUT = ROOT / 'docs/roman-kepler.html'
DIP_PPM = 276.0
REPO = 'https://github.com/pranava0x0/sciencesleuth/blob/main/'


def eclipse_depth(dmag, dip_ppm=DIP_PPM):
    """Fraction of its own light a blended star dmag fainter must lose to cause the dip (blend much fainter than target)."""
    return dip_ppm * 1e-6 * 10 ** (0.4 * dmag)


def blend_limit(depth=0.5, dip_ppm=DIP_PPM):
    """Faintest blend (magnitudes fainter than the target) that can cause the dip."""
    return 2.5 * math.log10(depth / (dip_ppm * 1e-6))


def pct(x):
    return f'{round(100 * x)}%'


def table(head, rows):
    h = ''.join(f'<th>{c}</th>' for c in head)
    b = ''.join('<tr>' + ''.join(f'<td>{c}</td>' for c in r) + '</tr>' for r in rows)
    return f'<table><thead><tr>{h}</tr></thead><tbody>{b}</tbody></table>'


def build(d):
    e = html.escape
    t = d['target']
    curve = [c for c in d['contrast_curves']['both'] if c['dmag_90'] is not None]
    at = {c['sep_arcsec']: c['dmag_90'] for c in curve}
    limit = blend_limit()
    srcs = d['target_sources_within_4arcsec']['confirmed']
    near = srcs[0]
    shift = {r['case']: r for r in d['parameter_space']['results']}
    same, median = shift['same colour as target'], shift['median field colour']
    lo, hi = (eclipse_depth(m) for m in sorted(near['dmag_F146']))
    med_depth = eclipse_depth(sum(near['dmag_F146']) / 2 + median['shift_mag'])
    nt, ch, cov = d['null_test'], d['chance_alignment'], d['koi_coverage_program1087']
    disp = cov['covered_by_disposition']
    import datetime
    g = datetime.date.fromisoformat(d['generated'])
    checked = f'{g.day} {g:%B %Y}'
    title = 'Does a Roman telescope image show a second star next to K07833.01?'
    desc = (f'Two Roman commissioning exposures show no second star near KIC {t["kic"]}, but they are deep '
            f'enough to rule out every possible culprit only from 1.25 arcseconds outward.')
    curve_rows = [(f'{c["sep_arcsec"]}″', f'{c["dmag_90"]} mag',
                   'yes' if c['dmag_90'] >= limit else 'no') for c in curve]
    src_rows = [(f'{s["sep_arcsec"]:.2f}″', f'{s["pa_deg"]:.0f}°',
                 ' / '.join('not measured' if m is None else f'{m:.2f}' for m in s['dmag_F146']),
                 ' / '.join('–' if x is None else f'{x:.0f}' for x in s['snr'])) for s in srcs]
    prior = ''.join(f'<li><a href="https://arxiv.org/abs/{e(p["arxiv"])}">{e(p["title"])}</a>: {e(p["note"])}</li>'
                    for p in d['prior_work']['relevant'])
    limits = ''.join(f'<li>{e(x)}</li>' for x in d['limitations'])
    body = f'''<p class="category">Space · New check by this site</p>
<h2>{title}</h2>
<p>No second star appears, but the search is deep enough only from 1.25 arcseconds outward. <a href="kepler.html">K07833.01</a> is a Kepler planet candidate whose star, KIC {t["kic"]}, dims by {DIP_PPM:.0f} parts per million every 173 days. A fainter eclipsing star hidden in the same Kepler pixel could cause the same dip. The Roman Space Telescope photographed this star twice on 3 November 2026 during commissioning, with pixels 0.11″ wide against Kepler's 4″. Between 0.5″ and 1.25″ the images rule out only the brighter possible culprits, and inside 0.33″ the star saturates the detector. This does not show that K07833.01 is a planet.</p>
<figure><img src="assets/roman/kic7300182-roman-cutout.png" alt="Two rows of three panels, one row per Roman exposure of KIC {t["kic"]}: the image, the image after subtracting a model of the star built from nearby stars, and a signal-to-noise map. A dashed circle marks 1.5 arcseconds. No bright peak lies inside the circle."><figcaption>Each row is one 28.5-second exposure in the F146 filter. Left: the star. Middle: after subtracting a model star built from neighbours. Right: signal-to-noise. Grey pixels are saturated or flagged. North is down in the detector frame; arrows show the directions. Data: <a href="https://archive.stsci.edu/missions-and-data/roman">Roman archive at MAST</a>, program {e(str(d["coverage"]["footprints_checked"][0]["program"]))}.</figcaption></figure>
<h3>How faint a second star could Roman have seen?</h3>
<p>We added artificial stars to the images at eight angles and counted a brightness as ruled out only when all eight were recovered in both exposures. A star must be within {limit:.2f} magnitudes of the target to cause the dip with an eclipse that blocks half its light. Roman reaches that depth from 1.25″ outward. It reaches {at[1.0]} magnitudes at 1.0″. At 0.5″ it reaches only {at[0.5]} magnitudes, and inside 0.33″ the star saturates the detector, so nothing can be ruled out there.</p>
<figure><img src="assets/roman/kic7300182-roman-contrast.png" alt="Line chart of the faintest companion ruled out against separation from the star. The limit deepens from {at[0.5]} magnitudes at 0.5 arcseconds to {at[1.5]} at 1.5 arcseconds; the region inside 0.33 arcseconds is shaded as saturated."><figcaption>Fainter is lower. The dotted line is the faintest star that could cause the dip with a 50% eclipse. Contrasts carry about ±0.2 magnitudes of uncertainty from the saturated target's brightness estimate.</figcaption></figure>
<p>Within 1.5″ and down to that brightness, the search covers {pct(same["excluded_fraction_area_weighted"])} of the sky area if a hidden star has the target's colour and {pct(median["excluded_fraction_area_weighted"])} at the median colour of stars in the field. Counted evenly by distance instead of by area, it covers {pct(same["excluded_fraction_uniform_in_separation"])} to {pct(median["excluded_fraction_uniform_in_separation"])}. A star physically bound to the target would most likely sit in the unsearched inner part.</p>
<h3>What did the images show near the star?</h3>
<p>Three faint sources appear in both exposures within 4″. None is in the Gaia catalogue. The nearest is {near["sep_arcsec"]:.2f}″ away, outside the 1.5″ zone, and {near["dmag_F146"][0]:.2f} to {near["dmag_F146"][1]:.2f} magnitudes fainter than the target. If it has the target's colour it would need to lose {pct(lo)} to {pct(hi)} of its light in each eclipse to cause the dip; at the median field colour it would need {pct(med_depth)}, which is impossible. We treat it as an unrelated background star: the same search around {nt["comparison_stars_in_both_exposures"]} comparison stars found {nt["mean_confirmed_sources_per_star"]} such sources per star on average.</p>
{table(['Separation', 'Angle east of north', 'Magnitudes fainter (exp. 1 / 2)', 'Signal-to-noise (exp. 1 / 2)'], src_rows)}
<details><summary>Limit at each separation</summary><div class="connection">{table(['Separation', 'Faintest star ruled out', f'Reaches the {limit:.2f} mag needed?'], curve_rows)}</div></details>
<details><summary>How do we know the search does not invent stars?</summary><div class="connection"><p>We ran the same search on {nt["comparison_stars_in_both_exposures"]} stars of similar brightness on the same detector. Each exposure alone produced {nt["mean_spurious_single_exposure_peaks_per_star"]} false peaks per star on average, mostly cosmic rays and subtraction residue. Requiring a peak in both exposures at the same sky position cuts the expected number of chance matches to {nt["expected_chance_coincidences_per_star"]} per star. The sources that survive are mostly real faint stars: their density is {ch["implied_density_per_arcsec2"]} per square arcsecond, which predicts {ch["expected_within_1.5arcsec"]:.2f} unrelated stars within 1.5″ of any target. A source near the target is therefore not evidence of a companion by itself.</p></div></details>
<details><summary>Has anyone else done this?</summary><div class="connection"><p>Yes, for other stars. A <a href="https://github.com/macrogrants/skydex/blob/main/findings/roman-gaia-dr4-exoplanet-companion-imaging.md">SkyDex report</a> dated 13 December 2026 searched the same public Roman images for companions of 158 Gaia planet and companion candidates, some of them Kepler stars, also by subtracting a model star and inserting artificial ones. We did not find K07833.01 in it. <a href="https://zenodo.org/records/25378424">Wilson Fung’s survey</a> of 14 December 2026 searched images from the same Roman program around 1,265 confirmed Kepler planet hosts. K07833.01 is an unconfirmed candidate, so it falls outside that list.</p><p>We searched arXiv on {e(d["prior_work"]["searched"].split(",")[0])} and found no paper that uses these Roman exposures of the Kepler field to image planet-candidate host stars. That does not rule out unpublished work. Related Roman commissioning papers:</p><ul>{prior}</ul><p>The same Roman program covers {cov["n_koi_covered"]:,} of the {cov["n_koi_total"]:,} Kepler objects of interest, including {disp["CANDIDATE"]:,} still listed as candidates, so the method can be repeated on them.</p></div></details>
<details><summary>What this check cannot show</summary><div class="connection"><ul>{limits}</ul><p>{e(d["status"])}</p><p>This page was drafted with an AI assistant (Claude). Every figure on it is read from the results file or computed from it by the page script.</p></div></details>
<p><a href="data/roman-kepler-field.json">Results file</a> · <a href="{REPO}docs/ROMAN-METHOD.md">Method and reproduction commands</a> · <a href="{REPO}scripts/roman_kepler_field.py">Analysis code</a> · <a href="https://science.nasa.gov/mission/roman-space-telescope/first-images/">NASA's first Roman images</a></p>
<p><a href="kepler.html">← The Kepler pixel investigation of K07833.01</a> · <a href="./">All investigations</a></p>'''
    return f'''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{title} — Science Sleuth</title><meta name="description" content="{e(desc)}"><link rel="stylesheet" href="style.css?v=7"><link rel="stylesheet" href="case.css"><style>.case>figure{{max-width:860px}}.case table{{display:block;overflow-x:auto}}</style><link rel="stylesheet" href="navigation.css?v=1"></head><body><header class="site-header"><h1><a href="./">Science Sleuth</a></h1><details class="site-menu"><summary>Menu</summary><nav aria-label="Main menu"><a href="./">All investigations</a><a href="dc-review.html">DC spending</a><a href="./?category=science">Space &amp; environment</a><a href="shredded.html">Document reconstruction</a><a href="ppp.html">Pandemic business loans</a><a href="federal.html">Federal contracts</a><a href="dc-archive.html">Search DC records</a></nav></details></header><main class="case">{body}
</main><footer><a href="./">Science Sleuth</a><span>Data checked {checked}</span></footer><script src="navigation.js?v=1"></script></body></html>
'''


def main():
    OUT.write_text(build(json.loads(DATA.read_text())))
    print(OUT.relative_to(ROOT))


if __name__ == '__main__':
    main()
