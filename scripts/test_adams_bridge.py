"""Checks of the Adam's Bridge page against its data files (standard library only)."""
import csv
import json
import re
import statistics
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / 'docs/data/adams-bridge'


class Page(unittest.TestCase):
    def setUp(self):
        self.page = re.sub(r'<[^>]+>', '', (ROOT / 'docs/adams-bridge.html').read_text())
        self.rows = list(csv.DictReader((DATA / 'sensor_depth.csv').open()))
        self.depth = json.loads((DATA / 'depth.json').read_text())

    def test_picture_counts(self):
        scenes = {(r['date'], r['satellite']) for r in self.rows}
        early = [d for d, _ in scenes if d < '19790101']
        self.assertEqual((len(scenes), len(early)), (62, 7))
        self.assertIn('62 remained: 7 from 1975 to 1978 and 55 later', self.page)
        moving = [r for r in csv.DictReader((DATA / 'scenes_T0.06.csv').open()) if r['band'] == 'SWIR']
        self.assertEqual((len(moving), min(r['date'] for r in moving)[:4]), (80, '1988'))
        self.assertIn('80 pictures from 1988 to 2026', self.page)

    def test_match_with_depth(self):
        def match(band):
            return [float(r['rank_correlation_with_depth']) for r in self.rows if r['band'] == band]
        self.assertEqual({b: round(statistics.median(match(b)), 2) for b in ('red', 'green', 'nir')}, {'red': .66, 'green': .65, 'nir': .23})
        self.assertEqual((min(match('red')), max(match('red'))), (.36, .77))
        self.assertIn('0.66 for red and 0.65 for green', self.page)

    def test_red_light_shows_every_strip(self):
        self.assertEqual({r['pct_strips_crest_brighter_than_both_seas'] for r in self.rows if r['band'] == 'red'}, {'100'})

    def test_ridge(self):
        d = self.depth
        self.assertEqual((d['deepest_crest_m'], d['pct_of_length_crest_within_1m'], d['sea_level_fall_for_dry_walk_m']), (1.8, 95, 2.0))
        self.assertLess(d['pct_volume_above_sea'], 1)
        self.assertAlmostEqual(d['volume_above_8m_km3'], 1.1, delta=.1)

    def test_sand_movement(self):
        over = {r['gap_from_days']: float(r['median_overlap']) for r in csv.DictReader((DATA / 'overlap_by_gap.csv').open())}
        self.assertEqual((over['300'], over['2601']), (.48, .23))
        self.assertIn('only 48% of island sand', self.page)

    def test_yojanas_add_up(self):
        self.assertEqual(14 + 20 + 21 + 22 + 23, 100)


if __name__ == '__main__':
    unittest.main()
