"""Offline checks for the Lake Superior historical prediction and nodal follow-up."""
from copy import deepcopy
from datetime import date
import json
import math
import unittest

import superior_tide as t


def orthogonal(m):
    # Remove the cosine projection from the sine column before solving.
    p = m['cs']/m['cc']
    b = (m['sy']-p*m['cy'])/(m['ss']-p*m['cs'])
    return (m['cy']/m['cc']-p*b, b)


class Measurements(unittest.TestCase):
    def setUp(self):
        self.code = '9099064'
        name, lat, lon = t.STATIONS[self.code]
        self.meta = dict(id=self.code, name=name, lat=lat, lon=lon)
        self.rows = [dict(t=f'2018-01-01 {h:02}:00', v='183.123', f='0,0') for h in range(24)]

    def parse(self):
        raw = json.dumps(dict(metadata=self.meta, data=self.rows)).encode()
        return t.parse(raw, self.code, 2018)

    def test_incomplete_day(self):
        receipt, w = self.parse()
        self.assertEqual(w[0], 183123)
        self.assertEqual(receipt['slots'], dict(valid=24, missing=8736))
        self.assertEqual(len(t.paired(w,w,2018)), 1)
        self.rows[1]['f'] = '0,1'
        self.rows[2]['f'] = '1,0'
        self.rows[3]['v'] = ''
        self.rows[-1] = self.rows[5].copy()
        receipt, e = self.parse()
        self.assertEqual(receipt['slots'], dict(valid=19, flag_or_empty=3, duplicate=1, missing=8737))
        for h in (1,2,3,5,23):
            self.assertIsNone(e[h])
            altered = w.copy()
            altered[h] = e[h]
            self.assertEqual(t.paired(w,altered,2018), [])
            self.assertEqual(t.paired(altered,w,2018), [])

    def test_invalid_source(self):
        for key, value in [('f','0,2'), ('t','2019-01-01 00:00'), ('v','183123'),
                           ('t','2018-02-01 12:30'), ('v','183.0001')]:
            saved = self.rows[0][key]
            self.rows[0][key] = value
            with self.assertRaises(ValueError):
                self.parse()
            self.rows[0][key] = saved
        self.meta['id'] = '9099004'
        with self.assertRaises(ValueError):
            self.parse()

    def test_reset_against_direct_clock(self):
        self.assertEqual((date(2023,1,1)-t.EPOCH).days*24, 43824)
        self.assertAlmostEqual(t.SHIFT, 43824*28.9841042 % 360)
        ab = [7.,-3.]
        def prediction(i):
            angle = math.radians(i*t.M2)
            return ab[0]*math.cos(angle) + ab[1]*math.sin(angle)
        y = t.center([prediction(h)+100 for h in range(24)])
        m = t.products([(date(2023,1,1),y)], t.M2)
        self.assertAlmostEqual(t.skill(m,t.reset(ab)), 1., places=7)
        observed = t.center([prediction(h+43824) for h in range(24)])
        direct = 1-sum((p-v)**2 for p,v in zip(observed,y))/sum(v*v for v in y)
        self.assertAlmostEqual(t.skill(m,ab), direct, places=7)
        self.assertLess(direct, 0)

    def test_wrap_and_degenerate(self):
        self.assertAlmostEqual(t.separation([1,.01],[1,-.01]), 1.1458774, places=6)
        m = t.products([],t.M2)
        self.assertIsNone(t.skill(m,[0,0]))
        with self.assertRaises(ValueError):
            t.fit(m)


