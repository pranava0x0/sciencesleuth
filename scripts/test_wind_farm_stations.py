"""Checks of the wind-farm station page against its frozen inputs."""
import csv, gzip, hashlib, json, re, statistics, subprocess, sys, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
EVID = ROOT / 'data/evidence/wind-farm-stations'
sys.path.insert(0, str(ROOT / 'scripts'))
import wind_farm_stations as wf


class WindFarmStations(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d = json.loads((ROOT / 'docs/data/wind-farm-stations.json').read_text())
        cls.page = (ROOT / 'docs/wind-farm-stations.html').read_text()
        cls.raw = gzip.open(EVID / 'monthly-means.csv.gz').read()

    def test_frozen_file_matches_manifest(self):
        man = json.loads((EVID / 'manifest.json').read_text())
        self.assertEqual(hashlib.sha256(self.raw).hexdigest(), man['sha256'])
        self.assertEqual(man['stations'], sum(1 for _ in open(EVID / 'stations.csv')) - 1)

    def test_rebuild_is_identical(self):
        before = (ROOT / 'docs/data/wind-farm-stations.json').read_text(), self.page
        subprocess.run([sys.executable, str(ROOT / 'scripts/wind_farm_stations.py')], check=True, capture_output=True)
        self.assertEqual(before, ((ROOT / 'docs/data/wind-farm-stations.json').read_text(),
                                  (ROOT / 'docs/wind-farm-stations.html').read_text()))

    def test_arrival_year_is_first_year_with_five_turbines(self):
        self.assertEqual(wf.arrival_year([(2007, 0, 4, 3.3), (2011, 8, 33, 1.0)]), 2011)
        self.assertEqual(wf.arrival_year([(2009, 0, 5, 3.0)]), 2009)
        self.assertIsNone(wf.arrival_year([(2009, 0, 4, 3.0)]))
        for r in self.d['stations']:
            self.assertEqual(r['arrival_year'], wf.arrival_year(wf.read_matches()[r['station']]))

    def test_one_pair_recomputed_by_hand(self):
        """One station against one neighbour for July lows, without the analysis code."""
        r = self.d['stations'][0]
        t, y0 = r['station'], r['arrival_year']
        nb = next(x['station'] for x in csv.DictReader(open(EVID / 'stations.csv')) if t in x['neighbour_of'].split())
        vals = {}
        for s, y, m, tn, tx, hr in csv.reader(self.raw.decode().splitlines()[1:]):
            if s in (t, nb) and m == '7' and tn:
                vals[(s, int(y))] = float(tn)
        diff = lambda ys: [vals[(t, y)] - vals[(nb, y)] for y in ys if (t, y) in vals and (nb, y) in vals]
        before, after = diff(range(y0 - 6, y0)), diff(range(y0 + 1, y0 + 7))
        M = wf.load()[0]
        got = wf.pair_effect(M, t, nb, 'TMIN', y0, [7])
        if len(before) >= 3 and len(after) >= 3:
            self.assertAlmostEqual(got, statistics.mean(after) - statistics.mean(before), places=9)
        else:
            self.assertIsNone(got)

    def test_turbines_added_in_the_later_years_set_the_distance_group(self):
        r = next(x for x in self.d['stations'] if x['station'] == 'USC00055934')
        self.assertEqual((r['arrival_year'], r['within_2km'], r['nearest_km']), (2007, 8, 1.0))
        for x in self.d['stations']:
            ev = [e for e in wf.read_matches()[x['station']] if e[0] <= x['arrival_year'] + wf.AFTER]
            self.assertEqual(x['within_2km'], sum(e[1] for e in ev))

    def test_reading_time_classes(self):
        self.assertEqual([wf.obs_class(h) for h in (7, 17, 24, 0)], ['morning', 'afternoon', 'midnight', 'midnight'])

    def test_no_group_differs_from_zero(self):
        for g in self.d['groups'].values():
            for el in ('TMIN', 'TMAX'):
                self.assertLess(abs(g[f'{el}.year']['z']), 2)

    def test_page_figures_match_results(self):
        text = re.sub(r'<[^>]+>', ' ', self.page).replace('−', '-')
        a, n = self.d['groups']['all']['TMIN.year'], self.d['groups']['within_2km']['TMIN.year']
        self.assertIn(f"At {a['n']} long-running US stations", text)
        self.assertIn(f"changed by {a['mean']:+.2f}°C against neighbouring stations", text)
        self.assertIn(f"At the {n['n']} stations with a turbine within 2 km the change was {n['mean']:+.2f}°C", text)
        self.assertIn('Not measurably', text)
        self.assertNotIn('discover', text.lower())


if __name__ == '__main__':
    unittest.main()
