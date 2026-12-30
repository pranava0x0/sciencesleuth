# Science Sleuth
A public investigation desk: reproducible checks on public spending records, astronomy data and historical documents, published as a static GitHub Pages site.

Public evidence only. Private notes and conversations stay local. Separate source facts, computed findings and hypotheses. No claim of new fraud, planets, archaeological discovery or other discovery without evidence. Read `EDITORIAL.md` before changing site content.

Python standard library and static HTML/CSS/JS. Raw snapshots are local; curated outputs and reproducible code ship together. Astronomy checks (FITS/WCS, numerical fitting, plots) may use scientific Python (NumPy, SciPy, Astropy, Matplotlib) in an isolated local environment (`requirements-kepler.txt`). The published site remains dependency-free.

Privacy: run logs and working notes are gitignored and never published. No device names, user names, local paths or references to other private projects in tracked files. Staff contact details (including EPA staff emails, phone numbers and street addresses) stay out of public pages, datasets, source mirrors, images, logs and artifacts. Supporting documents stay in the repository as copies with those details covered, listed by hash in `data/evidence/reviewed-documents.json`; keep uncovered originals in private storage and cite the issuing source. Run `python3 scripts/site_privacy.py --check` before and after page or data builds and the image contact audit before publication. Do not publish private chat extracts.

Read `AGENTS.md` for the one-folder rule, sharing the checkout, commit and pull request credit, and searching for earlier work before any new analysis. A test of a method on known answers goes in `docs/data/method-tests.json`; run `python3 scripts/method_tests_page.py`.

Navigation: after adding or renaming a page, run `python3 scripts/site_index.py` so the home page directory lists it.

Prior work: before starting an astronomy analysis and again before reporting a result, run `python3 scripts/skydex_check.py sync` and then `search`, `object` or `cone` against SkyDex, the public ledger where similar findings are posted daily. A match means credit it or drop the idea.

Search: the site stays out of search engines and AI answers. `scripts/site_privacy.py` adds a noindex tag to every page and strips descriptions and link-preview tags. Do not add `llms.txt`, a sitemap or a feed.
