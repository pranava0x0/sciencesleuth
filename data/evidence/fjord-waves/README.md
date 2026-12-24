# Fjord landslide waves: saved inputs

`python3 scripts/fjord_waves.py` rebuilds the results file, the chart and the page from these tables. Standard library only.

- `sensor-test.csv`: one row per landslide. `first_alarm_min` is the first check, in minutes after the slide, at which the slow rhythm was stronger than on every ordinary day at the same sensors. Blank means no alarm within 30 minutes. `ordinary_days` is how many ordinary days were compared.
- `wave-heights.csv`: the 14 wave heights kept out of the formula. The scored group is the 12 in confined water. Low and high are the range meant to hold 8 of 10 cases.
- `lead-times.csv`: time from a warning sign to the collapse, for the same set of cases, and whether it fell in the predicted range.
- `slopes.csv`: the 239 slopes in the US Geological Survey map (https://doi.org/10.5066/P1B64SZT), with polygon centers, photo dates and the mark given by the AI model that compared the photos. Three MAYBE marks were rechecked: slopes 215 and 216 show only a small new tail of debris, and 167 is melted snow.
- `hidden-slides.csv`: known slides placed among the pairs to test the model.
- `nearest-slopes.csv`: distance from each known slide since 2022 to the nearest mapped slope.
- `code/`: the main scripts, with file paths changed. This is not a complete runnable set. `followup.js` records the main steps of the final sensor test, and needs a loader and a version of `ring.js` that were not kept. The Pedersen Lagoon photo pair was rebuilt by hand with the dates in `hidden-slides.csv`. The daily sensor scores were not kept either, so the sensor result cannot be rebuilt from this folder.

The earthquake counts (5 alarms from 57) are typed into `scripts/fjord_waves.py`; no table of individual earthquakes is saved. The same goes for the speed of the Ellsworth slope on the radar map: an average of 0.3 mm a year, tied for lowest of the 239.
