"""Tests for the historical Colorado River lag experiment."""
import math
from copy import deepcopy
from random import Random
import unittest

import canyon_pulses as c


class Inputs(unittest.TestCase):
    def setUp(self):
        self.header = ('x,y,time_series_id,monitoring_location_id,parameter_code,statistic_id,time,'
                       'value,unit_of_measure,approval_status,qualifier,last_modified\n')

    def row(self,minute=0,value='100',status='Approved',q=''):
        code,sid,y,x = c.GAUGES['B']
        return (f'{x},{y},{sid},USGS-{code},00060,00011,2019-01-01 00:{minute:02d}:00+00:00,'
                f'{value},ft^3/s,{status},{q},\n')

    def read(self,rows):
        return c.read((self.header+rows).encode(),'B','2019-01')

    def test_slots(self):
        r,f = self.read(self.row()+self.row(5)+self.row(15)*2+
                        self.row(30,status='Provisional')+self.row(45,q='e'))
        self.assertEqual(r['slots'],dict(valid=1,missing=2684,rejected=2,duplicate=1))
        self.assertEqual(r['off_grid'],1)
        self.assertEqual(f[:4],[100,None,None,None])
        for v in ('','bad','-1','0','nan','inf'):
            self.assertIsNone(self.read(self.row(value=v))[1][0])

    def test_bad_identity_or_month(self):
        for value in ('USGS-09402500','ft^3/s','00060','00011','2019-01-01','+00:00',c.GAUGES['B'][1]):
            with self.assertRaises(ValueError):
                self.read(self.row().replace(value,'bad'))
        for bad in ('',self.row()*10000):
            with self.assertRaises(ValueError):
                self.read(bad)

    def test_remove_clock_and_insufficient_phase(self):
        x = [400+(i%96)**2 for i in range(c.N)]
        y = c.adjust(x)
        self.assertEqual(y[:12],[None]*12)
        self.assertEqual(set(y[12:]),{0})
        for i in range(9):
            x[96*i+40] = None
        y = c.adjust(x)
        self.assertIsNone(y[96*20+40])
        self.assertIsNone(y[96*20+52])
        self.assertEqual(y[96*20+53],0)

    def test_same_anchors_at_all_lags(self):
        flow = dict(A=[1]*c.N,B=[1]*c.N)
        flow['A'][400] = flow['B'][1500] = None
        adj = {k:c.adjust(v) for k,v in flow.items()}
        ids = c.anchors(flow,adj,'AB')
        self.assertEqual(ids,[i for i in range(384,2304)
                             if i not in (400,412) and not 1212<=i<=1800])
        self.assertEqual(len(ids),1329)


