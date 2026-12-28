"""Geometry, source identity, coverage and the public Apollo diagram."""
import copy
from itertools import combinations
import json
from math import radians, degrees, asin, atan2, sin, cos, sqrt
import re
import unittest

import lunar_impacts as s


def direct(p, km, az):
    # Spherical trigonometry, independent of the replay's local vector basis.
    a, b, t = map(radians, (*p, az))
    arc = km/1737.4
    lat = asin(sin(a)*cos(arc)+cos(a)*sin(arc)*cos(t))
    lon = b + atan2(sin(t)*sin(arc)*cos(a), cos(arc)-sin(a)*sin(lat))
    return degrees(lat), degrees(lon)


def hav(p, q):
    a,b,c,d = map(radians, (*p,*q))
    return 2*1737.4*asin(sqrt(sin((a-c)/2)**2+cos(a)*cos(c)*sin((b-d)/2)**2))


class Lunar(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d, cls.r = s.verify()
        cls.events = {e['day']:e for e in cls.d['events']}
        cls.html = (s.ROOT/'docs/lunar-impacts.html').read_text()

    def test_receipts(self):
        src = self.d['sources']
        book = src['handbook']
        spans = book['ranges_sha256']
        self.assertEqual(sum(end-start+1 for start,end,_ in spans),390204)
        self.assertTrue(all(a[1]<b[0] for a,b in zip(spans,spans[1:])))
        self.assertEqual(spans[-1][1]+1,book['file_length'])
        for source in [*book['pages'],src['camera'],src['nasa_catalog']]:
            self.assertIn(source['url'],self.html)
        self.assertEqual([v['printed'] for v in book['pages']],['4-19','4-22'])

    def test_transcriptions(self):
        v = self.events[s.DAY]
        self.assertEqual((v['printed_label'],v['printed']),('Apollo 17 SIVB',[-4.21,-12.31]))
        self.assertEqual((v['indexed_label'],v['indexed']),('Apollo 16 SIVB',[-2.29,-23.33]))
        self.assertEqual(v['observations'],[[338,96],[157,96],[1032,209],[850,278]])
        self.assertEqual(self.events['1971-038']['printed'],[-3.42,-19.67])
        self.assertEqual(self.events['1972-350']['observations'][0],[1750,64])
        self.assertEqual(self.d['camera_east']['Apollo 17 SIVB'],[-4.1681,347.6693])
        self.assertEqual(self.r['day345_offsets'],dict(indexed=337.824322,printed=1.4164))

    def test_slots(self):
        rows = [v['observations'] for v in self.events.values()]
        counts = lambda matrix: [sum(x is not None for x in row) for row in matrix]
        self.assertEqual(counts(rows),[1,1,1,2,2,3,0,4,4])
        self.assertEqual(counts(zip(*rows)),[8,5,3,2])
        deployed = self.d['station_deployment_day']
        self.assertEqual(deployed, {'12':'1969-323','14':'1971-036','15':'1971-212','16':'1972-112'})
        slots = [(v['day'] >= deployed[station], pair) for v in self.events.values()
                 for station, pair in zip(s.STATIONS, v['observations'])]
        self.assertEqual((len(slots), sum(eligible for eligible, _ in slots)), (36, 21))
        self.assertTrue(all(pair is None for eligible, pair in slots if not eligible))
        self.assertEqual(sum(eligible and pair is None for eligible, pair in slots),3)
        self.assertIn('15 predate station deployment',self.html)
        self.assertEqual(self.r['unscored'],['1972-110'])
        self.assertEqual(self.r['links']['1970-105']['runner'],'Apollo 16 SIVB')
        self.assertIsNone(self.r['links']['1970-105']['spread_max_pair_km'])

    def test_direct_inverse_and_residuals(self):
        for key,cells in self.r['checks'].items():
            self.assertEqual(len({(c['day'],c['station']) for c in cells}),18)
            for c in cells:
                p = self.d['stations'][c['station']]
                q = self.events[c['day']][key]
                x = direct(p,c['km'],c['az'])
                self.assertAlmostEqual(x[0],c['lat'],6)
                self.assertAlmostEqual(x[1],c['lon'],6)
                self.assertAlmostEqual(hav(x,q),c['miss'],6)
                self.assertAlmostEqual(c['km']-hav(p,q),c['range_given_minus_calc'],6)
                distance,angle = s.inverse(p,x)
                self.assertAlmostEqual(distance,c['km'],9)
                self.assertAlmostEqual(angle,c['az'],9)
                self.assertAlmostEqual(c['threshold'],5+c['km']*radians(1),6)

    def test_screen_and_rotation(self):
        for field,flags in [('printed',[0,0]),('indexed',[2,4])]:
            rows = self.r['checks'][field]
            for key,n,flag in zip(['15 16','12 14'],[5,13],flags):
                summary = self.r['groups'][field][key]
                self.assertEqual(summary['n'],n)
                for f in ['flag','flag_1735','flag_1738']:
                    self.assertEqual(summary[f],flag)
            for station in s.STATIONS:
                sub = [c for c in rows if c['station']==station]
                self.assertEqual([c['rotated'] for c in sub],[c['day'] for c in sub[1:]+sub[:1]])
                self.assertTrue(all(c['rotated_miss']>c['threshold'] for c in sub))
            errors = [c for c in rows if c['day']!=c['nearest']]
            self.assertEqual(len(errors),4 if field=='indexed' else 0)
            for c in errors:
                self.assertEqual((c['day'],c['nearest'],c['second']),(s.DAY,'1971-210','1971-038'))

    def test_offset_and_spread(self):
        v = self.r['links'][s.DAY]
        self.assertEqual((v['lat'],v['lon']),(-4.206226,-12.264571))
        self.assertAlmostEqual(v['spread_max_pair_km'],7.617565)
        self.assertEqual((v['nearest'],v['km']),('Apollo 17 SIVB',2.310011))
        self.assertEqual((v['runner'],v['second_km']),('Apollo 15 SIVB',89.437419))
        points = [direct(self.d['stations'][k],*pair)
                  for k,pair in zip(s.STATIONS,self.events[s.DAY]['observations'])]
        self.assertAlmostEqual(max(hav(a,b) for a,b in combinations(points,2)),v['spread_max_pair_km'],6)

    def test_candidate_ranking_and_dates(self):
        links = list(self.r['links'].values())
        self.assertEqual(len(links)*len(self.d['catalog']),72)
        self.assertEqual([v['rotated'] for v in links],[v['dated'] for v in links[1:]+links[:1]])
        for v in links:
            ranked = sorted((hav((v['lat'],v['lon']),c['position']),c['label']) for c in self.d['catalog'])
            self.assertEqual([row[1] for row in ranked[:2]],[v['nearest'],v['runner']])
            self.assertAlmostEqual(ranked[0][0],v['km'],4)
            self.assertAlmostEqual(ranked[1][0],v['second_km'],4)
            self.assertTrue(v['date_match'])
            self.assertFalse(v['rotated_match'])

    def test_no_label_or_date_leakage(self):
        d = copy.deepcopy(self.d)
        a,b = d['catalog'][:2]
        a['date'],b['date'] = b['date'],a['date']
        for v in d['events']:
            v['printed_label'] = v['indexed_label'] = 'hidden'
            v['printed'] = v['indexed'] = [0,0]
        links = s.analyze(d)['links']
        self.assertEqual([v['nearest'] for v in links.values()],
                         [v['nearest'] for v in self.r['links'].values()])
        self.assertEqual(sum(v['date_match'] for v in links.values()),6)

    def test_post_hoc(self):
        omits = rockets = 0
        for day,v in self.r['diagnostics'].items():
            expected = self.r['links'][day]['dated']
            self.assertEqual(v['ranges_top_two'][0][1],expected)
            for hit in v['omit'].values():
                omits += 1
                self.assertEqual(hit['nearest'],expected)
            if v['camera']:
                rockets += 1
                self.assertEqual(v['camera']['nearest'],expected)
        self.assertEqual((omits,rockets),(15,4))
        self.assertEqual(self.r['alternate_day350']['nearest'],'Apollo 17 LM')

    def test_bad_inputs(self):
        for change in ('duplicate','camera','slot','bearing'):
            d = copy.deepcopy(self.d)
            if change=='duplicate':
                d['events'][0]['day'] = d['events'][1]['day']
            if change=='camera':
                d['camera_east']['Apollo 17 SIVB'][1] += 1
            if change=='slot':
                d['events'][0]['observations'].pop()
            if change=='bearing':
                d['events'][0]['observations'][0][1] = 360
            with self.assertRaises(ValueError):
                s.analyze(d)

    def test_map(self):
        states = json.loads(re.search(r'const states = (.*);',self.html)[1])
        self.assertEqual(states,s.diagram(self.d))
        self.assertEqual(len(states),15)
        self.assertEqual([states[k]['km'] for k in ('12-14','15-16','12-14-15-16')],['0.65','4.30','2.31'])
        for k,v in states.items():
            self.assertTrue(10<v['x']<370 and 10<v['y']<308)
            if k in s.STATIONS:
                self.assertIn(f'cx="{v["x"]}" cy="{v["y"]}"',self.html)
        self.assertIn('aria-live="polite"',self.html)
        self.assertEqual(self.html.count('type="checkbox"'),4)
        self.assertNotRegex(self.html,r'<image|<img|data:image|<iframe')

    def test_public_table(self):
        table = self.html.split('<table class="events">')[1].split('</table>')[0]
        self.assertEqual(table.count('scope="row"'),9)
        self.assertEqual(table.count('No estimate'),1)
        for v in self.r['links'].values():
            self.assertIn(f'<td>{v["N"]}</td><td>{v["km"]:.2f} km</td>',table)


if __name__=='__main__':
    unittest.main()
