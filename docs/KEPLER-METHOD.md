# K07833.01 pixel investigation

Requested 2026-12-18: measure the signal itself and locate its source.

Two complementary approaches: (1) fit measured aperture light curves, which tests timing and repeatability but cannot locate blends; (2) fit the dimming in each pixel, which localizes variable flux but is noisier. Use both. A new blind planet search would not resolve the requested source attribution.

Before analysis: download all available long-cadence light curves and target pixel files for KIC 7300182 from MAST. Keep original FITS files locally and publish file hashes/URLs. Use only finite data with quality flag zero. Preserve negative difference flux; do not clip pixels to make an attractive source image.

Measurement specification: at the published period 172.820248 days, epoch 302.0399 BKJD and duration 7.343 hours, select each event and adjacent baseline. Fit a local polynomial plus a fixed transit-window depth in both SAP and PDCSAP flux. Vary baseline length and polynomial order to expose stellar-variability sensitivity. Repeat the identical linear fit per pixel to construct a detrended difference image. Fit a calibrated Kepler pixel response function to both the reference image and difference image; compare their positions in sky coordinates using each quarter's WCS. Reference-image offsets remove common PRF/WCS bias, but cannot remove a background blend. Check individual quarters, off-event controls and source-injection recovery. No centroid significance claim based only on independent-pixel fit errors.

Success means reproducible flux depths, honest uncertainty and a source-localization result (including an unresolved result), with plots generated from the FITS data. Published pipeline diagnostics are comparisons, not new measurements.

## Result

Seven eligible events (Q3, Q7, Q9, Q10, Q12, Q14, Q16) give a weighted box depth of **275.74 ± 26.66 ppm** in PDCSAP; the quoted error assumes white residual noise. SAP gives 275.48 ppm. Q5 has no sufficient baseline after the event within ±1 day and is excluded by the same coverage check used for other events. Five baseline variants (half-widths 0.6–2 days, polynomial degrees 2–4) give 275.74–357.06 ppm. Leaving out each quarter gives 261.51–289.14 ppm. These are depth estimates conditional on a published period, epoch and duration, not a new blind periodicity detection or a physical planet-radius fit.

Joint calibrated-PRF source: **east −0.3328″, north +0.2196″**, radius **0.3987″**, relative to each quarter's fitted reference image. A 300-realization circular moving-block bootstrap (five cadences per block, fixed seed 783301) gives coordinate standard deviations 0.1513″ and 0.1664″. Temporal residuals are resampled coherently across pixels. Uncertainty is conditional on the PRF, baseline and stationary residual-block approximation; stellar variability, PRF mismatch, reference blends and other calibration errors are not fully represented. The position varies by baseline choice, with radial offsets 0.256–0.440″. Removing a single quarter gives radial offsets 0.250–0.624″. A delete-one-quarter jackknife gives larger standard errors, 0.2586″ east and 0.1844″ north, because it also reflects quarter-to-quarter differences that the within-window bootstrap cannot; the offset is about 1.3 standard errors on each axis and is not significant. A grid of fixed positions gives Δχ² above 12 everywhere at 1″ and above 35 everywhere at 1.5″ (nominal, not rescaled for the jackknife). The fit does not resolve the target from a companion closer than about 1–1.5″.

The nearest separate Gaia DR3 source is 2077210462556011392, G=20.621, 8.360″ away at approximate mission midpoint. The next two are at 12.678″ and 14.438″. Fixing the difference-image source to these positions, with amplitudes and backgrounds still free each quarter, worsens χ² by 125.66, 137.01 and 139.18 relative to the joint near-target fit. A model with no source at all is worse by 144.06, and the second and third Gaia sources lie about two pixels outside the downloaded pixel mask, so their fits test only the outer wings of the pixel response function. These are conditional shape comparisons, not calibrated false-positive probabilities. Gaia is not a complete census of unresolved companions.

Seventeen shifted-time controls with complete seven-event coverage survive the same selection. They span −53.64 to +74.59 ppm, with 35.69 ppm standard deviation. Trial shifts were −6…−2 and +2…+6 days in 0.25-day steps; overlapping windows and asymmetric retained coverage make these a local variability diagnostic, not a false-alarm probability. There is no independent discovery claim, validated planet classification, full instrumental false-alarm search, or exclusion of an unresolved eclipsing binary.

## Reproduction

Python 3.12 was used. The runtime scientific dependencies are pinned in `requirements-kepler.txt`; none is loaded by the website.

```sh
python3 -m venv .venv-kepler
.venv-kepler/bin/python -m pip install -r requirements-kepler.txt
python3 scripts/fetch_kepler.py
.venv-kepler/bin/python scripts/kepler_pixels.py
.venv-kepler/bin/python scripts/kepler_results.py
.venv-kepler/bin/python scripts/plot_kepler.py
.venv-kepler/bin/python scripts/kepler_binary.py
.venv-kepler/bin/python scripts/kepler_phase_null.py
.venv-kepler/bin/python scripts/test_kepler.py
python3 scripts/investigate.py
```

The fetch step validates the 38 originals against SHA-256 hashes in `docs/data/kepler-analysis.json`. Raw FITS files are not committed. The plotted values, difference images, uncertainty samples and frozen Gaia response are committed. `kepler-cutouts.json` stores null for uncollected pixels. The photometry uses finite, positive uncertainties and quality flags exactly zero in both LC and TPF. Each event must have at least eight in-window points and eight points on each side beyond 0.25 day. Polynomial and box-depth terms are fitted simultaneously with per-cadence inverse-variance weighting; this is not a transit mask followed by arbitrary smoothing. Quarterly reference and signed difference images use the intercept and depth coefficients respectively. PRF fits include an amplitude and constant background; the joint fit shares east/north position but retains separate quarterly amplitudes/backgrounds. Negative pixels are never clipped.

