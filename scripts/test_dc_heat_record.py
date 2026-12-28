"""Checks of the Washington heat-record page against its frozen inputs."""
import csv, gzip, json, re, subprocess, sys, tempfile, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import dc_heat_record as H  # noqa: E402

EVID = ROOT / 'data/evidence/dc-heat-record'


def days(year):
    from datetime import date, timedelta
    d = date(year, 1, 1)
    while d.year == year:
        yield d.isoformat()
        d += timedelta(days=1)


class CountingRules(unittest.TestCase):
    def series(self, year, skip=()):
        a, b = {}, {}
        for d in days(year):
            if d in skip:
                continue
            a[d] = (80.0, 60.0)
            b[d] = (80.0, 60.0)
        return {'A': a, 'B': b}

    def test_thresholds_are_inclusive_and_only_shared_days_count(self):
        s = self.series(2001)
        s['A']['2001-07-01'] = (90.0, 75.0)    # exactly at both thresholds: counts
        s['A']['2001-07-02'] = (89.9, 74.9)    # just below: does not
        s['A']['2001-07-03'] = (95.0, 70.0)
        s['A']['2001-07-04'] = (99.0, 80.0)
        del s['B']['2001-07-04']               # station B missing that day: not counted for A either
        yc = H.year_counts(s, ['A', 'B'], 2001)
        self.assertEqual(yc['days'], 364)
        self.assertEqual(yc['counts']['A'], {'hot90': 2, 'night75': 1, 'hot95': 1, 'night70': 3})  # 75, 74.9 and 70 are all at or above 70
        self.assertEqual(yc['counts']['B'], {'hot90': 0, 'night75': 0, 'hot95': 0, 'night70': 0})

    def test_completeness_rule(self):
        all_days = list(days(2003))
        winter = [d for d in all_days if not H.is_maysep(d)]
        summer = [d for d in all_days if H.is_maysep(d)]
        self.assertEqual(len(summer), 153)
        self.assertIsNotNone(H.year_counts(self.series(2003, skip=winter[:35]), ['A', 'B'], 2003))       # 330 days
        self.assertIsNone(H.year_counts(self.series(2003, skip=winter[:36]), ['A', 'B'], 2003))          # 329 days
        self.assertIsNotNone(H.year_counts(self.series(2003, skip=summer[:15]), ['A', 'B'], 2003))      # 138 May-Sep
        self.assertIsNone(H.year_counts(self.series(2003, skip=summer[:16]), ['A', 'B'], 2003))         # 137 May-Sep

    def test_quality_flag_field(self):
        self.assertEqual(H.qflag(',,0'), '')
        self.assertEqual(H.qflag(',I,7'), 'I')
        self.assertEqual(H.qflag(''), '')
        with tempfile.TemporaryDirectory() as t:
            p = Path(t) / 'x.csv'
            p.write_text('"STATION","NAME","DATE","TMAX","TMAX_ATTRIBUTES","TMIN","TMIN_ATTRIBUTES"\n'
                         '"S","N","2000-01-01","  41",",,0","30",",D,7"\n')
            self.assertEqual(list(H.read_raw(p)), [('2000-01-01', '41', '30', '', 'D')])

    def test_theil_sen_and_break_periods(self):
        xs = list(range(2000, 2010))
        self.assertAlmostEqual(H.theil_sen(xs, [2 * x for x in xs]), 2.0)
        # a level jump of 10 at 2005 with no trend inside either period
        ys = [0] * 5 + [10] * 5
        self.assertGreater(H.theil_sen(xs, ys), 0)
        self.assertEqual(H.theil_sen(xs, ys, breaks=[2005]), 0)
        self.assertIsNone(H.segment_of(2005, [2005]))


