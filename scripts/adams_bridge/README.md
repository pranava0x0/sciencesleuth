# Adam's Bridge sand islands

Measures the sand islands between Rameswaram (India) and Mannar (Sri Lanka) in public Landsat and Sentinel-2 scenes, 1975 to 2026.

Run in this folder, in order: `landsat_list.py`, `s2_list.py`, `extract.py`, `measure.py 0.06`, `control.py`. They need numpy, scipy, rasterio and Pillow, and read the scenes over the network; nothing is downloaded whole. Outputs are the CSV files in `docs/data/adams-bridge/`.

`python3 scripts/adams_bridge_chart.py` (standard library) redraws the sand-movement chart from those CSV files. The three-date picture comes from `figures.py`, below.

## Which satellite shows the ridge best

After `landsat_list.py` and `s2_list.py`, run `sensor_scenes.py` (saves every colour of the clear scenes), then `sensor_depth.py` (compares each with the laser depth map), `radar.py` (one Sentinel-1 pass), `depth.py` (measures the ridge) and `figures.py` (also needs Matplotlib). Run them from a scratch folder with this folder on `PYTHONPATH`; scene files are large and stay out of git.

`data/evidence/adams-bridge/dbem30.npz` is a 30 m copy, in tenths of a metre and clipped at 12 m deep, of the CC0 depth map by Dandabathula and others (2024), doi 10.6084/m9.figshare.26003968.
