"""Checks of the K02770.01 / K03508.01 page against its frozen inputs."""
import gzip
import json
import math
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EVID = ROOT / 'data/evidence/kepler-two-more'
sys.path.insert(0, str(ROOT / 'scripts'))
import kepler_two_more as k  # noqa: E402

OUTPUTS = ['docs/data/kepler-two-more.json', 'docs/kepler-two-more.html', 'docs/assets/kepler-two-more.svg', 'docs/assets/kepler-two-more-mobile.svg']


def read(p):
    return json.loads(p.read_text())


class TwoMore(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d = read(ROOT / 'docs/data/kepler-two-more.json')
        cls.archive = read(EVID / 'archive.json')

    def test_inputs_are_small_and_listed(self):
        self.assertLess(sum(p.stat().st_size for p in EVID.iterdir()), 1_500_000)
        files = read(EVID / 'manifest.json')['files']
        self.assertEqual(len(files), self.d['manifest_files'])
        self.assertTrue(all(len(f['sha256']) == 64 and f['url'] for f in files))

    def test_archive_dispositions(self):
        for name in k.TARGETS:
            ar = self.archive['koi'][name]
            self.assertEqual(ar['koi_disposition'], 'CANDIDATE')
            self.assertEqual([ar[f] for f in ('koi_fpflag_nt', 'koi_fpflag_ss', 'koi_fpflag_co', 'koi_fpflag_ec')], ['0'] * 4)
        self.assertEqual(self.archive['koi']['K02770.01']['kepid'], '10917043')
        self.assertEqual(self.archive['koi']['K03508.01']['kepid'], '6697817')

    def test_light_curve_recomputed_from_frozen_data(self):
        for name in k.TARGETS:
            ar = self.archive['koi'][name]
            lc = json.loads(gzip.decompress((EVID / f'{name}-lightcurve.json.gz').read_bytes()))
            px = read(EVID / f'{name}-pixels.json')
            out, _ = k.lc_analysis(name, ar, self.archive['dv'][name], lc, px['reference'])
            rec = self.d['targets'][name]['lightcurve']
            self.assertAlmostEqual(out['depth'], rec['depth'], places=3)
            self.assertAlmostEqual(out['error'], rec['error'], places=3)
            # agrees with the original NumPy code run on the same numbers at freeze time
            self.assertLess(out['max_difference_from_numpy_ppm'], 1e-4)
            ev = out['events']
            weights = [1 / e['error'] ** 2 for e in ev]
            combined = sum(w * e['depth'] for w, e in zip(weights, ev)) / sum(weights)
            self.assertAlmostEqual(combined, out['depth'], places=6)
            self.assertAlmostEqual(out['odd_even_sigma'], abs(out['odd']['depth'] - out['even']['depth']) / math.hypot(out['odd']['error'], out['even']['error']), places=6)

    def test_pixel_numbers_are_consistent(self):
        for name in k.TARGETS:
            px = self.d['targets'][name]['pixels']
            frozen = read(EVID / f'{name}-pixels.json')['pixel']
            self.assertEqual(px['usable_quarters'], len(frozen['events']))
            self.assertAlmostEqual(px['radius_arcsec'], math.hypot(*frozen['joint_offset_east_north_arcsec']), places=3)
            z = math.hypot(px['east_arcsec'] / px['sigma_east'], px['north_arcsec'] / px['sigma_north'])
            self.assertAlmostEqual(z, px['offset_sigma'], places=2)
            self.assertLess(px['injection_max_error_arcsec'], 1e-6)
            self.assertTrue(all(n['delta_chi2'] > 0 for n in px['neighbors']))
            for n in px['neighbors']:
                self.assertAlmostEqual(n['delta_chi2'], next(f['chi2'] for f in frozen['neighbor_fits'] if f['source_id'] == n['source_id']) - frozen['joint_chi2'], places=2)

    def test_verdicts_follow_the_stated_rules(self):
        for name, t in self.d['targets'].items():
            v = t['verdict']
            self.assertIn(v['status'], ('on_target', 'cannot_tell', 'not_on_target'))
            if v['status'] == 'on_target':
                self.assertEqual(v['failed'] + v['unclear'], [])
            if t['dv']['diff_image_quality'] < 0.5:
                self.assertNotEqual(v['status'], 'on_target')
        page = (ROOT / 'docs/kepler-two-more.html').read_text()
        for phrase in ('This page was drafted with an AI assistant (Claude).', 'New check.', 'What this does not show.', '<a href="./">← All investigations</a>', 'href="kepler.html"'):
            self.assertIn(phrase, page)
        self.assertNotIn('confirmed planet', page.lower().replace('does not confirm', ''))

    def test_rebuild_is_byte_identical(self):
        before = [(ROOT / p).read_bytes() for p in OUTPUTS]
        subprocess.run([sys.executable, 'scripts/kepler_two_more.py'], cwd=ROOT, stdout=subprocess.DEVNULL, check=True)
        self.assertEqual(before, [(ROOT / p).read_bytes() for p in OUTPUTS])

    def test_charts_have_stated_sizes(self):
        self.assertIn('viewBox="0 0 720 420"', (ROOT / OUTPUTS[2]).read_text())
        self.assertIn('viewBox="0 0 420 470"', (ROOT / OUTPUTS[3]).read_text())


if __name__ == '__main__':
    unittest.main()
