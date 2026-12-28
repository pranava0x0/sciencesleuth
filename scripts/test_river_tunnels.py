"""Checks of the river-tunnels page against its frozen inputs."""
import csv, json, re, subprocess, sys, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
EVID = ROOT / 'data/evidence/river-tunnels'
OUT = [ROOT / 'docs/data/river-tunnels.json', ROOT / 'docs/river-tunnels.html', ROOT / 'docs/assets/river-tunnels.svg', ROOT / 'docs/assets/river-tunnels-mobile.svg']


def rows(name):
    return list(csv.DictReader(open(EVID / name, newline='')))


class RiverTunnels(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d = json.loads(OUT[0].read_text())
        cls.html = OUT[1].read_text()
        cls.y = {r['year']: r for r in cls.d['yearly']}

    def test_tunnel_dates_match_dc_water_text(self):
        q = json.loads((EVID / 'sources.json').read_text())['quotes']
        self.assertEqual(self.d['tunnels']['anacostia_river_tunnel']['opened'], '2018-03-28')
        self.assertEqual(self.d['tunnels']['northeast_boundary_tunnel']['opened'], '2023-09-15')
        self.assertEqual(q['art_date'], 'March 28, 2018')
        self.assertIn('commissioned', q['art_commissioned'])
        self.assertIn('September 15, 2023', q['nebt_operation'])
        self.assertIn('98%', q['nebt_98'])

    def test_grab_counts_recomputed(self):
        by = {}
        for r in rows('grab-oxygen.csv'):
            k = (r['group'], int(r['date'][:4]))
            n, low = by.get(k, (0, 0))
            by[k] = (n + 1, low + (float(r['surface_min_mg_l']) < 5))
        for g in ('anacostia', 'potomac'):
            for yr, row in self.y.items():
                if (g, yr) in by:
                    self.assertEqual((row[g]['readings'], row[g]['low']), by[(g, yr)])
                    self.assertAlmostEqual(row[g]['share'], by[(g, yr)][1] / by[(g, yr)][0], places=3)
                else:
                    self.assertIsNone(row[g])
        stations = {(r['group'], r['station']) for r in rows('grab-oxygen.csv')}
        self.assertEqual(len([s for s in stations if s[0] == 'anacostia']), 10)
        self.assertEqual(len([s for s in stations if s[0] == 'potomac']), 2)
        self.assertTrue(all(r['date'][5:7] in ('06', '07', '08', '09') for r in rows('grab-oxygen.csv')))

    def test_period_means_recomputed(self):
        for name, (a, b) in dict(before=(2000, 2017), art=(2018, 2023), nebt=(2024, 2025)).items():
            ys = [yr for yr in range(a, b + 1) if self.y[yr]['anacostia'] and self.y[yr]['anacostia']['covered']]
            m = sum(self.y[yr]['anacostia']['low'] / self.y[yr]['anacostia']['readings'] for yr in ys) / len(ys)
            self.assertAlmostEqual(self.d['periods']['anacostia'][name]['mean_share'], m, places=4)
        self.assertEqual(self.d['periods']['anacostia']['before']['years'].count(2013), 0)
        self.assertNotIn(2020, self.d['periods']['anacostia']['art']['years'])

    def test_upstream_counts_match_earlier_page(self):
        low = {}
        for r in rows('riverdale-days.csv'):
            if int(r['hours']) == 24:
                low[int(r['date'][:4])] = low.get(int(r['date'][:4]), 0) + int(r['low_2h'])
        self.assertEqual(sum(low[y] for y in range(2008, 2017)), 20)
        self.assertEqual(sum(low[y] for y in range(2017, 2026)), 87)
        for yr in (2019, 2023, 2024):
            self.assertEqual(self.y[yr]['riverdale']['low_2h_days'], low[yr])
        self.assertEqual([low[y] for y in (2019, 2023, 2024)], [22, 16, 45])

    def test_regression_matches_closed_form(self):
        sys.path.insert(0, str(ROOT / 'scripts'))
        import river_tunnels as rt
        m = rt.ols([[1.0], [2.0], [3.0], [4.0]], [2.0, 4.1, 5.9, 8.0])
        self.assertAlmostEqual(m['beta'][1], 1.98, places=6)
        self.assertAlmostEqual(m['beta'][0], 0.05, places=6)
        mod = self.d['models']['anacostia']
        self.assertTrue(all(y <= 2017 for y in mod['fit_years']))
        self.assertEqual(mod['n_fit'], len(mod['fit_years']))
        for r in mod['rows']:
            self.assertAlmostEqual(r['residual'], r['observed'] - r['predicted'], places=3)
            self.assertLessEqual(r['low'], r['predicted'])
            self.assertGreaterEqual(r['high'], r['predicted'])

    def test_tidal_continuous_record(self):
        t = self.d['tidal_continuous']
        days = rows('tidal-boat-ramp-days.csv')
        summer = [r for r in days if r['date'][5:7] in ('06', '07', '08', '09') and int(r['hours']) == 24]
        self.assertEqual(t['summer_complete_days'], len(summer))
        self.assertEqual(t['summer_low_2h_days'], sum(int(r['low_2h']) for r in summer))
        self.assertEqual(t['low_2h_before_nebt'] + t['low_2h_after_nebt'] - sum(int(r['low_2h']) for r in days if r['date'] >= '2023-10-01' and int(r['hours']) == 24),
                         t['summer_low_2h_days'])
        self.assertEqual(days[0]['date'][:4], '2023')
        self.assertTrue(all(r['date'] <= '2023-10-05' for r in days))
        self.assertFalse(t['any_data_after_2023'])
        self.assertEqual(self.d['catalog']['01651827']['oxygen_series'], [])

    def test_page_rules(self):
        h = self.html
        self.assertIn('<h2>Did low-oxygen days in the Anacostia River fall after DC Water’s sewer tunnels opened?</h2>', h)
        self.assertIn('<p class="category">Environment · River monitoring</p>', h)
        for s in ('<strong>Earlier work.</strong>', '<strong>What this does not show.</strong>', 'href="river-oxygen.html"', '<a href="./">← All investigations</a>',
                  'This page was drafted with an AI assistant (Claude). Every figure on it is computed by the reproduction script from the frozen inputs, not typed by hand.',
                  'combined sewer overflows', 'Dissolved oxygen'):
            self.assertIn(s, h)
        outside = re.sub(r'(?s)<details.*?</details>', '', h)
        for t in re.findall(r'(?s)<table>.*?</table>', outside):
            self.assertLessEqual(len(re.findall('<th>', t)), 4)
        self.assertNotRegex(h, '[\U0001F300-\U0001FAFF]')
        self.assertNotIn('nan', re.sub(r'<[^>]+>', ' ', h).lower().split())
        self.assertLess(sum(p.stat().st_size for p in EVID.glob('*')), 1_500_000)

    def test_rebuild_is_stable(self):
        before = [p.read_bytes() for p in OUT]
        subprocess.run([sys.executable, 'scripts/river_tunnels.py'], cwd=ROOT, stdout=subprocess.DEVNULL, check=True)
        self.assertEqual(before, [p.read_bytes() for p in OUT])


if __name__ == '__main__':
    unittest.main()
