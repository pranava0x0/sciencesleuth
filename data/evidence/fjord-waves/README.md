# Fjord landslide waves: saved inputs

`python3 scripts/fjord_waves.py` rebuilds the results file, the chart and the page from these tables. Standard library only.

- `sensor-rerun/`: the sensor test as run a second time, on 24 December 2026, with every daily score. The page's sensor counts come from here. There is one file per slide (Assapaat has two, for its two possible start times), one list of earthquakes per site, and `summary.json`. In each file `p` is the main detector and `v` the second one. Each entry is [strength, rhythm in seconds], or null where there was no score. `p` has seven checks: 10, 15, 20, 30, 60, 120 and 240 minutes after the slide. `v` has six, starting at 15. `days` holds the same scores for ordinary days. `shaking_db` is how much harder than usual the ground shook, in decibels. An earthquake is `strong` if that is no more than 5 decibels below the slide's own value. The Karrat list is empty because a station lacked data.
- `sensor-test.csv`: the first run, one row per landslide. Its daily scores, station lists and earthquake lists were not kept. `first_alarm_min` is the first check, in minutes after the slide, at which the slow rhythm was stronger than on every ordinary day at the same sensors. Blank means no alarm within 30 minutes. `ordinary_days` is how many ordinary days were compared.
- `wave-heights.csv`: the 14 wave heights kept out of the formula. The scored group is the 12 in confined water. Low and high are the range meant to hold 8 of 10 cases.
- `lead-times.csv`: time from a warning sign to the collapse, for the same set of cases, and whether it fell in the predicted range.
- `slopes.csv`: the 239 slopes in the US Geological Survey map (https://doi.org/10.5066/P1B64SZT), with polygon centers, photo dates and the mark given by the AI model that compared the photos. Three MAYBE marks were rechecked: slopes 215 and 216 show only a small new tail of debris, and 167 is melted snow.
- `hidden-slides.csv`: known slides placed among the pairs to test the model.
- `nearest-slopes.csv`: distance from each known slide since 2022 to the nearest mapped slope.
- `code/`: the main scripts, with file paths changed. `sensor-rerun.js` runs the whole sensor test again from public data. The others are not a complete runnable set: `followup.js` records the main steps of the first run, and needs a loader and a version of `ring.js` that were not kept. The Pedersen Lagoon photo pair was rebuilt by hand with the dates in `hidden-slides.csv`.

Limits set for the sensor test, on 23 December 2026:
- Before the slides were scored: a fast warning is supported only if most waves set off an alarm by 30 minutes and at most 1 slide without a wave does.
- After the slides were scored, but before any earthquake was checked in this version of the test: the result fails if more than 10% of the strong earthquakes set off an alarm.

Three things are typed in, not computed: the first run's earthquake counts (5 alarms from 57) and its Karrat Fjord earthquakes (2 alarms from 3) in `scripts/fjord_waves.py`, and the speed of the Ellsworth slope on the radar map, an average of 0.3 mm a year, tied for lowest of the 239.
