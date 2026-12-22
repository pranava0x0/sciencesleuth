"""Checks of the Gaia wobble fit on simulated stars with a known answer."""
import math
import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gaia_koi_wobble as w  # noqa: E402


def simulate(rng, n=90, noise=0.03, amp=0.0, pa=0.7, period=900.0, t0=3500.0, ecc_phase=0.0):
    t = np.sort(rng.uniform(1700, 3660, n))
    th = rng.uniform(0, 2 * np.pi, n)
    s, c = np.sin(th), np.cos(th)
    pf = np.cos(2 * np.pi * t / 365.25 + th)
    yr = (t - w.REF_DAY) / 365.25
    orbit = amp * np.sin(2 * np.pi * (t - t0) / period + ecc_phase)
    y = 0.3 * s - 0.2 * c + 2.0 * pf + (-10.4 * s - 10.2 * c) * yr + orbit * (math.sin(pa) * s + math.cos(pa) * c)
    y = y + rng.normal(0, noise, n)
    return np.column_stack([t, s, c, pf, y, np.full(n, noise * 0.6), np.full(n, noise), np.full(n, 9)])


class Wobble(unittest.TestCase):
    def test_null_statistic_follows_chi2(self):
        rng = np.random.default_rng(1)
        S = [w.fit(simulate(rng), 900.0, 3500.0)['S'] for _ in range(1500)]
        # 5% of null fits should exceed the chi-squared 95% point (5.99); allow sampling noise.
        self.assertTrue(0.03 < np.mean(np.array(S) > 5.99) < 0.075, np.mean(np.array(S) > 5.99))

    def test_p_value_is_calibrated_with_few_visits(self):
        # The noise level comes from the same residuals, so at 30 visits chi-squared understates the false-alarm rate.
        rng = np.random.default_rng(7)
        p = np.array([w.fit(simulate(rng, n=30, noise=0.2), 900.0, 3500.0)['p_value'] for _ in range(4000)])
        self.assertTrue(0.006 < np.mean(p < 0.01) < 0.015, np.mean(p < 0.01))
        self.assertTrue(0.04 < np.mean(p < 0.05) < 0.06, np.mean(p < 0.05))

    def test_failed_table_lookup_is_not_reported_as_absence(self):
        rng = np.random.default_rng(8)
        star = dict(gaia=dict(parallax='1.5', parallax_error='0.02'), points=simulate(rng).tolist())
        target = dict(kepoi_name='K00001.01', koi_disposition='CANDIDATE', source_id='1', koi_period='700', koi_time0bk='500', koi_prad='11')
        src = dict(stars={'1': star}, targets=[target], gaia_tables_checked=['gaiadr4.' + t for t in sorted(w.ORBIT_TABLES)],
                   gaia_tables_failed=['gaiadr4.nss_two_body_orbit: failed after 6 tries'])
        out = w.run(src)
        self.assertEqual(out['gaia_tables_failed'], src['gaia_tables_failed'])
        self.assertEqual(out['targets'][0]['gaia_tables_unchecked'], ['nss_two_body_orbit'])
        del src['gaia_tables_failed']
        self.assertIsNone(w.run(src)['gaia_tables_failed'])
        src['gaia_tables_checked'] = []                     # the table list itself could not be fetched
        self.assertEqual(w.run(src)['gaia_tables_unchecked'], sorted(w.ORBIT_TABLES))

    def test_recovers_injected_amplitude_and_parallax(self):
        rng = np.random.default_rng(2)
        f = w.fit(simulate(rng, amp=0.2, noise=0.03), 900.0, 3500.0)
        self.assertAlmostEqual(f['amp_mas'], 0.2, delta=0.02)
        self.assertAlmostEqual(f['parallax_mas'], 2.0, delta=0.02)
        self.assertGreater(f['S'], 100)

    def test_jitter_matches_real_scatter(self):
        rng = np.random.default_rng(3)
        f = w.fit(simulate(rng, n=400, noise=0.05), 700.0, 3400.0)   # formal errors are 0.03
        self.assertAlmostEqual(math.hypot(0.03, f['jitter_mas']), 0.05, delta=0.006)

    def test_upper_limit_covers_truth(self):
        rng = np.random.default_rng(4)
        true, hits, n = 0.02, 0, 400
        for _ in range(n):
            pts = simulate(rng, amp=true, noise=0.03, pa=rng.uniform(0, 6.28))
            f = w.fit(pts, 900.0, 3500.0)
            cov2 = w.wls(w.design(pts, 900.0, 3500.0), pts[:, 4], np.hypot(pts[:, 5], f['jitter_mas']))[1][5:, 5:]
            hits += w.amplitude_limit(f['amp_mas'], cov2) >= true
        self.assertGreater(hits / n, 0.93)

    def test_mass_inverts_keplers_law(self):
        m2 = 0.02
        a_rel = ((1.1 + m2) * (800 / 365.25) ** 2) ** (1 / 3)
        alpha = m2 / (1.1 + m2) * a_rel * 1.5
        self.assertAlmostEqual(w.companion_mass(alpha, 1.5, 800, 1.1), m2, places=6)

    def test_free_phase_fit_sees_shifted_orbit(self):
        rng = np.random.default_rng(5)
        pts = simulate(rng, amp=0.15, ecc_phase=math.pi / 2)      # signal entirely in the cosine term
        self.assertLess(w.fit(pts, 900.0, 3500.0)['S'], 30)
        self.assertGreater(w.fit(pts, 900.0, 3500.0, free_phase=True)['S'], 100)

    def test_run_on_small_sample(self):
        rng = np.random.default_rng(6)
        stars, targets = {}, []
        for i in range(8):
            amp = 0.3 if i == 0 else 0.0
            P, t0 = 300 + 150 * i, 3400 + 7 * i
            stars[str(i)] = dict(gaia=dict(parallax='1.5', parallax_error='0.02', phot_g_mean_mag='14', ruwe='1', sep='0.1'),
                                 points=simulate(rng, amp=amp, period=P, t0=t0).tolist())
            targets.append(dict(kepoi_name=f'K{i:05d}.01', kepler_name='', koi_disposition='CANDIDATE', source_id=str(i), koi_period=str(P),
                                koi_time0bk=str(t0 + w.GAIA0 - w.BKJD0), koi_prad='11', koi_smass='1.0', koi_kepmag='14', koi_num_transits='3'))
        out = w.run(dict(stars=stars, targets=targets))
        self.assertEqual([t['name'] for t in out['targets'] if t['detected']], ['K00000.01'])
        quiet = out['targets'][3]
        self.assertGreater(quiet['mass95_mjup'], 0)
        self.assertLess(quiet['mass95_mjup'], 60)


if __name__ == '__main__':
    unittest.main()
