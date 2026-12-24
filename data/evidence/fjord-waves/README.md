# Fjord landslide waves: saved inputs

`python3 scripts/fjord_waves.py` rebuilds the results file, the chart and the page from these tables. Standard library only.

- `sensor-test.csv`: one row per landslide. `first_alarm_min` is the first check, in minutes after the slide, at which the slow rhythm was stronger than on every ordinary day at the same sensors. Blank means no alarm within 30 minutes. `ordinary_days` is how many ordinary days were compared.
- `wave-heights.csv`: the 14 wave heights kept out of the formula. The scored group is the 12 in confined water. Low and high are the range meant to hold 8 of 10 cases.
- `lead-times.csv`: time from a warning sign to the collapse, for the same set of cases, and whether it fell in the predicted range.
- `slopes.csv`: the 239 slopes in the US Geological Survey map (https://doi.org/10.5066/P1B64SZT), with polygon centers, photo dates and the viewer's mark. Three MAYBE marks were rechecked on more dates and showed no collapse.
- `hidden-slides.csv`: known slides placed among the pairs to test the viewer.
- `nearest-slopes.csv`: distance from each known slide since 2022 to the nearest mapped slope.
- `code/`: the scripts used to read the public sensor and satellite archives, kept as run apart from file paths. They need network access, and the Python ones need NumPy, SciPy, Rasterio, Pillow and mgrs. `ring.js`, `second-detector.js` and `followup.js` ran in a browser on the public earthquake-sensor archive. The per-day scores from that run were not kept, so the sensor result cannot be rebuilt from this folder alone.
