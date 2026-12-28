# Can a cyclone’s wind pattern tell you which way it traveled?

Science Sleuth · 27 December 2026 · [Interactive pairs](../../docs/wind-turn.html) · [Protocol](wind-turn-plan.md) · [Exploratory control](wind-turn-clock.md) · [Result ledger](../../docs/data/wind-turn.json)

Of 52 Atlantic cyclones with a qualifying pair, 46 had a larger north-versus-south balance when traveling west. Only 27 showed both expected signs. Picking the earlier observation as westbound got 45 right. The rules disagreed seven times, with four wins for wind reach. The Atlantic met the planned criteria, but the time shortcut, small reverse-order sample and latitude sensitivity limit the inference. The separate Pacific test was inconclusive.

## Sources, rights and timing

We checked [National Hurricane Center terms](https://www.nhc.noaa.gov/disclaimer.shtml), access guidance, [archive listings](https://www.nhc.noaa.gov/data/) and field definitions before downloading the tracks. The terms permit reuse of public-domain government information unless marked otherwise. We found no separate restriction on these files. Selected values credit the U.S. National Oceanic and Atmospheric Administration, National Hurricane Center (NHC). The estimates remain as reported. The selection, displacement calculations, diagrams and interpretation are Science Sleuth’s own work. No raw archives, storm names, official graphic products or personal information are included.

The two protocols have local hashes without independent timestamps. The first predates inspection of either full track file. We saw format examples in the documentation. The second was written after the first results, before matching against other storms. The 5° follow-up limit was recorded then. The split of the residual looser group was examined afterward.

| Official file | Bytes | SHA-256 |
|---|---:|---|
| [Atlantic 1851–2025](https://www.nhc.noaa.gov/data/hurdat/hurdat2-1851-2025-092326.txt) | 7,071,568 | `75202780ce56c8458f16fbef5fb8a026b99b00878dbb95c458211b3e6ef125b4` |
| [Northeast and north-central Pacific 1949–2025](https://www.nhc.noaa.gov/data/hurdat/hurdat2-nepac-1949-2025-092926.txt) | 4,087,516 | `caece626f7038db64a803a73f5985b563693f0130f3ff16b4b0a0a93c7aa0507` |
| [Atlantic format guide](https://www.nhc.noaa.gov/data/hurdat/hurdat2-format-atl-1851-2021.pdf) | 227,296 | `918d1b332c4b4a5a27544141cead95d375cede55b19f72503a35f3123541475e` |
| [Pacific format guide](https://www.nhc.noaa.gov/data/hurdat/hurdat2-format-nencpac-1949-2021.pdf) | 160,968 | `98a539b778af53962ca4d503d282c2ac01d786162cdd48d84c1613169c6a6be5` |

See Landsea & Franklin (2013), *Atlantic Hurricane Database Uncertainty and Presentation of a New Database Format*, cited by NHC. The guides describe quadrant maxima at five-nautical-mile resolution from 2004 onward. For external observational context, [Tamizi et al. (2020)](https://doi.org/10.1175/MWR-D-20-0196.1) analyzed satellite scatterometer passes and found stronger winds on the right in the Northern Hemisphere. That provides a physical motivation, not independent validation of the reach estimates. The Pacific file supplies separate storm records under similar analysis practices. Positions and radii are retrospective estimates from a common system. Track motion may inform analysts’ wind estimates. We have no independent sensor check of these specific pairs.

## Selection and score

Use the year in each official storm identifier. Starting with the complete 2004–2025 cohorts, apply exclusions top to bottom. A fix is one recorded observation time. Neighboring center positions come from the full storm track, including ineligible fixes.

| Count | Atlantic | Pacific |
|---|---:|---:|
| Fixes in cohort | 11,885 | 12,292 |
| Outside six-hour clock | 356 | 91 |
| Outside tropical storm or hurricane status, or below 40 knots | 5,951 | 6,641 |
| Incomplete or entirely zero radii | 0 | 1 |
| Missing an exact six-hour neighbor | 30 | 14 |
| Insufficient east–west motion | 2,630 | 1,942 |
| Eligible fixes | 2,918 | 3,603 |
| Storm records in cohort | 388 | 438 |
| No eligible fix | 110 | 145 |
| Only one direction | 217 | 278 |
| Both directions but no time and wind match | 9 | 1 |
| Selected storms | **52** | **14** |

The pair arrays put west first regardless of chronology. Each point retains UTC, latitude in degrees north, signed 12-hour east and north displacement in nautical miles, maximum wind in knots and the four reported 34-knot reaches in nautical miles ordered NE, SE, SW, NW. Zero is retained. Negative missing codes are excluded. See the protocol for direction, matching and tie-breaks. Wind reach never determined which eligible pair to keep. A turn means opposite zonal directions at the selected times. We did not locate an exact turning point.

Compute A = (NE + NW − SE − SW) / (NE + NW + SE + SW). Rank by A. A tie loses. The switch test additionally requires A west > 0 and A east < 0. The perpendicular control uses east versus west reach with both signs tried. Rotating a balance is a specificity check, not a randomization test.

| Test | Atlantic | Pacific |
|---|---:|---:|
| Correct rankings | 46/52 | 11/14 |
| Ties | 0 | 0 |
| Expected sign switch | 27/52 | 5/14 |
| Median A west minus A east | 0.242118 | 0.120996 |
| Rotated, either orientation | 24 or 25 | 6 or 8 |
| West first, correct rankings | 42/45 | 10/13 |
| East first, correct rankings | 4/7 | 1/1 |
| All eight radii positive | 35/38 | 9/10 |
| Equal maximum winds | 36/39 | 8/10 |
| Larger absolute change than same-direction pair | 32/46 | 9/10 |

The Atlantic met the 20-storm minimum, 75% accuracy, median difference of 0.20 and 10 percentage point margin over the better rotated control. The Pacific fell below the sample and median cutoffs. Earlier time alone scored 13/14 there. Subsets are descriptive. Of the Atlantic pairs, 15 favored north twice, one south twice and nine had one exactly balanced snapshot. The six Atlantic misses were AL042004, AL112004, AL132004, AL182012, AL152016 and AL202019. Pacific misses were EP172006, EP172013 and EP192015. The same-direction control is a second pair from within the same storm. It shares one observation with the primary pair in 10 Atlantic and two Pacific comparisons.

## Exploratory chronology comparison

Use west-first pairs only. Match against west-to-west pairs from other storms with no qualifying eastbound fix. Match the interval exactly and each endpoint within 10 knots and 10° latitude. Assign once per storm, fewest available controls first. A storm with no eligible eastbound fix could still have turned outside the selection window. Elapsed time between observations is not storm age since formation.

Measure the early-to-late decrease in A for the turning storm minus the corresponding decrease for its comparison storm. A positive result means a greater southward shift relative to that comparison. The tighter check uses only existing matches within 5° at both endpoints.

| Comparison | Atlantic wins | Median excess | Pacific wins | Median excess |
|---|---:|---:|---:|---:|
| Within 10° | 16/19 | +0.191186 | 12/13 | +0.309182 |
| Within 5° | 2/5 | −0.594253 | 8/8 | +0.321220 |
| Remaining looser matches | 14/14 | +0.213294 | 4/5 | +0.309182 |

There were no exact ties. Of the 45 Atlantic targets, 24 had no candidate and two lost their only candidate during assignment. All 13 Pacific targets matched. The Atlantic tight sample is small and all three losses include a zero radius somewhere in the four snapshots. The apparent advantage is sensitive to which storms remain. These comparisons cannot distinguish storm motion from latitude, development, coastlines, wind shear or estimation practice. The two basins should not be pooled to rescue a threshold.

## Reproduction

Run `python3 -B scripts/wind_turn.py` for an offline recount of the selected observations. Run `python3 -B scripts/wind_turn.py --live` to check both original byte counts and SHA-256 values, parse every header and row boundary and repeat selection and scoring. The live run uses curl with capped downloads in memory. It stops on changed source bytes. Run `python3 -B scripts/test_wind_turn.py` for offline regressions. The live run is required to verify exclusions and competing matches.

A second implementation read the two pinned files with a CSV reader, joined exact neighbors in SQLite and ranked all candidate pairs using window functions. The eligible counts, chosen storm IDs and times, primary and within-storm control radii and motions, and across-storm assignments matched. It independently reproduced the 46 and 11 rankings and both sets of matched wins and median excesses. This checks computation against the same archives. It cannot establish causality or forecasting skill.
