# Science Sleuth

[Open the investigation desk](https://pranava0x0.github.io/sciencesleuth/).

Five executed, bounded pilots on public archival data: Amarna catalogue context, Kepler candidate triage, retraction intervals, Dracula's cargo ledger and Sherlock quotation provenance. Nine opportunities ranked. Findings are exploratory; known candidates and known literary facts are not presented as new discoveries.

## Run

Python 3, no third-party packages required:

```sh
python3 scripts/fetch.py
python3 scripts/analyze.py
python3 scripts/test.py
python3 -m http.server 8769 --directory docs
```

Fetch caches raw inputs locally (about 75 MB). Delete selected raw files to refresh intentionally. The published JSON and snapshot checksums record this run; refreshed upstream data may differ. Fetch errors fail loudly. Analysis is deterministic for identical inputs.

GitHub Pages serves `main:/docs`. Static HTML/CSS/JS, no runtime API dependencies or build step. `docs/cases.json` is the presentation source of truth. `docs/manifest.json` records input SHA-256 hashes. Public-domain literary excerpts retain links to the complete Gutenberg editions; museum data is from the Met Open Access API. Retraction Watch attribution and source links accompany its results. Raw data is not redistributed in this repository.

## Scope and limits

Astra 6.3-specific execution is not verified. Deterministic computation and assistant interpretation are labeled separately from proposed model experiments. The archaeology work groups catalogue records and reads curatorial context; the space work does not fit light curves; the integrity work does not detect new fraud. The two literary pilots are known-answer benchmarks. No claim of exhaustive novelty checking.

Verification: contract and filter checks, source-span checks, identical second build, browser interactions and responsive checks at 375, 800 and 1280 CSS pixels. Local issues and next steps are tracked in `issues.md` and `backlog.md`.
