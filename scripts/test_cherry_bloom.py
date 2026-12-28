"""Checks of the cherry-bloom page against its frozen inputs."""
import csv, json, re, subprocess, sys, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
EVID = ROOT / 'data/evidence/cherry-bloom'


def read(p):
    return json.loads(p.read_text())


def nonleap_day(date):
    y, m, d = (int(x) for x in date.split('-'))
    return [0, 31, 59, 90, 120, 151][m - 1] + d


def doy_nonleap(y, doy):
    return doy - 1 if (y % 4 == 0 and (y % 100 or y % 400 == 0)) and doy > 59 else doy


def fit(x, y):
    n = len(x)
    mx, my = sum(x) / n, sum(y) / n
    b = sum((a - mx) * (c - my) for a, c in zip(x, y)) / sum((a - mx) ** 2 for a in x)
    return b, my - b * mx


def station(sid):
    out = {}
    for r in csv.DictReader(open(EVID / f'{sid}.csv')):
        if r['date'][5:] == '02-29' or not (r['tmax'] and r['tmin']):
            continue
        out[r['date']] = ((float(r['tmax']) + float(r['tmin'])) / 2, float(r['tmax']), float(r['tmin']))
    return out


class CherryBloom(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d = read(ROOT / 'docs/data/cherry-bloom.json')
        cls.bloom = read(EVID / 'bloom.json')
        cls.reagan, cls.down = station('USW00013743'), station('USW00093725')
        ov = [f'{y}-{m:02d}-{d:02d}' for y in range(1942, 1966) for m, n in ((1, 31), (2, 28), (3, 31), (4, 30)) for d in range(1, n + 1)]
        both = [k for k in ov if k in cls.reagan and k in cls.down]
        cls.off = (sum(cls.reagan[k][1] - cls.down[k][1] for k in both) / len(both), sum(cls.reagan[k][2] - cls.down[k][2] for k in both) / len(both))
        cls.n_overlap = len(both)
        cls.actual = {int(y): doy_nonleap(int(y), v[1]) for y, v in cls.bloom['gmu'].items()}

    def test_bloom_sources_agree_as_reported(self):
        g, e, n = self.bloom['gmu'], self.bloom['epa'], self.bloom['nps']
        diff = [y for y in e if y in g and e[y][0] != g[y][1]]
        self.assertEqual(diff, [x['year'] for x in self.d['crosscheck']['epa_day_disagreements']])
        self.assertEqual(sum(y in e for y in g), self.d['crosscheck']['epa_overlap_years'])
        self.assertEqual([y for y in n if n[y][1] != g[y][0]], [x['year'] for x in self.d['crosscheck']['nps_disagreements']])
        self.assertEqual(len(g), 106)
        for y, v in g.items():  # the day number matches the date it came with
            self.assertEqual(v[0][:4], y)
            self.assertEqual(doy_nonleap(int(y), v[1]), nonleap_day(v[0]) )

    def test_inputs_are_small(self):
        self.assertLess(sum(p.stat().st_size for p in EVID.iterdir()), 1_000_000)

    def tfm(self, y):
        src = self.down if y < 1942 else self.reagan
        v = []
        for m, days in ((2, 28), (3, 31)):
            for dd in range(1, days + 1):
                t = src[f'{y}-{m:02d}-{dd:02d}']
                v.append((t[1] + (self.off[0] if y < 1942 else 0) + t[2] + (self.off[1] if y < 1942 else 0)) / 2)
        return sum(v) / len(v)

    def test_model_is_fitted_before_2000_and_scored_after(self):
        yrs = sorted(self.actual)
        tr = [y for y in yrs if y < 2000]
        te = [y for y in yrs if y >= 2000]
        b, a = fit([self.tfm(y) for y in tr], [self.actual[y] for y in tr])
        m = self.d['models']['a']
        self.assertAlmostEqual(b, m['slope_days_per_F'], places=6)
        self.assertAlmostEqual(a, m['intercept'], places=4)
        mae = sum(abs(a + b * self.tfm(y) - self.actual[y]) for y in te) / len(te)
        self.assertAlmostEqual(mae, self.d['mae_out_of_sample']['a'], places=6)
        mu = sum(self.actual[y] for y in tr) / len(tr)
        self.assertAlmostEqual(sum(abs(mu - self.actual[y]) for y in te) / len(te), self.d['mae_out_of_sample']['mean'], places=6)
        bt, at = fit(tr, [self.actual[y] for y in tr])
        self.assertAlmostEqual(sum(abs(at + bt * y - self.actual[y]) for y in te) / len(te), self.d['mae_out_of_sample']['trend'], places=6)
        self.assertEqual((self.d['coverage']['train_years'], self.d['coverage']['test_years']), (len(tr), len(te)))

    def test_degree_day_model_recomputed(self):
        g = self.d['models']['b']
        te = [r for r in self.d['predictions'] if r['year'] >= 2000]
        errs = []
        for y in sorted(self.actual):
            src = self.down if y < 1942 else self.reagan
            s, day = 0.0, None
            for i in range(151):
                mm = [(1, 31), (2, 28), (3, 31), (4, 30), (5, 31)]
                mo, dd, left = 1, i + 1, None
                for k, (mn, ln) in enumerate(mm, 1):
                    if dd <= ln:
                        mo = k
                        break
                    dd -= ln
                t = src[f'{y}-{mo:02d}-{dd:02d}']
                tx, tn = t[1] + (self.off[0] if y < 1942 else 0), t[2] + (self.off[1] if y < 1942 else 0)
                s += max(0.0, (tx + tn) / 2 - g['base_F'])
                if s >= g['threshold_F_days']:
                    day = i + 1
                    break
            errs.append((y, day))
        got = {r['year']: r['b'] for r in self.d['predictions']}
        for y, day in errs:
            self.assertEqual(got[y], float(day))
        mae = sum(abs(got[r['year']] - r['actual']) for r in te) / len(te)
        self.assertAlmostEqual(mae, self.d['mae_out_of_sample']['b'], places=9)

    def test_every_out_of_sample_miss_is_listed(self):
        rows = [r for r in self.d['predictions'] if r['year'] >= 2000]
        self.assertEqual([r['year'] for r in rows], list(range(2000, 2027)))
        html = (ROOT / 'docs/cherry-bloom.html').read_text()
        for r in rows:
            self.assertIn(f'<td>{r["year"]}</td>', html)
        self.assertEqual(len(self.d['big_misses']), 6)
        top = sorted(rows, key=lambda r: -abs(r['a'] - r['actual']))[:6]
        self.assertEqual([b['year'] for b in self.d['big_misses']], [r['year'] for r in top])

    def test_join_offset_and_trend(self):
        self.assertAlmostEqual(self.off[0], self.d['join']['offset_tmax_F'], places=2)
        self.assertAlmostEqual(self.off[1], self.d['join']['offset_tmin_F'], places=2)
        self.assertEqual(self.n_overlap, self.d['join']['overlap_days'])
        yrs = sorted(self.actual)
        b, _ = fit(yrs, [self.actual[y] for y in yrs])
        self.assertAlmostEqual(b * 10, self.d['trend']['days_per_decade'], places=6)

    def test_page_rules(self):
        h = (ROOT / 'docs/cherry-bloom.html').read_text()
        self.assertIn("<h2>Can late-winter temperature alone predict when Washington's cherry blossoms peak?</h2>", h)
        self.assertIn('<p class="category">Environment · Cherry blossoms</p>', h)
        self.assertIn('<a href="./">← All investigations</a>', h)
        self.assertIn('This page was drafted with an AI assistant (Claude). Every figure on it is computed by the reproduction script from the frozen inputs, not typed by hand.', h)
        self.assertIn('<strong>Earlier work.</strong>', h)
        self.assertIn('<strong>What this does not show.</strong>', h)
        self.assertLess(h.index('<figure>'), h.index('<strong>Earlier work.</strong>'))
        outside = re.sub(r'<details>.*?</details>', '', h, flags=re.S)
        for t in re.findall(r'<table>.*?</table>', outside, re.S):
            self.assertLessEqual(len(re.findall(r'<th>', t)), 4)
        self.assertEqual(len(re.findall(r'<table>', h)) - len(re.findall(r"<table>", outside)), 2)
        for svg in ('cherry-bloom.svg', 'cherry-bloom-mobile.svg'):
            t = (ROOT / 'docs/assets' / svg).read_text()
            self.assertIn('width="720" height="420"' if svg == 'cherry-bloom.svg' else 'width="420" height="470"', t)

    def test_rebuild_is_stable(self):
        files = [ROOT / p for p in ('docs/data/cherry-bloom.json', 'docs/cherry-bloom.html', 'docs/assets/cherry-bloom.svg', 'docs/assets/cherry-bloom-mobile.svg')]
        before = [p.read_bytes() for p in files]
        subprocess.run([sys.executable, 'scripts/cherry_bloom.py'], cwd=ROOT, stdout=subprocess.DEVNULL, check=True)
        self.assertEqual(before, [p.read_bytes() for p in files])


if __name__ == '__main__':
    unittest.main()
