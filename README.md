# Science Sleuth

[Live site](https://pranava0x0.github.io/sciencesleuth/)

Current investigations, with original images, numerical results and limits:

- [DC procurement](https://pranava0x0.github.io/sciencesleuth/dc.html): ten $9,999.74 orders under one requisition; separate official findings document deliberate splitting and a friendship scheme. The new order patterns remain unresolved.
- [V630 Cas](https://pranava0x0.github.io/sciencesleuth/stellar.html): three December 1982 plates support a possible earlier outburst, pending independent confirmation.
- [PPP](https://pranava0x0.github.io/sciencesleuth/ppp.html): matching borrower records show multiple forgiven first-draw loans; common tax identity and impropriety are unproven.
- [Shredded documents](https://pranava0x0.github.io/sciencesleuth/shredded.html): 28 physical strips placed with the original as a reference. Edge-only ordering failed; this recovered no unknown historical evidence.
- [Kepler K07833.01](https://pranava0x0.github.io/sciencesleuth/kepler.html): measured light curves and pixels retain an unresolved planet-versus-binary interpretation.

[New investigation inputs and reproduction](docs/NEW-METHODS.md). Earlier museum, publication and literary checks remain under “Earlier investigations” on the site. No Astra execution is claimed.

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

The deeper Kepler analysis uses scientific Python in a separate environment. See [the method and reproduction commands](docs/KEPLER-METHOD.md), [measured results](docs/data/kepler-analysis.json), and [plotted data](docs/data/kepler-cutouts.json). It downloads 38 original FITS/calibration files with checksum verification. Figures are generated from those measurements, not from NASA report screenshots. The code does not claim a newly discovered or validated planet.

PDF figures were rendered from downloaded source PDFs using bundled Poppler/PDFium tools; no generative imagery. Re-rendering figures requires a PDF renderer, but rebuilding data does not. NASA source figures and Gutenberg text are public domain. Met photographs are linked from the museum's public-domain API. The publisher notice appears only as a 21-word cropped excerpt; the full notice is linked. The Sidney Paget illustration is public domain, with source attribution. Raw PDFs remain local.

GitHub Pages serves `main:/docs`. No runtime API calls beyond loading static JSON, and no external JavaScript, fonts or package dependencies. Sources can change: these claims describe the captured responses, not perpetual status.
