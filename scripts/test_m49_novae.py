"""Checks of the M49 novae page against its data file (standard library only)."""
import json
import math
import unittest

import m49_novae_chart as n


class Page(unittest.TestCase):
    def setUp(self):
        self.data = json.loads(n.DATA.read_text())
        self.page = (n.ROOT / 'docs/m49-novae.html').read_text()

    def green(self, key, source='rubin'):
        return [r for r in self.data['objects'][key][source] if r['filter'] == 'g']

    def test_magnitudes_match_fluxes(self):
        for star in self.data['objects'].values():
            for r in star['rubin'] + star['decam']:
                if r['mag'] is not None:
                    self.assertAlmostEqual(31.4 - 2.5 * math.log10(r['flux']), r['mag'], delta=0.011)

    def test_peaks_and_fades(self):
        for key, date, mag, days in (('candidate1', '2026-02-20', '22.6', 7), ('candidate2', '2026-02-25', '23.5', 16)):
            peak = max(self.green(key), key=lambda r: r['flux'])
            fit = self.data['fits'][key]
            self.assertEqual(peak['utc_mid'][:10], date)
            self.assertEqual(f'{fit["peak_g_mag"]:.1f}', mag)
            self.assertEqual(round(2 / fit['g_fade_mag_per_day'][0]), days)
            self.assertIn(f'magnitude {mag}, {int(date[-2:])} February', self.page)
            self.assertIn(f'<td>about {days}</td>', self.page)
            self.assertIn(f'<td>{fit["alerts"]}</td>', self.page)

    def test_second_telescope(self):
        for key, star in self.data['objects'].items():
            self.assertLess(self.data['decam_chance_match'][key], 0.001)
            for r in star['decam']:
                if r['utc_mid'].startswith('2026-02-27'):
                    self.assertGreater(r['flux'], 2 * r['err'])
                else:
                    self.assertLess(r['flux'], 2 * r['err'])

    def test_chart_is_current(self):
        for name, size in n.SIZES:
            self.assertEqual((n.ASSETS / name).read_text(), n.svg(self.data['objects'], *size))


if __name__ == '__main__':
    unittest.main()
