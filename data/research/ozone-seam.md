# Can the edges of Antarctic ozone maps recover their order?

Science Sleuth · 27 December 2026

**Two eight-map sequences came back in the correct order from the two outermost columns alone.** The method uses 40 values per map, only 20 on each side. It did not recover the full sequence at any other cut in either test set. This is a relative ordering result under simulated label loss. No missing historical date was discovered.

## What was known

NASA Goddard's [Ozone Watch file description](https://ozonewatch.gsfc.nasa.gov/data/file_format_description.txt) describes a time discontinuity around 180° when measurements from a UTC day are averaged into one grid. We tested whether this boundary could be located by ranking every column pair, then whether it could order shuffled maps from other years. We knew which boundary to expect. The checks used the same satellite and grid processing.

We used [Nimbus-7 Total Ozone Mapping Spectrometer files](https://ozonewatch.gsfc.nasa.gov/data/nimbus7/) marked NIMBUS-7/TOMS NRT OZONE and V8. These are NASA's public convenience copies of Level 3 daily gridded values. See the [release notice](https://ozonewatch.gsfc.nasa.gov/data/README.txt). We used the numeric files only. Ozone Watch explains that some display maps fill missing coverage. No such fill or image data entered this study.

Both plans were recorded locally before retrieval of their respective data. Neither timestamp was independently registered. We chose October in Antarctic spring, the 60°–80° S band to leave out the innermost polar cap, and separated the years while holding the instrument and calendar dates fixed. No other dates were tried.

## 1. Find the cut

[Boundary plan](ozone-seam-plan.md), saved at 05:47:02 UTC. [Inputs and hashes](ozone-seam.json). October 10–17 of [1987](https://ozonewatch.gsfc.nasa.gov/data/nimbus7/Y1987/) and [1992](https://ozonewatch.gsfc.nasa.gov/data/nimbus7/Y1992/).

For cut index k, E is column k and W is column k−1 modulo 288. The cut longitude is −180 + 1.25k degrees east. At k = 0 the west side W sits at 179.375° E and the east side E at 179.375° W. The proposed join links E from day d to W from d+1. We tested all cuts equally. Only the grading step compares the ranks to the known boundary.

Use absolute differences of total ozone in Dobson units (DU). S averages same-date differences across both dates. F compares E(d) with W(d+1). R compares W(d) with E(d+1). Retain latitudes with all four values, then average equally across eligible transitions. Rank by S − F, largest first. All 20 latitudes were complete for all seven transitions at every cut, giving 40,320 latitude comparisons per year. These reuse observations.

| October transition | 1987 S | F | R | 1992 S | F | R |
|---|---:|---:|---:|---:|---:|---:|
| 10→11 | 14.550 | 7.65 | 19.25 | 27.675 | 8.30 | 36.65 |
| 11→12 | 37.400 | 7.00 | 35.40 | 35.225 | 9.45 | 52.40 |
| 12→13 | 38.200 | 3.05 | 72.55 | 30.550 | 3.80 | 45.60 |
| 13→14 | 14.725 | 4.80 | 15.25 | 25.175 | 6.55 | 44.80 |
| 14→15 | 30.375 | 6.05 | 54.30 | 14.950 | 5.35 | 21.65 |
| 15→16 | 35.550 | 4.45 | 64.05 | 13.900 | 5.25 | 17.85 |
| 16→17 | 23.625 | 11.90 | 26.95 | 24.000 | 10.45 | 37.75 |

The wrap ranked uniquely first of 288 and was the only positive score in each year. Forward beat both alternatives in 7/7 transitions each year. In 1987 the score was +21.361 DU versus −3.975 at the runner-up, 30° W. In 1992 it was +17.475 versus −7.157 at 30° E. Dropping one transition at a time left gains of 19.06–23.77 DU and 15.93–18.95 DU respectively. Both years passed the stated rule.

## 2. Restore the sequence

[Ordering plan](ozone-order-plan.md), saved at 05:48:35 UTC after the first results. [Inputs and hashes](ozone-order.json). October 10–17 of [1984](https://ozonewatch.gsfc.nasa.gov/data/nimbus7/Y1984/) and [1990](https://ozonewatch.gsfc.nasa.gov/data/nimbus7/Y1990/). Only the directory listings were checked before this plan. This is an additional test of the earlier observation. No calibration used these two weeks.

A through H correspond to October 15, 11, 17, 13, 10, 16, 12 and 14. For each cut the search receives only numerical strips. Score all 56 ordered links using mean absolute differences over common latitude rows. All had 20 valid rows across all 288 cuts in each year. The cost of a sequence is the sum of seven link scores. We considered all 8! = 40,320 orders per cut without fixing either end. Every map must appear once. Tied minima fail. We used integer sums with a common denominator to avoid rounding ties.

| Year | Best order in days of October | Sum, DU | Runner-up order | Sum, DU |
|---|---|---:|---|---:|
| 1984 | 10 11 12 13 14 15 16 17 | 50.70 | 11 12 13 14 15 10 16 17 | 66.10 |
| 1990 | 10 11 12 13 14 15 16 17 | 32.45 | 10 11 12 13 14 15 17 16 | 65.40 |

Each true sequence ranked first alone with 7/7 directed joins. Each year had 0/287 other cuts with a unique correct order. Even allowing ties, the best rank of the true order among control cuts was third in 1984 and fifth in 1990. These cuts share a field. Their fractions do not measure chance probabilities. Reversing the link convention reverses the winning path by symmetry.

**A trap for local matching.** On October 15, 1984, the best available successor by itself is October 11 (12.25 DU). October 10 also beats the true successor (13.85 versus 16.30 DU). The winning path needs October 11 immediately after October 10 and October 10 at the start. Matching one strip at a time can waste those options.

No conclusion follows about absolute dates, missing maps between observations, arbitrary map orientations, exact swath times or behavior in other seasons and sensors. We cannot separate the contributions of changing ozone, sampling and gridding to the measured differences. This method relies on knowing which side should come earlier.

## Verification

From the repository root with Node 20+ and Python 3.9+.

```sh
node scripts/ozone_seam.mjs
node scripts/ozone_seam.mjs --full
python3 -B scripts/test_ozone_seam.py
node scripts/ozone_seam.mjs --live
```

The first three commands run offline. The full output retains each boundary's measurements and ranking inputs. In the first check, divide s2 by 2n and f and r by n to get mean differences per transition. Indices start at zero. In the second check, paths index the shuffled list. Each result includes the real order's rank and tie count.

The last command reads only bytes 0–27,332 inclusive of each daily file (874,656 bytes total) and checks each range against its recorded SHA-256 and decoded subset. The hashes identify these ranges only. The header gives the instrument, version, date, day of year and grid. Each subset stores 20 row strings of 288 three-digit cells from 79.5° S to 60.5° S in increasing latitude. All 184,320 retained cells across the four windows were positive. The website embeds only the two edge columns of the ordering examples and draws its own diagrams.

An independent fixed-offset read of the same NASA byte ranges reproduced the retained rows. The Python tests recompute all daily comparisons and use a second algorithm that keeps the two least expensive paths for each subset and endpoint. It reproduced the best and second costs and success counts for every cut.