class Receipts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.a, cls.b, nodes = t.load()
        cls.years = nodes['years']
        cls.results = {k:t.analyze(cls.a['pairs'][k],cls.b['pairs'][k]) for k in t.PAIRS}

    def test_pinned_sources(self):
        sources = {str(x['year']):x for x in [self.a,self.b]}
        sources.update(self.years)
        hashes = set()
        size = invalid = 0
        for year,r in sources.items():
            for code,file in r['files'].items():
                self.assertEqual(file['url'], t.url(code,int(year)))
                self.assertEqual(sum(file['slots'].values()),8760)
                invalid += 8760-file['slots']['valid']
                size += file['bytes']
                hashes.add(file['sha256'])
        self.assertEqual((len(hashes), size, invalid), (16,8897634,178))
        with self.assertRaises(ValueError):
            t.verify(dict(sha256='changed'), dict(sha256='pinned'))

    def test_months_and_shores(self):
        for x in [self.a,self.b]:
            for k,r in x['pairs'].items():
                self.assertEqual((r['west'],r['east']),t.PAIRS[k])
                self.check_months(r,r['grid'],['lunar'])
                a,b = [orthogonal(r['shores'][i]) for i in t.PAIRS[k]]
                for west,east,delta in zip(a,b,orthogonal(r['grid']['lunar'])):
                    self.assertAlmostEqual(west-east,delta,places=8)
        for y in self.years.values():
            self.check_months(y,y,['lunar','solar'])

    def check_months(self,r,total,terms):
        self.assertEqual(r['n'],sum(m['n'] for m in r['months']))
        for i,m in enumerate(r['months'],1):
            self.assertEqual(m['n'],len({date(2018,i,d) for d in m['days']}))
        for term in terms:
            for k,v in total[term].items():
                self.assertAlmostEqual(sum(m[term][k] for m in r['months']), v, delta=1e-5)

    def test_frozen_models(self):
        self.assertEqual(len(t.SPEED),22)
        for k,r in self.a['pairs'].items():
            self.assertNotIn('frozen',self.b['pairs'][k])
            for key in t.SPEED:
                for v,w in zip(r['frozen'][key],orthogonal(r['grid'][key])):
                    self.assertAlmostEqual(v,w,places=9)
        bad = deepcopy(self.a['pairs']['ends'])
        bad['frozen']['lunar'][0] += .01
        with self.assertRaises(ValueError):
            t.analyze(bad,self.b['pairs']['ends'])

    def test_scores(self):
        for k,n,score,solar,reset,gap in [
            ('ends',(348,355),.110848736,.020998754,-.236642910,1.706047),
            ('inner',(359,359),.084960896,.019930374,-.183576314,1.886337)]:
            r = self.results[k]
            self.assertEqual(tuple(x['pairs'][k]['n'] for x in [self.a,self.b]),n)
            self.assertTrue(r['passed'] and r['opposed'])
            self.assertEqual((r['best_control'],r['wins'],len(r['scores'])),('solar',12,23))
            self.assertAlmostEqual(r['phase_gap'],gap,places=5)
            for label,v in zip(['lunar','solar','reset'],[score,solar,reset]):
                self.assertAlmostEqual(r['scores'][label],v,places=8)
            self.assertGreater(min(r['omit_month']),.08)
            months = self.b['pairs'][k]['months']
            weighted = [m['lunar']['yy'] for m in months]
            for i,g in enumerate(r['omit_month']):
                keep = [j for j in range(12) if i!=j]
                self.assertAlmostEqual(g,sum(weighted[j]*r['monthly'][j] for j in keep)/
                                       sum(weighted[j] for j in keep),places=8)

    def test_failure_paths(self):
        a,b = self.a['pairs']['ends'],deepcopy(self.b['pairs']['ends'])
        b['n'] = 299
        self.assertFalse(t.analyze(a,b)['passed'])
        b['n'] = 355
        for m in b['months'][:4]:
            m['lunar']['cy'] = m['lunar']['sy'] = 0
        r = t.analyze(a,b)
        self.assertEqual(r['wins'],8)
        self.assertFalse(r['passed'])
        b['grid']['solar']['cy'] *= 100
        b['grid']['solar']['sy'] *= 100
        self.assertFalse(t.analyze(a,b)['gates']['controls'])

    def test_chart(self):
        chart = t.chart()
        bins = {k:r['bins'] for k,r in chart['pairs'].items()}
        self.assertEqual(chart,t.display(self.a,self.b,bins))
        for k,rows in bins.items():
            self.assertEqual(len(rows),24)
            self.assertEqual(sum(x['n'] for x in rows),self.b['pairs'][k]['n']*24)
            for col in ('c','s','y'):
                self.assertAlmostEqual(sum(x[col]*x['n'] for x in rows),0,delta=1e-5)

    def test_two_predictions(self):
        result = t.compare(self.years)
        self.assertTrue(result['passed'])
        self.assertAlmostEqual(result['solar_mean'],-.31125724)
        self.assertAlmostEqual(result['lunar_mean'],1.58318465)
        first,second = result['pairs']
        self.assertAlmostEqual(first['common_ratio'],1.03566823)
        self.assertAlmostEqual(second['common_ratio'],1.03988367)
        midpoint = (1+1.038/.963)/2
        self.assertLess(first['common_ratio'],midpoint)
        self.assertGreater(second['common_ratio'],midpoint)
        for r,n,d,common in zip(result['pairs'],[360,355],[1.409416,1.756953],[1.190681,1.350639]):
            self.assertTrue(r['closer'])
            self.assertAlmostEqual(r['delta'],d,places=5)
            self.assertAlmostEqual(r['common_delta'],common,places=5)
            a,b = [self.years[y] for y in r['years']]
            overlap = sum(len(set(x['days']) & set(y['days'])) for x,y in zip(a['months'],b['months']))
            self.assertEqual((overlap,r['common_days']),(n,n))
            for i,x in enumerate(r['omit']):
                def refit(year):
                    m = {k:sum(row['lunar'][k] for j,row in enumerate(year['months']) if j!=i)
                         for k in t.METRICS}
                    return math.hypot(*orthogonal(m))
                self.assertAlmostEqual(x,refit(a)-refit(b),places=7)
                self.assertGreater(x,0)

    def test_ineligible_or_wrong_direction(self):
        years = deepcopy(self.years)
        years['1997']['months'][1]['n'] = 17
        self.assertIsNone(t.compare(years)['passed'])
        years = dict(self.years)
        years['2015'],years['2025'] = years['2025'],years['2015']
        self.assertFalse(t.compare(years)['passed'])


if __name__ == '__main__':
    unittest.main()
