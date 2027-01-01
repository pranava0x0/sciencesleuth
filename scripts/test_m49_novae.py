"""Checks of the M49 novae page against its data file (standard library only)."""
import json
import math
import unittest

import m49_novae_catalogues as c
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


class Catalogues(unittest.TestCase):
    EMPTY = '#\n#   VizieR Astronomical Server\n#INFO\trequest_date=2027-01-01T00:00:00\n#Name: J/X/1/2\n#Name: J/X/1/2/table2\n#Column\tID\n'

    def test_empty_answer_is_not_an_error(self):
        self.assertEqual(c.parse(self.EMPTY, 'J/X/1/2', 'table2'), [])
        rows = c.parse(self.EMPTY + 'ID\tmag\n \tmag\n---\t---\n 7\t21.5\n', 'J/X/1/2', 'table2')
        self.assertEqual(rows, [{'table': 'J/X/1/2/table2', 'ID': '7', 'mag': '21.5'}])

    def test_errors_are_not_empty_answers(self):
        header = '#\n#   VizieR Astronomical Server\n'
        for reply in ('', '<html><h1>404</h1>This page is currently unavailable</html>',
                      '<html><title>301 Moved Permanently</title></html>',
                      header + '#INFO\tError=Table or Catalog not found: J/X/1/2\n',
                      header + '#RESOURCE=\n#Name:\n#Title:\n',
                      self.EMPTY + 'ID\tmag\n'):
            with self.assertRaises(c.BadAnswer):
                c.parse(reply, 'J/X/1/2', 'table2')

    def test_cache_is_bound_to_query_and_contents(self):
        from unittest.mock import patch
        import fnmatch
        catalogue = next(iter(c.LISTS))
        raw = self.EMPTY.replace('J/X/1/2', catalogue).encode()
        saved = {}
        def write(path, data):
            saved[str(path)] = data
        with patch.object(c.urllib.request, 'urlopen') as request, \
             patch.object(c.Path, 'write_bytes', write), \
             patch.object(c.Path, 'read_bytes', lambda p: saved[str(p)]), \
             patch.object(c.glob, 'glob', lambda pattern: fnmatch.filter(saved, pattern)):
            request.return_value.__enter__.return_value.read.return_value = raw
            self.assertTrue(c.ask(catalogue, 'candidate1', 'first')['success'])
            request.side_effect = OSError('offline')
            self.assertFalse(c.ask(catalogue, 'candidate1', 'second')['success'])
            self.assertTrue(c.ask(catalogue, 'candidate1', 'first')['success'])
            saved[next(iter(saved))] += b'x'
            self.assertFalse(c.ask(catalogue, 'candidate1', 'first')['success'])

    def test_missing_date_is_not_a_successful_search(self):
        with self.assertRaises(c.BadAnswer):
            c.checked(self.EMPTY.replace('request_date=', 'missing=').encode(), 'J/X/1/2', 'table2')

    def test_totals_match_page_record(self):
        lists = json.loads(c.OUT.read_text())['lists']
        page = json.loads(n.DATA.read_text())['searches']['cluster_and_compact_galaxy_lists']
        self.assertEqual(set(lists), set(page['cover_both_positions']) | set(page['do_not_appear_to_cover']))
        self.assertEqual(set(lists), set(c.LISTS))
        answers = [a for entry in lists.values() for a in entry['positions'].values()]
        self.assertTrue(all(a['success'] and a['row_count'] == len(a['rows']) for a in answers))
        self.assertEqual(sum(a['row_count'] for a in answers), page['matches'])
        self.assertTrue(all(entry['control']['returned'] for entry in lists.values()))


if __name__ == '__main__':
    unittest.main()
