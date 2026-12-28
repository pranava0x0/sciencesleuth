"""Science Sleuth. No network or private inputs required."""
from collections import Counter
from copy import deepcopy
import json
import math
import re
from statistics import median
import unittest
from unittest.mock import patch

import solar_regions as s


def example():
    return b""":Product: 1001SRS.txt
:Issued: 2014 Oct 01 0030 UTC
Report compiled from data received at SWO on 30 Sep
I. Regions with Sunspots. Locations Valid at 30/2400Z
Nmbr Location Lo Area Z LL NN Mag Type
0003 S11E01 003 0100 Abc 01 01 Alpha
0004 N03W93 021 0100 Abc 01 01 Alpha
IA. H-alpha Plages without Spots.
0005 S02E08 100
II. Regions Due to Return
0007 N05 010
"""


class Boundaries(unittest.TestCase):
    def test_section_dates_signs_and_leading_zero(self):
        self.assertEqual(s.parse(example(),1),[['0003',-11,-1,3],['0004',3,93,21]])
        self.assertEqual(s.record(1,example())['valid_at_2400'],'2014-09-30')

    def test_bad_sources_stop(self):
        for a,b in [(b'30/2400Z',b'01/2400Z'),(b'30 Sep',b'30 Oct'),(b'0004',b'0003'),
                    (b'003 0100',b'361 0100'),(b'II.',b''),(b'IA.',b''),
                    (b'S11E01',b'X11E01'),(b'0030 UTC',b'0031 UTC'),(b' Alpha',b'')]:
            self.assertIn(a,example())
            with self.assertRaises(ValueError):
                s.parse(example().replace(a,b),1)
        for blob in [b'<html>', example()+b' '*s.LIMIT]:
            with self.assertRaises(ValueError):
                s.parse(blob,1)

    def test_reciprocity_and_ties(self):
        self.assertIsNone(s.match([(0,0)],[])[0]['pick'])
        self.assertIsNone(s.match([(0,0)],[(0,12),(0,14)])[0]['pick'])
        self.assertEqual([r['pick'] for r in s.match([(0,0),(0,0)],[(0,13)])],[None,None])
        a,b = s.match([(0,0),(0,5)],[(0,18)])
        self.assertEqual((a['colgap'],a['pick'],b['pick']),(-25,None,0))

    def test_distance_and_two_inclusive_margins(self):
        self.assertEqual(s.match([(0,0)],[(3,17)])[0]['pick'],0)
        self.assertIsNone(s.match([(0,0)],[(1,18)])[0]['pick'])
        for rival,expected in [(3,0),(2,None)]:
            self.assertEqual(s.match([(0,0)],[(0,13),(rival,13)])[0]['pick'],expected)
            self.assertEqual(s.match([(0,0),(rival,0)],[(0,13)])[0]['pick'],expected)
        self.assertIsNone(s.match([(0,88)],[(0,-79)])[0]['pick'])

    def test_wrap_and_strict_threshold(self):
        self.assertEqual(s.residual([359,0,1,3],3),3)
        self.assertEqual(s.residual([359,0,1,358],3),-2)
        checks = s.check_day([[str(i),1,0,v] for i,v in enumerate((359,0,1,358))])
        self.assertFalse(checks[-1]['flag'])
        self.assertTrue(all(t['invariant'] for t in checks))
        self.assertFalse(any(t['tested'] for t in s.check_day([['a',0,0,1]]*3)))

    def test_matcher_does_not_use_ids_order_or_longitude(self):
        rows = json.loads(s.LEDGER.read_bytes())['daily']
        days = {i:r['rows'] for i,r in enumerate(rows,1)}
        altered = {d:[[str(i),a,b,0] for i,(_,a,b,_) in enumerate(reversed(rr))]
                   for d,rr in days.items()}
        self.assertEqual(s.predict(days)[1],s.predict(altered)[1])


