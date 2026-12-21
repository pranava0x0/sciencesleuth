"""Checks of the Washington sole-source page against its frozen inputs."""
import json
import re
import subprocess
import sys
import unittest
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EVID = ROOT / 'data/evidence/wa-sole-source'
sys.path.insert(0, str(ROOT / 'scripts'))
import wa_sole_source as w  # noqa: E402


def read(p):
    return json.loads(p.read_text())


class WaSoleSource(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d = read(ROOT / 'docs/data/wa-sole-source.json')
        cls.counts = read(EVID / 'amounts.json')['counts']
        cls.src = read(EVID / 'source.json')
        cls.sole = read(EVID / 'sole-source.json')
        cls.ag = read(EVID / 'agencies.json')
        cls.html = (ROOT / 'docs/wa-sole-source.html').read_text()

    def amounts(self, only_db=False):
        c = Counter()
        for k, d in self.counts.items():
            if only_db and not k.startswith('db|'):
                continue
            for a, n in d.items():
                c[float(a)] += n
        return c

    def test_source_counts(self):
        self.assertEqual(sum(self.src['rows_per_year'].values()), sum(x['rows'] for x in self.src['datasets']))
        self.assertEqual([x['fiscal_year'] for x in self.src['datasets']], [2022, 2023, 2024, 2025])
        self.assertEqual(sum(self.counts_total() for _ in [0]), self.d['population']['histogram_contracts'])
        self.assertEqual(self.src['families']['in_histogram'], self.d['population']['histogram_contracts'])

    def counts_total(self):
        return sum(self.amounts().values())

    def test_limit_counts_recomputed(self):
        a = self.amounts()
        for L in w.LIMITS:
            r = self.d['heaping']['limits'][str(L)]
            self.assertEqual(r['exact'], a[float(L)])
            self.assertEqual(r['at_or_under'], sum(n for v, n in a.items() if L - 1000 < v <= L))
            self.assertEqual(r['just_above'], sum(n for v, n in a.items() if L < v <= L + 1000))
        self.assertGreater(self.d['heaping']['limits']['30000']['ratio'], 3 * self.d['heaping']['placebo']['median_ratio'])
        self.assertEqual(len(self.d['heaping']['placebo']['values']), 10)
        self.assertEqual(sum(b['all'] for b in self.d['heaping']['bins']), sum(n for v, n in a.items() if 15_000 < v <= 60_000))
        self.assertEqual(sum(b['db'] for b in self.d['heaping']['bins']), sum(n for v, n in self.amounts(True).items() if 15_000 < v <= 60_000))

    def test_agency_exact_counts_match_histogram(self):
        a = self.amounts()
        self.assertEqual(sum(v.get('all30000', 0) for v in self.ag['limits'].values()), a[30000.0])
        self.assertEqual(sum(v.get('db30000', 0) for v in self.ag['limits'].values()), self.amounts(True)[30000.0])

    def test_sole_source_totals(self):
        t = self.d['sole_source']['totals']
        tot = self.ag['totals']
        self.assertEqual(t['ss_usd'], sum(a.get('usd_ss', 0) for a in tot.values()))
        self.assertEqual(t['ss_families'], sum(1 for r in self.sole['rows'] if r[3] == 'ss'))
        self.assertEqual(t['em_families'], sum(1 for r in self.sole['rows'] if r[3] == 'em'))
        self.assertLess(t['ss_usd'] + t['em_usd'] + t['ss_exempt_usd'], t['all_usd'])
        for r in self.d['sole_source']['by_share']:
            self.assertAlmostEqual(r['share'], 100 * r['sole_emergency'] / r['total'], delta=0.06)
            self.assertGreaterEqual(r['total'], 50_000_000)

    def test_no_individual_names(self):
        names = {r[1] for r in self.sole['rows']} | {v[1] for v in self.ag['exact_vendors']}
        for n in names:
            self.assertTrue(n == w.NAMELESS or w.is_org(n), n)
        for r in self.d['sole_source']['repeat_pairs']['top'] + self.d['sole_source']['amendments']['top']:
            self.assertNotEqual(r['payee'], w.NAMELESS)

    def test_repeat_and_amendment_rules(self):
        for r in self.d['sole_source']['repeat_pairs']['top']:
            self.assertGreaterEqual(len(r['years']), 3)
        for r in self.d['sole_source']['amendments']['top']:
            self.assertGreaterEqual(r['peak'], 2 * r['first'])
            self.assertGreaterEqual(r['peak'] - r['first'], 100_000)

    def test_page_rules(self):
        h = self.html
        self.assertIn('<p class="category">Washington spending · State agency contracts</p>', h)
        self.assertIn('<a href="./">← All investigations</a>', h)
        self.assertIn('This page was drafted with an AI assistant (Claude). Every figure on it is computed by the reproduction script from the frozen inputs, not typed by hand.', h)
        self.assertIn('<strong>New check.</strong>', h)
        self.assertIn('<strong>What this does not show.</strong>', h)
        self.assertEqual(re.findall(r'<h2>(.*?)</h2>', h), [self.d['title'].replace('&', '&amp;')])
        self.assertNotRegex(h, r'(?i)fraud|misconduct|illegal')
        for f in ('assets/wa-sole-source.svg', 'assets/wa-sole-source-mobile.svg'):
            self.assertIn(f, h)
        wide = (ROOT / 'docs/assets/wa-sole-source.svg').read_text()
        mobile = (ROOT / 'docs/assets/wa-sole-source-mobile.svg').read_text()
        self.assertIn('viewBox="0 0 720 420"', wide)
        self.assertIn('viewBox="0 0 420 470"', mobile)
        # Tables outside native details blocks have at most four columns.
        outside = re.sub(r'<details>.*?</details>', '', h, flags=re.S)
        for t in re.findall(r'<table>.*?</table>', outside, flags=re.S):
            self.assertLessEqual(len(re.findall(r'<th>', t)), 4)

    def test_evidence_is_compact(self):
        self.assertLess(sum(p.stat().st_size for p in EVID.iterdir()), 1_500_000)

    def test_rebuild_is_stable(self):
        files = [ROOT / 'docs/data/wa-sole-source.json', ROOT / 'docs/wa-sole-source.html', ROOT / 'docs/assets/wa-sole-source.svg', ROOT / 'docs/assets/wa-sole-source-mobile.svg']
        before = [p.read_bytes() for p in files]
        subprocess.run([sys.executable, 'scripts/wa_sole_source.py'], cwd=ROOT, stdout=subprocess.DEVNULL, check=True)
        self.assertEqual(before, [p.read_bytes() for p in files])


if __name__ == '__main__':
    unittest.main()
