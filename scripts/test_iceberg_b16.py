"""Offline regressions for the two months and the public explorer."""
from copy import deepcopy
import json
from math import asin, cos, radians, sin, sqrt
import re
import unittest
from unittest.mock import patch

import iceberg_b16 as b


def line(day=244,lon=10,signal=-10,image='test-a',year=2011):
    return (f'lat: -65 lon: {lon} day: {day} {year} file: {image} backscat: {signal}\n').encode()


class TestIceberg(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d = b.verify()
        cls.sep,cls.oct = cls.d['windows'].values()
        cls.page = (b.ROOT.parents[1]/'docs/iceberg-b16.html').read_text()

    def test_listing(self):
        stems = self.d['eligible']
        raw = ''.join(f'<a href={name}.oscat>' for name in stems).encode()
        self.assertEqual(b.cohort(raw+b'<a href=b16a.oscat>'),stems)
        for x in (raw.replace(b'b016.',b'b018.'),raw+b'<a href=b16.oscat>'):
            with self.assertRaises(ValueError):
                b.cohort(x)

    def test_sources(self):
        sources = self.d['sources']
        self.assertEqual(set(sources),{b.COPY,b.LIST}|{f'oscat/{x}.oscat' for x in b.PAD+b.PLAIN})
        self.assertEqual(sum(x['bytes'] for x in sources.values()),1012118)
        self.assertEqual(len(set(x['sha256'] for x in sources.values())),14)
        note = (b.ROOT/'iceberg-b16.md').read_text()
        for path in sources:
            self.assertIn(b.BASE+path,note)

    def test_window_and_bad_dates(self):
        raw = b''.join(line(k) for k in (243,244,273,274,304,305))+line(year=2012)
        self.assertEqual(list(b.parse(raw)),[244,273,274,304])
        for x in (raw+line(),line(lon='nan'),line(signal='inf'),b'<html>',line()[:-5],line(0)):
            with self.assertRaises(ValueError):
                b.parse(x)

    def test_unique_intersection(self):
        a = b.parse(line()+line(245)+line(249))
        c = b.parse(line(245)+line(248)+line(249,signal=-8))
        self.assertEqual(b.compare(a,c),dict(n=2,over100=0,exact=1,km=[0,0,0]))
        self.assertEqual(b.compare(a,b.parse(line(247)))['km'],None)
        self.assertEqual(b.compare(a,b.parse(line(image='test-b')))['exact'],0)

    def test_strict_distance_boundary(self):
        data = b.parse(line()+line(245)+line(246))
        with patch.object(b,'km',side_effect=[99.9999,100,100.0001]):
            self.assertEqual(b.compare(data,data)['over100'],1)

    def test_seven_day_rule(self):
        pairs = [dict(n=10,over100=6) for _ in b.PAD]
        self.assertEqual(b.verdict(pairs),'failed')
        pairs[0]['over100'] = 7
        self.assertEqual(b.verdict(pairs),'unique')
        pairs[4]['over100'] = 7
        self.assertEqual(b.verdict(pairs),'failed')
        pairs[5]['n'] = 6
        self.assertEqual(b.verdict(pairs),'insufficient coverage')
        with self.assertRaises(ValueError):
            b.verdict(pairs[:-1])

    def test_haversine_distance(self):
        p,q = self.d['september_reference'].values()
        a,x,c,y = map(radians,p+q)
        expected = 12742*asin(sqrt(sin((c-a)/2)**2+cos(a)*cos(c)*sin((y-x)/2)**2))
        self.assertAlmostEqual(expected,b.km(p,q),9)
        self.assertAlmostEqual(expected,416.391177,6)
        self.assertAlmostEqual(b.km((0,179),(0,-179)),6371*radians(2))

    def test_six_pairs(self):
        for w,rows,counts,largest in [(self.sep,292,[18,19,19,18,19,19],13.327233),
                                    (self.oct,367,[31,29,31,30,30,30],13.774903)]:
            self.assertEqual(w['rows'],rows)
            self.assertEqual([s['n'] for s in b.pairs(w)],counts)
            self.assertEqual(w['both_fixed'],counts[0])
            self.assertEqual(w['test'],'unique')
            self.assertEqual(max(s['km'][2] for s in b.pairs(w)[1:]),largest)
            self.assertEqual(b.pairs(w)[0]['km'],[416.391177]*3)

    def test_controls(self):
        for w,n,control,low in [(self.sep,112,560,408.064468),(self.oct,181,905,407.820825)]:
            self.assertEqual(b.totals(w),dict(named=n,controls=control,far_controls=control,
                min_control_km=low,exact=0,far_flags=1,exact_flags=0))

    def test_copied_lines(self):
        for w,count in [(self.sep,24),(self.oct,31)]:
            self.assertEqual(w['identical_lines'],count)
            self.assertEqual(w['tracks'][b.COPY]['images'],{'oush':count})
            self.assertEqual(w['tracks']['b016']['images'],{'msfa':count})
        # Same centroids alone do not establish copied lines.
        tracks = {x:b.parse(line()+line(245)) for x in b.PAD+b.PLAIN}
        tracks[b.COPY] = b.parse(line()+line(245,signal=-11))
        self.assertEqual(b.month(tracks,244,273)['identical_lines'],1)
        tracks[b.COPY] = b.parse(line(245)+line(246))
        self.assertEqual(b.month(tracks,244,273)['identical_lines'],1)

    def test_corrupt_receipt(self):
        for key in ('identical_lines','both_fixed','rows','test','over100','days','exact'):
            d = deepcopy(self.d)
            w = d['windows']['October']
            if key=='days':
                w['tracks']['b16'][key][0] = 2
            elif key in ('over100','exact'):
                b.pairs(w)[0][key] = 3
            else:
                w[key] = 0
            with self.assertRaises(ValueError):
                b.check(d)

    def test_live_change_fails(self):
        altered = deepcopy(self.d)
        altered['sources'][b.COPY]['sha256'] = '0'*64
        with patch.object(b,'live',return_value=altered):
            with self.assertRaises(ValueError):
                b.verify(online=True)

    def test_chart(self):
        view = json.loads(re.search(r'const series = (.*);',self.page)[1])
        self.assertEqual(view,b.chart(self.d))
        self.assertIn('aria-live="polite"',self.page)
        self.assertNotRegex(self.page,r'<img|<iframe|data:image|backscat:')
        table = self.page.split('<table id="numbers">')[1].split('</table>')[0]
        for i,row in enumerate(table.split('<tr><th scope="row">')[1:]):
            for w in view.values():
                v = w[i]
                self.assertIn(' / '.join(v['names']),row)
                self.assertIn(f'{v["n"]} days<br>{v["km"][2]:.2f} km',row)


if __name__=='__main__':
    unittest.main()
