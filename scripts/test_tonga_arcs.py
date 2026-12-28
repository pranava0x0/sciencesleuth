"""No network. Independently calculate the arrival grid, masks and peaks."""
from math import radians, sin, cos, asin, sqrt, pi
import json
import re
from statistics import median
import unittest

import tonga_arcs as study


def travel(position):
    a, b = map(radians, position)
    c, d = map(radians, (-20.546, -175.390))
    x = sin((a-c)/2)**2 + cos(a)*cos(c)*sin((b-d)/2)**2
    return 2*6371000*asin(sqrt(x))/315


class TestArcs(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.s = study.load()['stations']
        cls.coast = study.coast_load()['stations']
        cls.short = study.analyze(cls.s, 'short')
        cls.long = study.analyze(cls.s, 'long')

    def test_identity(self):
        old = json.loads((study.DATA/'ice-barometers.json').read_text())['rows']
        self.assertEqual(set(self.s), set(study.CODES))
        self.assertEqual(len({r['url'] for r in self.s.values()}), 15)
        self.assertEqual(sum(r['bytes'] for r in self.s.values()), 4153230)
        for k, r in self.s.items():
            self.assertEqual(old[k]['read'],160)
            for field in ['url','name','doi','position','bytes']:
                self.assertEqual(old[k][field],r[field])
            self.assertTrue(r['url'].endswith('10min-'+k+'202201q10.txt'))
            self.assertEqual(len(r['contrast']),4464)
            self.assertEqual(sum(r['slots'].values()),4464)

    def test_search_independent(self):
        for result, route, half in [(self.short,'short',4),(self.long,'long',9)]:
            path = {k:travel(r['position']) for k,r in self.s.items()}
            if route=='long':
                path = {k:2*pi*6371000/315-v for k,v in path.items()}
            flat = sum(path.values())/15
            for day in range(1,30):
                keep = {}
                for k,seconds in path.items():
                    times = [seconds,flat,2*flat-seconds]
                    base = (day-1)*144+26.9
                    centers = [int(base+x/600+.5) for x in times]
                    traces = [[self.s[k]['contrast'][i+h] for h in range(-half,half+1)]
                              for i in centers]
                    if all(None not in seq for seq in traces):
                        keep[k] = traces
                ok = (len(keep)>=8 and len(set(keep)&set(study.NEAR))>=2
                      and len(set(keep)&set(study.FAR))>=2)
                self.assertEqual(ok,day in result['rows'])
                if not ok:
                    self.assertEqual(set(keep),set(result['excluded'][day]))
                    continue
                row = result['rows'][day]
                self.assertEqual(set(row['keys']),set(keep))
                for j,key in enumerate(['path','flat','reverse']):
                    profile = [median(t[j][h] for t in keep.values())/20 for h in range(2*half+1)]
                    best = max(profile)
                    self.assertEqual(best,row[key]['peak'])
                    self.assertEqual([(h-half)*10 for h,x in enumerate(profile) if x==best],
                                     row[key]['offsets'])

    def test_primary(self):
        r = self.short
        self.assertTrue(r['summary']['pass'])
        self.assertEqual([11,12,18,25,27],list(r['excluded']))
        self.assertEqual(r['summary']['best_other'],.10)
        x = r['rows'][15]
        self.assertEqual(len(x['keys']),10)
        self.assertEqual(x['path'],dict(peak=.55,offsets=[0],positive=[9]))
        for key,shift in [('flat',30),('reverse',-30)]:
            self.assertEqual(x[key]['peak'],.175)
            self.assertEqual(x[key]['offsets'],[shift])

    def test_no_two_route_claim(self):
        self.assertNotIn('jan15_by_rule', self.long['summary'])
        self.assertFalse(self.long['summary']['pass'])
        self.assertEqual(len(self.long['rows']),12)
        self.assertNotIn(15,self.long['rows'])
        keys = self.long['excluded'][15]
        self.assertEqual(len(keys),8)
        self.assertEqual(set(keys)&set(study.NEAR),{'lr2'})

    def test_control_rankings_and_threshold(self):
        self.assertEqual(len(self.short['rows']),24)
        for model,peak,count in [('path',.55,9),('flat',.175,7),('reverse',.175,6)]:
            values = {day:x[model]['peak'] for day,x in self.short['rows'].items()}
            self.assertEqual([day for day,v in values.items() if v==max(values.values())],[15])
            self.assertEqual(self.short['rows'][15][model]['positive'],[count])
            self.assertEqual(self.short['summary']['jan15_by_rule'][model],
                             dict(peak=peak,best_other=.1,rank=1,tied_others=0,
                                  at_least_030_hpa=model=='path'))
        altered = self.short['rows'].copy()
        altered[1] = altered[15]
        for rule in study.summarize(altered)['jan15_by_rule'].values():
            self.assertEqual(rule['tied_others'],1)

    def test_date_pair_and_station_counts(self):
        self.assertEqual((len(self.s),len(self.coast)),(15,3))
        self.assertEqual(self.short['post_hoc_date_pairs'],17)
        sizes = []
        for day,pair in self.short['paired'].items():
            self.assertNotEqual(day,15)
            shared = set(self.short['rows'][15]['keys']) & set(self.short['rows'][day]['keys'])
            self.assertEqual(shared,set(pair['keys']))
            sizes.append(len(shared))
        self.assertEqual(sorted(sizes),[8]*7+[9]*7+[10]*3)
        self.assertEqual(sum(r['bytes'] for r in self.coast.values()),187170)

    def test_diagnostics(self):
        for result,n in [(self.short,3),(self.long,2)]:
            self.assertEqual(len(result['fixed']['keys']),n)
            self.assertIsNone(result['fixed']['summary'])
        for drop,peak in [('without_far',1),('without_near',.5)]:
            x = self.short[drop]['scores']
            self.assertEqual(x['path']['peak'],peak)
            self.assertGreater(peak,max(x['reverse']['peak'],x['flat']['peak']))
        self.assertEqual(len(self.short['paired']),17)
        for pair in self.short['paired'].values():
            a,b = pair['peaks']
            self.assertGreater(a,b)

    def test_missing_duplicate_and_linear_trend(self):
        def sample(i,value):
            return f'2022 1 1 1 {i//6:02}{i%6}0 0 {value:.1f} 0 0 0 0\n'
        start = 'header\nposition\n'
        base = start+''.join(sample(i,900+i) for i in range(7))
        self.assertEqual(study.pressure(base.encode())[1][3],0)
        for text in [base+sample(6,906),base.replace('900.0','444.0'),
                     base.replace(sample(3,903),'')]:
            self.assertIsNone(study.pressure(text.encode())[1][3])
        with self.assertRaises(ValueError):
            study.pressure((start+sample(144,900)).encode())

    def test_common_mask(self):
        ticks = {k:[20,30,40] for k in study.CODES}
        rows = {k:dict(contrast=[1]*50) for k in ticks}
        rows['cdn']['contrast'][44] = None
        scans = study.align(rows,ticks,1,4)
        self.assertNotIn('cdn',scans)
        self.assertEqual(len(scans),14)
        self.assertEqual(len(study.score(scans,scans)['path']['offsets']),9)

    def test_ties_and_failed_agreement(self):
        rows = self.short['rows'].copy()
        rows[1] = rows[15]
        self.assertFalse(study.summarize(rows)['pass'])
        rows = self.short['rows'].copy()
        rows[15] = dict(rows[15],path=dict(peak=.55,positive=[9,6],offsets=[0,10]))
        self.assertFalse(study.summarize(rows)['pass'])

    def test_coastal_replay(self):
        for k,minute,shift,peaks in [
                ('1612340',534,6,[.30,.05,1.30,.15,.10]),
                ('9414290',720,-6,[.05,.10,1,.05,0]),
                ('9455920',768,-6,[.20,.50,1.30,.10,.15])]:
            row = self.coast[k]
            self.assertEqual(round((269*60+travel(row['position']))/360)*6,minute)
            p = row['pressure']
            self.assertEqual(len(p),1200)
            for i,value in enumerate(peaks):
                center = i*240+minute//6
                self.assertEqual(max(p[j]-(p[j-5]+p[j+5])/2
                                     for j in range(center-3,center+4))/10,value)
            result = study.coast_score(row)
            self.assertTrue(result['pass'])
            self.assertEqual([d['peak'] for d in result['days'].values()],peaks)
            self.assertEqual(result['days'][15]['offsets'],[shift])

    def test_coastal_missing_flags_and_duplicate(self):
        row = dict(t='2022-01-13 00:00',v='999.1',f='0,0,0')
        for records in [[],[row,row],[dict(row,f='0,0,1')],[dict(row,v='')]]:
            self.assertIsNone(study.coastal_series(records)[0])
        bad = dict(self.coast['1612340'])
        bad['pressure'] = bad['pressure'][:]
        bad['pressure'][89] = None
        self.assertFalse(study.coast_score(bad)['pass'])

    def test_chart_and_sources(self):
        page = (study.ROOT/'docs/tonga-arcs.html').read_text()
        self.assertEqual(re.search('id="observations">(.+?)</script>',page)[1],
                         study.interactive(self.s))
        for x in ['0.550 hPa','0.175 hPa','two-route test failed','24 dates','12 of 29']:
            self.assertIn(x,page)
        for k in self.coast:
            self.assertIn('id='+k,page)
        self.assertEqual(page.count('<td>1 of 24</td>'),3)
        report = (study.DATA/'tonga-arcs.md').read_text()
        for source in ('10.1590/0001-3765202420240556','10.3389/feart.2022.931545',
                       '10.1029/2023JD039329','Pago Pago','04:14:45','04:29','05:14',
                       'creativecommons.org/licenses/by/4.0','tidesandcurrents.noaa.gov/disclaimers'):
            for text in (report,page):
                self.assertIn(source,text)
        for name in ('tonga-arcs.html','contributions.html','data/contributions.json'):
            self.assertIn('All three timing rules ranked January 15 first',
                          (study.ROOT/'docs'/name).read_text())


if __name__=='__main__':
    unittest.main()
