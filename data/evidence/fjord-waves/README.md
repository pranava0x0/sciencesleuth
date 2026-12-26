# Fjord landslide waves: saved inputs

`python3 scripts/fjord_waves.py` rebuilds the results file, the chart and the page from these tables. Standard library only.

- `sensor-rerun/`: the sensor test as run a second time, on 24 December 2026, with every daily score. The page's sensor counts come from here. There is one file per slide (Assapaat has two, for its two possible start times), one list of earthquakes per site, and `summary.json`. In each file `p` is the main detector and `v` the second one. Each entry is [strength, rhythm in seconds], or null where there was no score. `p` has seven checks: 10, 15, 20, 30, 60, 120 and 240 minutes after the slide. `v` has six, starting at 15. `days` holds the same scores for ordinary days. `shaking_db` is how much harder than usual the ground shook, in decibels. An earthquake is `strong` if that is no more than 5 decibels below the slide's own value. The Karrat list is empty. See the coverage check below.
- `sensor-test.csv`: the first run, one row per landslide. Its daily scores, station lists and earthquake lists were not kept. `first_alarm_min` is the first check, in minutes after the slide, at which the slow rhythm was stronger than on every ordinary day at the same sensors. Blank means no alarm within 30 minutes. `ordinary_days` is how many ordinary days were compared.
- `wave-heights.csv`: the 14 wave heights kept out of the formula. The scored group is the 12 in confined water. Low and high are the range meant to hold 8 of 10 cases.
- `lead-times.csv`: time from a warning sign to the collapse, for the same set of cases, and whether it fell in the predicted range.
- `slopes.csv`: the 239 slopes in the US Geological Survey map (https://doi.org/10.5066/P1B64SZT), with polygon centers, photo dates and the mark given by the AI model that compared the photos. Three MAYBE marks were rechecked: slopes 215 and 216 show only a small new tail of debris, and 167 is melted snow.
- `hidden-slides.csv`: known slides placed among the pairs to test the model.
- `nearest-slopes.csv`: distance from each known slide since 2022 to the nearest mapped slope.
- `code/`: the main scripts, with file paths changed. The original batch runner is preserved in Git at `4670f2a`. The current `sensor-rerun.js` is a checkpoint scoring module for new records only. The others are not a complete runnable set: `followup.js` records the main steps of the first run, and needs a loader and a version of `ring.js` that were not kept. The Pedersen Lagoon photo pair was rebuilt by hand with the dates in `hidden-slides.csv`.

Limits set for the sensor test, on 23 December 2026:
- Before the slides were scored: a fast warning is supported only if most waves set off an alarm by 30 minutes and at most 1 slide without a wave does.
- After the slides were scored, but before any earthquake was checked in this version of the test: the result fails if more than 10% of the strong earthquakes set off an alarm.

Three historical figures come from notes rather than these tables, including the first run's earthquake counts (5 alarms from 57) and its Karrat Fjord earthquakes (2 alarms from 3) and the speed of the Ellsworth slope on the radar map, an average of 0.3 mm a year, tied for lowest of the 239.

## 26 December 2026 — what the archive can establish

The second run exceeds the 10% ceiling when the unit is a distinct strong earthquake. The notes above record the order of decisions. They do not settle how repeats should count. This correction uses the literal earthquake criterion. It is a retrospective choice.

The archived [batch code](https://github.com/pranava0x0/sciencesleuth/blob/4670f2a/data/evidence/fjord-waves/code/sensor-rerun.js) has SHA-256 `ca7ad762fb4b598e6b49a72205d3c0edf03a4ac55302eb5cbd59b72a4229393e`. The builder pins all 22 JSON inputs together by hashing each filename followed by its unchanged bytes in filename order. It checks station lists and saved classifications and compares the rounded main scores with the maximum available comparison score at each checkpoint. A tie is below the alarm threshold. Missing comparisons stay unscored. The separate historical browser scripts are for provenance only.

The old US Geological Survey (USGS) search spanned 2017-01-01 to 2025-11-30, magnitudes 5.3–7.5 within 50–1,500 km. It skipped windows around listed wave events, took the first qualifying origin per calendar month before checking station availability, then kept up to 25 complete station sets per site. Shaking strength was measured relative to each site's reference slide. This selects controls retrospectively. The old algorithm rotated channels and set travel delays using the earthquake epicenter for earthquakes and the slide location for reference days, another mismatch for a fixed fjord monitor.

| Reference file | Saved pairs | Strong pairs | Alarm by 30 min |
|---|---:|---:|---:|
| tracy | 19 | 12 | 1 |
| dickson-sep | 15 | 14 | 2 |
| pedersen | 25 | 24 | 2 |
| karrat | 0 | 0 | unavailable |

The 50 strong pairs give 5 alarms (10%). The public JSON now gives 48 in `strong_earthquakes` and preserves 50 in `strong_site_pairs`. Group by whole UTC second, latitude, longitude and magnitude. Reject contradictory same-second identities. Count an event once if any strong site crossed at 10, 15, 20 or 30 minutes. Two repeats across Tracy Arm and Pedersen were checked against USGS origins using the catalog time truncated to seconds.

- [ak021bwmmasc](https://earthquake.usgs.gov/earthquakes/eventpage/ak021bwmmasc/executive), 2021-09-16 17:51:55.858 UTC, 55.071, −156.4993, magnitude 5.6. Neither site crossed.
- [ak021d1u1nos](https://earthquake.usgs.gov/earthquakes/eventpage/ak021d1u1nos/executive), 2021-10-11 09:10:25.147 UTC, 56.2954, −156.581, magnitude 6.9. Tracy crossed at 15 minutes and Pedersen did not.

That leaves 5/48 (10.42%). This small excess changes the decision under the stated rule. It cannot establish the population rate. Across the four checks, 0/5, 3/44, 3/50 and 2/50 scorable pairs crossed. At exactly 30 minutes 2/48 earthquakes crossed. In an exploratory requirement for both 20 and 30 minutes at one site, only 1/48 crossed, but only Tracy and the two Dickson waves remained (3/6), with 0/10 dry slides. All 50 strong pairs and 17 slide windows had both scores. This rule loses two wave hits and delays action. Do not substitute it for the original test.

The old runner centered components and screened stations over six hours before and four after each event. Sparse clipping could borrow the whole trace. Its comparison days all postdate the earthquake for 48/50 strong pairs (14 Dickson, 10 Tracy, 24 Pedersen). Among slides, 37 Karrat, 9 Taan and 32 Lamplugh comparison days were later. Comparing Karrat against just the 23 earlier days moves its first crossing from 20 to 15 minutes. That is a sensitivity check on saved scores. No original waveforms, complete rejection logs, telemetry delays or proof of real-time performance survive here.

### Clocks and coverage

- [USGS Tracy Arm](https://www.usgs.gov/programs/landslide-hazards/science/2025-tracy-arm-landslide-generated-tsunami) places the slide at 13:26 UTC on 2025-08-10. The 13:41 crossing is elapsed time after that origin. The [National Weather Service](https://www.tsunami.gov/previous.events/?p=10-18-15_Icy_Bay) gives approximately 05:19 UTC on 2015-10-18 for Taan, which was missed.
- [USGS Pedersen](https://www.usgs.gov/programs/landslide-hazards/science/2024-pedersen-glacier-lagoon-landslide-generated-tsunami) rounds to 12:55 UTC in the introduction. Its seismic findings give 12:54:49 UTC on 2024-08-07, 49 seconds after the saved 12:54:00 center. The sole crossing through 30 minutes occurred at the archived 30-minute checkpoint. A check at 13:24:49 requires waveforms.
- [Karrat us20009nlg](https://earthquake.usgs.gov/earthquakes/eventpage/us20009nlg/executive) matches 2017-06-17 23:39:12 UTC. The [Dickson study](https://doi.org/10.1126/science.adm9247) estimates 2023-09-16 12:35:03 UTC, three seconds after the saved 12:35:00. [Table S1](https://www.ipgp.fr/~mangeney/svennevig-etal-science-2024-SUPP1.pdf#page=64) supports the 2023-10-11 16:50 UTC center and reports observed tsunamis for both 2023 events.
- For Dickson on 2016-02-12, Table S1 gives 04:10 UTC and [section S4](https://www.ipgp.fr/~mangeney/svennevig-etal-science-2024-SUPP1.pdf#page=19) gives 04:12. Both give 08:10 UTC on 2017-01-20. The historical runner at `4670f2a` used the table times in `WAVES` to block comparison windows and omitted these events from the scored list `EV`. It records no separate selection rationale. We preserve that boundary because both slides ran onto sea ice. The table attributes disturbed ice to a tsunami in 2017 but lists only run-out onto ice in 2016. Neither is a secure dry control. Adding either as a confirmed wave would require separately adjudicating the wave evidence and obtaining scores.
- For Assapaat on 2021-06-13, [the event paper, Figure 2 and seismic analysis](https://link.springer.com/content/pdf/10.1007/s10346-022-01922-7.pdf#page=6) pairs 04:04 local with **07:04 UTC**. The authors tentatively associate a local magnitude 1.0 signal recorded at two local and six regional stations with the slide. [The geological survey summary, p. 3](https://www.geus.dk/Media/638140439061892019/2022-10-04D%20GEUS%20Notat%20Seismologiske%20data.pdf#page=3) reports no locally or regionally detectable shaking. We prefer the paper for alignment because it supplies the clock, traces and station analysis. The signal was near the detection limit and required extended analysis. Attribution remains uncertain.
- Assapaat did not cross by 30 minutes at the published time. Using that saved window and keeping the other nine slides unchanged gives **0/10** dry slides. Only the alternate 06:04 window crossed, at 15 minutes. The archived either-clock rule gives **1/10**. These are two readings of the same ten slides. Neither alters the failed 5/48 earthquake result. Other dry-slide clocks remain unverified here.
- `python3 code/check-epochs.py` queries the [EarthScope station service](https://service.earthscope.org/fdsnws/station/1/). Response SHA-256 `86494d5cdf10cd0075d80ae2b27758e67f5c58651a0159c87371eec55da0de10`. Across 50 network/station codes, a location listed three 1 Hz channels over the full ten hours for 85/85 slide station windows and 295/295 retained earthquake station windows. This checks metadata only. The two Assapaat centers count separately here.
- The first Karrat candidate [us10007s20](https://earthquake.usgs.gov/earthquakes/eventpage/us10007s20/executive) illustrates the gap. [GE.SUMG data for 2017-01-08 17:47:14 through 03:47:13 next day](https://service.earthscope.org/fdsnws/dataselect/1/query?net=GE&sta=SUMG&cha=LH?&starttime=2017-01-08T17:47:14&endtime=2017-01-09T03:47:13) contained only LHZ, 88,064 bytes, SHA-256 `6844002ae434de9cf6ee4de916f2be07245e2f67c0ee7242b4acf01643271e57`. The four other stations returned three component types each. This single check explains one exclusion. Karrat's empty list is missing evidence, never a zero alarm rate.

## Separate experiment on a later earthquake sequence

Run from this directory with Node, curl and Python 3. The two network commands read public services. They write only to standard output.

```sh
node --test code/test-sensor.js
python3 ../../../scripts/test_fjord_waves.py
python3 code/check-epochs.py
node code/tracy-pilot.js | python3 -c 'import json,sys; assert json.load(sys.stdin)==json.load(open("tracy-pilot.json"))'
```

The new scorer takes fixed ordered station coordinates and 1 Hz vertical, north and east traces with the event at sample 21,600. It freezes the first five stations with complete six-hour histories and nonzero median absolute deviation per channel. Fewer than three means no score. Means, clipping limits and spectral background use only history ending five minutes before the event. Missing or nonfinite samples in a selected channel through the exclusive checkpoint cancel that check. There is no backfill or substitution. The main detector needs three stations with enough time after the modeled travel delay and four baseline windows. The secondary detector needs two usable halves and is attempted from 15 minutes. A null score is unavailable. The input must already be time-aligned. The bundled miniSEED decoder is limited to the pilot's on-grid one-second records. It applies signed fixed-header corrections only when activity bit 1 is clear, adds the signed blockette 1001 microsecond offset and rejects off-grid results ([SEED manual, fields 12 and 16](https://www.fdsn.org/pdf/SEEDManual_V2.4.pdf#page=113)). The earlier decoder ignored unapplied corrections. A synthetic record demonstrates the defect without establishing any error in the saved January scores. The pilot rejects empty or malformed catalog responses before assigning a month with no qualifying origin.

We chose the first qualifying USGS event per month in January–March 2026, outside the old earthquake search period, using the same distance and magnitude range around Tracy Arm. We fixed both windows to the Tracy coordinates and station list in `sensor-rerun/tracy.json`. The contrast was the primary 30-minute score minus the score exactly 24 hours earlier, with all five stations required. No substitute month, event or threshold. This exploratory comparison was specified before waveform scoring, without formal preregistration. The earlier day is a time match, with no guarantee of quiet conditions.

[USGS us7000rluk](https://earthquake.usgs.gov/earthquakes/eventpage/us7000rluk/executive) began at 06:46:54.742 UTC on January 1. We anchored both windows at the whole second below that time. [us7000rlum](https://earthquake.usgs.gov/earthquakes/eventpage/us7000rlum/executive) followed 483.787 seconds later. February and March yielded no qualifying earthquake. Each of the 30 component traces had all 23,400 samples. The ledger holds one catalog receipt and ten waveform receipts totaling 1,572,352 waveform bytes. It documents one set of hashes. A single set cannot establish repeatability across retrievals. [EarthScope](https://service.earthscope.org/fdsnws/dataselect/1/) served Alaska Regional Network (AK) records. `tracy-pilot.json` retains request URLs, hashes, counts and derived measurements only. Catalog revisions or archive repacking can change hashes.

| Minutes | Sequence score (dB) | Previous day (dB) | Difference (dB) |
|---|---:|---:|---:|
| 10 | 9.85 | 5.22 | +4.63 |
| 15 | 7.09 | 7.88 | −0.79 |
| 20 | 5.55 | 7.34 | −1.79 |
| 30 | 7.62 | 5.76 | +1.86 |

The 30-minute contrast compares separate spectral maxima of 7.62 dB at 40.2 seconds and 5.76 dB at 62.1 seconds. The +1.86 dB difference does not track a single oscillation. The direction changes with the checkpoint. One compound event with one time match cannot identify a causal effect, estimate a warning error rate or validate discrimination from waves. The pilot measures a spectral contrast, without classifying the sequence under the old shaking cutoff.

**Proposed next test.** Freeze the code and target before collecting the next 20 distinct qualifying sequences or stopping after 24 months, whichever comes first. Group origins less than 24 hours apart and retain the first. Use the same previous-day match, exclude overlapping windows and log every loss. Stop as inconclusive with fewer than 20 complete independent pairs or over 20% missing. Test whether at least 15/20 fixed 30-minute differences are positive, with ties counted against the hypothesis. Check station availability and serial dependence before inference. Even success would indicate sensitivity to earthquake interference only. A warning claim would still require independently timed new waves, thresholds frozen from earlier days, measured delivery delays and a continuous false-alarm denominator.
