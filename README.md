# Science Sleuth

[Live site](https://pranava0x0.github.io/sciencesleuth/)

Five investigations, with source images and reproducible evidence:

- Met object 834275: the corrected title and old dimension label disagree.
- A journal reinstatement is missing from the original DOI's Crossref update linkage.
- Kepler candidate K07833.01 has two significant centroid offsets; comparison with a weaker diagnostic prevents a misleading ranking.
- A date-led passage scan finds 13 backward jumps in Dracula, including a 57-day rewind.
- A Holmes quotation explainer assigns the year of one newspaper story to another.

These include new cross-source checks and corpus measurements, not claims of five unprecedented scientific discoveries. Read the evidence drawers and [source notes](docs/SOURCES.md) for scope and counterevidence.

## Reproduce

```sh
python3 scripts/fetch.py
python3 scripts/analyze.py
python3 scripts/investigate.py
python3 scripts/test.py
python3 scripts/test_findings.py
python3 -m http.server 8769 --directory docs
```

Python 3 standard library suffices for the data rebuild. Frozen second-pass source responses are committed under `data/evidence/`; the main fetch caches larger first-pass datasets locally. `scripts/investigate.py` rebuilds `docs/findings.json` and `docs/audit.json`. The first-pass case files remain in `docs/pilots.json` and `docs/cases.json` for comparison; they are not shown on the homepage.

PDF figures were rendered from downloaded source PDFs using bundled Poppler/PDFium tools; no generative imagery. Re-rendering figures requires a PDF renderer, but rebuilding data does not. NASA source figures and Gutenberg text are public domain. Met photographs are linked from the museum's public-domain API. The publisher notice appears only as a 21-word cropped excerpt; the full notice is linked. The Sidney Paget illustration is public domain, with source attribution. Raw PDFs remain local.

GitHub Pages serves `main:/docs`. No runtime API calls beyond loading static JSON, and no external JavaScript, fonts or package dependencies. Sources can change: these claims describe the captured responses, not perpetual status.
