"""Independently recheck six V630 image fits and all localization summaries.

Uses bounded least squares on the full design matrix, rather than the analysis
pipeline's background projection followed by NNLS. No thresholds are changed.
"""
from pathlib import Path
from datetime import datetime, timezone
import hashlib
import json
import numpy as np
from scipy.ndimage import map_coordinates
from scipy.optimize import lsq_linear

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'rawdata/raw/new/stellar-localization'


def read(name):
    return json.loads((DATA / name).read_text())


def main():
    target = read('target-result.json')
    refs = read('reference-result.json')
    tid = target['target_id']
    ti = next(i for i, row in enumerate(target['catalog']) if row['source_id'] == tid)
    fits = []
    for record in target['records']:
        plate = record['plate']
        saved = np.load(DATA / (plate + '-target-fit.npz'))
        psf = np.load(DATA / (plate + '-epsf.npy'))
        z, xx, yy, coords = [saved[key] for key in ('data', 'xx', 'yy', 'coords')]
        columns = [map_coordinates(psf, [yy - y + 20, xx - x + 20], order=1,
                                   mode='constant', cval=0).ravel() for x, y in coords]
        design = np.column_stack(columns + [np.ones(z.size),
                                            (xx.ravel() - xx.mean()) / 20,
                                            (yy.ravel() - yy.mean()) / 20])
        lower = np.r_[np.zeros(len(coords)), [-np.inf] * 3]
        fit = lsq_linear(design, z.ravel(), bounds=(lower, np.inf),
                         method='bvls', tol=1e-11, max_iter=1000)
        assert fit.success, plate
        rss = float(np.sum((z.ravel() - design @ fit.x) ** 2))
        contrast = float(fit.x[ti] / record['normalizer_median_four_control_contrast'])
        original = record['variants'][0]
        assert np.isclose(rss, original['rss'], rtol=1e-8), plate
        assert np.isclose(contrast, original['component_contrast'][tid], rtol=1e-6, atol=1e-6), plate
        profiles = record['profile_grid'] + record['profile_fine']
        best = min(profiles, key=lambda row: row['rss'])
        assert np.isclose(best['rss'], record['best_profile']['rss'])
        fits.append(dict(plate=plate, target_contrast=contrast,
                         rss=rss, independently_reproduced=True))
    for record in refs['records']:
        held = [row for row in record['reference_rows']
                if row.get('accepted') and row['group'] == 'held_out']
        residual = np.array([row['base_xy'] + [1] for row in held]) @ np.array(record['affine'])
        residual -= np.array([row['center'] for row in held])
        rms = np.sqrt(np.mean(np.sum(residual ** 2, axis=1))) * 1.44
        assert np.isclose(rms, record['held_out_rms_arcsec'])
    injections = {}
    for mode in ('actual', 'symmetric'):
        result = read(f'injection-refit-{mode}-result.json')
        assert len(result['rows']) == 156
        groups = {}
        for row in result['rows']:
            distance = np.linalg.norm(np.array(row['recovered_xy']) - row['truth_xy']) * 1.44
            assert np.isclose(distance, row['error_arcsec'])
            assert bool(distance <= 5) == row['within5']
            groups.setdefault(row['injected_source'], []).append(row)
        summaries = []
        for summary in result['summary']:
            rows = groups[summary['source_id']]
            recovered = sum(row['within5'] for row in rows)
            assert len(rows) == summary['cases'] == 78
            assert recovered == summary['within5']
            assert np.isclose(recovered / len(rows), summary['fraction_within5'])
            summaries.append(dict(source_id=summary['source_id'], cases=len(rows), within5=recovered))
        assert not result['nominal_5_arcsec_90percent_gate_passed']
        injections[mode] = summaries
    controls = read('temporal-control-result.json')
    events = {'dnb03343', 'dnb03344', 'dnb03373'}
    for row in controls['rows']:
        delta = np.median([value for key, value in row['contrast'].items() if key in events])
        delta -= np.median([value for key, value in row['contrast'].items() if key not in events])
        assert np.isclose(delta, row['event_minus_quiet_contrast'])
    assert len(controls['rows']) == 30
    assert sum(row['event_minus_quiet_contrast'] >= controls['target_event_minus_quiet_contrast']
               for row in controls['rows']) == controls['controls_at_least_as_large'] == 0
    sources = ['target-result.json', 'reference-result.json', 'temporal-control-result.json',
               'injection-refit-actual-result.json', 'injection-refit-symmetric-result.json']
    out = dict(checked_utc=datetime.now(timezone.utc).isoformat(), fits=fits,
               reference_rms_reproduced=True, injection_summaries=injections,
               all_312_refit_recovery_distances_checked=True, temporal_controls_checked=30,
               conclusion='Numerical checks reproduce. The source-identification accuracy gate still fails.',
               hashes={name: hashlib.sha256((DATA / name).read_bytes()).hexdigest() for name in sources})
    (DATA / 'parent-verification.json').write_text(json.dumps(out, indent=2) + '\n')
    print(json.dumps(out, indent=2))


if __name__ == '__main__': main()
