# How sharply does ground motion change across the San Andreas Fault?

Science Sleuth · 27 December 2026 · [Interactive comparison](../../docs/fault-width.html) · [Frozen local design](fault-width-plan.md) · [Derived receipt](../../docs/data/fault-width.json)

A GPS velocity profile with a narrow bend predicted withheld cells better in the creeping corridor. A broad bend won at Carrizo. Both cleared the planned test. The contrast in slip behavior was [known before selection](https://www.usgs.gov/publications/detection-a-locked-zone-depth-parkfield-california-segment-san-andreas-fault). Our contribution is the spatial prediction comparison, including an exploratory attempt to bridge a gap in the network. There was no blind discovery of fault behavior.

## Inputs and source checks

Before retrieving the measurements we checked [USGS terms](https://www.usgs.gov/information-policies-and-instructions/copyrights-and-credits), the [public data record](https://data.usgs.gov/datacatalog/data/USGS%3A62a3c998d34ec53d2770be4c) and [ScienceBase access guidance](https://www.usgs.gov/sciencebase-instructions-and-documentation/api-and-web-services). USGS-produced data are generally public domain. The accompanying metadata reserve third-party rights. We used a public anonymous table and provide our own computed summaries and diagrams. No original files, instrument identifiers from the GPS network, maps or photographs are republished.

- Y. Zeng (2022), [2023 NSHM western United States GPS velocities](https://doi.org/10.5066/P9MXY6RC), U.S. Geological Survey data release. The [agency listing](https://www.usgs.gov/data/2023-nshm-western-united-states-gps-velocities) is dated June 23, 2022. The file header says version 1.0 and release date 2021/02/09. The 2023 label refers to the National Seismic Hazard Model. None of those labels supplies a common observation date.
- ScienceBase item 62a3c998d34ec53d2770be4c, anonymous `nshm2023_wus_v1.txt`, 319,151 bytes. SHA-256 `284c132727890437ceb0341b9f8db436f10caa0d9f60f55026ef931578d61e78`. Catalog MD5 matched `1333b0b94b4c7abb8128d0febab5d18b`. Companion `nshm2023_GPS_velocity.xml`, SHA-256 `2e816990407bba8ad9c3b115abf3ec210d81fa2d4670ab125e54bb9230d66f40`. The XML describes survey and continuous solutions from seven sources combined in a common North American frame. We used the released velocities directly.
- All 4,979 rows passed numeric and physical range checks. There are 4,973 distinct printed coordinate pairs, six occurring twice. Position alone cannot distinguish duplicate instruments from shared or rounded positions. The processing description mentions removing uncertainties above 2 mm/year. In the released file, 17 rows exceed 2 in at least one component standard deviation. The filtering stage and exact statistic behind the description are unclear. **None of those 17 rows enters either corridor.** No additional uncertainty cuts or velocity-based exclusions.
- We transcribed four instrument locations from the indexed [1989 USGS Table 1, PDF page 11](https://pubs.usgs.gov/of/1989/0650/report.pdf#page=11). We used decimal minutes and California north/west signs. No visual verification of the original page. See the plan for the exact values. Later USGS instrument summaries for [Melendy Ranch](https://pubs.usgs.gov/of/2024/1011/ofr20241011.pdf#page=61), [Twisselman Ranch](https://pubs.usgs.gov/of/2024/1011/ofr20241011.pdf#page=95) and [Panorama Hills](https://pubs.usgs.gov/of/2024/1011/ofr20241011.pdf#page=97) and the [Slack Canyon compilation](https://pubs.usgs.gov/of/2013/1165/pdf/ofr2013-1165_appendixD.pdf#page=36) support the approximate locations and contrasting surface slip. No creepmeter rates entered the fits.

## Planned comparison

We fixed the plan locally before reading velocity rows, after seeing file metadata, availability and the title. There is no independent timestamp. The local plane places distance x across a straight segment, positive northeast, and s along it from northwest to southeast. The target is the horizontal velocity projected toward the northwest parallel to that segment. Fit an intercept and multiplier on atan(x/w), with w fixed at 1 or 15 km, or on x alone. The arctangent changes by half its full asymptotic range between −w and +w. This is a comparison of shapes. Neither w estimates a physical depth.

| Coverage | Creeping | Carrizo |
|---|---:|---:|
| Segment length in km | 77.296 | 64.709 |
| Rows → occupied 4 km squares | 33 → 29 | 50 → 47 |
| Held out by quarter from northwest | 9, 7, 6, 7 | 13, 10, 14, 10 |
| Within 15 km, southwest / northeast | 11 / 6 | 18 / 13 |
| Minimum training cells by side | 10 / 9 | 19 / 13 |

Each cell contributed once to the pooled mean absolute error. Units throughout are mm/year. The rows below give the errors for each model.

| Test | Creeping narrow | Broad | Line | Carrizo narrow | Broad | Line |
|---|---:|---:|---:|---:|---:|---:|
| 4 km cells | **2.4635** | 5.6019 | 7.5502 | 2.9198 | **0.8476** | 1.5224 |
| Each row | 2.7908 | 6.4496 | 8.3956 | 2.9511 | 0.8614 | 1.4475 |
| 8 km cells | 2.4635 | 5.6019 | 7.5502 | 3.0082 | 0.8232 | 1.5509 |
| Bend shifted 10 km southwest | 8.3896 | 6.6827 | — | 3.6981 | 2.3550 | — |
| Bend shifted 10 km northeast | 9.0350 | 7.3689 | — | 3.1854 | 1.2720 | — |
| Perpendicular motion | 0.7823 | 0.7119 | — | 0.6568 | 0.6451 | — |

The expected winners reduced error by 56.02% and 70.97% relative to the rival curve, above the 20% threshold. Both sloped down in every training fit and beat both alternatives in each withheld quarter. The unpooled and 8 km reruns passed the original coverage and score rules. At 8 km the creeping sample stayed at 29 cells, giving no extra replication. Carrizo fell to 36. Moving only the model center hurt both winners, reversing the creeping preference in both directions. The perpendicular control failed to reproduce the contrast. The broad model won narrowly in both sections. Lower overall perpendicular errors also reflect a different range of velocities.

## Exploratory checks after scoring

- **Can we predict the missing center?** Fit only on cells with |x| > 10 km and score only those with |x| ≤ 10. In the creeping section 15 cells predicted 14. Narrow, broad and linear errors were 3.415, 8.925 and 10.901. At Carrizo 22 predicted 25 with errors of 5.177, 1.274 and 1.419. The broad curve barely improved on a line at Carrizo. This different split of the same sample has no separate pass rule.
- **How far are other landmarks from the lines?** Using the same projection and the indexed 1989 positions of Bitterwater and Monarch Peak, x is −0.15 and −0.94 km. At [Wallace Creek, exercise §2.3](https://cdn.serc.carleton.edu/files/getsi/teaching_materials/imaging_active_tectonics/student_materials/unit_2_student_exercise.v2.pdf#page=4), the approximate point 35.271° N, 119.827° W gives −0.76 km. These spot checks cannot validate the whole trace. Even a sub-kilometer offset matters for the narrow model.

The two sections were chosen for their different histories. Neighboring cells can share errors, and a held-out quarter may border training cells. Shared reference-frame adjustments, uneven spacing, other faults, variations along strike and uncertain geometry remain plausible influences. We did not infer individual station independence, statistical significance, locking depth, a universally optimal width or earthquake timing.

## Reproduction

Run `python3 -B scripts/fault_width.py --live` for the exact source replay. The script requires curl, caps the anonymous file at 350,000 bytes, checks its SHA-256 and compares the complete result with the saved receipt. No download is retained. The default offline run checks primary fits, shifts, perpendicular and central scores against display cells rounded to 0.01, allowing 0.02 in the rounded replay. Source scores use full-precision inputs. The unpooled and 8 km sensitivities require original rows. Run `python3 -B scripts/test_fault_width.py` for regression tests.

The receipt arrays named cells give cross-line distance in km, zero-based quarter, northwest velocity and perpendicular velocity. Each fit triple gives intercept, multiplier and held-out mean absolute error. A separate NumPy check used a fresh byte-matched source read, bearing rotation, unique floor bins and least squares by matrix decomposition. After correcting the checker's initially reversed cross-axis orientation, all primary, unpooled and coarser fit triples and all planned control errors agreed within 0.0000001. It also confirmed both central-strip comparisons. This was an implementation check on the same data.
