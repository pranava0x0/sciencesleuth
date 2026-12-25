"""Checks of the landslide wave page against its saved tables."""
import csv
import json
import re
import unittest
from pathlib import Path

import fjord_waves as fw

ROOT = Path(__file__).resolve().parents[1]


class FjordWaves(unittest.TestCase):
    def setUp(self):
        self.d = fw.results()
        self.text = re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', (ROOT / 'docs/fjord-waves.html').read_text()))

    def test_saved_files_match_a_fresh_build(self):
        self.assertEqual(json.loads((ROOT / 'docs/data/fjord-waves.json').read_text()), self.d)
        self.assertEqual((ROOT / 'docs/fjord-waves.html').read_text(), fw.page(self.d))
        self.assertEqual((ROOT / 'docs/assets/fjord-waves.svg').read_text(), fw.chart(760))
        self.assertEqual((ROOT / 'docs/assets/fjord-waves-mobile.svg').read_text(), fw.chart(360))

    def test_every_slope_is_listed_once(self):
        ids = [int(r['slope']) for r in fw.read('slopes.csv')]
        self.assertEqual(ids, list(range(1, 240)))

    def test_only_the_dated_slope_counts_as_collapsed(self):
        for r in fw.read('slopes.csv'):
            self.assertEqual(r['result'] == 'collapsed', bool(r['collapse_date']))
            self.assertEqual(r['result'] == 'unreadable', r['viewer_mark'] == 'CANT')
            self.assertLess(r['first_photo'], r['second_photo'])
            if r['collapse_date']:
                self.assertTrue(r['first_photo'] < r['collapse_date'] < r['second_photo'])

    def test_rate_range(self):
        # Half of the 95% chi-square limits with three degrees of freedom: 0.2158 and 9.3484.
        low, high = fw.rate_range(1, 1)
        self.assertAlmostEqual(low, 0.2158 / 2, places=4)
        self.assertAlmostEqual(high, 9.3484 / 2, places=4)
        with self.assertRaises(ValueError):
            fw.rate_range(2, 1000)

    def test_unreadable_slopes_add_no_time(self):
        row = dict(result='unreadable', collapse_date='', first_photo='2021-08-01', second_photo='2026-08-01')
        self.assertEqual(fw.slope_years([row]), 0)
        self.assertAlmostEqual(fw.slope_years([dict(row, result='no collapse')]), 5, places=2)
        self.assertAlmostEqual(fw.slope_years([dict(row, result='collapsed', collapse_date='2022-08-01')]), 1, places=2)

    def test_miss_counts_over_and_under_alike(self):
        self.assertAlmostEqual(fw.miss([dict(predicted_m='10', observed_m='5'), dict(predicted_m='5', observed_m='10')]), 2)

    def test_sensor_counts_come_from_the_saved_daily_scores(self):
        slides, quakes = fw.rerun()
        self.assertEqual((len(slides), len(quakes), sum(quakes)), (16, 50, 5))
        self.assertEqual({k: v['alarms'] for k, v in slides.items() if any(v['alarms'])},
                         {'tracy': [15], 'dickson-sep': [15], 'dickson-oct': [15], 'pedersen': [30], 'karrat': [20], 'assapaat': [15, None]})

    def test_saved_earthquake_alarms_match_their_scores(self):
        folder = fw.EVID / 'sensor-rerun'
        load = lambda name: json.loads((folder / f'{name}.json').read_text())
        for site, slide in (('tracy', 'tracy'), ('dickson', 'dickson-sep'), ('pedersen', 'pedersen')):
            slide = load(slide)
            for q in load(f'quakes-{site}'):
                self.assertEqual(q['first_alarm_p'], fw.first_alarm(q, slide['days'], 240))
                self.assertEqual(q['strong'], q['shaking_db'] is not None and q['shaking_db'] >= slide['shaking_db'] - 5)

    def test_an_alarm_must_beat_every_ordinary_day(self):
        row = lambda v: {'p': [None, [v, 60], None, None, [99, 60], None, None]}
        self.assertEqual(fw.first_alarm(row(5), [row(4), row(3)]), 15)
        self.assertIsNone(fw.first_alarm(row(4), [row(4), row(3)]))
        self.assertIsNone(fw.first_alarm(row(5), []))

    def test_page_leads_with_the_answer_and_the_limits(self):
        self.assertIn('Not yet, with the public data we tested.', self.text)
        for part in ('The challenge', 'The goal', 'What we did', 'What we found', 'What this does not show'):
            self.assertIn(part, self.text)
        self.assertIn('5 of 6 waves detected', self.text)
        self.assertIn('False alarms from 1 of 10 slides without a wave, and from 5 of 50 earthquakes', self.text)
        self.assertIn('We ran the sensor test twice.', self.text)
        self.assertIn('1 of the 216 slopes', self.text)
        self.assertIn('Our first version did not support a 30-minute claim.', self.text)


if __name__ == '__main__':
    unittest.main()
