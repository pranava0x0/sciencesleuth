"""Checks of the federal simplified-acquisition-threshold page against its frozen inputs."""
import json
import re
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EVID = ROOT / 'data/evidence/federal-sat'
sys.path.insert(0, str(ROOT / 'scripts'))
import federal_sat as m  # noqa: E402


def read(p):
    return json.loads(p.read_text())


class BandArithmetic(unittest.TestCase):
    def test_cents(self):
        self.assertEqual(m.to_cents('249999.99'), 24_999_999)
        self.assertEqual(m.to_cents('250000'), 25_000_000)
        self.assertEqual(m.to_cents('250000.5'), 25_000_050)
        self.assertEqual(m.to_cents('-0.01'), -1)
        self.assertEqual(m.to_cents('2.5E+5'), 25_000_000)
        self.assertIsNone(m.to_cents(''))

    def test_bins_include_upper_edge(self):
        self.assertEqual(m.NB, 120)
        self.assertIsNone(m.bin_index(15_000_000))            # exactly $150,000 is below the first range
        self.assertEqual(m.bin_index(15_000_001), 0)
        self.assertEqual(m.bin_index(15_250_000), 0)
        self.assertEqual(m.bin_index(15_250_001), 1)
        self.assertEqual(m.bin_index(45_000_000), 119)
        self.assertIsNone(m.bin_index(45_000_001))
        self.assertIsNone(m.bin_index(None))

    def test_just_under_and_baseline(self):
        for t in (250_000, 350_000):
            u = m.under_bin(t)
            self.assertEqual(m.bin_index(t * 100), u)                 # exactly the threshold is inside, as the rule says "not exceeding"
            self.assertEqual(m.bin_index((t - 2_500) * 100 + 1), u)
            self.assertEqual(m.bin_index((t - 2_500) * 100), u - 1)
            self.assertEqual(m.bin_index(t * 100 + 1), u + 1)
            b = m.base_bins(t)
            self.assertEqual(len(b), 8)
            self.assertEqual(m.bin_index((t - 25_000) * 100 + 1), b[0])
            self.assertEqual(m.bin_index((t - 5_000) * 100), b[-1])
        for t in m.PLACEBO:
            self.assertGreaterEqual(min(m.base_bins(t)), 0)
            self.assertLess(m.under_bin(t) + 1, m.NB)

    def test_ratios(self):
        bins = [10] * m.NB
        bins[m.under_bin(250_000)] = 30
        bins[m.under_bin(250_000) + 1] = 5
        r = m.ratios(bins, 250_000)
        self.assertEqual((r['under'], r['base_mean'], r['ratio'], r['over_ratio']), (30, 10, 3.0, 0.5))

    def test_periods(self):
        self.assertEqual(m.period_of('2025-09-30'), 'before')
        self.assertEqual(m.period_of('2025-10-01'), 'after')
        self.assertEqual(m.period_of('2023-09-30'), None)
        self.assertEqual(m.period_of('2026-09-01'), None)


