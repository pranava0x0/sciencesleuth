"""Checks of the shipwreck page, notes and manifest that need no scientific packages."""
import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PAGE = (ROOT / 'docs/shipwreck-search.html').read_text()
NOTES = (ROOT / 'data/research/shipwreck-search.md').read_text()
MANIFEST = json.loads((ROOT / 'data/evidence/shipwreck-search.json').read_text())


class ShipwreckPage(unittest.TestCase):
    def test_sources_are_pinned(self):
        files = MANIFEST['regions'] + MANIFEST['verification_sources']
        for item in files:
            self.assertRegex(item['sha256'], r'^[0-9a-f]{64}$')
            self.assertTrue(item['source_url'].startswith('https://'))
        self.assertEqual(len({item['file'] for item in files}), len(files))

    def test_counts_agree(self):
        rows = re.findall(r'\| (?:Golden Gate|Rocky Point) \| ([\d.]+) km² \| [\d,]+ \| (\d+) \|', NOTES)
        self.assertEqual(len(rows), 2)
        kept = [int(k) for _, k in rows]
        area = sum(float(a) for a, _ in rows)
        self.assertEqual(sum(kept), 317)
        self.assertIn(f'{kept[0]} and {kept[1]} patches, 317 in all', PAGE)
        self.assertIn(f'{area:.2f} km²', NOTES)
        self.assertIn('8.82 km²', PAGE)
        self.assertIn('20.88 km²', PAGE)

    def test_page_states_the_limits(self):
        for phrase in ('found neither of the two known wrecks we tested cleanly', 'not confirmed as a wreck',
                       'false-alarm rate is unknown', 'Others already do this'):
            self.assertIn(phrase, PAGE)
        self.assertNotIn('recovered', PAGE.lower())
        self.assertIn('noindex', PAGE)
        self.assertIn('We do not show the unidentified Golden Gate feature', PAGE)
        self.assertNotIn('unidentified return', (ROOT / 'scripts/shipwreck_search.py').read_text())

    def test_golden_gate_window_is_withheld(self):
        region = MANIFEST['regions'][0]
        self.assertEqual(region['id'], 'golden-gate')
        self.assertNotIn('bounds_west_south_east_north', region)
        self.assertNotIn('bbox', region['source_url'])
        source = (ROOT / 'scripts/shipwreck_search.py').read_text()
        self.assertNotIn('exact', source)
        self.assertIn('print(json.dumps(rounded(results)', source)

    def test_output_positions_are_rounded(self):
        import ast
        source = (ROOT / 'scripts/shipwreck_search.py').read_text()
        tree = ast.parse(source)
        function = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == 'rounded')
        scope = {}
        exec(compile(ast.Module(body=[function], type_ignores=[]), 'rounded', 'exec'), scope)
        out = scope['rounded']({
            'a': {'survivors': 1, 'ranked_returns': [{'longitude_latitude': [-122.123456, 37.654321], 'cells': 5}]},
            'b': {'skipped': 'input file not present'}})
        self.assertEqual(out['a']['ranked_returns'][0]['longitude_latitude'], [-122.1, 37.7])
        self.assertEqual(out['b'], {'skipped': 'input file not present'})
        self.assertNotRegex(json.dumps(out), r'\d\.\d{2,}')

    def test_unidentified_position_is_not_published(self):
        controls = {round(v, 2) for r in MANIFEST['regions'] for c in r['controls'] for v in c['longitude_latitude']}
        for text in (PAGE, NOTES, (ROOT / 'docs/data/contributions.json').read_text()):
            plain = re.sub(r'https?://\S+', '', text)
            for found in re.findall(r'-?\d{2,3}\.\d{3,}', plain):
                value = float(found)
                if 37.7 < abs(value) < 37.9 or 122.4 < abs(value) < 122.6:
                    self.assertIn(round(value, 2), controls, found)

    def test_search_record_says_what_was_not_done(self):
        record = json.loads((ROOT / 'docs/data/shipwreck-search-prior-work.json').read_text())
        self.assertTrue(record['searches'])
        self.assertTrue(record['not_done'])


if __name__ == '__main__':
    unittest.main()
