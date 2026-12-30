"""Checks of the 2012 nova page against its data files (standard library only)."""
import json
import unittest

import nova_2012_chart as n


class Page(unittest.TestCase):
    def setUp(self):
        self.rows = n.light_curve()
        self.data = json.loads((n.ROOT / 'docs/data/nova-2012-rise.json').read_text())
        self.page = (n.ROOT / 'docs/nova-2012-rise.html').read_text()

    def test_no_clear_signal_before_2_july(self):
        early = [r for r in self.rows if r['time'].isoformat() < '2012-07-02']
        self.assertEqual(len(early), 72)
        for r in early:
            self.assertLess(r['a_flux'], 3 * r['a_err'])
            self.assertLess(r['b_flux'], 3 * r['b_err'])

    def test_both_cameras_clear_by_the_end_of_2_july(self):
        last = [r for r in self.rows if r['time'].day == 2 and r['time'].month == 7][-1]
        self.assertGreater(last['a_flux'], 3 * last['a_err'])
        self.assertGreater(last['b_flux'], 3 * last['b_err'])

    def test_both_cameras_peak_on_4_july(self):
        for key in ('a_flux', 'b_flux'):
            self.assertEqual(max(self.rows, key=lambda r: r[key])['time'].isoformat(), '2012-07-04T13:58:00')

    def test_page_matches_stored_results(self):
        d = self.data
        self.assertEqual(d['false_alarms']['same_dates']['all']['1'][2], 0)
        self.assertEqual(d['false_alarms']['any_dates']['all']['1'], [0, 17, 0])
        self.assertEqual(sum(d['inputs']['images_used'].values()), 549)
        for text in ('all 549 full images', '17 of the 600', '18 arcseconds', '59 arcseconds', 'magnitude 7.30', 'gave 7.31',
                     '1.75 times', 'at least 1,900 times', '0.31 magnitudes', 'could not be searched', 'No astronomer has checked'):
            self.assertIn(text, self.page)

    def test_chart_is_current(self):
        for name, size in (('nova-2012-rise.svg', (1100, 560, 1)), ('nova-2012-rise-mobile.svg', (620, 560, 3))):
            self.assertEqual((n.ASSETS / name).read_text(), n.svg(self.rows, *size))


if __name__ == '__main__':
    unittest.main()
