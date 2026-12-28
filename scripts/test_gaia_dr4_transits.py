"""Checks of the Gaia DR4 transit-candidate page against its frozen inputs."""
import json, subprocess, sys, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]


class GaiaTransits(unittest.TestCase):
    def test_rebuild_is_stable(self):
        files = [ROOT / 'docs/data/gaia-dr4-transits.json', ROOT / 'docs/gaia-dr4-transits.html']
        subprocess.run([sys.executable, str(ROOT / 'scripts/gaia_dr4_transits.py')], check=True, capture_output=True)
        before = [p.read_bytes() for p in files]
        subprocess.run([sys.executable, str(ROOT / 'scripts/gaia_dr4_transits.py')], check=True, capture_output=True)
        self.assertEqual(before, [p.read_bytes() for p in files])

    def test_figures(self):
        d = json.loads((ROOT / 'docs/data/gaia-dr4-transits.json').read_text())
        k = json.loads((ROOT / 'data/evidence/gaia-dr4-transits/kepler-check.json').read_text())['result']
        a = d['troi_00951']
        self.assertEqual(a['quarters'], 18)
        self.assertEqual(a['kepler_points'], sum(q[2] for q in k['quarters']))
        self.assertLess(a['deepest_box_ppm'], a['depth_ppm'] / 100)
        self.assertGreater(a['injected_recovered_ppm'], 0.9 * a['depth_ppm'])
        self.assertEqual(a['tces'], 0)
        self.assertEqual(d['box']['without'], 2 + len(d['box']['not_kepler_targets']))
        self.assertAlmostEqual(d['troi_00967']['period_ratio'], 1.25, places=2)


if __name__ == '__main__':
    unittest.main()
