# V630 Cassiopeiae: checking the saved image fits

The analysis does not confirm an additional eruption. Three December 1982
photographs contain a brightening near V630; source localization failed its
preselected accuracy requirement. These files preserve that failed check.

Download [the saved inputs](https://pranava0x0.github.io/sciencesleuth/data/v630-localization-inputs.zip)
and extract them at the repository root. The archive creates
`rawdata/raw/new/stellar-localization/` with the six actual image patches,
empirical image profiles, reference-star patches and all numerical results.
It contains no generated replacement pixels.

With Python, NumPy, SciPy and Matplotlib installed, run:

```sh
python scripts/stellar_localization_parent_verify.py
python scripts/stellar_localization_mobile.py
```

The first command independently fits all six saved patches using bounded least
squares on the full design matrix. The original calculation projected out the
background before fitting nonnegative star amplitudes. It checks both methods'
agreement, reference-position residuals, all 312 refit injection errors and the
30 comparison locations. The second command redraws the two compact figures.
This reproduces numerical verification from saved inputs, not independent
observations or a fresh blind experiment.

## Interpretation

- The 5-arcsecond requirement was at least 90% successful recovery. V630
  injections recovered 64/78 (82.1%): the requirement failed.
- The conditional neighbor test recovered 18/78 (23.1%). It removes the known
  injected source from the fixed model, so it is not blind source identification.
- The actual-estimator test instead always removes V630. A neighboring star
  remains a fitted component; the location of the added component cannot be
  interpreted as a measurement of that neighbor's full position.
- Initial fixed-baseline injections used a different estimator. Their outputs
  are retained for audit, not presented as calibration of the final estimator.
- Additive photographic-density injections approximate a nonlinear emulsion.
  They do not reproduce all observed residual structure. Neither their recovery
  fractions nor zero hits among comparison cases are false-alarm probabilities.

The full acquisition and modeling scripts are `environment_v630_*.py`.
They additionally require the archived six plate cutouts, Gaia catalog and
registration inputs under `rawdata/raw/new/stellar-depth/`, plus the original
FITS cutout under `data/raw/new/`. These acquisition inputs are not in this
compact verification archive; the scripts alone are not a complete fresh-data
reproduction package. Original source identities and hashes remain in the
saved manifest and reference/target results.

Sources: [Harvard plate archive](https://api.starglass.cfa.harvard.edu/public/plates/p/dnb03344),
[DASCH data products](https://dasch.cfa.harvard.edu/dr7/data-products/),
[photographic blending limitations](https://dasch.cfa.harvard.edu/dr7/ki/undetected-blends/).
