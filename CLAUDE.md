# Science Sleuth
A public investigation desk: reproducible checks on public spending records, astronomy data and historical documents, published as a static GitHub Pages site.

Public evidence only. Private notes and conversations stay local. Separate source facts, computed findings and hypotheses. No claim of new fraud, planets, archaeological discovery or other discovery without evidence. Read `EDITORIAL.md` before changing site content.

Python standard library and static HTML/CSS/JS. Raw snapshots are local; curated outputs and reproducible code ship together. Astronomy checks (FITS/WCS, numerical fitting, plots) may use scientific Python (NumPy, SciPy, Astropy, Matplotlib) in an isolated local environment (`requirements-kepler.txt`). The published site remains dependency-free.

Privacy: run logs and working notes are gitignored and never published. No device names, user names, local paths or references to other private projects in tracked files. Phone numbers and street addresses stay out of `docs/`; run `python3 scripts/site_privacy.py` after page or data builds. Do not publish private chat extracts.

Navigation: after adding or renaming a page, run `python3 scripts/site_index.py` so the home page directory lists it.
