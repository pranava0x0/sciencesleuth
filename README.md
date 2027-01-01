# Science Sleuth

[Live site](https://pranava0x0.github.io/sciencesleuth/)

Current investigations, with original images, numerical results and limits:

- [DC procurement](https://pranava0x0.github.io/sciencesleuth/dc.html): ten $9,999.74 orders under one requisition; separate official findings document deliberate splitting and a friendship scheme. The new order patterns remain unresolved.
- [DC record checks](https://pranava0x0.github.io/sciencesleuth/dc-record-checks.html): published audit and research methods for checking spending data, which ones DC’s public files support, and what six checks on the contract list and purchase orders flag.
- [DC vendors](https://pranava0x0.github.io/sciencesleuth/dc-vendor-profiles.html): what 13 vendors named in the DC checks were paid for, the contracts cited, what the posted contract documents say, and each company’s public record.
- [V630 Cas](https://pranava0x0.github.io/sciencesleuth/stellar.html): three December 1982 plates support a possible earlier outburst, pending independent confirmation.
- [PPP](https://pranava0x0.github.io/sciencesleuth/ppp.html): matching borrower records show multiple forgiven first-draw loans; common tax identity and impropriety are unproven.
- [Papyrus fragments](https://pranava0x0.github.io/sciencesleuth/shredded.html): outline, texture and ink tests on Metropolitan Museum photographs of the Meketre and Lisht papyri. No join is confirmed and no text was recovered. The earlier shredded modern page is kept as a method test: 28 strips placed using the original as a reference, and edge-only ordering matched 0 of 27 neighbors.
- [DC school laptops](https://pranava0x0.github.io/sciencesleuth/dc-school-laptops.html), [river oxygen monitoring](https://pranava0x0.github.io/sciencesleuth/river-oxygen.html) and [federal laboratory contracts](https://pranava0x0.github.io/sciencesleuth/federal.html) were added later; the [DC spending review](https://pranava0x0.github.io/sciencesleuth/dc-review.html) lists the other DC pages.
- [Kepler K07833.01](https://pranava0x0.github.io/sciencesleuth/kepler.html): measured light curves and pixels retain an unresolved planet-versus-binary interpretation.
- [Two probable novae in M49](https://pranava0x0.github.io/sciencesleuth/m49-novae.html): public Rubin Observatory alerts show two lights flaring in February 2026 that fit novae. We found no earlier report. No spectrum exists to prove it, and the result is unreviewed.
- [Early rise of a 2012 nova](https://pranava0x0.github.io/sciencesleuth/nova-2012-rise.html): two spacecraft show V5592 Sagittarii brightening by 2 July 2012, about five days before its reported discovery. We found no earlier published detection. The result is unreviewed.
- [Peaks hidden behind the Sun](https://pranava0x0.github.io/sciencesleuth/hidden-peaks.html): Sun-watching spacecraft images point to about three and at least four yearly peaks in a row that two red giant stars, V745 Sagittarii and AG Sagittarii, reached in the Sun’s glare. The counts assume steady cycles and are unreviewed.
- [Adam’s Bridge, or Ram Setu](https://pranava0x0.github.io/sciencesleuth/adams-bridge.html): how the ridge between India and Sri Lanka formed, what the Ramayana, NASA and old books say about it, and which satellites show it best. No satellite can date it or show who made it.
- [Tones near 52 Hz off Monterey](https://pranava0x0.github.io/sciencesleuth/whale-52hz.html): a public underwater microphone records short tones that resemble the published calls of the 52-hertz whale in length and spacing, but not in side tones. Similar sounds recur for ten years, some beside machine tones. No convincing evidence of the whale; the source is not identified.
- [Warm trails after fireballs](https://pranava0x0.github.io/sciencesleuth/fireball-afterglow.html): weather satellites recorded a heat glow 11 to 55 seconds after three fireballs. Over Ohio in March 2026 it follows the path NASA measured. The glow looks like warm rock dust, and a faint trace seems to drift with the wind for five to ten minutes. No meteor scientist has reviewed the result.
- [Fireballs in flight](https://pranava0x0.github.io/sciencesleuth/fireballs-in-flight.html): weather satellite pictures show three listed fireballs, from 2020, 2021 and 2025, while they were still moving, and give a rough speed across the view. No meteor scientist has reviewed the result.
- [Landslide waves](https://pranava0x0.github.io/sciencesleuth/fjord-waves.html): a replay flagged 5 of 6 landslide waves by 30 minutes. False alarms from 5 of 48 strong earthquakes (10.42%) exceeded the 10% limit. The replay used later data and cannot establish warning time.
- [Roman image of K07833.01](https://pranava0x0.github.io/sciencesleuth/roman-kepler.html): two Roman commissioning exposures show no second star, with limits that are deep enough only from 1.25 arcseconds outward.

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

Python 3 standard library suffices for the data rebuild. Frozen second-pass source responses are committed under `data/evidence/`; the main fetch caches larger first-pass datasets locally. `scripts/investigate.py` rebuilds `docs/findings.json` and `docs/audit.json`. The two test scripts skip, rather than fail, the checks that need the local `data/raw` cache when it is absent. `scripts/analyze.py` reads live Retraction Watch and NASA tables, so a fresh download changes its counts (5,661 image-duplication retractions on 17 December 2026; 5,665 on 20 December) and rewrites `docs/cases.json` and `docs/manifest.json`. The first-pass case files remain in `docs/pilots.json` and `docs/cases.json` for comparison; they are not shown on the homepage.

The deeper Kepler analysis uses scientific Python in a separate environment. See [the method and reproduction commands](docs/KEPLER-METHOD.md), [measured results](docs/data/kepler-analysis.json), and [plotted data](docs/data/kepler-cutouts.json). It downloads 38 original FITS/calibration files with checksum verification. Figures are generated from those measurements, not from NASA report screenshots. The code does not claim a newly discovered or validated planet.

The Roman check uses scientific Python with the optional readers pinned in `requirements-roman.txt` (alongside `requirements-kepler.txt`). See [the method and reproduction commands](docs/ROMAN-METHOD.md) and [results](docs/data/roman-kepler-field.json). `python3 scripts/roman_page.py` rebuilds the page from the results file with the standard library only. It does not claim a companion, a planet or a discovery.

PDF figures were rendered from downloaded source PDFs using bundled Poppler/PDFium tools; no generative imagery. Re-rendering figures requires a PDF renderer, but rebuilding data does not. NASA source figures and Gutenberg text are public domain. Met photographs are linked from the museum's public-domain API. The publisher notice appears only as a 21-word cropped excerpt; the full notice is linked. The Sidney Paget illustration is public domain, with source attribution. Raw PDFs remain local.

GitHub Pages serves `main:/docs`. No runtime API calls beyond loading static JSON, and no external JavaScript, fonts or package dependencies. Sources can change: these claims describe the captured responses, not perpetual status.

## Privacy

Everything here comes from public records, and each saved file names its source. Names on public contracts and orders are shown. Phone numbers and street addresses are not shown on the site: `python3 scripts/site_privacy.py` hides them in `docs/` and must run after any page or data build (`scripts/test_site_privacy.py` checks it). Requester, buyer and cardholder fields are never saved. Working notes are not published.

## Evidence audit

Run `python3 -B scripts/study_audit.py` to check saved project results and source-coded published studies. The [audit guide and cases](data/research/study-audit.md) describe the inputs, findings and limits. Add `--json` to get the machine-readable results.

## Snapshot validation

The [DC source recheck](data/research/dc-snapshot-recheck.json) records the fresh official capture used by the four annual input hashes. Its aggregate results reproduce the earlier publication; the original 22 December bytes were not recovered. Keep annual inputs in private storage and select that directory explicitly:

```sh
DC_ORDER_RAW=/path/to/private/annual-inputs python3 scripts/test_dc_review.py
```

The directory must contain `dc-all-2022.json` through `dc-all-2025.json` with the published hashes. Other payment/report caches still come from `data/raw/new`. An older annual cache fails hash validation; it must not be relabelled as the newer snapshot. `DC_ORDER_RAW` also selects annual inputs for `scripts/dc_four_years.py`; apply the existing privacy transform after any build before publishing.

For the [Roman source recheck](data/research/roman-source-recheck.json), seven files were recovered with exact published hashes. Set `ROMAN_DATA` to the private input directory. Missing inputs produce explicit skips; WCS and synthetic checks do not establish a full rerun of the image analysis.
