"""Checks on the Roman page generator (standard library only)."""
import json
import re
import unittest

import roman_page as r


class Page(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d = json.loads(r.DATA.read_text())
        cls.html = r.build(cls.d)
        cls.text = re.sub(r'<[^>]+>', ' ', cls.html)

    def test_blend_limit_matches_results_file(self):
        self.assertIn(f'{r.blend_limit():.2f}', self.d['dKp_note'])

    def test_eclipse_depth_inverts_blend_limit(self):
        self.assertAlmostEqual(r.eclipse_depth(r.blend_limit()), 0.5, places=9)

    def test_fainter_blend_needs_deeper_eclipse(self):
        self.assertLess(r.eclipse_depth(8.0), r.eclipse_depth(9.0))
        self.assertGreater(r.eclipse_depth(9.1), 1.0)

    def test_page_does_not_claim_more_than_the_curve_shows(self):
        limit = r.blend_limit()
        first = min(c['sep_arcsec'] for c in self.d['contrast_curves']['both']
                    if c['dmag_90'] is not None and c['dmag_90'] >= limit)
        self.assertIn(f'only from {first} arcseconds outward', self.text)
        self.assertIn('does not show that K07833.01 is a planet', self.text)
        for word in ('discover', 'confirmed planet', 'validated'):
            self.assertNotIn(word, self.text.lower())

    def test_saved_page_is_current(self):
        self.assertEqual(r.OUT.read_text(), self.html)

    def test_figures_exist(self):
        for src in re.findall(r'<img src="([^"]+)"', self.html):
            self.assertTrue((r.OUT.parent / src).exists(), src)


if __name__ == '__main__':
    unittest.main()
