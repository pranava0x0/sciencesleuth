# Could weather stations see the dimmer edge of the Sun?

Science Sleuth · 27 December 2026 · [Interactive curves](../../docs/eclipse-edge.html) · [Local plan](eclipse-edge-plan.md) · [Derived measurements](../../docs/data/eclipse-edge.json) · [Code](../../scripts/eclipse_edge.py)

**The planned comparison passed, but neither single-sided daylight estimate passed all the same tests.** A fixed dim-rim model reduced mean absolute error by 24.34% relative to uniform brightness, from 4.934 to 3.733 percentage points of estimated ordinary light. That is a 1.201-point improvement. The errors on days without an eclipse were larger than this difference even at the best station-day. The comparison does not isolate limb darkening from atmospheric or instrument effects.

Solar limb darkening is established. For prior eclipse measurements see [Bernhard and Petkov (2019)](https://doi.org/10.5194/acp-19-4703-2019). Here the question is whether a simple brightness model helps predict the signal in ordinary five-minute broadband measurements. We chose the Southwest for a useful range of eclipse coverage. We recorded the five sites, controls and scoring rules before retrieving their radiation data. The local plan has no independent timestamp. There was no substitution for the missing station, tuning of sky conditions or fitting of a solar coefficient.

## Eclipse results

October 14, 2023. Values are percentage points, except the three counts. Shallow and deep differences are signed means of measured minus uniform light. The expected signs are positive at 10–35% obscuration and negative at 65% or more. The primary score includes intermediate obscurations too.

| Site | Usable / expected | Shallow / deep bins | Uniform error | Dim rim error | Shallow difference | Deep difference |
|---|---:|---:|---:|---:|---:|---:|
| Torrey | 27/27 | 9 / 8 | 3.866 | 2.085 | +2.314 | −7.473 |
| Cortez | 0/28 | 0 / 0 | — | — | — | — |
| Socorro | 28/28 | 10 / 9 | 7.069 | 6.222 | +10.865 | −6.139 |
| Las Cruces | 29/29 | 11 / 8 | 5.800 | 4.611 | −2.912 | −3.814 |
| Yuma | 27/27 | 10 / 6 | 3.002 | 2.013 | +4.323 | −3.557 |

All four eligible sites favored the dim rim. Three showed both signs. The gate required at least four eligible sites, at least four wins, at least a 20% reduction in the equal-site mean and at least three sites with both signs. Removing Torrey, Socorro, Las Cruces or Yuma in turn gave reductions of 19.05%, 31.24%, 25.95% and 22.80%. Each omission leaves only three sites, below the eligibility minimum. The 111 retained bins share one eclipse, overlapping weather systems and common calibration assumptions. They cannot be treated as 111 independent tests.

At Torrey in the bin ending at 16:30 UTC, a uniform disk leaves 11.16% of the light. The dim rim leaves 7.77%. The measured fraction is only 5.48%. Thus even the preferred curve overestimates that interval. The brightness effect is small compared with some station residuals.

## Controls

| Daylight scale | Uniform error | Dim rim error | Reduction | Wins | Both signs |
|---|---:|---:|---:|---:|---:|
| Interpolated between both anchors | 4.934 | 3.733 | 24.34% | 4/4 | 3/4 |
| Early anchor only | 7.384 | 6.941 | 6.01% | 3/4 | 3/4 |
| Late anchor only | 5.653 | 4.188 | 25.92% | 4/4 | 1/4 |

With the early anchor alone, Yuma favored the uniform disk, 6.83 versus 7.61 points. With only the late anchor, Torrey alone kept both signs. Results are particularly sensitive to what counts as uneclipsed light. At Socorro the two scale factors were 0.754 and 0.999. At Torrey they were 0.996 and 1.044. The anchor ratios do not diagnose cloud cover.

For the adjacent-day checks, we reused the October 14 clock-time template and the same selection of bins. Each day supplies its own two anchor estimates. The table reports mean absolute errors in percentage points across each station-day.

| Site | October | No eclipse | Uniform | Dim rim |
|---|---:|---:|---:|---:|
| Torrey | 13 | 27.36 | 68.34 | 69.84 |
| Torrey | 15 | 2.28 | 51.29 | 52.79 |
| Socorro | 13 | 1.46 | 50.77 | 52.29 |
| Socorro | 15 | 2.71 | 52.02 | 53.54 |
| Las Cruces | 13 | 8.60 | 52.66 | 54.28 |
| Las Cruces | 15 | 4.10 | 51.66 | 53.10 |
| Yuma | 13 | 6.00 | 49.79 | 51.10 |
| Yuma | 15 | 7.64 | 51.45 | 52.76 |

No eclipse won all eight comparisons. Cortez had no usable test bins or baseline on either adjacent day. This control tests whether copying the large light dip helps on ordinary days. It cannot rule out a small atmospheric contribution during the event or validate an exact solar intensity profile.

## Geometry and measurement

Eclipse Predictions by Fred Espenak, NASA's GSFC. We checked the permission and acknowledgment on the [October 2023 element table](https://eclipse.gsfc.nasa.gov/SEbeselm/SEbeselm2001/SE2023Oct14Abeselm.html). The [path table](https://eclipse.gsfc.nasa.gov/SEpath/SEpath2001/SE2023Oct14Apath.html) provides a separate tabulation of the same astronomy. The published 16:24, 16:30 and 16:34 UTC center coordinates reduce to separations below 0.0001 solar radii and reproduce all three Moon-to-Sun diameter ratios at the printed precision. This tests conventions and arithmetic, not an independent ephemeris. No source imagery was copied.

- Evaluate the published polynomial coefficients in hours from 18:00 terrestrial time, using the supplied 70.5 s difference and adjusting Greenwich hour angle by −70.5/239.34 degrees. Use the station’s rounded latitude and east-positive longitude at zero height on a WGS84 ellipsoid. Project the observer onto the plane perpendicular to the shadow axis. Subtract those coordinates from the published axis coordinates. Correct the two cone radii by the line-of-sight projection times their respective cone slopes.
- In this annular case the local sum and difference radii give the apparent sizes. With corrected radii L1 and L2 use (L1 + L2)/2 for the Sun and (L1 − L2)/2 for the Moon. This is an approximation using the published shadow conventions. The actual lunar limb, site elevation, refraction and small clock differences are omitted.
- Use 800 concentric equal-width rings. The unblocked arc fraction of each ring is weighted by radius for a uniform Sun or by radius times 0.4 + 0.6 sqrt(1 − r²) for the dim rim. Each model divides by its own unobscured sum. The fixed 0.6 is a simple [gray-atmosphere approximation](https://doi.org/10.3847/1538-4357/ae29ea), not a calibration to the instruments. Average ten midpoint samples per bin. The plotted disk is a midpoint illustration. The screen positions show relative projected motion, not a horizon view.
- Take 48 end times at 15:05–19:00 UTC. For scores require at least 10% mean area covered. Estimate ordinary global horizontal light with the [Haurwitz expression](https://pvlib-python.readthedocs.io/en/stable/reference/generated/pvlib.clearsky.haurwitz.html), 1098 c exp(−0.059/c), using geometric rather than refraction-corrected zenith cosine c. Average across the same substeps. Only the slow solar direction terms are extrapolated into the early anchor just before 15:00 terrestrial time. Shadow calculations stay within the published interval.
- Take median observed-to-curve ratios for positive readings ending at 14:50, 14:55, 15:00 and separately at 19:15, 19:20, 19:25 UTC. Interpolate those scale factors linearly between window centers. Divide observed light by the scaled curve. Never clip ratios above one. A zero quality flag alone is insufficient. Negative sentinel readings are excluded. Require all anchors, 90% primary coverage and at least two usable shallow and two deep bins.

## Weather sources and verification

Palecki, M.A., J.H. Lawrimore, R.D. Leeper, J.E. Bell, S. Embler and N. Casey (2013), [U.S. Climate Reference Network Products](https://doi.org/10.7289/V5H13007), NOAA National Centers for Environmental Information. Subhourly global solar radiation and quality codes, October 13–15, 2023, accessed December 27, 2026. [Network description by Diamond et al. (2013)](https://doi.org/10.1175/BAMS-D-12-00170.1). We checked [use constraints and citation requirements](https://www.ncei.noaa.gov/metadata/geoportal/rest/metadata/item/gov.noaa.ncdc%3AC00546/html) and the [public file guide](https://www.ncei.noaa.gov/pub/data/uscrn/products/subhourly01/README.txt) before retrieval. Original calculations and derived ratios only. No station files are redistributed.

For each [2023 annual file](https://www.ncei.noaa.gov/pub/data/uscrn/products/subhourly01/2023/), the filename is CRNS0101-05-2023- followed by the station key and .txt. Bytes 11080800–11197439 inclusive contain 864 end-stamped records from October 13 at 00:05 through October 16 at 00:00. Five ranges total 583,200 bytes. The receipt holds the individual range hashes, station IDs and coordinates. No fallback to full files. The five station keys are UT_Torrey_7_E, CO_Cortez_8_SE, NM_Socorro_20_N, NM_Las_Cruces_20_N and AZ_Yuma_27_ENE.

Run `python3 -B scripts/eclipse_edge.py` to check saved scores or add `--live` to verify the NASA element page hash and rerun against all five pinned ranges. The code transcribes the fixed coefficients. Run `python3 -B scripts/test_eclipse_edge.py` for offline regressions. In the receipt, each model row gives UTC end minute, uniform and dim-rim visible fractions, then midpoint x, y and lunar radius in solar-radius units. Daily ratios use the interpolated baseline. The first and last keys represent the separate scale checks.

A second calculation re-read each range by fixed character positions. It used geocentric coordinates, analytic circle overlap and adaptive quadrature for the additional brightness term. All 240 model bins agreed within 0.000019 of unobscured light. All available station-day errors for both models under all three daylight estimates agreed within 0.00002. These numerical comparisons check implementation only.
