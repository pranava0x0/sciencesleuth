# Can a river pulse locate a gauge in the Grand Canyon?

Science Sleuth · 27 December 2026 · [Interactive comparison](../../docs/canyon-pulses.html)

In four eligible 28-day windows, timing flow changes placed a gauge at river mile 94.94–95.90. Its published reference is mile 87. The apparent distance bias survived all 16 five-day omissions. **Both planned group tests remain inconclusive** because one window in each failed the coverage requirement. Allowing different samples at different delays afterward put the gauge at mile 100 in the high-flow window.

## What the test measures

[The USGS map, PDF page 13](https://pubs.usgs.gov/sir/2026/5010/sir20265010.pdf#page=13), uses rounded river miles downstream of Lees Ferry. A is [Lees Ferry](https://waterdata.usgs.gov/monitoring-location/USGS-09380000/) at 0, B is [near Grand Canyon](https://waterdata.usgs.gov/monitoring-location/USGS-09402500/) at 87, and C is [above Diamond Creek](https://waterdata.usgs.gov/monitoring-location/USGS-09404200/) at 225. We knew the geography. Only the endpoint distance enters the initial position estimate.

The [USGS history of Lees Ferry](https://pubs.usgs.gov/publication/fs20263002/full) describes the daily cycling associated with releases from Glen Canyon Dam. [USGS dye work](https://pubs.usgs.gov/fs/FS-168-97/) already distinguished discharge waves from water travel. Here we ask how well a constant propagation speed would reconstruct the geographic spacing of the gauges. The signal is a pattern in discharge, the volume flowing past a gauge per unit time. These alignments do not follow water parcels or establish the location of a particular wave crest.

### Sources and order

U.S. Geological Survey, National Water Information System, [continuous measurements](https://api.waterdata.usgs.gov/ogcapi/v0/collections/continuous), discharge code 00060, instantaneous statistic 00011, cubic feet per second, accessed 27 December 2026. We checked the [USGS use policy](https://www.usgs.gov/information-policies-and-instructions/copyrights-and-credits) and [API guidance](https://api.waterdata.usgs.gov/docs/ogcapi/keys/) before retrieval. USGS-produced data are public domain in the United States. No raw observations, copied maps, credentials or individual records are included. The charts are our own work.

- Before opening the January and June records we checked the format on an unrelated hour in February 2023. The [initial plan](canyon-pulses-plan.md) fixes four windows, three gauges and the controls. The [first receipt](canyon-pulses.json) contains 12 exact request URLs and hashes, coverage and derived correlation curves. A 3,000-row request was too short for one file. We raised the request limit to 10,000 for every final query and kept the same dates and exact quarter-hour grid.
- We saved the [spring prediction](canyon-spring-plan.md) after seeing those outcomes and before opening either April–May series. The [second receipt](canyon-spring.json) contains six further requests. The [Bureau of Reclamation](https://www.usbr.gov/uc/progact/amp/ltemp.html) documents the April 24–27, 2023 high-flow experiment. Its presence motivated the spring test. Both plans are local freezes without independent timestamps.
- We then examined the [two coverage failures](canyon-sensitivity.json) with a different sampling rule. This sensitivity is post hoc and cannot change eligibility.

All 18 files totaled 8,709,118 bytes and 48,853 data rows. We excluded 481 off-grid readings from B in January 2019. Of 48,384 expected quarter hours across all gauges and windows, 48,372 were usable and 12 absent. The deficits were five at B in January 2019 and six at B and one at C in spring 2023. All stations cleared 95%. Each request checks gauge, position, series identifier, parameter, units, statistic and time bounds. We reject duplicate slots, nonpositive or nonnumeric values, qualifiers and readings without approval.

## From changes to miles

Each date range is inclusive, in Coordinated Universal Time. Form a three-hour difference at each quarter hour. Subtract the mean difference at that same clock time across the whole window, requiring 20 valid changes per clock time. The resulting values measure departures from the daily routine. Both this template and the alignment use the window retrospectively.

Correlate each upstream series at time t with a downstream series at t plus a delay. Scan −72 to +72 hours at quarter-hour spacing, 577 possibilities including zero. Positive means downstream later. Days 5–24 supply 1,920 possible starting times. Each pair uses the same starts for every delay, for both adjusted changes and unadjusted discharge. A usable start requires both upstream signals at t and both downstream signals at every candidate time. One gap can therefore rule out many starts. No gap filling or assumed flow direction.

| Window | AB starts | AC starts | BC starts | AB hours | AC hours | BC hours | Estimated mile | Sum of legs minus AC, hours |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Jan 1–28, 2019 | 750 | 1,920 | 1,910 | — | 42.75 | 24.50 | — | — |
| Jun 1–28, 2019 | 1,920 | 1,920 | 1,920 | 18.00 | 42.25 | 24.25 | 95.86 | 0 |
| Jan 1–28, 2024 | 1,920 | 1,920 | 1,920 | 18.25 | 43.25 | 25.25 | 94.94 | +0.25 |
| Jun 1–28, 2024 | 1,920 | 1,920 | 1,920 | 19.50 | 45.75 | 26.00 | 95.90 | −0.25 |
| Apr 10–May 7, 2023 | 1,261 | 1,691 | 1,679 | — | 35.75 | 19.75 | — | — |
| Apr 10–May 7, 2024 | 1,920 | 1,920 | 1,920 | 19.25 | 45.25 | 26.00 | 95.72 | 0 |

A dash indicates that AB had fewer than 1,344 usable starts. We do not infer AB by subtracting BC from AC. In each eligible window, 225 × AB / AC gives a position estimate without using B’s known mile. The first 87 miles gave apparent speeds of 4.46–4.83 mph. The next 138 miles gave 5.31–5.69 mph. The first leg consistently used more than its share of travel time. This can reflect different channel conditions, tributaries, wave deformation or the conversion of water level to discharge. The test does not isolate a cause or suggest a misplaced gauge.

The original rule required all four windows, a position within ten miles, three qualifying peaks and agreement of the summed and direct delays within two hours. All three eligible windows passed individually and beat guessing mile 112.5. January 2019 lacked the necessary starts, leaving the overall test ungraded. Among the original four windows, mean flow at A was highest in June 2019 (13,715 cubic feet per second) and lowest in June 2024 (10,821). The direct delay was shorter at higher flow, 42.25 versus 45.75 hours. This is one comparison.

## Controls and uncertainty

A qualifying peak had to be unique, positive in delay, inside the endpoints, at least 0.50 in Pearson correlation and ahead by 0.05 or more of the best nonpositive delay and each available one-day alternative. All 16 eligible adjusted pairs passed. In January 2024 all three unadjusted pairs failed the separation controls. The end-to-end raw correlation was 0.838 at 43.25 hours, 0.812 one day earlier and 0.822 at the best nonpositive delay. Adjusted values were 0.610, 0.312 and 0.270. Removing the clock routine and differencing are combined here, so we cannot attribute the improvement to one step alone.

| Window | Adjusted AC correlation | AC hours within 0.01 of peak, outer limits | Raw estimate, miles | Adjusted miles across four omissions |
|---|---:|---|---:|---|
| Jan 2019 | 0.664 | 42.50–43.25 | — | — |
| Jun 2019 | 0.796 | 41.75–43.00 | 96.43 | 94.53–95.86 |
| Jan 2024 | 0.610 | 43.00–43.50 | 94.94 | 94.40–95.69 |
| Jun 2024 | 0.635 | 45.50–46.00 | 95.72 | 95.72–95.90 |
| Spring 2023 | 0.693 | 35.25–36.25 | — | — |
| Spring 2024 | 0.710 | 45.00–45.75 | 96.96 | 95.00–95.72 |

The four omitted blocks were days 5–9, 10–14, 15–19 and 20–24 of each window. Dropping April 24–28, 2023 as starts moved the direct peak from 35.75 to 40 hours. Other omissions left it at 35.75. Removing starts does not remove the release from the clock means or all shifted downstream samples. The observations overlap, the precision of the grid is 15 minutes, and neither diagnostic is a confidence interval.

## Spring transfer and the missing-data sensitivity

We rounded the mean apparent mile in the three eligible original windows to the nearest half mile, 95.5. We predicted AB from AC using that fixed fraction of 225. Both spring estimates had to be within one hour and closer than the geographic fraction, subject to the timing controls. In 2024 the prediction gave 19.21 hours against an observed 19.25, compared with 17.50 from the map or 18.25 from the original median. The 0.04-hour difference is smaller than one sample. This is a timing prediction using the same-window endpoint observations, with no independent position claim.

Spring 2023 failed the AB coverage gate. As a sensitivity, we scored each lag on its own available starts while preserving the original clock adjustment. AB then had 1,910 available starts per lag in January 2019 and 1,908 in spring 2023, with membership varying. The AB and AC peaks were 18.25 and 42.75 hours in January 2019, and 16 and 36 hours in spring 2023. The inferred miles were 96.05 and 100.00. That last position is 13 miles off. The spring timing rule would give 15.28 hours versus 13.92 from geography, but this different sample cannot supply the missing planned verdict.

## Reproduction

Run from the project root with Python 3.9 or later.

```sh
python3 -B scripts/canyon_pulses.py
python3 -B scripts/test_canyon_pulses.py
python3 -B scripts/canyon_pulses.py --live
```

The [script](../../scripts/canyon_pulses.py) checks plans, receipts and chart data and prints peak diagnostics, one-day controls, omissions and verdicts. A null verdict means insufficient evidence. [Tests](../../scripts/test_canyon_pulses.py) include synthetic missing slots, negative delays, ties, independent direct correlation and a known delay. Offline replay uses derived curves and stored omission peaks. Live replay reads all 18 responses in memory, requires the same source hashes and recomputes all three receipts’ measurements. Revisions to even a timestamp can change a byte hash.

During preparation a second retrieval matched all 18 original response hashes. An independent JavaScript implementation rebuilt the quarter-hour arrays and daily means, centered the overlapping samples separately at each delay, and matched all 18,464 full-curve correlations to within 0.000000001, all 64 omitted-block peaks and all six post hoc peaks. This verifies the calculation on one archive. No independent instruments were used.
