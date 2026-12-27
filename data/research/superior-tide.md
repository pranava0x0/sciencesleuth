# Can Lake Superior keep lunar time for five years?

Science Sleuth · 27 December 2026 · [Interactive comparison](../../docs/superior-tide.html)

Using 2018 alone to set amplitude and timing, the lunar wave reduced 2023 squared error by **11.08%** across the lake. Restarting the identical wave in January increased error by **23.66%**. Both results concern the hourly difference between two gauges relative to that day's measured average. Even with the right clock, most variation remained.

[NOAA describes the Great Lakes](https://oceanservice.noaa.gov/facts/gltides.html) as effectively non-tidal because weather can overwhelm their tides. [Sanchez, Rao and Wolfson](https://ntrs.nasa.gov/api/citations/19850019192/downloads/19850019192.pdf#page=117) already modeled Lake Superior’s main twice-daily lunar tide, M2 (indexed NASA report, PDF p. 117). The contribution here is a historical prediction contest and a separate directional test on four other years. We make no priority claim.

## Records and order of work

We saved a [plan](superior-tide-plan.md) before retrieving levels. We chose two geographically separated pairs, saved the [2018 fit](superior-tide-fit.json) and pinned its SHA-256 before opening [2023](superior-tide-holdout.json). After seeing those results we wrote a [second plan](superior-nodes-plan.md) before opening [four additional years](superior-nodes.json). Both freezes are local. Neither has independent timestamp verification.

Each receipt lists the exact [NOAA CO-OPS](https://api.tidesandcurrents.noaa.gov/api/prod/) requests, response sizes, SHA-256 values, coverage and derived products. All 16 responses together were 8,897,634 bytes. We checked returned gauge name, ID, coordinates, timestamps and plausible metric values. We used verified hourly heights, [IGLD](https://tidesandcurrents.noaa.gov/gldatums.html), GMT. Among 140,160 station-hour slots, 178 failed screening. We discarded whole UTC days on either gauge's missing, empty, duplicate, inferred or limit-flagged hours ([flags](https://api.tidesandcurrents.noaa.gov/api/prod/responseHelp.html)). Every pair-year cleared 300 days and 18 per month. Only derived statistics, dates and receipts are included. See [NOAA’s reuse notice](https://tidesandcurrents.noaa.gov/disclaimers.html).

| Western minus eastern gauge | Year | Paired days / 365 | Thinnest month | M2 amplitude in mm | Peak phase in degrees |
|---|---:|---:|---:|---:|---:|
| [Duluth](https://tidesandcurrents.noaa.gov/stationhome.html?id=9099064) − [Point Iroquois](https://tidesandcurrents.noaa.gov/stationhome.html?id=9099004) | 2018 | 348 | 24 | 35.029 | 241.706 |
| Same ends | 2023 | 355 | 27 | 33.949 | 240.000 |
| [Grand Marais, MN](https://tidesandcurrents.noaa.gov/stationhome.html?id=9099090) − [Marquette C.G.](https://tidesandcurrents.noaa.gov/stationhome.html?id=9099018) | 2018 | 359 | 28 | 15.201 | 243.214 |
| Same inner pair | 2023 | 359 | 28 | 14.645 | 241.327 |

## Five years on one clock

For each UTC day remove the mean separately from the difference in millimeters and from each model column. Regress that centered difference on centered cosine and sine of 28.9841042° per hour since 2018-01-01 00:00 UTC ([Parker, NOAA](https://tidesandcurrents.noaa.gov/publications/Tidal_Analysis_and_Predictions.pdf#page=50)). The coefficient vector length is amplitude, half the uncentered fitted wave’s peak-to-trough range. Its angle is the peak phase relative to the epoch. The independently refitted 2023 phases above are diagnostics only.

Carry the 2018 coefficients across 43,824 hours, including leap day. Restarting subtracts 119.38° from the predictor angle, delaying the peak by about 4 h 7 min. The solar and 20 nearby models each have their own 2018 fit. Nearby frequencies differ from M2 by ±1 through ±10 multiples of 0.005 cycles/day. We did no exhaustive frequency search or nodal adjustment.

Score every retained 2023 hour as part of one sum. Improvement is 100 × (1 − residual sum of squares / centered observation sum of squares). Zero predicts the measured daily average. The plot groups these hours into 24 equal intervals of phase since January 1, 2023 for display only. Moving the slider after scoring is exploratory.

| 2023 measure | Ends | Inner pair |
|---|---:|---:|
| Hours | 8,520 | 8,616 |
| Lunar improvement | +11.085% | +8.496% |
| Best control, 12-hour solar | +2.100% | +1.993% |
| Nearby controls, range | −0.296 to +0.039% | −0.223 to +0.063% |
| January restart | −23.664% | −18.358% |
| Baseline → lunar root mean squared error, mm | 71.98 → 67.87 | 35.46 → 33.92 |
| Positive months | 12/12 | 12/12 |
| Monthly improvements | 4.21 to 27.06% | 2.82 to 20.21% |
| Omit each month without retraining | 10.43 to 12.78% | 8.07 to 9.84% |
| Wrapped peak difference from 2023 refit | 1.706° | 1.886° |

Both contrasts passed the planned rules including strict wins over all 22 alternatives, at least nine positive months and phase gaps within 30°. The small phase gaps describe full-year fits. They do not measure accuracy for individual high waters. Using each day’s observed average precludes a real-time lake-level forecast.

The separate shore fits on the same days help explain why subtraction worked. Peak phases at the ends were 168.84° apart in 2018 and 171.08° in 2023. Amplitudes were 20.00 and 15.20 mm, then 19.50 and 14.55 mm, west first. The inner pair gave separations of 144.79° and 144.20° and amplitudes of 11.39 and 4.41 mm, then 11.45 and 3.74 mm. All cleared the 120° diagnostic. The pairs share one lake and processing system.

## A smaller, less secure effect

[Zhao et al., Table 1 and surrounding text](https://pure.bangor.ac.uk/ws/portalfiles/portal/89839948/JGR2026-LNC.pdf#page=5) give an astronomical basis for predicting stronger M2 near March 1997 and October 2015 and weaker M2 near June 2006 and February 2025. This [ocean study](https://doi.org/10.1029/2026JC024284) supplies timing only. For each whole year separately we estimated the amplitude across the ends with free phase. The nominal extreme ratio from Parker is 1.038 / 0.963, about 1.078.

| Stronger vs weaker year | Days | Amplitudes, mm | Difference, mm | Omit same month from both, mm | Solar difference, mm |
|---|---|---|---:|---|---:|
| 1997 vs 2006 | 365 / 360 | 34.792 / 33.382 | +1.409 | +0.769 to +1.847 | −1.055 |
| 2015 vs 2025 | 356 / 364 | 35.143 / 33.386 | +1.757 | +1.271 to +2.187 | +0.432 |

Both differences stayed positive in all 24 month deletions. The mean lunar difference of +1.583 mm exceeded the magnitude of the signed solar mean (−0.311 mm). The solar signs partly cancel. The full-year increases of 4.22% and 5.26% were both closer to 7.79% than to zero, though smaller than the nominal contrast.

On the planned intersection of available calendar dates, 360 and 355 days respectively cleared the 250-day floor. Differences fell to +1.191 and +1.351 mm. As an additional sensitivity, their ratios imply increases of 3.57% and 3.99%. The first is now closer to zero. Post hoc, refitting each quarter alone gave eight positive differences ranging from +0.32 to +4.21 mm. Omitting each quarter also preserved direction. These overlapping checks reuse observations.

Four selected years cannot establish an 18.6-year cycle. Weather, ice, station changes, nearby frequencies and serial dependence could affect the contrasts. No significance estimate or causal attribution follows. A demanding next test would predict the intervening years across several cycles, with gauge-history checks and a time-dependent uncertainty model.

## Replay

From the repository root with Python 3.9 or later, run the following commands.

```sh
python3 -B scripts/superior_tide.py
python3 -B scripts/test_superior_tide.py
python3 -B scripts/superior_tide.py --live
```

The [script](../../scripts/superior_tide.py) checks the plans and receipts. Offline calculations use sums of products of the centered cosine, sine and observation columns, rounded to seven decimals. The last command fetches all 16 responses into memory, requires exact source hashes and recomputes the products and chart with absolute floating-point tolerance below 0.000001. A changed response needs investigation before updating any pin.

A separate JavaScript check during preparation read the same sources, orthogonalized the two model columns, and scored individual hours directly. The fitted coefficients, scores and plotted averages agreed. This checks the arithmetic against the same archive. It provides no independent calibration of the instruments.
