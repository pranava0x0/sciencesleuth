"""Checks of the Gaia wobble page against its results file (standard library only)."""
import json, re, subprocess, sys, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]


class WobblePage(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d = json.loads((ROOT / 'docs/data/gaia-koi-wobble.json').read_text())
        cls.t = {t['name']: t for t in cls.d['targets']}
        cls.html = (ROOT / 'docs/gaia-koi-wobble.html').read_text()

    def test_rebuild_is_stable(self):
        files = [ROOT / 'docs/gaia-koi-wobble.html', ROOT / 'docs/assets/gaia-koi-wobble.svg', ROOT / 'docs/assets/gaia-koi-wobble-mobile.svg']
        before = [p.read_bytes() for p in files]
        subprocess.run([sys.executable, str(ROOT / 'scripts/gaia_koi_wobble_page.py')], check=True, capture_output=True)
        self.assertEqual(before, [p.read_bytes() for p in files])

    def test_every_pass_gaia_does_not_list_has_a_stated_reading(self):
        unlisted = sorted(t['name'] for t in self.d['targets'] if t['detected'] and not t['gaia_lists_motion'])
        self.assertEqual(unlisted, ['K00422.01', 'K01375.01', 'K03811.01'])
        for words in ('Unconfirmed mass estimate.', 'Known eclipsing pair', 'Not reliable'):
            self.assertIn(words, self.html)

    def test_control_separates_the_lead_from_the_weak_case(self):
        c, t = self.d['control'], self.t
        self.assertGreater(t['K00422.01']['fit']['S'], c['strongest_circular_S'])
        self.assertLess(t['K05805.01']['fit']['S'], c['strongest_circular_S'])
        self.assertFalse(t['K05805.01']['detected'])
        self.assertIn('K05805.01 does not pass', self.html)
        self.assertEqual(c['total_passes'], 0)
        self.assertIn(f"No star passed in any of the {c['runs']} runs", self.html)

    def test_page_says_whether_gaia_table_lookups_failed(self):
        self.assertIsNone(self.d['gaia_tables_failed'])
        self.assertIn('does not record whether any request', self.html)

    def test_recheck_provenance_does_not_imply_complete_coverage(self):
        manual = json.loads((ROOT / 'data/evidence/gaia-koi-wobble/table_recheck.json').read_text())
        self.assertEqual(manual['evidence_type'], 'manual_transcription')
        self.assertFalse(manual['original_response_preserved'])
        capture = json.loads((ROOT / 'data/evidence/gaia-koi-wobble/table_recheck_capture.json').read_text())
        requests = capture['requests']
        self.assertEqual(sum(r['status'] == 'validated_csv' for r in requests), 2)
        self.assertEqual(sum(r['http_status'] == 503 for r in requests), 4)
        for phrase in ('manual transcription', 'original responses were not preserved', 'HTTP 503',
                       'remains unverified', 'table_recheck_capture.json'):
            self.assertIn(phrase, self.html)
        self.assertNotIn('Every request succeeded and returned no rows', self.html)
        self.assertNotIn('Gaia lists no orbit', self.html)

    def test_headline_numbers_match_results(self):
        a = self.t['K00422.01']
        ts = a['transit_shape']
        self.assertIn(f"{round(a['fit']['amp_mas'] * 1000)} ± {round(a['fit']['sigma_mas'] * 1000)} microarcseconds", self.html)
        self.assertIn(f"{round(ts['size_mas'] * 1000)} ± {round(ts['sigma_mas'] * 1000)} microarcseconds", self.html)
        self.assertIn(f"about {ts['mass_msun']:.1f} times the Sun’s mass ({ts['mass_range_msun'][0]:.2f} to {ts['mass_range_msun'][1]:.2f})", self.html)
        self.assertNotIn('0.12 times the Sun', self.html)
        self.assertEqual(ts['kepler_transits_observed'], 2)
        self.assertGreater(ts['eccentricity'], 0.7)
        self.assertLess(ts['p_value'], a['fit']['p_value'])       # the shape the transit requires fits Gaia better than a circle
        self.assertLess(a['fit']['p_value'], 0.01 / (2 * self.d['n_tested']))

    def test_known_companions_recovered(self):
        for name in ('K02677.01', 'K05833.01', 'K05850.01'):
            self.assertTrue(self.t[name]['detected'] and self.t[name]['gaia_lists_motion'], name)

    def test_every_candidate_is_on_the_page(self):
        for name in self.t:
            self.assertIn(name, self.html)

    def test_no_claim_of_confirmation(self):
        text = re.sub(r'<[^>]+>', ' ', self.html)
        self.assertIn('it is not confirmed', text)
        self.assertNotIn('we discovered', text.lower())


if __name__ == '__main__':
    unittest.main()
