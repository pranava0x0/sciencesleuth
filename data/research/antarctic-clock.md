# Can a thermometer give away its longitude under the midnight sun?

Science Sleuth · 26 December 2026 Eastern time

The timing of daily warming put all eleven stations within 30° of their recorded longitude in both December windows. The median summer error was 11.90° in 2019 and 10.59° in 2022. The broad tolerance matters. Halving it after scoring left six and seven summer hits respectively. This is a test of an approximate geographic clue in historical observations. We claim no global priority or new climate effect.

## Design and outcomes

We saved the [plan](antarctic-clock-plan.md) at 04:49:12 UTC on December 27 before reading temperatures. We already knew the roster, station metadata, formats and file sizes. The clock assumes a 14:00 local mean solar peak without fitting a lag. Reference longitudes enter only for scoring and plotting. We fixed both years before the first calculation. Neither plan in this study has an external timestamp.

| Window | Complete dates out of 231 | Within 30° | Within 15°, post hoc | Median absolute error | Amplitude under 0.25 °C |
|---|---:|---:|---:|---:|---:|
| December 2019 | 225 | 11/11 | 6/11 | 11.90° | 0 |
| June–July 2019 | 221 | 1/11 | 0/11 | 60.18° | 4 |
| December 2022 | 214 | 11/11 | 7/11 | 10.59° | 0 |
| June–July 2022 | 220 | 5/11 | 4/11 | 48.75° | 6 |

Each station needed at least 14 of 21 dates in each season. No station dropped out. Both summers therefore scored 11/11 on the full roster as well. Vostok in 2022 had exactly 14 dates in both windows. Its summer error of 29.74° nearly failed. Weak phases remained eligible. All five winter hits in 2022 were below the amplitude caution threshold.

Rotate the reference list forward by 1 through 10 in ascending station number, wrapping at the end. The summer counts were 5, 2, 0, 0, 0, 0, 1, 1, 3, 6 in 2019 and 4, 2, 0, 0, 0, 1, 1, 1, 5, 6 in 2022. In each year more than six stations qualified and summer beat half the paired cohort, winter, and the median rotated score of one. Using the alternative British Antarctic Survey coordinates leaves every count unchanged. The rotations are dependent and nearby stations can match by chance. Weather patterns, shared reporting schedules, overlapping time windows within each season and the same stations in both years preclude treating these as independent trials.

## Reproduction

From the repository root with Python 3.9 or later, run the first two commands offline. The last command checks live sources.

```sh
python3 -B scripts/antarctic_clock.py --full
python3 -B scripts/test_antarctic_clock.py
python3 -B scripts/antarctic_clock.py --live
```

The [derived input file](antarctic-clock.json) contains coordinates and the needed six-hour grid, with 86 slots per station and season. Its two windows center on December 11–31 and June 11–July 1 inclusive. Day indices in full output start at one. Each date needs readings at UTC hours −12, −6, 0, 6, 12 and 18 relative to midnight. Drop the whole date if a slot is absent, duplicated or coded −9999. An afternoon slot can affect two dates. Temperatures in the file are tenths of a degree Celsius.

For temperatures in Celsius, average (2T₀ − T₋₁₂ − T₁₂)/4 and (2T₆ − T₋₆ − T₁₈)/4 across complete dates to get X and Y. Centered differences cancel a linear drift. For a pure 24-hour wave the opposite hours reverse the sign, leaving its cosine and sine coefficients. Amplitude is the length of this vector. Convert its angle from the positive X axis to hours modulo 24. A zero vector gives no phase and counts as a miss. Multiply 14 minus that peak hour by 15 and wrap to the interval from −180° inclusive to 180° exclusive. Score by shortest angular distance. We do not convert to civil time or correct for local terrain, weather or seasonal departures from mean solar time. Solar elevation varies even when there is no geometric sunset. These windows assume an ideal horizon, ignoring refraction.

## Sources and identity

We used [NOAA Integrated Surface Database open data](https://registry.opendata.aws/noaa-isd/) via the [ISD-Lite archive](https://noaa-isd-pds.s3.amazonaws.com/index.html#isd-lite/data/) on 27 December 2026 UTC. NOAA permits reuse. Our subsets, clock results and gap counts are derived work. See the [hour labels and selection rules](https://noaa-isd-pds.s3.amazonaws.com/isd-lite/isd-lite-technical-document.txt), [temperature units and missing code](https://noaa-isd-pds.s3.amazonaws.com/isd-lite/isd-lite-format.txt), [UTC definition](https://www.ncei.noaa.gov/pub/data/noaa/ISH-DVD2012/ish-format-document.pdf#page=4) and [NOAA merge warning](https://noaa-isd-pds.s3.amazonaws.com/NOTICE-ISD-MERGE-ISSUE.TXT). Lite selects observations close to the hour and omits detailed quality flags. A fitted peak does not recover actual reading times.

The [British Antarctic Survey roster](https://legacy.bas.ac.uk/met/metlog/stations.list.html) has 30 entries, 17 at 67.5° S or farther south excluding the pole. Six codes lacked a unique matching file in both years (89001, 89083, 89125, 89132, 89657 and 89665). This is a roster sample, not a census. Match the five-digit number plus zero, retain the actual suffix from each year's NOAA listing, require the same key across years, then check coverage dates and coordinates against [NOAA station history](https://noaa-isd-pds.s3.amazonaws.com/isd-history.csv). We used bytes 2400000–2499999 inclusive. The older McMurdo key ending 99999 was inactive. The 87601 key covers these observations. The two rosters place Belgrano II at 38.8° W and 34.617° W respectively. We preserved both. Station history points are reference values, not verified day-specific instrument coordinates.

The receipt gives a base URL and relative source paths for the 22 annual files, compressed sizes totaling 908,201 bytes, SHA-256 hashes and source keys. A second read using fixed-width columns and complex-number sums reproduced the dates counted, amplitudes, estimates and errors across all 44 station-season combinations. This tests implementation on the same observations.

## The missing midnight

We noticed an absent midnight across all eleven Lite files after scoring. At 04:50:51 UTC we fixed a [separate diagnostic](antarctic-clock-gap-plan.md) before looking for those rows in NOAA Global Hourly. For each matching key we read the CSV header and last 160,000 bytes only. The [range receipt](antarctic-clock-gap.json) records URLs, byte hashes and outcomes. We required the first and last complete parsed records to bracket December 15–17 at 00 UTC including half-hour margins. McMurdo's parsed tail starts December 22, leaving ten eligible stations.

| December 2022 | Lite rows at midnight | Global Hourly rows at midnight | With temperature | Within ±30 min, any row |
|---|---:|---:|---:|---:|
| 15 | 10/11 | 9/10 | 9/10 | 9/10 |
| 16 | 0/11 | 0/10 | 0/10 | 0/10 |
| 17 | 11/11 | 10/10 | 10/10 | 10/10 |

Vostok also lacks the 15th. No substitution was made. The missing timestamp survives a change of product and a wider time search. Related NOAA products cannot establish where the gap originated or whether any instruments were offline. The offline replay checks the saved gap counts. The live replay re-parses the source portions.
