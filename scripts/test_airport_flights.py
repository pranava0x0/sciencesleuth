"""Checks of the airport-thermometer page against its frozen inputs."""
import csv, gzip, hashlib, json, re, subprocess, sys, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
EVID = ROOT / 'data/evidence/airport-flights'
ORDINARY = (2015, 2016, 2017, 2018, 2019, 2023, 2024)


def minus(s):
    return s.replace('−', '-')


class AirportFlights(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d = json.loads((ROOT / 'docs/data/airport-flights.json').read_text())
        cls.page = (ROOT / 'docs/airport-flights.html').read_text()
        cls.raw = gzip.open(EVID / 'hour-means.csv.gz').read()
        cls.means = {}
        for r in csv.reader(cls.raw.decode().splitlines()[1:]):
            cls.means[(r[0], int(r[1]), int(r[2]))] = [int(v) / 100 if v else None for v in r[3:]]
        cls.stations = list(csv.DictReader(open(EVID / 'stations.csv')))

    def test_frozen_file_matches_manifest(self):
        man = json.loads((EVID / 'manifest.json').read_text())
        self.assertEqual(hashlib.sha256(self.raw).hexdigest(), man['sha256'])
        self.assertEqual(man['stations'], len(self.stations))

    def test_rebuild_is_identical(self):
        before = (ROOT / 'docs/data/airport-flights.json').read_text(), self.page
        subprocess.run([sys.executable, str(ROOT / 'scripts/airport_flights.py')], check=True, capture_output=True)
        self.assertEqual(before, ((ROOT / 'docs/data/airport-flights.json').read_text(),
                                  (ROOT / 'docs/airport-flights.html').read_text()))

    def test_one_pair_recomputed_by_hand(self):
        """Atlanta against one neighbour, July 2020 at 3 pm, without the analysis code."""
        hub = next(s for s in self.stations if s['airport_code'] == 'KATL')
        sys.path.insert(0, str(ROOT / 'scripts'))
        import airport_flights as af
        near = [s for s in self.stations if s['role'] == 'control' and af.km(
            dict(lat=float(hub['lat']), lon=float(hub['lon'])), dict(lat=float(s['lat']), lon=float(s['lon']))) < 100
            and abs(float(s['elev_m']) - float(hub['elev_m'])) < 150]
        self.assertTrue(near)
        c = near[0]
        diff = {y: self.means[(hub['station'], y, 7)][15] - self.means[(c['station'], y, 7)][15] for y in range(2015, 2025)
                if self.means.get((c['station'], y, 7), [None] * 24)[15] is not None}
        want = diff[2020] - sum(diff[y] for y in ORDINARY if y in diff) / sum(y in diff for y in ORDINARY)
        got = af.pair_anomaly({(y, m): v for (s, y, m), v in self.means.items() if s == hub['station']},
                              {(y, m): v for (s, y, m), v in self.means.items() if s == c['station']})[(2020, 7, 15)]
        self.assertAlmostEqual(got, want, places=9)

    def test_no_planned_comparison_beyond_two_sd(self):
        self.assertEqual(self.d['verdict']['comparisons'], 10)
        self.assertEqual(self.d['verdict']['beyond_2sd'], 0)
        for r in self.d['main'].values():
            self.assertAlmostEqual(r['z'], r['y2020'] / r['ordinary_sd'], places=4)
            self.assertLessEqual(r['ordinary_min'], r['ordinary_max'])

    def test_page_figures_match_results(self):
        a = self.d['main']['apr_dec.all']
        text = minus(re.sub(r'<[^>]+>', ' ', self.page))
        self.assertIn(f"{self.d['counts']['hubs']} large and medium hub airports ran {abs(a['y2020']):.2f}°C", text)
        self.assertIn(f"{a['ordinary_min']:+.2f} to {a['ordinary_max']:+.2f}°C, so 2020 does not stand out", text)
        ba = self.d['before_after']['all']
        self.assertIn(f"which puts 2020 at {ba['z']:+.1f} SDs", text)
        f = self.d['flights']
        self.assertIn(f"{f['may_2020']:,} flights against {f['may_2019']:,}", text)

    def test_page_keeps_the_result_negative(self):
        self.assertIn('Not by an amount these records can detect', self.page)
        self.assertNotIn('discover', self.page.lower())


if __name__ == '__main__':
    unittest.main()