class Calculation(unittest.TestCase):
    def test_known_delay_and_direct_rescore(self):
        rng = Random(974)
        x = [10000+rng.random()*700 for _ in range(c.N)]
        y = x[-73:]+x[:-73]
        ids = list(range(c.START,c.STOP,3))
        curves = c.curves(x,y,ids)
        for j,curve in enumerate(curves):
            self.assertAlmostEqual(c.peak(curve)['lag'],18.25)
            self.assertEqual(c.peak(curve)['r'],1.)
            take = [i for i in ids if (i-c.START)//480!=j-1]
            for h in (-288,-23,0,3,73,271):
                a,b = [x[i] for i in take],[y[i+h] for i in take]
                ma,mb = sum(a)/len(a),sum(b)/len(b)
                cov = sum((u-ma)*(v-mb) for u,v in zip(a,b))
                corr = cov/math.sqrt(sum((u-ma)**2 for u in a)*sum((v-mb)**2 for v in b))
                self.assertAlmostEqual(corr,curve[h+288],places=9)

    def test_clock_alias_tie_boundary_and_sign(self):
        r = [0.]*577
        r[400] = .60
        r[304] = .55
        self.assertTrue(c.peak(r)['passed'])
        r[304] += .001
        self.assertFalse(c.peak(r)['passed'])
        r[304] = .60
        self.assertEqual(c.peak(r)['status'],'tie')
        for i in (0,60,288,576):
            r = [0.]*577
            r[i] = .99
            self.assertFalse(c.peak(r)['passed'])
        self.assertEqual(c.peak([None]*577)['status'],'constant')

    def test_estimation_without_clipping(self):
        peaks = {p:dict(lag=v,passed=True) for p,v in zip(c.PAIRS,(10,20,10))}
        self.assertEqual(c.locate(peaks)['mile'],112.5)
        self.assertFalse(c.grade(peaks)['beats_midpoint'])
        peaks['AB']['lag'] = -10
        self.assertEqual(c.locate(peaks)['mile'],-112.5)
        peaks['AC']['lag'] = 0
        self.assertIsNone(c.locate(peaks)['mile'])
        self.assertFalse(c.timing(peaks)['passed'])


class Evidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.windows = c.load()
        cls.result = c.summarize(cls.windows)
        cls.all = cls.result['windows']

    def test_sources(self):
        files = []
        for month,record in self.windows.items():
            for key,f in record['files'].items():
                files.append(f)
                self.assertEqual(f['url'],c.url(key,month))
                self.assertEqual(sum(f['slots'].values()),2688)
                self.assertEqual(f['off_grid']+f['slots']['valid'],f['rows'])
                self.assertNotIn('api_key',f['url'])
        self.assertEqual(len({f['sha256'] for f in files}),18)
        self.assertEqual(sum(f['bytes'] for f in files),8709118)
        self.assertEqual(sum(f['rows'] for f in files),48853)
        self.assertEqual(sum(f['off_grid'] for f in files),481)
        self.assertEqual(sum(f['slots']['valid'] for f in files),48372)

    def test_coverage_withheld(self):
        for month,n in [('2019-01',750),('2023-04',1261)]:
            pair = self.windows[month]['pairs']['AB']
            self.assertEqual(pair['n'],n)
            self.assertNotIn('adjusted',pair)
            self.assertIsNone(self.all[month]['adjusted']['mile'])
            self.assertIsNone(self.all[month]['raw']['passed'])
        self.assertIsNone(self.result['primary_passed'])
        self.assertIsNone(self.result['spring_passed'])
        self.assertTrue(self.result['high_shorter'])

    def test_eligible_estimates_and_removals(self):
        for month,ab,ac,bc,mile in [
            ('2019-06',18,42.25,24.25,95.86),('2024-01',18.25,43.25,25.25,94.94),
            ('2024-06',19.5,45.75,26,95.90),('2024-04',19.25,45.25,26,95.72)]:
            adj = self.all[month]['adjusted']
            self.assertEqual([adj['peaks'][p]['lag'] for p in c.PAIRS],[ab,ac,bc])
            self.assertEqual(round(adj['mile'],2),mile)
            self.assertTrue(adj['passed'] and adj['beats_midpoint'])
            self.assertTrue(all(r['passed'] and r['mile']>87 for r in self.all[month]['omit']))
        self.assertEqual([x['peaks']['AC']['lag'] for x in self.all['2023-04']['omit']],
                         [35.75,35.75,40.,35.75])

    def test_alias_controls(self):
        x = self.all['2024-01']
        self.assertTrue(all(not v['passed'] for v in x['raw']['peaks'].values()))
        for name,top,earlier in [('adjusted',.610,.312),('raw',.838,.812)]:
            p = x[name]['peaks']['AC']
            self.assertEqual(round(p['r'],3),top)
            self.assertEqual(round(p['shift']['-24'],3),earlier)

    def test_transfer(self):
        self.assertIsNone(self.all['2023-04']['spring'])
        spring = self.all['2024-04']['spring']
        self.assertTrue(spring['passed'])
        self.assertEqual(round(spring['fixed'],2),19.21)
        self.assertEqual(round(spring['uniform'],2),17.50)
        self.assertEqual(spring['median_error'],1.)
        bad = deepcopy(self.all['2024-04']['adjusted']['peaks'])
        bad['AB']['lag'] = 17
        self.assertFalse(c.timing(bad)['passed'])

    def test_secondary_rule_and_display(self):
        for month,pairs in c.sensitivity().items():
            prediction = c.locate({p:r['peak'] for p,r in pairs.items()})
            self.assertEqual(round(prediction['mile'],2),96.05 if month=='2019-01' else 100)
            self.assertNotIn('AB',self.all[month]['adjusted']['peaks'])
        self.assertEqual(c.chart(),c.display(self.windows))
        for v in c.chart().values():
            for mode in ('raw','adjusted'):
                self.assertEqual(len(v[mode]['curve']),577)


if __name__=='__main__':
    unittest.main()