Independent integrity checks sum the aperture pixels back to SAP flux (relative discrepancy < 2.4e-7), check FITS raw-HDU checksums, validate all download hashes, and recover synthetic PRF locations at (0,0), (−2,+1), (+1,−3) arcseconds to <1e-5″. Synthetic noiseless injections test code and coordinate rotation, not calibration or scientific accuracy.

## Sources

- [MAST download conventions](https://archive.stsci.edu/kepler/download_options.html), [original light curves](https://archive.stsci.edu/pub/kepler/lightcurves/0073/007300182/), [original pixels](https://archive.stsci.edu/pub/kepler/target_pixel_files/0073/007300182/), [calibration files](https://archive.stsci.edu/missions/kepler/fpc/prf/). All retrieved 2026-12-18; exact URLs and SHA-256 hashes are in the result JSON.
- [Lightkurve PRF implementation](https://github.com/lightkurve/lightkurve/blob/main/src/lightkurve/prf/prfmodel.py): convention for oversampled-grid coordinates and inverse-distance interpolation of the five PRF calibration images. This project implements its own fit; Lightkurve itself is not a dependency.
- [Kepler false-positive handbook §3.5](https://archive.stsci.edu/kepler/manuals/KSCI-19093-001-Signed.pdf): interpretation and limitations of reference/difference PRF offsets.
- [NASA's original K07833.01 report](https://exoplanetarchive.ipac.caltech.edu/data/KeplerData/007/007300/007300182/dv/kplr007300182-001-20160209194854_dvs.pdf). Its OOT 0.918″ offset is a different pipeline measurement; our result neither reproduces nor disproves that exact analysis.
- [ESA Gaia archive](https://gea.esac.esa.int/archive/): TAP sync endpoint `https://gea.esac.esa.int/tap-server/tap/sync`, format CSV, ADQL below. Frozen response: `data/evidence/kepler-gaia-dr3.csv`. Positions propagated with catalog proper motions from J2016.0 to approximate Kepler midpoint J2011.5, relative to source 2077210462561453952. Parallax and perspective effects are below the present localization precision and were not modeled.

```sql
select source_id,ra,dec,phot_g_mean_mag,pmra,pmdec,parallax,ruwe
from gaiadr3.gaia_source
where 1=CONTAINS(POINT('ICRS',ra,dec),
                CIRCLE('ICRS',296.78555,42.880291,0.00833333))
```

## Binary tests

NASA's Data Validation summary (`data/evidence/K07833.01-pdf.txt`) already reports these tests: odd/even depth significance 0.07σ; strongest secondary 125.7 ± 44.3 ppm at 23.403 days after transit, MES 3.3; transit MES 7.6 from 8 transits; fitted depth 357.2 ± 41.0 ppm. The archive (queried 2026-12-20) lists disposition CANDIDATE, score 0.923, all four false-positive flags 0. Our scan gives 91.37 ± 23.53 ppm at phase 0.1352 (23.37 days). The tests below are a recheck with a different baseline method.

`scripts/kepler_binary.py` fits quality-zero PDCSAP windows from all 17 quarters, retaining the published ephemeris. Odd/even numbering uses the original cycle number, so missing Q5 does not shift parity. Odd=251.83±34.64 ppm (4 events); even=310.50±41.77 (3); difference=−58.67±54.27 ppm. Errors are conditional white-residual estimates.

At phase 0.5, six eligible events give −59.29±27.75 ppm for 7.343 hours. Half/double durations give −68.00±35.09 and −84.22±25.88. Reported upper bounds use max(0,depth)+3×error and do not include all time-correlated noise. A scan of 2,001 phases from 0.02 through 0.98, fixed duration, finds a local peak at 0.59408 (143.05±30.49 ppm); the opposite-sign extreme is −4.67σ. The robust scatter of scan z scores is 1.486, and phases are correlated. The feature persists across four baseline choices, but is not a secondary detection. `scripts/kepler_phase_null.py` repeats the identical 2,001-phase scan at 400 trial periods drawn from 120–230 days (excluding ±2 days of the published period, random epoch, seed 783302, windows within 1.5 days of a published transit removed). The strongest dip is at least as strong as 4.69 in 280 of 400 scans (70%); the median strongest dip is 4.95 and the median robust z scatter is 1.48. Result: `docs/data/kepler-phase-null.json`. The trial scans reuse one light curve and are not fully independent. The same 1.48 factor applied to the primary gives about 39.5 ppm instead of 26.66 ppm. A bright, comparable-depth circular secondary is disfavored; eccentric or faint binaries remain possible.

MAST TIC filtering on KIC=7300182 returns TIC 272708009 and the matching Gaia ID. ExoFOP's migrated TESS page for that TIC identifies KOI-7833 and lists zero imaging observations / zero files. The [ExoFOP target record](https://exofop.ipac.caltech.edu/tess/target.php?id=272708009) remains the source; the local HTML mirror was removed because it included contact details. The old /kepler/target.php path returned 404. Targeted KIC/KOI imaging and speckle searches returned no usable observation. This is bounded archive coverage, not evidence of absence everywhere; no image-based companion exclusion is claimed.
