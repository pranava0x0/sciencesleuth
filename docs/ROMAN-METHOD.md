# K07833.01 in Roman commissioning images

Requested 2026-12-20: does any public Nancy Grace Roman Space Telescope exposure cover KIC 7300182, and what does it show within 4 arcseconds of the star?

This is our new check on commissioning data that the Space Telescope Science Institute (STScI) released on 8 December 2026 and labels as pipeline-test quality. It is not peer reviewed, and it does not validate the planet candidate.

## Coverage (measured)

A MAST Roman search (all programs, 0.05° around the star) returns three footprints. All three contain the star. They come from program 1087 ("CAR-916.4: Kepler mega tile"), visit 0108702036001001010, on 2026-11-03:

- two dithered F146 exposures on detector WFI05, each 28.46 s, with 5 resultants (`r0108702036001001010_0001/0002_wfi05_f146`). The star lies 44″ and 86″ inside the detector edges.
- one L3 skycell coadd (`298p42x59y65`).

No other filter, epoch or program covers the star. F146 spans about 0.93–2.0 µm, while Kepler observed at about 0.42–0.9 µm. The exposures were guided (`GUIDESTAR`, jitter 16×10 mas). Two pipeline steps are marked incomplete: outlier detection and flux.

## Result (measured unless marked)

- **Saturation.** The L1 ramps were checked against the WFI05 saturation reference. Pixels within 2 pixels of the star centre have at most one unsaturated resultant and are flagged DO_NOT_USE. Between 2 and 3 pixels, 20–33% are DO_NOT_USE. From 3 pixels (0.33″) outward, all 5 resultants are good. The test therefore gives no constraint inside about 0.33″, and the 0.2″ and 0.3″ points are empty.
- **Astrometry.** Gaia DR3 positions were propagated with proper motion to 2026.84 and projected with each file's own gwcs. They were compared with Gaussian centroids of 740 and 769 isolated, unsaturated stars with G 15–21. Median offsets are −4.2/−1.1 mas (east/north) in exposure 1 and −4.1/−3.6 mas in exposure 2. Robust rms is 6–8 mas, or 10–12 mas at G 20–21. Within 66″ of the target, the median offsets are within 6.5 mas. The pipeline's own WCS fit was tied to a reference catalogue (rmse 12.7 mas, 1004 matches), so this check confirms consistency rather than providing independent calibration. Sub-arcsecond positions are reliable to about 0.01″.
- **Companion limit.** A companion counts as detected only if it reaches S/N ≥ 5 in both exposures at the same sky offset, within 0.15″. Injected companions were recovered at all 8 position angles down to these F146 contrasts: 5.25 mag at 0.5″, 7.5 at 0.75″, 8.0 at 1.0″, 8.5 at 1.25″, 9.0 at 1.5″, 8.5 at 2.0″ and 9.25–9.5 mag at 2.5–4″. The step is 0.25 mag, and the 50%-recovery values are 0.25–0.75 mag fainter. The target's F146 flux was set from a G and BP−RP relation built from unsaturated stars. A fit to the PSF wings agrees within 0.18 mag in exposure 1 and 0.01 mag in exposure 2, so contrasts carry about ±0.2 mag systematic error.
- **Sources found.** Three sources are confirmed in both exposures:
  - at 1.99″, position angle 192°, ΔF146 = 8.36 / 8.57 mag, S/N 19 / 13
  - at 3.15″, ΔF146 9.4–9.7
  - at 3.95″, ΔF146 9.6

  None is in Gaia DR3. The pipeline catalogues list none of them: their segmentation merges faint neighbours into the bright star. None is in a DQ-flagged pixel. The L1 ramp increments are steady, with no single jump. None appears at the same offset around any comparison star, which argues against a diffraction spike or a fixed PSF feature.
- **Interpretation of the 1.99″ source (inferred).** Each of these is one commissioning detection in one visit and needs confirmation. The density of confirmed sources around comparison stars is 0.039 per arcsec². These sources are therefore most likely unrelated field stars. To produce the 276 ppm dip with a 50%-deep eclipse, a blend can be at most ΔKp = 8.15 mag fainter. With the target's colour, the 1.99″ source would need an eclipse 61–74% deep (from its two measured contrasts; computed by `scripts/roman_page.py`). With the median field colour (ΔKp ≈ ΔF146 + 0.56), it would need about 113%, which is impossible. The site's Kepler pixel fit already disfavours sources at 1.5″ (Δχ² > 35). A fixed-position Kepler fit at (−0.43″ E, −1.91″ N) is the direct next test.
- **Parameter space (inferred from the measured curve).** The region considered is 0–1.5″ and ΔKp 0–8.15. Weighting by area (uniform sky density), the curve rules out 86% of it at the target's colour, 89% at the median field colour, and 91% for the reddest 5% of field stars. Weighting uniformly in separation, the figures are 65–72%. The unexcluded part is mainly inside 0.5″, and above all inside the saturated 0.33″. On the same basis, about 0.27 unrelated stars are expected within 1.5″ above the detection limit.