class SavedData(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d = read(ROOT / 'docs/data/federal-sat.json')
        cls.clusters = read(EVID / 'clusters.json')
        cls.by_type = read(EVID / 'by-type.json')
        cls.rule = read(EVID / 'rule.json')
        cls.pop = read(EVID / 'population.json')
        cls.html = (ROOT / 'docs/federal-sat.html').read_text()

    def test_headline_recomputed_from_clusters(self):
        tot = {'before': [0] * m.NB, 'after': [0] * m.NB}
        for k, v in self.clusters.items():
            p = m.period_of(k.rsplit('|', 1)[1] + '-01')
            for b, n in v.items():
                tot[p][int(b)] += n
        self.assertEqual(tot, self.d['bins'])
        T = {x['amount']: x for x in self.d['thresholds']}
        for t in (250_000, 350_000):
            for p in ('before', 'after'):
                base = sum(tot[p][i] for i in m.base_bins(t)) / 8
                self.assertEqual(T[t][p]['under'], tot[p][m.under_bin(t)])
                self.assertAlmostEqual(T[t][p]['ratio'], round(tot[p][m.under_bin(t)] / base, 3))

    def test_types_add_up(self):
        for p in ('before', 'after'):
            self.assertEqual([sum(x) for x in zip(*self.by_type[p]['obligation'].values())], self.d['bins'][p])

    def test_intervals_contain_estimates(self):
        for x in self.d['thresholds']:
            for p in ('before', 'after'):
                lo, hi = x['ci'][p]
                self.assertLessEqual(lo, x[p]['ratio'] + 1e-9)
                self.assertGreaterEqual(hi, x[p]['ratio'] - 1e-9)

    def test_verdict_follows_rule(self):
        T = {x['amount']: x for x in self.d['thresholds']}
        moved = T[350_000]['ci']['change'][0] > 0 and T[250_000]['ci']['change'][1] < 0 and T[350_000]['change'] > max(T[c]['change'] for c in (200_000, 300_000, 400_000))
        self.assertEqual(moved, self.d['moved']['all'])

    def test_rule_from_primary_source(self):
        q = self.rule['quotes']
        self.assertEqual(self.rule['citation'], '90 FR 41872')
        self.assertEqual(self.rule['effective_on'], '2025-10-01')
        self.assertIn('from $250,000 to $350,000', q['change'])
        self.assertIn('FAR Case 2024-001', q['case'])

    def test_no_recipient_fields(self):
        cols = set(self.pop['columns'])
        self.assertFalse({c for c in cols if c.startswith('recipient') or 'officer' in c})
        text = ''.join(p.read_text() for p in EVID.glob('*.json')).lower()
        for field in ('recipient_name', 'recipient_uei', 'contracting_officer', 'award_id_piid":"'):
            self.assertNotIn(field, text)

    def test_requests_recorded(self):
        self.assertTrue(self.pop['download_requests'])
        for r in self.pop['download_requests']:
            self.assertTrue(r['url'].startswith('https://api.usaspending.gov/'))
            self.assertIn('filters', r['body'])
        for f in self.pop['files']:
            self.assertEqual(len(f['sha256']), 64)
            self.assertLess(f['rows'] or 0, 500_000)

    def test_frozen_size(self):
        self.assertLess(sum(p.stat().st_size for p in EVID.glob('*')), 1_500_000)

    def test_page_rules(self):
        h = self.html
        self.assertIn('<p class="category">Federal spending · New contract awards</p>', h)
        self.assertEqual(h.count('<h2>'), 1)
        self.assertIn(f"<h2>{self.d['title']}</h2>", h)
        self.assertTrue(h.index('<figure>') < h.index('<strong>What this does not show.</strong>') < h.index('<h3>'))   # phones fold from the first h3
        self.assertNotIn('every multiple of $10,000 has some pile', h)
        self.assertIn('<strong>Reproduction, not a new finding.</strong>', h)
        self.assertIn('<summary>Method, limits and sources</summary>', h)
        for bad in ('fraud', 'illegal', 'kickback', 'splitting was'):
            self.assertNotIn(bad, h.lower())
        dc = (ROOT / 'docs/dc-million-line.html').read_text()
        self.assertIn(re.search(r'<header class="site-header">.*?</header>', dc, re.S).group(0), h)
        self.assertIn(re.search(r'</main><footer>.*?<span>', dc, re.S).group(0), h)

    def test_registered(self):
        index = (ROOT / 'docs/index.html').read_text()
        self.assertIn('<article id="federal-sat" data-category="spending">', index)
        self.assertIn('href="federal-sat.html"', index[index.index('<!-- directory:start -->'):])

    def test_charts_exist(self):
        for name, size in (('federal-sat.svg', (720, 490)), ('federal-sat-mobile.svg', (340, 610))):
            s = (ROOT / 'docs/assets' / name).read_text()
            self.assertIn(f'width="{size[0]}" height="{size[1]}"', s)
            self.assertIn('>other limit</text>', s)            # the two threshold bars are labelled, not told apart by colour alone
            self.assertNotIn('#9fb3a7', s)                      # grey bars below 3:1 against the background

    def test_mobile_chart_text_readable_at_320px(self):
        s = (ROOT / 'docs/assets/federal-sat-mobile.svg').read_text()
        scale = 280 / 340                                       # 320px phone, 20px page padding each side
        for size in re.findall(r'font-size="(\d+)"', s):
            self.assertGreaterEqual(int(size) * scale, 12)

    def test_rebuild_is_stable(self):
        files = [ROOT / 'docs/data/federal-sat.json', ROOT / 'docs/federal-sat.html', ROOT / 'docs/assets/federal-sat.svg', ROOT / 'docs/assets/federal-sat-mobile.svg']
        before = [p.read_bytes() for p in files]
        subprocess.run([sys.executable, 'scripts/federal_sat.py'], cwd=ROOT, stdout=subprocess.DEVNULL, check=True)
        self.assertEqual(before, [p.read_bytes() for p in files])


class FetchLock(unittest.TestCase):
    def test_failed_download_releases_its_lock(self):
        import tempfile
        from unittest import mock
        import federal_sat_fetch as f
        with tempfile.TemporaryDirectory() as d:
            calls = []

            def boom(*a, **k):
                calls.append(a)
                raise RuntimeError('network down')
            with mock.patch.object(f, 'RAW', Path(d)), mock.patch.object(f, 'http', boom):
                for _ in range(2):   # the second run must try again, not skip a locked month
                    with self.assertRaises(RuntimeError):
                        f.fetch_job('2024-01', '2024-01-01', '2024-01-31', None)
            self.assertEqual(len(calls), 2)
            self.assertEqual(list(Path(d).glob('*.lock')), [])


if __name__ == '__main__':
    unittest.main()
