# Supply chain
Last updated: 2026-12-25
Fetched the user's compact advisory index before scaffolding. No packages, CDN libraries, or third-party Actions added. Python standard library plus static browser assets only.

2026-12-18: re-fetched the compact advisory before installing Astropy, SciPy and Matplotlib wheels in .venv-kepler. No matching package advisory found in the index (including NumPy and the plotting/FITS dependencies). No browser dependencies added.

2026-12-21: checked the compact advisory index before using Ubuntu's poppler-utils for PDF text extraction in the source-capture workflow. No Poppler or upload-artifact entry matched. The first-party upload-artifact action is pinned to commit ea165f8d65b6e75b540449e92b4886f43607fa02. This is an analysis-only dependency; site runtime remains dependency-free.
The same index had no Tesseract entry before adding distribution tesseract-ocr and English language data for scanned pages. OCR renders and text are separate from immutable originals.

2026-12-21: refreshed the advisory index before installing Ubuntu distribution python3-numpy, python3-scipy and python3-pil in the isolated evidence workflow. No matching NumPy, SciPy or Pillow entry appeared. No site dependency was added.

2026-12-25: refreshed the advisory index before installing the optional Roman WCS readers in the existing scientific environment. No package-name matches for the 13 packages pinned in requirements-roman.txt. The registry metadata identifies roman-datamodels 1.2.0 with the Space Telescope Science Institute repository. The dry run adds these readers without replacing existing scientific packages. This is an advisory-index check, not a guarantee that the packages have no vulnerabilities.
