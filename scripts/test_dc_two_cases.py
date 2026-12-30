"""Checks of the film office and auto parts pages against their figures."""
import json
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import dc_two_cases_page as page


class TwoCases(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.film = json.loads((ROOT / 'docs/data/dc-film-office.json').read_text())
        cls.auto = json.loads((ROOT / 'docs/data/dc-auto-parts.json').read_text())

    def test_pages_match_data(self):
        for name, build in (('dc-film-office', page.film), ('dc-auto-parts', page.auto)):
            self.assertEqual(build(), (ROOT / f'docs/{name}.html').read_text())

    def test_film_office_figures(self):
        d = self.film
        self.assertEqual(sum(r[4] for r in d['program']), 750000)
        self.assertTrue(all(r[4] < 100000 and r[4] == r[5] for r in d['program']))
        at_edge = sum(a == 85000 for _, a, _ in d['six_orders'])   # a bin leaves out its lower edge
        self.assertEqual(sum(d['office']['bins'][7:10]) + at_edge, d['office']['in_band'])
        self.assertEqual(len(d['six_orders']), sum(r[1] for r in d['six']))
        self.assertLess(max(a for _, a, _ in d['six_orders']), 100000)
        for name, orders, total, band, _, largest in d['six']:
            mine = [a for _, a, v in d['six_orders'] if v == name]
            self.assertEqual((len(mine), max(mine), sum(85000 <= a <= 100000 for a in mine)), (orders, largest, band))

    def test_only_two_auto_contracts_pass_their_listed_amount(self):
        paid = {}
        for _, _, contract, amount, got, _ in self.auto['orders']:
            self.assertEqual(amount, 1000000)
            paid[contract] = paid.get(contract, 0) + got
        listed = {c[0]: c[3] for c in self.auto['contracts']}
        self.assertEqual([c for c in listed if paid.get(c, 0) > listed[c]], ['CW123186', 'CW131490'])

    def test_plain_wording(self):
        for text in (page.film(), page.auto(), json.dumps(self.film), json.dumps(self.auto)):
            self.assertIsNone(re.search(r'(?i)fraud|illegal|violat|kickback|brib|scheme|rigg|suspicious|favorit', text))


if __name__ == '__main__':
    unittest.main()
