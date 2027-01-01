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
            self.assertFalse(b['excludes_central_transit'], f'{label} is a real transit and must not be ruled out')
        # The threshold is set from these scores, so a count of passes would be zero by construction
        self.assertFalse([k for k in d['summary']['negative_controls'] if k.endswith('_passes')])
        self.assertEqual(len(d['inclination_controls']), d['summary']['n_inclination_controls'])
        for r in d['targets']:
            if r['excludes_central_transit']:
                t = r['tess_superior']
                self.assertEqual(t['timing_coverage_fraction'], 1.0)
                self.assertTrue(t['timing_range_complete'])
                self.assertLess(t['limit95_undiluted_ppm'],
                                t['pulse_response'] * r['model']['predicted_net_disk_ppm'])

    def test_crossing_time_matches_speed_times_diameter(self):
        """A circular orbit crosses 2 R1 at speed 2 pi a / P. Earlier code doubled this."""
        m = gsl.lensing_expectations({'period_days': 79.587, 'eccentricity': 0.0, 'arg_periastron_deg': 90.0,
                                      'inclination_deg': 90.0, 'm1_msun': 1.04, 'm2_msun': 0.637,
                                      'radius_flame_rsun': 0.9747})
        speed = 2 * math.pi * m['a_au'] * gsl.AU_RSUN / (79.587 * 24.0)
        self.assertAlmostEqual(m['central_crossing_hr'], 2 * 0.9747 / speed, places=6)

    def scan(self, sectors, sigma_tc=0.1):
        """A quiet star whose predicted flash is large and far above the noise."""
        ent = {'period_days': 40.0, 'period_err_days': 0.001, 't_periastron_days': 0.0, 'eccentricity': 0.0,
               'arg_periastron_deg': 90.0, 'sigma_tc0_days': sigma_tc, 'inclination_deg': 90.0,
               'm1_msun': 1.0, 'm2_msun': 5.0, 'radius_flame_rsun': 1.0}
        return gsl.scan_tess_branch(ent, [gsl.prepare_sector_index(s) for s in sectors],
                                    gsl.lensing_expectations(ent))

    def quiet_sector(self, drop=None):
        sec = make_synthetic_sector(seed=3)
        tc, _ = gsl.conjunction_epoch_bjd(0.0, 40.0, 0.0, 90.0)
        k = round((sec['t_start_bjd'] + 12.0 - tc) / 40.0)
        shift = tc + k * 40.0 - (sec['t_start_bjd'] + 12.0)
        sec['t_start_bjd'] += shift
        sec['t_end_bjd'] += shift
        sec['noise_stats'] = {f'{w:.1f}': sec['noise_stats']['5.0'] for w in gsl.WIDTHS_HR}
        if drop:
            sec['bins'] = [b for b in sec['bins'] if not drop[0] <= b[0] <= drop[1]]
        return sec

    def test_quiet_star_with_full_data_is_ruled_out(self):
        r = self.scan([self.quiet_sector()])
        self.assertEqual(r['timing_coverage_fraction'], 1.0)
        self.assertTrue(r['excludes_central_pulse'])

    def test_gap_is_not_ruled_out(self):
        r = self.scan([self.quiet_sector(drop=(12.0, 12.6))])
        self.assertLess(r['timing_coverage_fraction'], 1.0)
        self.assertFalse(r['excludes_central_pulse'])

    def test_capped_timing_range_is_not_ruled_out(self):
        r = self.scan([self.quiet_sector()], sigma_tc=5.0)
        self.assertFalse(r['timing_range_complete'])
        self.assertFalse(r['excludes_central_pulse'])

    def test_conjunctions_differ_in_eccentric_orbit(self):
        ent = {'period_days': 200.0, 'eccentricity': 0.5, 'arg_periastron_deg': 60.0, 'inclination_deg': 90.0,
               'm1_msun': 1.0, 'm2_msun': 5.0, 'radius_flame_rsun': 1.0}
        near, far = gsl.lensing_expectations(ent), gsl.lensing_expectations(ent, 'inferior')
        self.assertLess(near['d_conj_au'], far['d_conj_au'])
        self.assertLess(near['central_crossing_hr'], far['central_crossing_hr'])

    def test_weakest_response_is_not_taken_at_the_edge(self):
        m = gsl.lensing_expectations({'period_days': 46.0, 'eccentricity': 0.0, 'arg_periastron_deg': 90.0,
                                      'inclination_deg': 90.0, 'm1_msun': 0.9, 'm2_msun': 1.45,
                                      'radius_flame_rsun': 0.9})
        m = {**m, 'central_crossing_hr': 40.0}
        self.assertLess(gsl.weakest_response(m, 12.0, 9.0), gsl.pulse_response(m, 12.0, 9.0))

    def test_short_window_or_bad_timing_lowers_response(self):
        m = gsl.lensing_expectations({'period_days': 46.0, 'eccentricity': 0.0, 'arg_periastron_deg': 90.0,
                                      'inclination_deg': 90.0, 'm1_msun': 0.9, 'm2_msun': 1.45,
                                      'radius_flame_rsun': 0.9})
        centred = gsl.pulse_response(m, 5.0)
        self.assertGreater(centred, 0.8)
        self.assertLess(gsl.pulse_response(m, 5.0, offset_hr=3.0), 0.5 * centred)
        self.assertLess(gsl.pulse_response({**m, 'central_crossing_hr': 100.0}, 5.0), 0.1)

    def test_kawahara_cuts(self):
        star = {'g_mag': 11.0, 'logg_cgs': 2.0, 'period_days': 200.0, 'inclination_deg': 89.0,
                'inclination_err_deg': 1.0, 'm2_msun': 0.8, 'significance': 20.0, 'gof': 1.0,
                'parallax_mas': 5.0, 'parallax_err_mas': 0.1}
        self.assertTrue(gsl.meets_kawahara_selection(star))   # no gravity cut below G = 12 in their first group
        self.assertFalse(gsl.meets_kawahara_selection({**star, 'g_mag': 12.5}))
        self.assertFalse(gsl.meets_kawahara_selection({**star, 'g_mag': 13.5, 'logg_cgs': 4.5}))
        self.assertFalse(gsl.meets_kawahara_selection({**star, 'm2_msun': 2.0}))


if __name__ == '__main__':
    unittest.main()
