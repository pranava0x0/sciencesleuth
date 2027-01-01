"""Checks of the fireball afterglow page against its measurements (standard library only)."""
import csv
import json
import re
import unittest

import fireball_afterglow as f
import fireball_holdout as holdout


class Holdout(unittest.TestCase):
    def test_excludes_discovery_sample_and_repeated_events(self):
        with self.assertRaises(ValueError):
            holdout.selected((f.EVIDENCE / "looks.csv").read_bytes())
        header = b"time_utc,latitude,longitude\n"
        row = b"2027-01-02T00:00:00,0,0\n"
        self.assertEqual(len(holdout.selected(header + row)), 1)
        with self.assertRaises(ValueError):
            holdout.selected(header + row + row)

    def test_requires_paired_controls_and_counts_each_event_once(self):
        events = [dict(time_utc=t) for t in ("first", "second")]
        row = dict(time_utc="first", satellite="A", picture="full disk", seconds_after=5,
                   test="after", event_score=20, event_chance=.005, before_score=19.9,
                   before_chance=0, next_score=21, next_chance=.006)
        result = holdout.summary(events, [row, dict(row, satellite="B"),
                                          dict(row, time_utc="second", before_score=None)])
        self.assertEqual(result["events_passing"], {"event": 1, "before": 0, "next": 0})
        self.assertEqual(result["unscored_events"], 1)
        with self.assertRaises(ValueError):
            holdout.summary(events, [row, row])


class Page(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.summary, cls.cases = f.load()
        cls.dust = json.loads((f.EVIDENCE / 'dust.json').read_text())
        cls.html = f.page(cls.summary, cls.cases, cls.dust, f.reports())

    def test_saved_files_are_current(self):
        self.assertTrue(f.main(check=True))

    def test_every_picture_is_listed_once(self):
        with open(f.EVIDENCE / 'looks.csv', newline='') as file:
            rows = [(r['test'], r['time_utc'], r['satellite'], r['picture'], r['seconds_after']) for r in csv.DictReader(file)]
        self.assertEqual(len(rows), len(set(rows)))
        for test, *_, seconds in rows:
            if test == 'after':
                self.assertTrue(3 <= float(seconds) <= 150)
            else:
                self.assertTrue(-3.1 <= float(seconds) <= 20.1)

    def test_clear_cases_beat_every_comparison_picture(self):
        self.assertLess(self.summary['after']['comparison_highest_passing_score'], f.CLEAR)
        highest = max(s['comparison_highest_passing_score'] for s in self.summary.values())
        for key, _ in f.CASES:
            self.assertGreater(float(self.cases[key]['event_score']), highest)

    def test_ohio_streak_follows_the_measured_path(self):
        path = self.cases['2026-03-17']['nasa_path']
        self.assertGreater(path['pixels'], 20)
        self.assertLess(path['farthest_from_path_pixels'], 2)

    def test_ohio_glow_is_not_only_at_9_6(self):
        light = self.cases['2026-03-17']['spectrum']
        for band in ('11', '13'):
            value, scatter = light[band]
            self.assertGreater(value, 3 * scatter)

    def test_dust_fits_better_than_ozone_or_a_plain_surface(self):
        misfit = self.dust['misfit']
        self.assertLess(misfit['broad'] + 50, min(misfit['ozone'], misfit['grey']))

    def test_later_spots_stand_out_and_move_with_the_wind(self):
        for look in self.dust['later'][1:]:
            self.assertLess(look['share_of_other_places_as_bright'], .005)
            if look['satellite'] == 'goes19':
                self.assertLess(abs(look['meters_per_second'] - 38), look['plus_or_minus'])

    def test_every_other_report_has_a_source_and_ours_match_the_measured_cases(self):
        rows = f.reports()
        self.assertEqual([r['date'] for r in rows], sorted(r['date'] for r in rows))
        self.assertEqual({r['date'] for r in rows if r['ours'] == 'yes'}, set(self.cases))
        for row in rows:
            if row['ours'] == 'yes':
                self.assertAlmostEqual(float(row['latitude']), self.cases[row['date']]['latitude'], places=1)
                self.assertTrue(row['source'] or row['seen_by'].startswith('No witness'))
            else:
                self.assertTrue(row['source'].startswith('https://'))

    def test_every_summary_counts_the_same_fireballs(self):
        self.assertEqual(len(f.CASES), 4)
        self.assertIn('at the places of four fireballs, 3 to 55 seconds', self.html)
        for name in ('docs/index.html', 'README.md'):
            self.assertIn('glow 3 to 55 seconds after four fireballs', (f.ROOT / name).read_text(encoding='utf-8'))
        self.assertIn('Four fireballs show a clear glow', (f.DOCS / 'contributions.html').read_text(encoding='utf-8'))

    def test_page_has_no_unfilled_values(self):
        self.assertIsNone(re.search(r'\{[a-z]|None|nan\b', self.html.split('<main')[1]))


if __name__ == '__main__':
    unittest.main()