## Null test (measured)

The comparison set has 44 stars on exposure 1 and 29 on exposure 2, all within 1.5 mag in G, on the same detector and processed identically. 15 of them appear in both exposures.

- **Single exposure.** Every star had at least one S/N ≥ 5 peak in one exposure that was absent in the other, where the other exposure's S/N at that position was below 3. The mean is 5.4 such peaks per star. Likely causes are cosmic rays, uncorrected outliers and residuals from neighbours of the reference stars. A single 28 s commissioning exposure should not be used to claim a companion.
- **Two exposures.** The chance that two such peaks coincide within 0.15″ is estimated at 0.010 per star (inferred from the spurious density).
- **Confirmed sources.** Ten of 15 comparison stars have at least one confirmed source, 1.93 per star on average. These are mostly faint field stars, so "a confirmed source exists" is a common outcome and not evidence of a bound companion.

## Kepler field coverage (measured)

Every one of the 17,784 program 1087 L2 detector footprints was tested against the NASA Exoplanet Archive cumulative KOI table. Together they contain 8,896 of the 9,564 KOIs: 1,846 CANDIDATE, 2,554 CONFIRMED and 4,496 FALSE POSITIVE, on 7,631 Kepler targets. The candidate list is in the JSON file. The same test can be run for most unconfirmed Kepler candidates. Stars brighter than about G 17 have saturated core pixels in these 28 s F146 exposures, and the DO_NOT_USE core grows with brightness, so the inner limit depends on the star.

## Prior work

A search of arXiv (export API, 20 December 2026) found many Roman commissioning papers from 8–17 December, for example the GBTDS commissioning catalogue (arXiv:2612.19240) and weak lensing of Abell 3128 (arXiv:2612.25358). None of them uses program 1087, the Kepler field, KOI host imaging, or a comparison of Kepler-field astrometry with Gaia. The queries are listed in the JSON file. The absence of a paper here does not rule out unpublished work.

## Limitations

- These are commissioning data, and the reference files are still changing.
- There is one filter and one visit.
- G is used as a proxy for the Kepler band.
- The empirical PSF comes from 39–44 fainter stars on the same detector, not from the CRDS ePSF reference file.
- The "all 8 position angles" criterion is conservative; a single bad angle sets the curve.
- The reference stars' own faint neighbours leave residuals near the stamp corners.
- A 50% eclipse depth is a common choice but not a maximum. A total eclipse of a faint star by a larger, cooler companion can be deeper (ΔKp ≤ 8.9 at 100%).

## Reproduction

```sh
python3 -m venv .venv-roman
.venv-roman/bin/pip install numpy scipy astropy asdf astroquery pyarrow matplotlib gwcs roman_datamodels
# versions used: numpy 2.5.5, scipy 1.18.1, astropy 8.0.3, asdf 6.0.0, astroquery 0.4.12,
# pyarrow 26.0.1, matplotlib 3.11.2, gwcs 1.0.4, roman_datamodels 1.2.0
.venv-roman/bin/python -I scripts/roman_fetch.py --dest /path/outside/repo      # about 1.4 GB
.venv-roman/bin/python -I scripts/roman_kepler_field.py --data /path/outside/repo --recompute   # about 40 min
.venv-roman/bin/python -I scripts/test_roman.py
```

`roman_fetch.py` records URLs, byte sizes and SHA-256 hashes in `manifest.json`. `roman_kepler_field.py` refuses to run if any input hash differs, and copies the manifest into `docs/data/roman-kepler-field.json`. L2/L3/L4 files come from the anonymous STScI S3 bucket (`stpubdata/roman/public/1087/`). L1 ramps and the saturation reference come from the MAST Roman retrieve API. Gaia DR3 comes from the ESA TAP service, and KOIs from the Exoplanet Archive TAP service. Raw files stay outside the repository.
