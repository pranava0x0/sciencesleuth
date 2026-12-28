"""Checks of the tide-flood page against its frozen inputs."""
import gzip, json, re, subprocess, sys, unittest
from datetime import date, timedelta
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
EVID = ROOT / 'data/evidence/dc-tide-floods'
DC, BAL, ANN = '8594900', '8574680', '8575512'
FT = 0.3048


def gz(p):
    with gzip.open(p, 'rb') as g:
        return json.loads(g.read().decode())


class TideFloods(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d = json.loads((ROOT / 'docs/data/dc-tide-floods.json').read_text())
        cls.meta = json.loads((EVID / 'meta.json').read_text())
        cls.html = (ROOT / 'docs/dc-tide-floods.html').read_text()

    def counts(self, st, shift=0.0, ref=1936.0):
        """Independent recount of flood days per year from the frozen daily maxima."""
        thr = self.meta['stations'][st]['flood_levels_ft_above_station_datum']['nos_minor'] * FT * 1000
        out = {}
        for ys, yd in gz(EVID / f'daily-{st}.json.gz')['years'].items():
            y = int(ys)
            n = len(yd['max'])
            out[y] = sum(1 for i, v in enumerate(yd['max']) if v >= 0 and v - shift * (y + (i + .5) / n - ref) > thr)
        return out

    def test_threshold_and_units(self):
        for st, ft in ((DC, 9.49), (BAL, 7.47), (ANN, 7.65)):
            self.assertEqual(self.meta['stations'][st]['flood_levels_ft_above_station_datum']['nos_minor'], ft)
            self.assertEqual(self.d['stations'][st]['threshold_ft'], ft)
            self.assertEqual(self.meta['stations'][st]['datum_units'], 'meters')
        # a minor flood sits about half a metre above mean higher high water at every gauge
        for st in (DC, BAL, ANN):
            self.assertTrue(0.45 < self.d['stations'][st]['threshold_above_mhhw_m'] < 0.6)

    def test_flood_days_recomputed(self):
        for st in (DC, BAL, ANN):
            mine = self.counts(st)
            for r in self.d['stations'][st]['years']:
                self.assertEqual(r['flood_days'], mine[r['year']], (st, r['year']))
        dc = {r['year']: r for r in self.d['stations'][DC]['years']}
        self.assertEqual(dc[2018]['flood_days'], 25)
        self.assertEqual(len(self.d['stations'][DC]['flood_dates']), sum(r['flood_days'] for r in dc.values()))

    def test_coverage_rule(self):
        for st in (DC, BAL, ANN):
            days = gz(EVID / f'daily-{st}.json.gz')['years']
            for r in self.d['stations'][st]['years']:
                obs = sum(1 for k in days[str(r['year'])]['n'] if k >= 20)
                self.assertEqual(r['observed_days'], obs)
                self.assertEqual(r['full_year'], obs / r['days'] >= 0.9)
            s = self.d['stations'][st]['summary']
            self.assertEqual(s['poor_years'], [r['year'] for r in self.d['stations'][st]['years'] if not r['full_year']])
        self.assertEqual(self.d['stations'][DC]['summary']['poor_years'], [1931, 1980, 1989, 2003, 2004])

    def test_headline_averages(self):
        dc = {r['year']: r for r in self.d['stations'][DC]['years']}
        s = self.d['stations'][DC]['summary']
        for key, (a, b) in (('early', (1931, 1960)), ('late', (1996, 2025)), ('recent', (2016, 2025))):
            ys = [dc[y] for y in range(a, b + 1) if dc[y]['full_year']]
            self.assertEqual(s[key]['full_years'], len(ys))
            self.assertAlmostEqual(s[key]['mean'], sum(r['flood_days'] for r in ys) / len(ys))
        self.assertGreater(s['recent']['mean'], 5 * s['early']['mean'])

    def test_river_classification(self):
        j = gz(EVID / 'little-falls-discharge.json.gz')
        r0, cfs = date.fromisoformat(j['start']), j['cfs']
        self.assertTrue(all(v >= 0 for v in cfs))  # unbroken record
        v = sorted(cfs)
        k = (len(v) - 1) * .95
        cut = v[int(k)] + (v[min(int(k) + 1, len(v) - 1)] - v[int(k)]) * (k - int(k))
        self.assertEqual(self.d['river']['percentile_cuts_cfs']['95'], round(cut))
        n = 0
        for dd, mx, q in self.d['stations'][DC]['flood_dates']:
            t = date.fromisoformat(dd)
            k = (t - r0).days
            self.assertEqual(q, max(cfs[k - 1], cfs[k]))
            n += q >= cut
        self.assertEqual(n, sum(r['river']['95'] for r in self.d['stations'][DC]['years']))
        for r in self.d['stations'][DC]['years']:
            self.assertLessEqual(r['river']['95'], r['flood_days'])
            self.assertLessEqual(r['river']['99'], r['river']['95'])
            self.assertLessEqual(r['river']['95'], r['river']['90'])

    def test_counterfactual(self):
        for st in (DC, BAL, ANN):
            slope = self.d['stations'][st]['sea_level_trend_computed']['mm_per_year']
            mine = self.counts(st, slope)
            for r in self.d['stations'][st]['years']:
                self.assertEqual(r['flood_days_1930s_level'], mine[r['year']], (st, r['year']))
            s = self.d['stations'][st]['summary']
            self.assertLess(s['recent']['flood_days_1930s_level'], s['recent']['flood_days'] / 5)
            self.assertGreater(s['counterfactual_mk']['p_two_sided'], 0.05)  # no trend left once sea level is held

    def test_sea_level_trend_near_noaa(self):
        for st in (DC, BAL, ANN):
            x = self.d['stations'][st]
            self.assertLess(abs(x['sea_level_trend_computed']['mm_per_year'] - x['sea_level_trend_noaa_mm_per_year']), 0.3)

    def test_noaa_comparison(self):
        nc = self.d['noaa_comparison'][DC]
        noaa = {r['year']: r['minor'] for r in self.meta['stations'][DC]['noaa_htf']}
        dc = {r['year']: r['flood_days'] for r in self.d['stations'][DC]['years']}
        rows = [(dc[y], noaa[y]) for y in dc if y in noaa and noaa[y] is not None and any(
            True for r in self.meta['stations'][DC]['noaa_htf'] if r['year'] == y and (r['complete_pct'] or 0) >= 90) and
            next(q for q in self.d['stations'][DC]['years'] if q['year'] == y)['full_year']]
        self.assertEqual(nc['years_compared'], len(rows))
        self.assertEqual(nc['ours_total'], sum(a for a, _ in rows))
        self.assertEqual(nc['noaa_total'], sum(b for _, b in rows))
        self.assertLess(nc['mean_abs_diff'], 0.5)

    def test_inputs_are_compact(self):
        self.assertLess(sum(p.stat().st_size for p in EVID.iterdir()), 1_500_000)

    def test_page_rules(self):
        h = self.html
        self.assertIn('<h2>Have high-tide flood days in Washington, DC multiplied?</h2>', h)
        self.assertIn('<p class="category">Environment · Tide gauge</p>', h)
        self.assertIn('<strong>Earlier work.</strong>', h)
        self.assertIn('<strong>What this does not show.</strong>', h)
        self.assertIn('This page was drafted with an AI assistant (Claude). Every figure on it is computed by the reproduction script from the frozen inputs, not typed by hand.', h)
        self.assertIn('<a href="./">← All investigations</a>', h)
        self.assertLess(h.index('<figure>'), h.index('<strong>Earlier work.</strong>'))
        self.assertIn('mean higher high water', h)
        self.assertIn('station datum', h)
        outside = re.sub(r'<details.*?</details>', '', h, flags=re.S)
        for t in re.findall(r'<table.*?</table>', outside, flags=re.S):
            self.assertLessEqual(len(re.findall(r'<th>', t)), 4)
        for t in re.findall(r'<table.*?</table>', h, flags=re.S):
            self.assertLessEqual(len(re.findall(r'<th>', t)), 4)
        s = self.d['stations'][DC]['summary']
        self.assertIn(f"{s['recent']['mean']:.1f} a year in 2016–2025", h)
        self.assertNotIn('Co-Authored', h)

    def test_chart_sizes(self):
        a = (ROOT / 'docs/assets/dc-tide-floods.svg').read_text()
        b = (ROOT / 'docs/assets/dc-tide-floods-mobile.svg').read_text()
        self.assertIn('width="720" height="420"', a)
        self.assertIn('width="420" height="470"', b)

    def test_rebuild_is_stable(self):
        files = [ROOT / 'docs/data/dc-tide-floods.json', ROOT / 'docs/dc-tide-floods.html', ROOT / 'docs/assets/dc-tide-floods.svg', ROOT / 'docs/assets/dc-tide-floods-mobile.svg']
        before = [p.read_bytes() for p in files]
        subprocess.run([sys.executable, 'scripts/dc_tide_floods.py'], cwd=ROOT, stdout=subprocess.DEVNULL, check=True)
        self.assertEqual(before, [p.read_bytes() for p in files])


if __name__ == '__main__':
    unittest.main()
