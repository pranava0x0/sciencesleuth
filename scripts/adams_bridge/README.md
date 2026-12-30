# Adam's Bridge sand islands

Measures the sand islands between Rameswaram (India) and Mannar (Sri Lanka) in public Landsat and Sentinel-2 scenes, 1975 to 2026.

Run in this folder, in order: `landsat_list.py`, `s2_list.py`, `extract.py`, `measure.py 0.06`, `control.py`. They need numpy, scipy, rasterio and Pillow, and read the scenes over the network; nothing is downloaded whole. Outputs are the CSV files in `docs/data/adams-bridge/`.

`python3 scripts/adams_bridge_chart.py` (standard library plus Pillow for the picture strip) redraws the page's chart from those CSV files and checks the page's numbers.
