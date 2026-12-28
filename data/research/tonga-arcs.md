# Can Antarctic barometers pick out the day Hunga erupted?

Science Sleuth · 27 December 2026

**All three timing rules ranked January 15, 2022 first among 24 eligible short-route dates.** Aligning the records by predicted travel time increased the median contrast by 0.375 hPa compared with either control. Only this alignment reached our 0.30 hPa threshold. The long route lacked coverage, so the combined test failed. The study used 18 stations in total, 15 Antarctic and three in a separate U.S. coastal check.

| Short-route rule | Jan 15 peak median | Highest other date | Jan 15 rank | Positive at peak |
|---|---:|---:|---:|---:|
| Predicted travel time | 0.550 hPa | 0.100 hPa | 1/24 | 9/10 |
| Same time | 0.175 hPa | 0.100 hPa | 1/24 | 7/10 |
| Reversed order | 0.175 hPa | 0.100 hPa | 1/24 | 6/10 |

The controls also recovered the date. The rank alone cannot identify propagation direction. The pressure threshold was specified for the travel-time prediction. We show the control values against the same benchmark for context.

[Evangelista et al. (2024)](https://doi.org/10.1590/0001-3765202420240556) used station measurements to trace the pressure pulse over Antarctica. [Dalal et al.](https://doi.org/10.3389/feart.2022.931545) analyzed NOAA coastal pressure measurements and successive Lamb wave passages. We compared three arrival schedules across candidate dates in a selected archive. The NOAA network is separate from the Antarctic network and has already featured in published work on this event. We have not established station-by-station independence from prior studies. This is a retrospective retrieval of a known event. We knew which date should win. We make no claim of discovering the wave, independently estimating its speed or establishing a working eruption detector.

## What was decided when

The [Antarctic plan](tonga-arcs-plan.md) was saved locally at 07:33 UTC, before opening the target pressure series. We had the [previous project's header receipt](ice-barometers.json) and inspected the approximate distance order. We excluded all 11 files used for pressure in that project, plus Marble Point II because another record shared its rounded header coordinates. We chose 15 of the remaining 36 by name to span distances, without substitutions. Selection was deliberate. The earlier 160-byte prefixes could include part of January 1. The first full observations appeared in a format check after saving the plan.

The [coastal plan](tonga-coast-plan.md) was saved at 07:35 UTC after seeing the Antarctic results and before reading the coastal pressures. We checked metadata for four candidates and excluded Pago Pago because the satellite study discussed pressure there. Both protocols have SHA-256 pins in the replay code. Neither time is independently certified.

## Independent input and timing

[Horváth et al., 2024](https://doi.org/10.1029/2023JD039329) combined satellite imagery with two-minute pressure observations from Pago Pago. Their Figure 2 links the 05:14 UTC pressure maximum to an estimated main pulse around 04:29 UTC, allowing about 45 minutes to cross roughly 850 km at 315 m/s. We used that approximate speed throughout. The short description in the frozen plan omits the pressure input to the timing estimate. Their Figure 11 and accompanying text discuss variations in speed along different paths. We did not process the imagery. The [U.S. Geological Survey event record](https://earthquake.usgs.gov/earthquakes/eventpage/us7000gc8r/) fixes the epicenter to the volcano at 20.546° S, 175.390° W. Its seismic time of 04:14:45 UTC refers to a different observable. The search width would absorb much of this difference, so a winning zero shift cannot adjudicate between those clocks.

Distances use a sphere of radius 6,371 km and the January file header coordinates. For the two routes we used great-circle distance and Earth's circumference minus that distance. A launch 269 minutes after midnight plus path length in km divided by 18.9 gives minutes of arrival. Round to the nearest sampling time, with exact halves rounded up. The long-route readings occur the following day. We kept January 1–29 as the planned launch dates, leaving the end of the month as a buffer.

## Antarctic observations

Antarctic Meteorological Research and Data Center, 2022. Automatic Weather Station quality-controlled observational data, AMRDC Data Repository, accessed 27 December 2026. [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Each linked dataset below contains a January ten-minute file. The [derived contrasts and receipts](tonga-arcs.json) identify exact URLs, sizes, SHA-256 hashes of the full files, station codes and coordinates. We extracted the UTC timestamps and pressure column, applied missing-data checks, calculated contrasts and produced the interactive display. The source files remain unchanged.

| Group | Station | Short path, km | Jan 15 short search | Contrast at zero shift, hPa |
|---|---|---:|---|---:|
| Near | [Cape Denison](https://doi.org/10.48567/91qz-m836) | 5947 | Complete | +1.10 |
| Near | [D-10](https://doi.org/10.48567/gn8v-zb43) | 6024 | Complete | +1.25 |
| Near | [D-47](https://doi.org/10.48567/4ybz-kb87) | 6107 | Complete | +1.00 |
| Near | [Laurie II](https://doi.org/10.48567/cfh8-ss54) | 6377 | Complete | +2.10 |
| Near | [Cape Bird](https://doi.org/10.48567/a864-dc55) | 6380 | Incomplete | — |
| Middle | [Bear Peninsula](https://doi.org/10.48567/jx70-nw96) | 7037 | Incomplete | — |
| Middle | [Elizabeth](https://doi.org/10.48567/da92-1w75) | 7087 | Complete | −0.05 |
| Middle | [Byrd](https://doi.org/10.48567/n3py-qx23) | 7130 | Complete | +0.60 |
| Middle | [Erin](https://doi.org/10.48567/2xwx-sr41) | 7339 | Complete | +0.05 |
| Far | [PANDA-South](https://doi.org/10.48567/cv7r-bj11) | 8013 | Complete | +0.35 |
| Far | [Baldrick](https://doi.org/10.48567/822m-1y90) | 8524 | Incomplete | — |
| Far | [Dome Fuji](https://doi.org/10.48567/he9m-6207) | 8893 | Incomplete | — |
| Far | [Relay Station](https://doi.org/10.48567/qpra-7x18) | 9141 | Complete | +0.05 |
| Far | [JASE2007](https://doi.org/10.48567/wyz2-ca88) | 9192 | Complete | +0.50 |
| Far | [Mizuho](https://doi.org/10.48567/22w4-vj38) | 9414 | Incomplete | — |

Of 66,960 pressure slots, 9,631 contained the archive's missing code 444.0. At each time we subtracted the mean of pressures 30 minutes before and after. This removes a linear trend. An unavailable, repeated or flagged reading invalidates every contrast needing it. The receipt stores contrasts as integer multiples of 0.05 hPa with null for unavailable values. Small positive values can reflect the input rounding of 0.1 hPa.

For each route we compared predicted arrivals with a common time at the mean path length of all 15 stations and with reversed times reflected around that same mean before rounding. Every model got the same common shifts in ten-minute increments, ±40 minutes on the short route and ±90 on the long. A station had to cover every required contrast under all three rules for the date and route. A valid reading at the center alone was insufficient. This conservative rule uses data after the predicted arrival and cannot serve as an early warning test.

### Planned results and failures

Each date needed at least eight records including two near and two far. We maximized the median contrast over common shifts. The event had to be the unique winner over at least 20 alternatives, beat both timing controls, reach 0.30 hPa and have positive contrasts in at least two thirds of the records at every winning shift.

* **Short route** — 24/29 dates eligible. Excluded January 11, 12, 18, 25 and 27. January 15 had 10/15 complete records, including four near and three far. Nine were positive at the winning zero shift. Both controls peaked at 0.175 hPa, at +30 minutes for simultaneous arrivals and −30 minutes for reversed order. All six requirements passed.
* **Long route** — 12/29 eligible dates, January 1, 2, 4, 7, 8, 9, 14, 17, 18, 23, 28 and 29. The January 15 launch had eight complete records, but only Laurie II in the near group. There is no event score and too few alternative dates. This is a failure of coverage and leaves the second passage unresolved.
* **Dropping groups** — starting from the ten short-route records, dropping the near group left six with a peak of 0.500 versus 0.125 simultaneous and 0.025 reversed. Dropping the far group left seven with 1.000 versus 0.200 and 0.250. These subsets are diagnostic. The long route had no eligible event set to reduce.
* **Fixed station set** — Elizabeth, Erin and PANDA-South covered all eligible short-route dates. Only Laurie II and JASE2007 covered all eligible long-route dates. Both fell below four. We did not lower the minimum.

**Post hoc matched-date check.** We paired the eruption date with each of 23 other eligible short-route dates. We retained the stations present on both dates and again required eight stations including two near and two far. Seventeen date pairs qualified. Seven pairs used eight stations, seven used nine and three used ten. With identical records by station code on both sides of each comparison, event peaks ranged from 0.425 to 0.600 and other peaks from 0.025 to 0.100 hPa. The event led in 17/17. These pairs share one event. Neither this ranking nor the original ranking gives a false alarm probability. The date controls can include later passages, stations share weather, and the timing controls sample different parts of the day.

## Northern coastal follow-up

NOAA Center for Operational Oceanographic Products and Services, [air pressure data service](https://api.tidesandcurrents.noaa.gov/api/prod/) and [flag definitions](https://api.tidesandcurrents.noaa.gov/api/prod/responseHelp.html). The [receipt](tonga-coast.json) includes queries, response hashes and six-minute metric observations converted to tenths of hPa. All 3,600 slots had a unique unflagged value. We rejected empty observations and any nonzero maximum, minimum or rate flag. The metadata links give the coordinates used in the plan. NOAA’s [public domain notice](https://www.tidesandcurrents.noaa.gov/disclaimers.html) covers government-server information unless otherwise marked. We found no contrary annotation on these air pressure responses. We identified NOAA as the source, applied the flag filter and converted units. The Antarctic license applies to the Antarctic data. We link the studies without reproducing their figures.

| Site | Predicted UTC | Jan 13 | Jan 14 | Jan 15 | Jan 16 | Jan 17 | Jan 15 peak UTC |
|---|---|---:|---:|---:|---:|---:|---|
| [Honolulu](https://api.tidesandcurrents.noaa.gov/mdapi/prod/webapi/stations/1612340.json) | 08:54 | 0.30 | 0.05 | 1.30 | 0.15 | 0.10 | 09:00 |
| [San Francisco](https://api.tidesandcurrents.noaa.gov/mdapi/prod/webapi/stations/9414290.json) | 12:00 | 0.05 | 0.10 | 1.00 | 0.05 | 0.00 | 11:54 |
| [Anchorage](https://api.tidesandcurrents.noaa.gov/mdapi/prod/webapi/stations/9455920.json) | 12:48 | 0.20 | 0.50 | 1.30 | 0.10 | 0.15 | 12:42 |

Each cell is the highest contrast in hPa over seven six-minute offsets from −18 to +18 minutes at one site. All three January 15 peaks exceeded their four controls and reached 0.30 hPa. These were separate site searches, unlike the common Antarctic shift. The independent network supports the timing comparison for the same known eruption. It cannot fill gaps in the Antarctic archive.

## Reproduction

Run from the repository root with Python 3.9 or later. Only the final command uses the network.

```sh
python3 -B scripts/tonga_arcs.py --full
python3 -B scripts/test_tonga_arcs.py
python3 -B scripts/tonga_arcs.py --chart
python3 -B scripts/tonga_arcs.py --live
```

The default replay verifies both plans and derived receipts. Full output includes all tied shifts, winners and exclusions. The chart command emits the exact embedded JSON. The live check compares 15 full January files (4,153,230 bytes) including their earlier header hashes, and three NOAA pressure responses (187,170 bytes). It checks the original response hashes as well as the derived values. Changes in API formatting alone can break byte equality. The study and station metadata links are citations, outside the hashed observation files.

A fresh replay on December 27 matched the exact bytes of all 18 responses (4,340,400 bytes) against the saved hashes. We rechecked all 15 Antarctic URLs, DOIs, sizes and CC BY 4.0 catalog flags. A separate Node reader checked all 18 response hashes, the 15 header names, codes and coordinates, and calculated the Antarctic contrasts by row index after checking the ten-minute sequence. It matched all 70,560 time slots, including unavailable values, across 66,960 Antarctic contrasts and 3,600 NOAA pressure readings. The offline suite independently uses the haversine formula and a seconds-based grid to verify timing, exclusions and peaks.
