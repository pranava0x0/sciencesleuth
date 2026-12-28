# Can solar positions recover a hidden region number?

Science Sleuth · 26 December 2026 · base f958318

**We recovered 69 of 70 recurring region numbers, with no wrong links.** A separate check found a five-degree inconsistency in the published coordinates for region 2173. It cannot identify the cause. Both tests use the same reports. Neither establishes a new solar event.

## What the archive says

The [joint US Air Force and National Oceanic and Atmospheric Administration (NOAA) report](https://www.ngdc.noaa.gov/stp/space-weather/swpc-products/daily_reports/solar_region_summaries/2014/10/20141003SRS.txt) was issued October 3, 2014 at 00:30 UTC. Section I gives locations valid October 2 at 24:00 UTC, the start of October 3. The [field guide, page 1](https://www.ngdc.noaa.gov/stp/space-weather/swpc-products/daily_reports/solar_region_summaries/docs/SolarRegionSummary.pdf#page=1) describes a location rotated to that time and a Carrington longitude (Lo). If these fields describe the same point at that time, subtracting the west-positive central-meridian distance from Lo should imply the same central longitude across groups, modulo 360°.

| Region | Location | Lo and signed distance | Implied longitude |
| --- | --- | --- | ---: |
| 2172 | S08W82 | 239 − 82 | 157° |
| 2173 | S13W85 | 247 − 85 | 162° |
| 2176 | N09W52 | 209 − 52 | 157° |
| 2177 | N12W11 | 168 − 11 | 157° |
| 2178 | S02E05 | 152 + 5 | 157° |
| 2179 | S10E15 | 142 + 15 | 157° |
| 2181 | S11W05 | 162 − 5 | 157° |

The October 6 [weekly report 2040, printed and PDF page 10](https://www.ngdc.noaa.gov/stp/space-weather/swpc-products/weekly_reports/PRFs_of_SGD/2014/10/prf2040.pdf#page=10) shows S13W85 and 247 on the October 2 row. Use the dated row, separate from the summary longitude underneath. Holding Lo fixed would require W90 to give 157°. Holding W85 fixed would require Lo 242°. These are arithmetic alternatives only. The weekly table may reuse the daily compilation. No independent group position with the same epoch, grouping and rotation convention was verified. A search for a matching observatory record, including the Debrecen catalog, did not yield a verifiable same-time comparison. A flare position at a different hour would not settle this. We leave timing, compilation, transcription and measurement explanations open.

## Frozen matching test

We used all complete disjoint pairs by issue date in the [October directory](https://www.ngdc.noaa.gov/stp/space-weather/swpc-products/daily_reports/solar_region_summaries/2014/10/). October 1 covers September 30. October 31 has no in-month partner. The table uses section I only. New means present only on the later side of that pair. An absent identifier may still appear elsewhere. The matcher saw only two signed angles for each row. It never saw the region number, Lo or the published row order.

| October issue days | Earlier | Later | Candidate pairs | Present | Correct | Absent | New | Alternatives after removal |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1–2 | 10 | 9 | 90 | 9 | 9 | 1 | 0 | 72 |
| 3–4 | 7 | 9 | 63 | 6 | 6 | 1 | 3 | 48 |
| 5–6 | 8 | 8 | 64 | 8 | 8 | 0 | 0 | 56 |
| 7–8 | 6 | 6 | 36 | 5 | 4 | 1 | 1 | 25 |
| 9–10 | 5 | 4 | 20 | 3 | 3 | 2 | 1 | 9 |
| 11–12 | 4 | 3 | 12 | 2 | 2 | 2 | 1 | 4 |
| 13–14 | 2 | 3 | 6 | 2 | 2 | 0 | 1 | 4 |
| 15–16 | 5 | 7 | 35 | 5 | 5 | 0 | 2 | 30 |
| 17–18 | 5 | 3 | 15 | 2 | 2 | 3 | 1 | 4 |
| 19–20 | 3 | 4 | 12 | 3 | 3 | 0 | 1 | 9 |
| 21–22 | 4 | 4 | 16 | 3 | 3 | 1 | 1 | 9 |
| 23–24 | 5 | 5 | 25 | 5 | 5 | 0 | 0 | 20 |
| 25–26 | 7 | 6 | 42 | 6 | 6 | 1 | 0 | 30 |
| 27–28 | 6 | 5 | 30 | 5 | 5 | 1 | 0 | 20 |
| 29–30 | 6 | 6 | 36 | 6 | 6 | 0 | 0 | 30 |
| Total | 83 | 82 | 502 | 70 | 69 | 13 | 12 | 370 |

The 502 opportunities include 70 same-number pairs and 432 other pairs. The 13 naturally unmatched rows faced 62 candidates in total. All 13 were rejected. Of the 70 with a partner, 69 were correct, one was withheld and none was wrong. The 70 comparisons involve 24 distinct region numbers. Seven contributed once and 17 contributed more than once, up to six times per number. The local rule passed. These dependent results describe this month, without an independent estimate of performance elsewhere.

For each deletion we kept every earlier row. All 82 possible later-row deletions were scored before grading (2,882 pair costs). Only 70 deletions removed a true partner (2,566 pair costs including competing queries). Only the deprived query counted in each, leaving 370 candidate alternatives across 70 trials. All 70 were rejected. These trials reuse the original rows.

**Missed link.** In the [October 7](https://www.ngdc.noaa.gov/stp/space-weather/swpc-products/daily_reports/solar_region_summaries/2014/10/20141007SRS.txt) and [October 8](https://www.ngdc.noaa.gov/stp/space-weather/swpc-products/daily_reports/solar_region_summaries/2014/10/20141008SRS.txt) reports, region 2184 went from S17E26 to S23E22. The model projected S17E13. The true partner was nearest among six, but the cost was 6² + 9² = 117 square degrees, above 25. Both margins passed (904 and 28 square degrees). The October 20 [weekly report 2042, printed and PDF page 8](https://www.ngdc.noaa.gov/stp/space-weather/swpc-products/weekly_reports/PRFs_of_SGD/2014/10/prf2042.pdf#page=8) retains the label on the October 6 and 7 observation dates. The grading key measures catalog continuity. It does not track the identity of individual spots.

## Longitude controls

Of 165 rows, 14 from issue days 12–14 and 18–19 lacked three comparison rows. We tested 151 rows on 25 days. Only 2173 on the October 3 issue exceeded two degrees in absolute difference from the other rows’ circularly unwrapped median. A difference of exactly two degrees did not count.

All 151 one-at-a-time additions of 15° to Lo yielded flags, including the already flagged row. That is 150 new flags in originally unflagged cases and one retained flag. Shifting every Lo on a day together left all 151 differences unchanged. This verifies sensitivity to the specified isolated change and demonstrates blindness to common shifts. It gives no absolute calibration or false-positive rate.

## Provenance and replay

The local plan and original program were hashed without independent registration. A format check preceded the plan. The original scorer saved all decisions before grading. This separate implementation knew the outcome. The original package passed its manifest checks. The [ledger](solar-regions.json) records the original plan and scorer hashes, the three frozen output hashes and the official source receipts. The complete predictions, grading and longitude logs regenerated byte for byte.

On December 26, 2026 we retrieved all 30 daily texts directly. The original viewer copies totaled 25,393 bytes. The NOAA responses totaled 25,423. Each had a trailing space after 2400Z on the Section I heading that the corresponding copy lacked. Removing just that space reproduced every copy hash. All 165 selected rows agreed exactly. We visually read the weekly table pages from the two government PDFs. File hashes pin the bytes checked. The live check verifies the hashes and compares the saved visual readings with the daily fields. It does not perform a new visual reading.

Joint USAF/NOAA Space Weather Prediction Center records, public US government data. See the [National Weather Service reuse notice](https://www.weather.gov/disclaimer). Only the needed numeric and position fields appear here. The illustrations, synthetic changes and calculations are Science Sleuth’s, without government endorsement. No logos, images or full reports are redistributed.

Run from the checkout with Python 3.9 or later. Default and detailed replays need no network. Use one of `predictions`, `grading` or `meridian` for the full log. Live verification reads only the 30 pinned daily sources and two small weekly PDFs in memory, with a 16 KiB limit per daily file and 600,000 bytes per weekly file. A failed source check stops verification. No replacement dates.

```sh
python3 -B scripts/solar_regions.py
python3 -B scripts/solar_regions.py --show grading
python3 -B scripts/test_solar_regions.py
python3 -B scripts/solar_regions.py --live
```

## Original local specification

This block records the original scout phase. The access log it mentions belongs to the initial local handoff. The source summary above covers the viewer copies. The direct verification above followed that phase.

```text
# Science Sleuth | Can a detached row in a sunspot report recover its next observation?

Local prospective specification. Earlier archive work includes cut prints, physical shreds, papyrus edges and reverse faces, weather pages, polar maps and stellar plates. This is a test of record linkage and coordinate consistency on real separate daily reports. No claim of novel solar physics or an actually lost identifier.

Source: https://www.ngdc.noaa.gov/stp/space-weather/swpc-products/daily_reports/solar_region_summaries/2014/10/
File pattern 201410DDSRS.txt. Joint USAF/NOAA Solar Region Summary. First month index returned in the NOAA archive search, chosen by availability before looking at results. All 15 complete disjoint pairs of issue days 1-2 through 29-30. Day 31 unused because it lacks an in-month partner. The first text response was checked programmatically for accessibility and its header/one-row pattern viewed with digits masked. No row values or outcome counts examined before freeze. Local hash only. Directory sizes about 1 KB each. Limit each to 16,384 bytes (491,520 total); no replacement dates. Stop short of a full verdict on any missing/malformed file or duplicate key; retain failures and other pairs. Repeated groups across pairs are dependent.

Section I only, all regions with spots, locations at 2400 UTC on the preceding day. Preserve four-digit numbers (including zeroes). Grader alone uses equal region numbers within each pair. Left-only IDs are known unmatched in section I even if in a different section or visible later. New right-only rows are distractors. No physical disappearance implied. Also challenge every true pair individually by removing only its mate from the candidate day, leaving all queries in play, scoring only the deprived query. No matching on names, ID, order, size, class or Carrington longitude.

Match on signed latitude (N positive) and central-meridian distance (W positive) only. Project left row 13 degrees west in one day, a fixed rounded approximation. Cost in squared degrees = (latitude difference)^2 + (right signed distance - left signed distance - 13)^2. No wrapping the visible disk. Require unique reciprocal minima, cost <=25 and runner-up squared cost minus winning cost >=9 on BOTH sides. No rival = infinite margin. Ties abstain. Matcher takes shuffled coordinate pairs only. Write predictions including all rejected and removal runs before scoring identifiers. Pass requires all files, >=30 true links, >=5 natural left-only queries, >=75% of true links accepted correctly, zero false accepts overall and zero false accepts after deletion. Always report every denominator, wrong links, missed links and rejections. No tuning.

Separate measurement integrity check: for every day with >=4 Section I rows calculate (Lo - signed distance) mod 360, the implied common central meridian. Compare each to the median of the other rows unwrapped around the first other value (wrap to [-180,180)). Flag absolute circular residual >2 degrees as a discrepancy to inspect, not evidence of cause. Keep smaller days as untested. Positive sensitivity controls add 15 degrees mod 360 to that row's Lo only, one row at a time. Negative controls add 15 degrees to every Lo, which must leave all residuals unchanged. Require all injected errors detected and all common-shift residuals invariant for validated sensitivity. Report raw flags separately. Rounding, transcription, compilation and differing epochs are possible. Cannot detect common shifts. No independent positional truth.

Source notes and access failures in access.md. No site changes, contact or publication.
```
