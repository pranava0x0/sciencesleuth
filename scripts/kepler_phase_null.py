"""How often does a phase scan of this light curve produce a dip as strong as phase 0.594?

Run with .venv-kepler/bin/python scripts/kepler_phase_null.py after fetch_kepler.py.

kepler_binary.py scans 2,001 orbital phases at the published period and reports the
strongest local dip (z = depth / white-noise error). This script repeats exactly the
same scan at other trial periods where no signal is published. Each trial period
stacks a different set of windows from the same quality-zero PDCSAP data, so the
real red noise, gaps and stellar variability are kept. The fraction of trial-period
scans whose strongest dip is at least as strong as the real one is an empirical
false-alarm rate for "the strongest dip in one scan".

Windows within 1.5 days of a published primary transit are left out of the null
scans, so the known 173-day signal cannot enter them.
"""
import json
import sys
import numpy as np
from astropy.io import fits
from kepler_pixels import ROOT, RAW, PERIOD, EPOCH, DURATION

SEED = 783302
N_PERIODS = 400
PERIOD_RANGE = (120.0, 230.0)
EXCLUDE_NEAR_REAL_PERIOD = 2.0   # days
PHASES = np.linspace(.02, .98, 2001)
TRANSIT_GUARD = 1.5              # days

quarters = []
for p in sorted(RAW.glob('*llc.fits')):
    with fits.open(p) as h:
        d = h[1].data
        m = ((d['SAP_QUALITY'] == 0) & np.isfinite(d['TIME']) & np.isfinite(d['PDCSAP_FLUX'])
             & (d['PDCSAP_FLUX_ERR'] > 0))
        quarters.append((np.array(d['TIME'][m], float), np.array(d['PDCSAP_FLUX'][m], float),
                         np.array(d['PDCSAP_FLUX_ERR'][m], float)))
T0 = min(t[0] for t, _, _ in quarters)
T1 = max(t[-1] for t, _, _ in quarters)
REAL_TRANSITS = EPOCH + PERIOD * np.arange(-1, 10)


def measure(center, duration=DURATION, window=1., degree=3):
    """Same event fit and coverage rule as kepler_binary.measure."""
    for t, y, e in quarters:
        lo, hi = np.searchsorted(t, [center - window, center + window])
        dt = t[lo:hi] - center; yy = y[lo:hi]; ee = e[lo:hi]
        inside = abs(dt) <= duration / 2
        if (inside.sum() < max(4, int(duration / .020434 * .55))
                or (dt < -max(.25, duration)).sum() < 8 or (dt > max(.25, duration)).sum() < 8):
            continue
        x = np.column_stack([*(dt ** k for k in range(degree + 1)), -inside.astype(float)])
        a = x / ee[:, None]
        iv = np.linalg.inv(a.T @ a)
        b = iv @ (a.T @ (yy / ee))
        res = yy - x @ b
        err = np.sqrt(iv[-1, -1] * max(1, np.sum((res / ee) ** 2) / (len(dt) - 5)))
        return b[-1] / b[0] * 1e6, err / b[0] * 1e6
    return None


def scan(period, epoch, guard=False):
    """Return z scores for every phase with at least four covered events."""
    cycles = np.arange(int(np.floor((T0 - epoch) / period)) - 1, int(np.ceil((T1 - epoch) / period)) + 1)
    zs = []
    for phase in PHASES:
        depths = []; errors = []
        for n in cycles:
            center = epoch + (n + phase) * period
            if center < T0 - 1 or center > T1 + 1:
                continue
            if guard and np.min(abs(center - REAL_TRANSITS)) < TRANSIT_GUARD:
                continue
            r = measure(center)
            if r:
                depths.append(r[0]); errors.append(r[1])
        if len(depths) < 4:
            continue
        w = 1 / np.array(errors) ** 2
        zs.append(float(np.sum(w * depths) / w.sum() * np.sqrt(w.sum())))
    return np.array(zs)


def main():
    n_periods = int(sys.argv[1]) if len(sys.argv) > 1 else N_PERIODS
    real = scan(PERIOD, EPOCH)
    stored = json.loads((ROOT / 'docs/data/kepler-binary.json').read_text())
    # kepler_binary.py fits the archive's 32-bit fluxes directly; this script converts
    # them to 64-bit first, which moves z by about 1e-4.
    assert abs(real.max() - stored['scan_max_z']) < 1e-3, (real.max(), stored['scan_max_z'])
    assert abs(real.min() - stored['scan_min_z']) < 1e-3
    rng = np.random.default_rng(SEED)
    rows = []
    while len(rows) < n_periods:
        period = float(rng.uniform(*PERIOD_RANGE))
        if abs(period - PERIOD) < EXCLUDE_NEAR_REAL_PERIOD:
            continue
        epoch = float(T0 + rng.uniform(0, period))
        z = scan(period, epoch, guard=True)
        mad = float(1.4826 * np.median(abs(z - np.median(z))))
        rows.append(dict(period_days=period, epoch_bkjd=epoch, phases_used=int(len(z)),
                         max_z=float(z.max()), min_z=float(z.min()), robust_z_scatter=mad))
        if len(rows) % 50 == 0:
            print(len(rows), flush=True)
    mx = np.array([r['max_z'] for r in rows]); mn = np.array([r['min_z'] for r in rows])
    scatter = np.array([r['robust_z_scatter'] for r in rows])
    k = int(np.sum(mx >= real.max()))
    k_two = int(np.sum(np.maximum(mx, -mn) >= real.max()))
    result = dict(
        question='How often does the same 2,001-phase scan, run at a period with no published signal, give a dip at least as strong as the phase 0.594 feature?',
        method='Same PDCSAP quality-zero cadences, same cubic +/-1 day event fit, same 7.343-hour box, same >=4-event rule and same phase grid as kepler_binary.py. Trial periods drawn uniformly from %g-%g days, excluding within %g days of %.6f; trial epoch uniform over one period. Windows within %g days of a published primary transit are left out of the null scans.' % (*PERIOD_RANGE, EXCLUDE_NEAR_REAL_PERIOD, PERIOD, TRANSIT_GUARD),
        seed=SEED, trial_periods=len(rows),
        real_scan=dict(period_days=PERIOD, max_z=float(real.max()), min_z=float(real.min()),
                       robust_z_scatter=stored['scan_robust_z_scatter']),
        null_max_z_percentiles={str(q): float(np.percentile(mx, q)) for q in [5, 16, 50, 84, 95, 99]},
        null_min_z_percentiles={str(q): float(np.percentile(mn, q)) for q in [1, 5, 16, 50, 84, 95]},
        null_robust_z_scatter_median=float(np.median(scatter)),
        null_scans_with_dip_at_least_as_strong=k,
        false_alarm_fraction_dip=k / len(rows),
        null_scans_with_dip_or_brightening_at_least_as_strong=k_two,
        false_alarm_fraction_either_sign=k_two / len(rows),
        note='Trial-period scans reuse the same light curve, so they are not fully independent of each other or of the real scan. The fraction is an empirical rate for the strongest dip anywhere in one scan, not a probability that a secondary eclipse exists.',
        trials=rows)
    (ROOT / 'docs/data/kepler-phase-null.json').write_text(json.dumps(result, indent=2, allow_nan=False) + '\n')
    print(json.dumps({k: v for k, v in result.items() if k != 'trials'}, indent=2))


if __name__ == '__main__':
    main()
