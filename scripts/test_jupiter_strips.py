"""Independent count and alignment checks on derived Jupiter positions."""
from collections import Counter
from datetime import date
import json
import re
import unittest

import jupiter_strips as j


def alignments(observed, model):
    """Minimum cost and number of paths by dynamic programming, allowing skipped dates."""
    # Each state is the number of observations placed after reading a prefix of sky.
    previous = {0:(0,1)}
    for y in model:
        after = previous.copy()
        for used,(score,ways) in previous.items():
            if used==len(observed):
                continue
            loss = sum(abs(int(a)-int(b)) for a,b in zip(observed[used],y))
            old,count = after.get(used+1,(999,0))
            if score+loss<=old:
                after[used+1] = score+loss, ways+(count if score+loss==old else 0)
        previous = after
    return previous[len(observed)]


class Jupiter(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d,cls.model = j.load()
        cls.results = j.results(cls.d,cls.model)
        cls.strips = cls.d['strips']
        cls.sky = list(map(j.visible,cls.model['grids']['18']))

    def test_dates_and_counts(self):
        self.assertEqual((j.N,len(j.DAYS)),(91,107))
        self.assertEqual(j.DAYS[90],date(1610,3,1))
        self.assertEqual(j.DAYS[-1],date(1610,3,17))
        for strip,gaps in zip(self.strips,[[9,14,20],[5,14]]):
            counts = strip['counts']
            self.assertEqual(len(counts),17)
            self.assertEqual([date.fromisoformat(strip['start']).day+i for i,x in enumerate(counts)
                              if x=='-'],gaps)
            for v in counts:
                if v!='-':
                    self.assertRegex(v,r'^[0-4]{2}$')
                    self.assertLessEqual(sum(map(int,v)),4)

    def test_source_sizes(self):
        files = self.model['horizons']
        self.assertEqual(set(files),{'Jupiter',*j.MOONS})
        self.assertEqual(sum(r['bytes'] for r in files.values()),78228)
        self.assertEqual(len({r['block_sha256'] for r in files.values()}),5)
        for rows in self.model['grids'].values():
            self.assertEqual(len(rows),107)
            self.assertTrue(all(len(r)==4 and max(map(abs,r))<28 for r in rows))

    def test_merging_and_sign(self):
        self.assertEqual(j.visible([2,3,-2,-1.999]),'21')
        self.assertEqual(j.visible([-3,-3.9,-4.1,1.6]),'01')
        self.assertEqual(j.visible([3,3.9,4.1,-1.6],1,0),'31')
        self.assertEqual(j.distance('31','13'),4)
        self.assertEqual(j.distance('31','13',True),0)
        for row in self.model['grids']['18']:
            self.assertEqual(j.visible(row),j.visible([-x for x in row])[::-1])

    def test_orientation_and_ranking(self):
        for strip in self.strips:
            got = dict(j.contest(strip['counts'],self.sky))
            self.assertEqual(len(got),364)
            for (start,mode),costs in got.items():
                log = strip['counts'].copy()
                if mode in ('reverse','both'):
                    log.reverse()
                if mode in ('mirror','both'):
                    log = [v[::-1] for v in log]
                pairs = [(u,v) for u,v in zip(log,self.sky[start:]) if u!='-']
                expected = sum(abs(ord(a)-ord(b)) for u,v in pairs for a,b in zip(u,v))
                self.assertEqual(sum(costs.values()),expected)
                self.assertEqual(len(costs),len(pairs))

    def test_true_and_wrong_starts(self):
        a,b = self.results['scores']['18']
        for r,error,exact,start,wrong in [(a,7,8,'01-07','02-21'),(b,10,7,'02-01','01-27')]:
            self.assertTrue(r['passed'])
            self.assertEqual((r['error'],r['exact']),(error,exact))
            self.assertEqual(r['best'],[error,[['1610-'+start,'forward']]])
            self.assertEqual(r['other_start'],[12,[['1610-'+wrong,'both']]])
            self.assertEqual(r['failed_omission_offsets'],[])

    def test_ties_never_win(self):
        r = j.summarize(self.strips[0],['22']*107)
        self.assertEqual(r['tied'],364)
        self.assertFalse(r['passed'])
        with self.assertRaises(ValueError):
            j.summarize(dict(start='1610-01-07',counts=['-']*10+['12']*7),self.sky)

    def test_negative_controls(self):
        a,b = self.results['scores']['18']
        self.assertEqual([a['ideal'],b['ideal']],[12,15])
        self.assertEqual([(r['total_only']['rank'],r['total_only']['tied']) for r in [a,b]],
                         [(1,3),(6,4)])
        self.assertEqual(a['neighbors']+b['neighbors'],[[36,28,36],[31,25,36],[33,28,32],[34,30,35]])
        for left,middle,right in a['neighbors']+b['neighbors']:
            self.assertLess(middle,min(left,right))

    def test_hour_and_engine(self):
        scores = self.results['scores']
        self.assertEqual(scores['18'],scores['JPL'])
        self.assertEqual(self.results['crosscheck']['disagreements'],0)
        self.assertAlmostEqual(self.results['crosscheck']['max_radii'],.043802)
        self.assertEqual(scores['17'][1]['failed_omission_offsets'],[1,6,7,9])
        for hour in ('17','19'):
            for r in scores[hour]:
                self.assertEqual((r['rank'],r['tied']),(1,1))

    def test_gap_search_against_independent_dp(self):
        for strip,got in zip(self.strips,self.results['gaps']):
            log = [x for x in strip['counts'] if x!='-']
            fits = {}
            for i in range(91):
                for mode in j.MODES:
                    obs = log[::-1] if mode in ('reverse','both') else log
                    if mode in ('mirror','both'):
                        obs = [x[::-1] for x in obs]
                    fits[str(j.DAYS[i]),mode] = alignments(obs,self.sky[i:i+17])
            low = min(score for score,n in fits.values())
            winners = {k:n for k,(score,n) in fits.items() if score==low}
            self.assertEqual(low,got['minimum'])
            self.assertEqual(winners,Counter((r['start'],r['mode']) for r in got['optimal']))

    def test_lost_blanks(self):
        a,b = self.results['gaps']
        self.assertEqual([(r['attempts'],r['better'],r['equal']) for r in (a,b)],
                         [(247520,2,8),(49504,0,2)])
        self.assertEqual(sorted(x['gaps'] for x in a['optimal']),[[6,8,13],[6,8,14]])
        self.assertEqual(sorted(x['gaps'] for x in b['optimal']),[[5,12],[5,14]])

    def test_ambiguous_west_count(self):
        for code,cost in [('12',8),('13',7)]:
            log = self.strips[0]['counts'].copy()
            log[13] = code
            result = j.summarize(dict(start='1610-01-07',counts=log),self.sky)
            self.assertEqual(result['error'],cost)
            self.assertTrue(result['passed'])

    def test_single_point_and_february_doubt(self):
        a,b = self.results['exploratory_changes']
        self.assertEqual(a,dict(trials=44,exceptions=[]))
        self.assertEqual((b['trials'],len(b['exceptions'])),(50,7))
        self.assertTrue(all(len(r['winners'])==2 for r in b['exceptions']))
        extra, = [r for r in b['exceptions'] if r['offset']==7 and r['replacement']=='40']
        self.assertEqual(extra['minimum'],11)
        self.assertEqual(extra['winners'],[['1610-02-01','forward'],['1610-01-27','both']])

    def test_display(self):
        page = (j.DATA.parents[1]/'docs/jupiter-strips.html').read_text()
        embedded = json.loads(re.search(r'id="ledger">(.+?)</script>',page)[1])
        self.assertEqual(embedded,dict(strips=[s['counts'] for s in self.strips],sky=self.sky))


if __name__=='__main__':
    unittest.main()
