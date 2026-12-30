"""Checks of the hidden-peaks page against its data file (standard library only)."""
import datetime as dt
import json
import re
import unittest

import hidden_peaks_chart as h


class Counting(unittest.TestCase):
    def test_offset_uses_nearest_conjunction(self):
        self.assertEqual(h.offset(dt.date(2021, 12, 23), '12-20'), 3)
        self.assertEqual(h.offset(dt.date(2002, 12, 28), '01-05'), -8)
        self.assertEqual(h.offset(dt.date(2010, 6, 1), '01-05'), 147)

    def test_run_must_be_unbroken(self):
        days = [dt.date(y, 12, d) for y, d in ((2001, 20), (2002, 21), (2003, 22))]
        days += [dt.date(2004, 10, 1), dt.date(2005, 12, 20)]
        self.assertEqual(len(h.hidden_run(days, '12-20', 25)), 3)
        self.assertEqual(h.hidden_run([dt.date(2004, 10, 1)], '12-20', 25), [])

    def test_constant_period_maxima(self):
        days = h.maxima(dict(epoch=2455108.0, period=372.0))
        self.assertIn(dt.date(2020, 12, 16), days)
        self.assertTrue(all(1997 <= d.year <= 2027 for d in days))


class Page(unittest.TestCase):
    def setUp(self):
        self.data = json.loads(h.DATA.read_text())
        self.result = h.summary(self.data)
        self.page = (h.ROOT / 'docs/hidden-peaks.html').read_text()

    def test_recount_matches_data_file(self):
        self.assertEqual(h.check(self.data, self.result), [])
        self.assertEqual((self.result['V745 Sgr']['firm'], self.result['AG Sgr']['firm']), (6, 8))
        self.assertEqual((self.result['V745 Sgr']['best'], self.result['AG Sgr']['best']), (8, 9))

    def test_ruled_out_fit_is_not_counted(self):
        self.assertNotIn('ground only', self.result['V745 Sgr']['per_fit'])

    def test_page_states_the_counts_and_forecast(self):
        rows = re.findall(r'<tr><th scope="row">(.*?)</th><td>.*?</td><td>(\d+) in a row.*?</td><td>(\d+)</td>', self.page)
        self.assertEqual(rows, [('V745 Sagittarii', '3', '6'), ('AG Sagittarii', '4', '8')])
        self.assertEqual(h.strict_counts(), {'V745 Sgr': 3, 'AG Sgr': 4})
        survey = json.loads(h.SURVEY.read_text())
        self.assertEqual((survey['forecast']['from'], survey['forecast']['to']), ('2027-01-03', '2027-02-12'))
        self.assertIn('3 January and 12 February 2027', self.page)

    def test_strict_peaks_lie_inside_the_window(self):
        for star, v in json.loads(h.SURVEY.read_text())['two_stars'].items():
            conj = self.data['stars'][star]['conjunction']
            for lo, hi in v['hidden_in_every_allowed_fit']:
                for d in (lo, hi):
                    self.assertLessEqual(abs(h.offset(dt.date.fromisoformat(d), conj)), h.WIDTH)

    def test_observer_records_match(self):
        self.assertEqual(self.data['aavso']['V745 Sgr']['records'], 1)
        self.assertEqual(self.data['aavso']['AG Sgr']['records'], 220)
        self.assertIn('held one record of V745 Sagittarii', self.page)
        self.assertIn('220 of AG Sagittarii', self.page)


if __name__ == '__main__':
    unittest.main()
