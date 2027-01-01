"""Standard-library regression tests for scripts/gaia_self_lensing.py."""
import json
import math
import random
import unittest
from pathlib import Path

import gaia_self_lensing as gsl

ROOT = Path(__file__).resolve().parents[1]
OUT_PATH = ROOT / 'docs/data/gaia-self-lensing.json'


def make_synthetic_sector(pulse_amp_ppm=0.0, pulse_center_d=12.0, pulse_width_hr=5.0,
                          trough_amp_ppm=0.0, trough_center_d=12.6, trough_width_hr=10.0,
                          bin_sigma_ppm=215.0, seed=42):
    rng = random.Random(seed)
    cad_min = 30.0
    cad_d = cad_min / 1440.0
    n_bins = int(24.0 / cad_d)
    t_start = 2459000.0
    bins = []
    half_pw = 0.5 * pulse_width_hr / 24.0
    half_tw = 0.5 * trough_width_hr / 24.0
    for i in range(n_bins):
        dt = i * cad_d
        val = rng.gauss(0.0, bin_sigma_ppm)
        if abs(dt - pulse_center_d) <= half_pw:
            val += pulse_amp_ppm
        if trough_amp_ppm != 0.0 and abs(dt - trough_center_d) <= half_tw:
            val += trough_amp_ppm
        bins.append([dt, val, bin_sigma_ppm, 1, val, 0.0, 0.0])
    # Window-averaged MAD sigma for 5.0 hr (~10 bins) is bin_sigma / sqrt(10) * sqrt(1.5)
    mad_5h = bin_sigma_ppm / math.sqrt(10.0) * math.sqrt(1.5)
    return {
        'sector': 1,
        'provenance': 'TESS-SPOC',
        't_start_bjd': t_start,
        't_end_bjd': t_start + 24.0,
        'cadence_min': cad_min,
        'noise_stats': {
            '5.0': {'median_ppm': 0.0, 'mad_sigma_ppm': mad_5h, 'q95_ppm': 1.96 * mad_5h, 'n_grid': 200},
            '8.0': {'median_ppm': 0.0, 'mad_sigma_ppm': mad_5h * 0.8, 'q95_ppm': 1.6 * mad_5h, 'n_grid': 200},
        },
        'bins': bins,
    }


class TestGaiaSelfLensing(unittest.TestCase):
    def test_thiele_innes_roundtrip(self):
        a0, inc, om, Om = 1.308017, 89.926401, 131.389015, 174.194365
        A, B, F, G = gsl.campbell_to_thiele_innes(a0, inc, om, Om)
        back = gsl.thiele_innes_to_campbell(A, B, F, G)
        self.assertAlmostEqual(back['a0_mas'], a0, places=6)
        self.assertAlmostEqual(back['inclination_deg'], inc, places=5)
        self.assertAlmostEqual(back['arg_periastron_deg'], om, places=5)
        self.assertAlmostEqual(back['pos_ascending_node_deg'], Om, places=5)

    def test_circular_conjunctions_half_period_apart(self):
        t_sup, _ = gsl.conjunction_epoch_bjd(0.0, 40.0, 0.0, 120.0, 'superior')
        t_inf, _ = gsl.conjunction_epoch_bjd(0.0, 40.0, 0.0, 120.0, 'inferior')
        diff = abs(t_sup - t_inf) % 40.0
        self.assertAlmostEqual(diff, 20.0, places=6)

    def test_small_pulse_not_vetoed_by_single_bin_photon_noise(self):
        """Regression: 250 ppm pulse (like SLB6) must survive normal 215 ppm single-bin noise."""
        sec = make_synthetic_sector(pulse_amp_ppm=280.0, bin_sigma_ppm=215.0, seed=7)
        sidx = gsl.prepare_sector_index(sec)
        res = gsl.eval_sector_event(sidx, sec['t_start_bjd'] + 12.0, 5.0, detailed=True)
        self.assertIsNotNone(res)
        self.assertTrue(res['localized_pulse'], 'Low-amplitude pulse was falsely vetoed by single-bin noise')
        self.assertGreater(res['z'], 2.0)

    def test_eclipse_shoulder_still_vetoed(self):
        """Regression: deep adjacent eclipse (like Gaia DR4 2325938753170457216) must be vetoed."""
        sec = make_synthetic_sector(pulse_amp_ppm=0.0, trough_amp_ppm=-22000.0,
                                    trough_center_d=12.45, trough_width_hr=12.0,
                                    bin_sigma_ppm=300.0, seed=11)
        sidx = gsl.prepare_sector_index(sec)
        # Evaluate right before the eclipse where the aft window sits inside the eclipse
        res = gsl.eval_sector_event(sidx, sec['t_start_bjd'] + 12.0, 8.0, detailed=True)
        self.assertIsNotNone(res)
        self.assertFalse(res['localized_pulse'], 'Adjacent deep eclipse shoulder should be vetoed')
        self.assertEqual(res['z'], 0.0)

    def test_post_event_eclipse_drop_vetoed(self):
        """Regression: wide flat-bottomed eclipse right after window (like 2325938753170457216) must fail vetting."""
        res = {
            'median_amp_ppm': 11500.0,
            'events': [{
                'half_asymmetry': 0.05,
                'post_tail_ratio': -1.29,
                'sap_amp_ppm': 10900.0,
                'bkg_amp_ppm': 1800.0,
            }],
        }
        vet = gsl.vet_candidate_branch(res, {'flux_ratio_42arcsec': 0.0})
        self.assertFalse(vet['passes_vetting'])
        self.assertIn('post_event_eclipse_drop', vet['flags'])

    def test_output_positive_controls_and_invariants(self):
        if not OUT_PATH.exists():
            self.skipTest('docs/data/gaia-self-lensing.json not built')
        d = json.loads(OUT_PATH.read_text())
        by_name = {b['name']: b for b in d['benchmarks']}
        for label in ('SLB5 (TIC 272090787)', 'SLB6 (TIC 382044802)'):
            b = by_name[label]
            self.assertGreaterEqual(b['tess_superior']['repeatable_score'], 10.0, f'{label} not recovered')
            self.assertTrue(b['vetting']['passes_vetting'], f'{label} failed vetting')
        self.assertEqual(d['summary']['negative_controls']['inclination_control_passes'], 0)
        self.assertEqual(d['summary']['negative_controls']['anti_conjunction_passes'], 0)


if __name__ == '__main__':
    unittest.main()
