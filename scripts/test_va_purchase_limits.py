"""Checks of the Virginia purchase-limit page against its frozen inputs."""
import gzip
import hashlib
import json
import re
import subprocess
import sys
import tempfile
import unittest
from html.parser import HTMLParser
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
EVID = ROOT / 'data/evidence/va-purchase-limits'
NB, UNDER, EXACT, OVER = 41, 19, 20, 21


def read(p):
    return json.loads(p.read_text())


def total(win, key_filter):
    out = [0] * NB
    for k, v in win.items():
        if key_filter(k):
            for i, x in enumerate(v):
                out[i] += x
    return out


class Tables(HTMLParser):
    """Counts columns of each table that is outside a details block."""

    def __init__(self):
        super().__init__()
        self.depth = 0
        self.in_table = False
        self.cols = 0
        self.rows = []

    def handle_starttag(self, tag, attrs):
        if tag == 'details':
            self.depth += 1
        if tag == 'table':
            self.in_table = True
            self.cols = 0
        if tag == 'th' and self.in_table:
            self.cols += 1

    def handle_endtag(self, tag):
        if tag == 'details':
            self.depth -= 1
        if tag == 'table':
            self.in_table = False
            if self.depth == 0:
                self.rows.append(self.cols)


class VaPurchaseLimits(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d = read(ROOT / 'docs/data/va-purchase-limits.json')
        cls.bins = read(EVID / 'bins.json')
        cls.det = read(EVID / 'detail.json')
        cls.pop = read(EVID / 'population.json')
        cls.thr = read(EVID / 'thresholds.json')
        cls.html = (ROOT / 'docs/va-purchase-limits.html').read_text()

    def test_headline_recomputed(self):
        w = self.bins['windows']['10000']
        fresh = total(w, lambda k: k.endswith(tuple(f'/fresh/{y}' for y in range(2022, 2026))) and not k.startswith(('orig', 'prof')))
        self.assertEqual(fresh[UNDER], self.d['limits'][0]['under'])
        base = sum(fresh[10:18]) / 8
        self.assertAlmostEqual(self.d['limits'][0]['ratio'], round(fresh[UNDER] / base, 2))
        self.assertGreater(self.d['limits'][0]['ratio'], 2)
        self.assertEqual(self.d['fresh_bins_10000'], fresh)

    def test_kinds_add_up(self):
        w = self.bins['windows']['10000']
        by_kind = [self.d['bins_10000_by_kind'][k] for k in ('fresh', 'contract', 'import')]
        all_ = total(w, lambda k: not k.startswith(('orig', 'prof')))
        self.assertEqual([sum(x) for x in zip(*by_kind)], all_)
        # years add up to the same totals as the group split
        for X in self.bins['limits']:
            ww = self.bins['windows'][str(X)]
            self.assertEqual(sum(sum(v) for k, v in ww.items() if not k.startswith(('orig', 'prof'))), sum(sum(v) for k, v in ww.items() if re.match(r'(agency|highered)/', k)))

    def test_entities_match_global_bins(self):
        w = self.bins['windows']['10000']
        fresh = total(w, lambda k: re.match(r'(agency|highered)/fresh/', k) is not None)
        ent = [0] * NB
        for r in self.det['entities']:
            self.assertEqual(len(r['bins']), NB)
            for i, x in enumerate(r['bins']):
                ent[i] += x
        self.assertEqual(ent, fresh)

    def test_bin_rule(self):
        sys.path.insert(0, str(ROOT / 'scripts'))
        import va_purchase_limits as m
        self.assertEqual(m.bin_index(9_999_99, 10_000), UNDER)
        self.assertEqual(m.bin_index(9_900_00, 10_000), UNDER)
        self.assertEqual(m.bin_index(9_899_99, 10_000), UNDER - 1)
        self.assertEqual(m.bin_index(10_000_00, 10_000), EXACT)
        self.assertEqual(m.bin_index(10_000_01, 10_000), OVER)
        self.assertEqual(m.bin_index(10_100_00, 10_000), OVER + 1)
        self.assertIsNone(m.bin_index(7_999_99, 10_000))
        self.assertIsNone(m.bin_index(12_000_01, 10_000))
        self.assertEqual(m.bin_index(7_500_00 - 1, 7_500), UNDER)

    def test_thresholds_from_primary_sources(self):
        s = self.thr['statute']
        self.assertEqual((s['goods_and_nonprofessional_services'], s['professional_services'], s['nontransportation_construction'], s['transportation_construction']), (200_000, 80_000, 300_000, 25_000))
        for t in ('$200,000', '$80,000', '$300,000', '$25,000'):
            self.assertIn(t, s['text_g'])
        ids = {a['id']: a for a in self.thr['apspm']}
        self.assertEqual((ids['single_quote']['amount'], ids['small_purchase']['amount'], ids['professional']['amount']), (10_000, 100_000, 80_000))
        for a in ids.values():
            self.assertTrue(a['quote'])
        self.assertEqual(self.thr['statute_history'][0]['date'], '2020-07-01')

    def test_population_is_state_only_and_documented(self):
        self.assertEqual(sorted(self.pop['rows_by_file']), ['eva2022.csv', 'eva2023.csv', 'eva2024.csv', 'eva2025.csv'])
        self.assertEqual(len(self.pop['sources']), 10)
        for s in self.pop['sources']:
            self.assertEqual(len(s['sha256']), 64)
        self.assertTrue(all(len(r['code']) == 4 and r['code'].startswith('A') for r in self.det['entities']))

    def test_no_people_fields(self):
        text = ''.join(p.read_text() for p in EVID.glob('*.json')).lower()
        for field in ('requisitioner', 'buyer name', 'buyer_name', 'requester', 'created by', 'approver'):
            self.assertNotIn(field, text)
        for p in EVID.glob('*.json'):
            self.assertNotIn('@', p.read_text())

    def test_frozen_size(self):
        size = sum(p.stat().st_size for p in EVID.glob('*'))
        self.assertLess(size, 1_500_000)

    def test_examples(self):
        rows = self.d['monarch']['rows']
        self.assertEqual(len(rows), self.d['monarch']['orders'])
        self.assertAlmostEqual(sum(o['final'] for o in rows), self.d['monarch']['total'], places=2)
        self.assertEqual(sum(1 for o in rows if 9900 <= o['final'] < 10000), self.d['monarch']['just_under'])
        self.assertGreaterEqual(self.d['dvs']['orders_just_under'], 50)

    def test_page_rules(self):
        h = self.html
        self.assertIn('<p class="category">Virginia spending · State purchase orders</p>', h)
        self.assertIn('This page was drafted with an AI assistant (Claude). Every figure on it is computed by the reproduction script from the frozen inputs, not typed by hand.', h)
        self.assertIn('<a href="./">← All investigations</a>', h)
        self.assertIn('<strong>New check.</strong>', h)
        self.assertIn('<strong>What this does not show.</strong>', h)
        self.assertEqual(h.count('<h2>'), 1)
        self.assertTrue(h.index('<figure>') < h.index('<strong>New check.</strong>'))
        for bad in ('fraud', 'illegal', 'kickback', 'crooked'):
            self.assertNotIn(bad, h.lower().replace('procurement fraud', ''))
        t = Tables()
        t.feed(h)
        self.assertTrue(t.rows)
        self.assertTrue(all(c <= 4 for c in t.rows), t.rows)
        dc = (ROOT / 'docs/dc-million-line.html').read_text()
        nav = re.search(r'<header class="site-header">.*?</header>', dc, re.S).group(0)
        self.assertIn(nav, h)
        foot = re.search(r'</main><footer>.*?<span>', dc, re.S).group(0)
        self.assertIn(foot, h)

    def test_charts_exist(self):
        for name, size in (('va-purchase-limits.svg', (720, 420)), ('va-purchase-limits-mobile.svg', (420, 470))):
            s = (ROOT / 'docs/assets' / name).read_text()
            self.assertIn(f'width="{size[0]}" height="{size[1]}"', s)

    def test_rebuild_is_stable(self):
        files = [ROOT / 'docs/data/va-purchase-limits.json', ROOT / 'docs/va-purchase-limits.html', ROOT / 'docs/assets/va-purchase-limits.svg', ROOT / 'docs/assets/va-purchase-limits-mobile.svg']
        before = [p.read_bytes() for p in files]
        subprocess.run([sys.executable, 'scripts/va_purchase_limits.py'], cwd=ROOT, stdout=subprocess.DEVNULL, check=True)
        self.assertEqual(before, [p.read_bytes() for p in files])


class CompressedCopies(unittest.TestCase):
    def test_gz_copy_reads_like_the_original(self):
        sys.path.insert(0, str(ROOT / 'scripts'))
        import va_purchase_limits as va
        import va_purchase_limits_fetch as fetch
        content = '\ufeffOrder_#,Vendor\r\n1,"Caf\u00e9\r\nLLC"\r\n'.encode('utf-8')
        with tempfile.TemporaryDirectory() as d:
            raw = Path(d)
            (raw / 'plain.csv').write_bytes(content)
            (raw / 'packed.csv.gz').write_bytes(gzip.compress(content))
            with mock.patch.object(va, 'RAW', raw), mock.patch.object(fetch, 'RAW', raw):
                with va.open_csv('plain.csv') as a, va.open_csv('packed.csv') as b:
                    self.assertEqual(a.read(), b.read())
                with self.assertRaises(FileNotFoundError):
                    va.open_csv('missing.csv')
                # a kept .gz is not downloaded again, and its recorded size and hash are the original's
                with mock.patch.object(fetch.urllib.request, 'urlopen', side_effect=AssertionError('downloaded')):
                    kept = fetch.download('packed.csv', 'https://example.invalid')
                self.assertEqual(fetch.size_and_sha256(kept), (len(content), hashlib.sha256(content).hexdigest()))


if __name__ == '__main__':
    unittest.main()
