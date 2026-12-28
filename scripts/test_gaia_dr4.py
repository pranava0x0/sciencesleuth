"""Checks of the Gaia DR4 page against its frozen inputs."""
import json, subprocess, sys, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]


class GaiaDR4(unittest.TestCase):
    def test_rebuild_is_stable(self):
        files = [ROOT / 'docs/data/gaia-dr4.json', ROOT / 'docs/gaia-dr4.html']
        before = [p.read_bytes() for p in files]
        subprocess.run([sys.executable, str(ROOT / 'scripts/gaia_dr4_check.py')], check=True, capture_output=True)
        self.assertEqual(before, [p.read_bytes() for p in files])

    def test_values_match_inputs(self):
        src = json.loads((ROOT / 'data/evidence/gaia-dr4/query.json').read_text())
        d = json.loads((ROOT / 'docs/data/gaia-dr4.json').read_text())
        self.assertEqual(d['tables_with_rows'], [])
        for name, t in d['targets'].items():
            rows = src['targets'][name]['cone']
            host = next(r for r in rows if r[0] == t['source_id'])
            self.assertEqual(round(host[4], 3), t['ruwe'])
            self.assertEqual(len(rows) - 1, len(t['neighbours_within_6']))
            self.assertFalse(t['companion_signal'])
        self.assertEqual(d['targets']['V630 Cas']['variable_class'], 'CV')

    def test_period_fits_66_months(self):
        # 66 months from mid-2014 ends in January 2020.
        self.assertNotIn('2025', (ROOT / 'docs/gaia-dr4.html').read_text())


if __name__ == '__main__':
    unittest.main()
