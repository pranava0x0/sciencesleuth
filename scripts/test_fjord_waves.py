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
        self.assertEqual(len(slides), 16)
        self.assertEqual((quakes['strong_site_pairs'], quakes['pairs_alarmed']), (50, 5))
        self.assertEqual((quakes['strong_earthquakes'], quakes['earthquakes_alarmed']), (48, 5))
        self.assertTrue(quakes['over_ten_percent'])
        self.assertEqual({k: v['alarms'] for k, v in slides.items() if any(v['alarms'])},
                         {'tracy': [15], 'dickson-sep': [15], 'dickson-oct': [15], 'pedersen': [30], 'karrat': [20], 'assapaat': [15, None]})

    def test_independent_recount_and_repeated_events(self):
        sites = {}
        for path in sorted((fw.EVID / 'sensor-rerun').glob('quakes-*.json')):
            for q in json.loads(path.read_text()):
                if q['strong']:
                    origin = tuple(q[k] for k in ('time', 'lat', 'lon', 'mag'))
                    sites.setdefault(origin, []).append(q['first_alarm_p'])
        self.assertEqual((len(sites), sum(any(m and m <= 30 for m in v) for v in sites.values())), (48, 5))
        self.assertEqual({k: v for k, v in sites.items() if len(v) > 1}, {
            ('2021-09-16T17:51:55Z', 55.071, -156.4993, 5.6): [None, None],
            ('2021-10-11T09:10:25Z', 56.2954, -156.581, 6.9): [None, 15]})

    def test_fixed_vs_any_and_persistence(self):
        q = self.d['sensors']
        self.assertEqual(q['pairs_with_all_reference_days_later'], 48)
        self.assertEqual(q['fixed_30_distinct'], 2)
        self.assertEqual(q['earthquakes_alarmed'], 5)
        self.assertEqual(q['both_20_and_30'], {'distinct': 1, 'waves': 3, 'no_wave': 0})
        self.assertEqual([(x['scored'], x['alarmed']) for x in q['pairs_by_minute'].values()],
                         [(5, 0), (44, 3), (50, 3), (50, 2)])

    def test_bad_identity_flag_score_and_missing_data(self):
        folder = fw.EVID / 'sensor-rerun'
        q = json.loads((folder / 'quakes-tracy.json').read_text())[0]
        slide = json.loads((folder / 'tracy.json').read_text())
        seen = {}
        fw.identity(q, seen)
        for k in ('mag', 'lat', 'lon'):
            with self.assertRaises(ValueError):
                fw.identity(dict(q, **{k: q[k]+.1}), seen)
        for change in [dict(strong=False), dict(first_alarm_p=10), dict(p=q['p'][:-1]),
                       dict(p=[None]*7), dict(p=[[float('nan'), 50]]+q['p'][1:])]:
            with self.assertRaises(ValueError):
                fw.validate_pair(dict(q, **change), slide)
        self.assertIsNone(fw.crossings(q, slide['days'])[10])
        self.assertIsNone(fw.crossings(q, [dict(p=[None]*7)])[30])

    def test_alternate_times_and_after_event_reference_days(self):
        def load(key):
            return json.loads((fw.EVID / 'sensor-rerun' / (key+'.json')).read_text())
        for key, time, hit in [('assapaat-0604','06:04',15), ('assapaat-0704','07:04',None),
                               ('tracy','13:26',15), ('pedersen','12:54',30)]:
            row = load(key)
            self.assertEqual((row['time'][11:16], fw.first_alarm(row, row['days'])), (time,hit))
        k = load('karrat')
        prior = [day for day in k['days'] if day['day'] < 0]
        self.assertEqual((len(prior), fw.first_alarm(k,prior), fw.first_alarm(k,k['days'])), (23,15,20))
        self.assertEqual(load('quakes-karrat'), [])

    def test_dry_alignment_and_historical_units(self):
        s = self.d['sensors']
        self.assertEqual(s['assapaat_paper_origin'], '2021-06-13T07:04:00Z')
        self.assertEqual(s['assapaat_first_alarm_minutes_by_origin'],
                         {'2021-06-13T06:04:00Z': 15, '2021-06-13T07:04:00Z': None})
        self.assertEqual(s['no_wave_rule'], 'archived_either_assapaat_clock')
        self.assertEqual((s['no_wave'], s['no_wave_alarmed_paper_alignment'], s['no_wave_alarmed']),
                         (10, 0, 1))
        first = s['first_run']
        self.assertNotIn('strong_earthquakes', first)
        self.assertIsNone(first['distinct_earthquakes'])
        self.assertEqual((first['strong_earthquake_tests'], first['earthquake_tests_alarmed']), (57,5))
        self.assertTrue(s['over_ten_percent'])

    def test_clock_sources_and_exclusions(self):
        html = fw.page(self.d)
        for link in ('s10346-022-01922-7.pdf', 'www.geus.dk', '2024-pedersen-glacier',
                     'science.adm9247', 'SUPP1.pdf#page=64', 'SUPP1.pdf#page=19'):
            self.assertIn(link, html)
        for phrase in ('04:04 local time with 07:04 UTC', 'tentatively link',
                       'two local and six regional stations', 'reports no detectable shaking',
                       '12:54:49 UTC', '12:54:00', '12:35:03 UTC', '12:35:00', '16:50 UTC',
                       '04:10 UTC', '04:12', '08:10 UTC', 'disturbed ice', 'cannot establish warning time'):
            self.assertIn(phrase, self.text)
        self.assertNotIn('start times are unknown', self.text)
        for event,clock in [('dickson-sep','12:35:00'), ('dickson-oct','16:50:00'), ('pedersen','12:54:00')]:
            archive = json.loads((fw.EVID / 'sensor-rerun' / (event+'.json')).read_text())
            self.assertEqual(archive['time'][11:19], clock)
        methods = (ROOT / 'docs/NEW-METHODS.md').read_text()
        self.assertIn('sensor-rerun.js` scores new records', methods)
        self.assertNotIn('sensor-rerun.js` repeats', methods)

    def test_matched_sequence_receipts(self):
        pilot = json.loads((fw.EVID / 'tracy-pilot.json').read_text())
        month, feb, mar = pilot['months']
        self.assertEqual([feb['reason'],mar['reason']], ['no qualifying origin']*2)
        self.assertEqual([q['id'] for q in pilot['candidates']], ['us7000rluk','us7000rlum'])
        self.assertEqual(month['id'],pilot['candidates'][0]['id'])
        sequence, prior = month['sequence'], month['prior']
        self.assertEqual((sequence['center'],prior['center']), ('2026-01-01T06:46:54Z','2025-12-31T06:46:54Z'))
        for record in (sequence, prior):
            self.assertEqual([s['counts'] for s in record['records']], [[23400]*3]*5)
            self.assertEqual([r['minute'] for r in record['checks']], [10,15,20,30])
            for r in record['checks']:
                self.assertEqual(r['ids'], ['AK.R32K','AK.S32K','AK.S31K','AK.U33K','AK.V35K'])
                self.assertEqual(r['p']['count'],5)
        records = sequence['records'] + prior['records']
        self.assertEqual(sum(r['bytes'] for r in records), 1572352)
        self.assertEqual(len({r['url'] for r in records}),10)
        for receipt in [pilot['catalog'], *records]:
            self.assertRegex(receipt['sha256'], r'^[0-9a-f]{64}$')
        trial = self.d['tracy_sequence']
        self.assertEqual((trial['sequence_db'], trial['sequence_peak_seconds']), (7.62,40.2))
        self.assertEqual((trial['prior_db'], trial['prior_peak_seconds']), (5.76,62.1))
        self.assertEqual(trial['delta30_db'],1.86)
        for phrase in ('40.2 seconds', '62.1 seconds', 'two different rhythms', 'no independent alarm threshold'):
            self.assertIn(phrase, self.text)
        notes = (fw.EVID / 'README.md').read_text()
        self.assertIn('one catalog receipt and ten waveform receipts', notes)
        self.assertNotIn('Two retrievals agreed', notes)
        differences = [round(a['p']['db'] - b['p']['db'],2)
                       for a,b in zip(sequence['checks'],prior['checks'])]
        self.assertEqual(differences, [4.63,-.79,-1.79,1.86])
        self.assertEqual(month['delta30_db'],differences[-1])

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
        self.assertIn('False alarms from 5 of 48 strong earthquakes', self.text)
        self.assertIn('0 of 10 using the published Assapaat time and 1 of 10 under the archived rule', self.text)
        for phrase in ('10.42%', '5 alarms in 50 site–earthquake pairs', 'We withdraw', '13:41'):
            self.assertIn(phrase, self.text)
        self.assertIn('We ran the sensor test twice.', self.text)
        self.assertIn('1 of the 216 slopes', self.text)
        self.assertIn('Our first version did not support a 30-minute claim.', self.text)


if __name__ == '__main__':
    unittest.main()
