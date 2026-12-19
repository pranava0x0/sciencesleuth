# Reproducing the authentic papyrus tests

These scripts were written for this investigation. They contain no copy of the
published C++ strip solver, no trained model and no external solver source.
They use Python's standard library and the separately installed NumPy, SciPy,
Pillow and Matplotlib packages. The Met image/data sources are Public Domain
under the museum's CC0 Open Access policy.

Include **all `shred_met_*.py`, all `shred_lisht_*.py`, and
`shred_archival_geometry.py`**. The last file supplies two own-code geometry
helpers imported by `shred_lisht_two_prepare.py`; importing it does not load or
require Cambridge photographs. It does create an empty geometry output directory
when imported, which is why the setup command creates its parent directory. None of the `shred_blind_*` scripts, author
source/binaries, or OCR model files is needed for the Met/Lisht investigation.

The observed environment was Python 3.12.16, NumPy 2.3.5, SciPy 1.18.1,
Pillow 13.0.0 and Matplotlib 3.11.2 on macOS arm64. This is a recorded environment,
not an immutable lockfile. The machine-readable record is
`data/raw/new/shred-met/analysis-environment.json`.

## Fresh numerical rerun

Run from the repository root in an environment with those packages. The commands
below use `python` for that environment. Use a separate clean checkout: frozen stages intentionally refuse to overwrite an existing freeze,
prediction or assessment. Do not delete the archived investigation to rerun it.

```sh
mkdir -p data/raw/new/shred-met data/raw/new/shred-archival
python scripts/shred_met_acquire.py
python scripts/shred_met_native_acquire.py
python scripts/shred_met_registration_check.py
python scripts/shred_met_prepare.py
python scripts/shred_met_extract.py
python scripts/shred_met_texture.py
python scripts/shred_met_join.py freeze
python scripts/shred_met_join.py geometry
python scripts/shred_met_join.py comparisons
python scripts/shred_met_join.py assess
python scripts/shred_met_report.py

python scripts/shred_met_native_measure.py prepare
python scripts/shred_met_native_measure.py assess
python scripts/shred_met_resolution_control.py
python scripts/shred_met_native_report.py
python scripts/shred_met_native_preview.py

python scripts/shred_lisht_two_prepare.py
python scripts/shred_lisht_two_test.py freeze
python scripts/shred_lisht_two_test.py geometry
python scripts/shred_lisht_native_controls.py
python scripts/shred_lisht_two_test.py assess
python scripts/shred_lisht_two_report.py

python scripts/shred_lisht_negative_acquire.py
python scripts/shred_lisht_negative_test.py prepare
python scripts/shred_lisht_negative_test.py freeze
python scripts/shred_lisht_negative_v2.py freeze
python scripts/shred_lisht_negative_v2.py geometry
python scripts/shred_lisht_negative_v2.py assess
python scripts/shred_lisht_negative_report.py
python scripts/shred_met_verify_archive.py
```

The registration checker reproduces the recorded full-frame resize differences
without fitting any pose. The final archive verifier checks stored code/input
hashes and geometry/assessment links; it does not recompute scores.

The unused first negative-source pool is deliberately prepared/frozen but never
scored. Its visual audit found frame/panel contamination in two photographs.
Version 2 restricts the pool to the clean 13-patch source before any of its scores.
That restriction, the lower-resolution source enlargement, and the extra
controls are explicitly post-hoc; they do not become fresh validation when the
numbers are rerun. The original target poses remain unchanged.

The digital half-cut controls are measurement checks on excluded development
pieces, not naturally torn-fragment recovery accuracy. The scripts neither read
historical words nor generate missing text. A positive contrast correlation is
not identification of individual continuous fibers or proof of a join.

## Historical freezes versus a fresh rerun

A fresh run makes new timestamps and hashes. Reproducing numerical calculations
does not recreate an untouched experiment after its outcomes have been seen.
The original 1200 px pilot and later same-pose resolution/control checks remain
separate records.

For byte-for-byte archived verification, also preserve the acquisition manifests,
source hashes and the following own-data records under
`data/raw/new/shred-met/`:

- `prepared/component-audit.json` and `prepared/extraction-provenance.json`;
- `texture-controls.json`, plus the retained developmental control/failure
  records if discussing that history;
- `join-test/freeze.json`, `serialization-repair.json`, the original own-code
  `shred_met_join_frozen.py`, and saved target/comparison/texture JSONs;
- `native/same-pose/freeze.json`, `assessment.json`, and
  `upsampled-control/{freeze,assessment}.json`;
- `lisht-two/{prepared,freeze,geometry,assessment}.json`, and native control
  protocol/results;
- the unused negative-pool preparation/freeze/exclusion audit and the final
  `negative-controls-v2/{prepared,freeze,geometry,assessment}.json`.

Publish frozen algorithm files without reformatting them if their recorded
source hashes are to remain valid. The serialization-only repair is retained
because the original first run failed to serialize a NumPy integer after its
calculations; the scientific calculations were not changed. A fresh freeze of
the corrected source does not need that historical repair exception.

Images are reacquired from the official Met URLs and cached with hashes.
Changes in live source pixels or library versions can affect numerical results;
the stored hashes make those changes visible. Exact archived rendering also
requires the recorded source/derived image files, which are CC0; public result
JSONs alone are summaries, not every intermediate raster or all searched poses.

Primary source and rights pages:

- <https://www.metmuseum.org/art/collection/search/565440>
- <https://www.metmuseum.org/art/collection/search/546510>
- <https://www.metmuseum.org/art/collection/search/546511>
- <https://www.metmuseum.org/art/collection/search/546512>
- <https://www.metmuseum.org/art/collection/search/479343>
- <https://metmuseum.github.io/>
- <https://www.metmuseum.org/hubs/open-access>