class Archive(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d = json.loads(s.LEDGER.read_bytes())
        cls.summary, cls.logs = s.verify()
        cls.days = {i:day['rows'] for i,day in enumerate(cls.d['daily'],1)}

    def test_earlier_prediction_hashes(self):
        self.assertEqual(self.summary['replay_sha256'],dict(
            predictions='f352e3eff7a754f92524c95532ea0f8abb3acbff60a4ba3a53debb1c9088624d',
            grading='d106171d4ae3f20bc4b51e4c57345b608b8d9d68079e284d4fd90dbad700f9d9',
            meridian='17587177edfcd5f7d42ed883be93e139903d49aa058a8b92f1828383ecfceb5b'))

    def test_coverage_and_failure(self):
        records = deepcopy(self.d['daily'])
        for bad in (records[:-1],records[::-1],records[1:]+[records[-1]]):
            with self.assertRaises(ValueError):
                s.replay(bad)
        records[2]['rows'][1][3] += 1
        with self.assertRaises(ValueError):
            s.replay(records)
        with patch.object(s,'fetch',return_value=b'changed'):
            with self.assertRaises(ValueError):
                s.verify(live=True)

    def test_exhaustive_costs_and_all_removals(self):
        # Recompute every acceptable edge by comparing against all competitors.
        counts = Counter()
        for day,log in self.logs['grading'].items():
            by_id = {v[0]:v[1:3] for v in self.days[day]}
            right = {v[0]:v[1:3] for v in self.days[day+1]}
            a,b = log['left'],log['right']
            self.assertEqual((set(a),set(b)),(set(by_id),set(right)))
            costs = {(i,j):(right[j][0]-by_id[i][0])**2+(right[j][1]-by_id[i][1]-13)**2
                     for i in a for j in b}
            pred = self.logs['predictions'][day]
            for removed,decisions in zip([None]+b,[pred['base']]+pred['removed']):
                candidates = [j for j in b if j!=removed]
                counts['removed' if removed else 'base'] += len(a)*len(candidates)
                if removed in a:
                    counts['alternatives'] += len(candidates)
                    counts['deprived_cells'] += len(a)*len(candidates)
                for i,row in zip(a,decisions):
                    if not removed and i not in b:
                        counts['absent'] += len(b)
                    eligible = [j for j in candidates if costs[i,j]<=25 and
                                all(costs[k,j]>=costs[i,j]+9 for k in a if k!=i) and
                                all(costs[i,k]>=costs[i,j]+9 for k in candidates if k!=j)]
                    self.assertEqual([] if row['pick'] is None else [candidates[row['pick']]],eligible)
        self.assertEqual(counts,dict(base=502,removed=2882,alternatives=370,deprived_cells=2566,absent=62))

    def test_counts_and_miss(self):
        c = self.summary['linkage']
        self.assertEqual(tuple(c[k] for k in 'pairs left right entrants present correct missed rejected_orphan rejected_removed'.split()),
                         (15,83,82,12,70,69,1,13,70))
        self.assertTrue(self.summary['passed'])
        for key in ('wrong','false_orphan','false_removed'):
            self.assertFalse(s.passed({**c,key:1}))
        pairs = [r for g in self.logs['grading'].values() for r in g['results'] if r['available']]
        freq = Counter(r['id'] for r in pairs)
        self.assertEqual((len(freq),sum(freq.values()),max(freq.values())),(24,70,6))
        self.assertEqual(Counter(freq.values()),{1:7,2:3,3:6,4:4,5:1,6:3})
        miss, = [r for r in pairs if r['pick'] is None]
        self.assertEqual((miss['id'],miss['cost'],miss['why']),('2184',117,['distance']))
        self.assertEqual(self.logs['grading'][7]['right'][miss['top']],'2184')
        self.assertEqual((miss['rowgap'],miss['colgap']),(904,28))

    def test_independent_circular_differences(self):
        # Pairwise angular differences avoid the scorer's first-neighbor anchor.
        flagged, excluded, sizes = [], [], Counter()
        for day, rows in self.days.items():
            by_id = {r['id']:r for r in self.logs['meridian'][day]}
            for k,lat,west,lo in rows:
                item = by_id[k]
                if len(rows)<4:
                    self.assertFalse(item['tested'])
                    excluded.append(day)
                    continue
                for own,others,field in [(0,0,'residual'),(15,0,'inject'),(15,15,'common')]:
                    expected = median(math.remainder(lo-west+own-L+W-others,360)
                                      for j,_,W,L in rows if j!=k)
                    self.assertEqual(item[field],expected)
                sizes[item['residual']] += 1
                if item['flag']:
                    flagged.append((day,k,item['residual']))
        self.assertEqual(flagged,[(3,'2173',5)])
        self.assertEqual((len(excluded),set(excluded)),(14,{12,13,14,18,19}))
        self.assertEqual(sizes,{0:110,-1:19,1:15,-.5:3,-2:1,2:1,-1.5:1,5:1})
        self.assertTrue(self.summary['controls_passed'])
        self.assertEqual(self.summary['meridian'],dict(rows=165,tested=151,flags=1,detected=151,
                         invariant=151,untested_issue_days=[12,13,14,18,19]))

    def test_public_page_and_sources(self):
        page = (s.ROOT/'docs/solar-regions.html').read_text()
        report = s.LEDGER.with_suffix('.md').read_text()
        fields = re.findall(r'data-group="(\d+)" data-lo="(\d+)" data-west="(-?\d+)"',page)
        self.assertEqual(fields,[(k,str(lo),str(w)) for k,_,w,lo in self.days[3]])
        for k,_,w,lo in self.days[3]:
            equation = f'{lo} {"−" if w>0 else "+"} {abs(w)}'
            self.assertIn(equation,page)
            self.assertIn(equation,report)
        for entry in self.d['weekly']+[self.d['daily'][i] for i in (2,6,7)]:
            self.assertIn(entry['url'],page)
            self.assertIn(entry['url'],report)
        for day in s.STARTS:
            a,b = self.days[day],self.days[day+1]
            n = len({v[0] for v in a}&{v[0] for v in b})
            cells = [f'{day}–{day+1}',len(a),len(b),len(a)*len(b),n,n-(day==7),len(a)-n,len(b)-n,n*(len(b)-1)]
            self.assertIn('| '+' | '.join(map(str,cells))+' |',report)
        for name in ['index.html','navigation.js','contributions.html','data/contributions.json']:
            self.assertIn('solar-regions.html',(s.ROOT/'docs'/name).read_text())
        self.assertNotRegex(page,r'<(?:img|iframe)|data:image|mailto:|tel:')


if __name__=='__main__':
    unittest.main()
