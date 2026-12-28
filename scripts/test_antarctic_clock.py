"""Offline checks of the Antarctic clock, both controls and source diagnostic."""
from copy import deepcopy
import gzip
import json
import math
import re
import unittest

import antarctic_clock as c


class Clock(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d,cls.g,cls.r = c.verify()
        cls.page = (c.ROOT/'docs/antarctic-clock.html').read_text()

    def test_drift_and_phase(self):
        for a,b,hour in [(10,0,0),(0,20,6),(-10,0,12),(0,-10,18),(15,15,3)]:
            samples = [-400+2*i+[-a,-b,a,b][i%4] for i in range(86)]
            r = c.estimate(samples)
            self.assertEqual(r['n'],21)
            self.assertAlmostEqual(r['peak'],hour)
            self.assertAlmostEqual(r['amplitude'],math.hypot(a,b)/10)
            self.assertAlmostEqual(r['longitude'],math.remainder((14-hour)*15,360))

    def test_wrap_and_zero(self):
        self.assertEqual(c.error(-172,167),21)
        self.assertEqual(c.error(181,-179),0)
        r = c.estimate(list(range(86)))
        self.assertIsNone(r['longitude'])
        self.assertIsNone(c.error(r['longitude'],10))
        self.assertEqual(r['amplitude'],0)

    def test_no_filling_and_overlap(self):
        for value in [-9999,'duplicate',None]:
            samples = [0]*86
            samples[4] = value
            self.assertEqual(c.estimate(samples)['days'],list(range(3,22)))
        for bad in ([0]*85,[None]*87,[9999]*86,[True]*86):
            with self.assertRaises(ValueError):
                c.estimate(bad)

    def test_parser(self):
        line = b'2019 06 10 12  -200 -9999 -9999 -9999 -9999 -9999 -9999 -9999\n'
        winter = c.decode(gzip.compress(line+line+line.replace(b'10 12',b'11 00')),'2019')['winter']
        self.assertEqual(winter[:3],['duplicate',None,-200])
        with self.assertRaises(ValueError):
            c.decode(gzip.compress(line),'2022')
        self.assertEqual(c.slots(2019,6)[-1],c.datetime(2019,7,1,18))
        self.assertEqual(c.slots(2022,12)[-1],c.datetime(2022,12,31,18))

    def test_source_keys(self):
        self.assertEqual(len(self.d['bas_eligible']),17)
        self.assertEqual(self.d['stations']['89664']['key'],'896640-87601')
        sources = [v for y in self.d['tracks'].values() for v in y.values()]
        self.assertEqual(len({v['sha256'] for v in sources}),22)
        self.assertEqual(sum(v['bytes'] for v in sources),908201)
        d = deepcopy(self.d)
        d['tracks']['2019']['89664']['path'] = d['tracks']['2019']['89606']['path']
        with self.assertRaises(ValueError):
            c.analyze(d)

    def test_no_coordinate_leakage(self):
        d = deepcopy(self.d)
        for v in d['stations'].values():
            v['position'][1] += 180
        shifted = c.analyze(d)
        for y in c.YEARS:
            self.assertEqual(shifted[y]['noaa']['summer'],0)
            for w in c.WMO:
                for k in c.START:
                    self.assertEqual(shifted[y]['values'][w][k]['longitude'],
                                     self.r[y]['values'][w][k]['longitude'])

    def test_complete_date_gate(self):
        d = deepcopy(self.d)
        self.assertEqual(self.r['2022']['values']['89606']['winter']['n'],14)
        for w in c.WMO[:6]:
            d['tracks']['2022'][w]['winter'] = [None]*86
        y = c.analyze(d)['2022']
        self.assertEqual(y['paired'],list(c.WMO[6:]))
        self.assertEqual(y['noaa']['status'],'insufficient')

    def test_rotation_and_counts(self):
        for year,winter,shifts in [('2019',1,[5,2,0,0,0,0,1,1,3,6]),
                                   ('2022',5,[4,2,0,0,0,1,1,1,5,6])]:
            y = self.r[year]
            self.assertEqual(y['paired'],list(c.WMO))
            self.assertEqual(y['bas'],y['noaa'])
            self.assertEqual(y['noaa'],dict(summer=11,winter=winter,shifts=shifts,median=1,status='pass'))

    def test_ties_fail_and_boundary_counts(self):
        sites = {i:{'position':[0,0]} for i in range(6)}
        values = {i:{'summer':{'longitude':30},'winter':{'longitude':30.001}} for i in sites}
        result = c.counts(values,list(sites),sites,'position')
        self.assertEqual((result['summer'],result['winter'],result['status']),(6,0,'fail'))

    def test_independent_oscillator(self):
        for y in c.YEARS:
            for w in c.WMO:
                for season in c.START:
                    data = self.d['tracks'][y][w][season]
                    valid = []
                    for start in range(0,84,4):
                        window = data[start:start+6]
                        if any(x in [None,'duplicate',-9999] for x in window):
                            continue
                        valid.append(sum(v*weight*1j**(j-2) for j,(weight,v) in
                                         enumerate(zip((1,1,2,2,1,1),window)))/40)
                    z = sum(valid)/len(valid)
                    r = self.r[y]['values'][w][season]
                    self.assertEqual(r['n'],len(valid))
                    self.assertAlmostEqual(r['amplitude'],abs(z))
                    self.assertAlmostEqual(r['longitude'],
                                           math.remainder(210-math.degrees(math.atan2(z.imag,z.real)),360))

    def test_sensitivity(self):
        metrics = c.summary(self.r)
        for y,k,ok,n,weak,med in [('2019','summer',6,225,0,11.90),('2019','winter',0,221,4,60.18),
                                  ('2022','summer',7,214,0,10.59),('2022','winter',4,220,6,48.75)]:
            m = metrics[y]['metrics'][k]
            self.assertEqual((m['within_15'],m['complete'],m['weak'],round(m['median_error'],2)),
                             (ok,n,weak,med))
        hits = [v['winter'] for v in self.r['2022']['values'].values() if v['winter']['error']<=30]
        self.assertTrue(all(r['amplitude']<.25 for r in hits))

    def test_hourly_partial_and_brackets(self):
        head = b'STATION,DATE,TMP\n'
        tail = (b'first partial row\nA,2022-12-13T00:00:00,"+0001,1"\n'
                b'A,2022-12-15T00:00:00,"+9999,9"\nA,2022-12-16T00:30:00,"+0100,1"\n'
                b'A,2022-12-16T00:31:00,"+0110,1"\nA,2022-12-19T00:00:00,"+0060,1"\n')
        self.assertEqual(c.diagnose(head,tail,'A')['counts'],[[1,0,1],[0,0,1],[0,0,0]])
        self.assertIsNone(c.diagnose(head,tail.split(b'\n',1)[1],'A')['counts'])
        with self.assertRaises(ValueError):
            c.diagnose(head,tail,'B')

    def test_midnight_controls(self):
        self.assertIsNone(self.g['sites']['89664']['counts'])
        for q,absent,full in zip(c.gap_summary(self.d,self.g),(1,11,0),(9,0,10)):
            self.assertEqual(q['lite_absent'],absent)
            self.assertEqual(q['covered'],10)
            self.assertEqual([q[k] for k in ('exact','temperature','half_hour')],[full]*3)

    def test_public_view(self):
        series = json.loads(re.search(r'const series = (.*);',self.page)[1])
        self.assertEqual(series,c.chart(self.d,self.r))
        self.assertEqual(self.page.count('<option'),11)
        self.assertIn('aria-live="polite"',self.page)
        self.assertNotRegex(self.page,r'<img|<iframe|data:image|mailto:')
        for y in self.r.values():
            for v in y['values'].values():
                row = ''.join(f'<td>{z["error"]:.2f}° ({z["n"]})</td>' for z in v.values())
                self.assertIn(row,self.page)


if __name__=='__main__':
    unittest.main()