class FrozenResults(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d = json.loads((ROOT / 'docs/data/dc-heat-record.json').read_text())

    def load(self, sid):
        out = {}
        with gzip.open(EVID / f'{sid}.csv.gz', 'rt') as f:
            for r in csv.DictReader(f):
                if r['tmax'] and r['tmin']:
                    out[r['date']] = (float(r['tmax']), float(r['tmin']))
        return out

    def test_counts_recomputed_independently(self):
        dca, iad = self.load('USW00013743'), self.load('USW00093738')
        rows = {r['year']: r for r in self.d['yearly']['USW00093738']}
        for y in (1970, 1999, 2010, 2025):
            shared = [k for k in dca if k.startswith(f'{y}-') and k in iad]
            self.assertEqual(rows[y]['shared_days'], len(shared))
            self.assertEqual(rows[y]['national']['hot90'], sum(dca[k][0] >= 90 for k in shared))
            self.assertEqual(rows[y]['references']['USW00093738']['night75'], sum(iad[k][1] >= 75 for k in shared))
            self.assertEqual(rows[y]['difference']['night75'], sum(dca[k][1] >= 75 for k in shared) - sum(iad[k][1] >= 75 for k in shared))

    def test_every_year_used_meets_the_rule(self):
        for key, rows in self.d['yearly'].items():
            self.assertTrue(all(r['shared_days'] >= 330 for r in rows), key)
            self.assertTrue(all(1961 <= r['year'] <= 2025 for r in rows), key)
        self.assertEqual(self.d['coverage']['all']['years_used'], len(self.d['yearly']['all']))

    def test_units_are_fahrenheit(self):
        for sid, u in self.d['units_check'].items():
            self.assertGreater(u['values_compared'], 4000, sid)
            self.assertLess(u['max_abs_diff_F'], 0.3, sid)   # metric values carry one decimal of °C

    def test_breaks_are_in_the_homr_extract(self):
        homr = json.loads((EVID / 'homr.json').read_text())
        for sid, bl in H.BREAKS.items():
            dates = {r[0] for r in homr[sid]['relocations']} | {c[0] for c in homr[sid]['coordinates']} | {t[0] for t in homr[sid]['temperature']}
            for year, dt, _ in bl:
                self.assertIn(dt, dates, (sid, dt))
                self.assertEqual(int(dt[:4]), year)

    def test_page_matches_results(self):
        h = (ROOT / 'docs/dc-heat-record.html').read_text()
        self.assertIn(f'<h2>{H.TITLE}</h2>', h)
        self.assertIn('<p class="category">Environment · Washington heat record</p>', h)
        self.assertIn('<strong>Earlier work.</strong>', h)
        self.assertIn('<strong>What this does not show.</strong>', h)
        self.assertIn('reported, not confirmed', h)
        self.assertLess(h.index('<figure>'), h.index('<strong>Earlier work.</strong>'))
        r = self.d['results']['all']
        for k in H.MAIN:
            t = r[k]['all_years']
            self.assertIn(f"{H.fmt(t['per_decade'])} ({H.rng(t['ci95_per_decade'])})", h)
        outside = re.sub(r'<details>.*?</details>', '', h, flags=re.S)
        for t in re.findall(r'<table>.*?</table>', outside, re.S):
            self.assertLessEqual(len(re.findall(r'<th>', t)), 4)
        for svg, size in (('dc-heat-record.svg', 'width="720" height="360"'), ('dc-heat-record-mobile.svg', 'width="280" height="560"')):
            self.assertIn(size, (ROOT / 'docs/assets' / svg).read_text())
        self.assertIn('dc-heat-record.html', (ROOT / 'docs/index.html').read_text())

    def test_added_interval_checks(self):
        xs = list(range(1961, 2001))
        for f in (H.residual_bootstrap, H.ols_newey_west):
            b, ci = f(xs, [0.5 * x for x in xs])
            self.assertAlmostEqual(b, 0.5)
            self.assertAlmostEqual(ci[0], 0.5, places=6)
            self.assertAlmostEqual(ci[1], 0.5, places=6)
        h = (ROOT / 'docs/dc-heat-record.html').read_text()
        for k, rows in self.d['interval_checks_added_after_results'].items():
            self.assertEqual(len(rows), 3)
            for r in rows:
                self.assertIn(f"{H.fmt(r['per_decade'])} ({H.rng(r['ci95_per_decade'])})", h, (k, r['method']))
        self.assertIn('chosen after seeing the result', h)

    def test_night_warming_recomputed_independently(self):
        w = self.d['night_warming_added_after_results']
        s = {sid: self.load(sid) for sid in H.STATIONS}
        years = [r['year'] for r in self.d['yearly']['all']]
        gap = []
        for y in years:
            shared = [k for k in s[H.NATIONAL] if k[:4] == str(y) and '06' <= k[5:7] <= '08' and all(k in v for v in s.values())]
            low = {sid: sum(v[k][1] for k in shared) / len(shared) for sid, v in s.items()}
            gap.append(low[H.NATIONAL] - sum(low[r] for r in H.REFS) / 4)
        self.assertAlmostEqual(w['mean_gap_F'], sum(gap) / len(gap), places=5)
        self.assertAlmostEqual(w['gap']['per_decade_F'], 10 * H.theil_sen(years, gap), places=5)
        n = w['national_nights75_per_year']
        self.assertLess(n['1996-2025'], n['if_warmed_like_references'])
        self.assertIn('did not warm measurably faster', (ROOT / 'docs/dc-heat-record.html').read_text())

    def test_rebuild_is_stable(self):
        files = [ROOT / p for p in ('docs/data/dc-heat-record.json', 'docs/dc-heat-record.html', 'docs/assets/dc-heat-record.svg', 'docs/assets/dc-heat-record-mobile.svg')]
        before = [p.read_bytes() for p in files]
        subprocess.run([sys.executable, 'scripts/dc_heat_record.py'], cwd=ROOT, stdout=subprocess.DEVNULL, check=True)
        self.assertEqual(before, [p.read_bytes() for p in files])

    @unittest.skipUnless(H.RAWBASE.exists() and any(H.RAWBASE.iterdir()), 'raw downloads not present (data/raw is not committed)')
    def test_frozen_inputs_rebuild_from_saved_raw_files(self):
        with tempfile.TemporaryDirectory() as t:
            old = H.EVID
            H.EVID = Path(t)
            try:
                H.freeze()
            finally:
                H.EVID = old
            for p in sorted(EVID.iterdir()):
                self.assertEqual(p.read_bytes(), (Path(t) / p.name).read_bytes(), p.name)


if __name__ == '__main__':
    unittest.main()
