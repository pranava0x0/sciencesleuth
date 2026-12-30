"""Checks of the spending summary page against its totals."""
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import spending_checks_page as page


class SpendingChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d = json.loads((ROOT / 'docs/data/spending-checks.json').read_text())
        cls.html = (ROOT / 'docs/spending-checks.html').read_text()

    def test_page_matches_data(self):
        self.assertEqual(page.build(), self.html)

    def test_parts_add_up(self):
        c, f = self.d['contracts'], self.d['vendor_signs']
        self.assertEqual(sum(n for _, n in c['outcomes']), c['flagged'])
        self.assertEqual(sum(n for _, n in f['by_number_of_signs']), f['vendors'])
        for limit in self.d['limits']:
            self.assertEqual({len(v) for v in limit['years'].values()}, {12})
            self.assertEqual((limit['limit'] - limit['from']) % limit['step'], 0)

    def test_repeat_groups_are_described_as_near_chance(self):
        for r in self.d['repeats']['rows']:
            self.assertTrue(r['chance_low'] <= r['found'] <= r['chance_high'])

    def test_no_company_names_from_the_vendor_pages(self):
        names = ['ABC Technical', 'SAMU', 'CitySchools', 'Bayne', 'MDM Office', 'Carahsoft']
        text = self.html + json.dumps(self.d)
        self.assertEqual([n for n in names if n.lower() in text.lower()], [])


if __name__ == '__main__':
    unittest.main()
