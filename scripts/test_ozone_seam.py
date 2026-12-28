"""Offline cross-check of the Nimbus-7 seam and ordering tests. Requires Node 20+."""
import itertools
import json
from pathlib import Path
import re
import subprocess
import unittest

ROOT = Path(__file__).resolve().parents[1]


def run_js(code):
    return subprocess.check_output(['node','--input-type=module','-e',
        """import assert from 'node:assert/strict';
import * as s from './scripts/ozone_seam.mjs';
""" + code],cwd=ROOT,text=True)


def best_two(cost):
    # Independent subset dynamic program. Keep ties and every possible endpoint.
    dp = {(1<<i,i):[0] for i in range(8)}
    for mask in range(1,256):
        for j in range(8):
            sub = mask ^ (1<<j)
            if not sub or sub>mask:
                continue
            scores = (v+cost[i][j] for i in range(8) if sub & (1<<i) for v in dp[sub,i])
            dp[mask,j] = sorted(scores)[:2]
    return sorted(s for j in range(8) for s in dp[255,j])[:2]


def matrix(maps,k):
    return [[sum(abs(x[k]-y[k-1]) for x,y in zip(a,b)) for b in maps] for a in maps]


class Ozone(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.r = json.loads(subprocess.check_output(['node','scripts/ozone_seam.mjs','--full'],cwd=ROOT))
        cls.grids = {}
        for name in ('seam','order'):
            data = json.loads((ROOT/f'data/research/ozone-{name}.json').read_text())
            for year,files in data['maps'].items():
                cls.grids[year] = [[[int(s[i:i+3]) for i in range(0,864,3)] for s in f['band']] for f in files]

    def test_complete_grids(self):
        self.assertEqual(sorted(self.grids),['1984','1987','1990','1992'])
        for grids in self.grids.values():
            self.assertEqual(len(grids),8)
            for g in grids:
                self.assertEqual(len(g),20)
                for row in g:
                    self.assertEqual(len(row),288)
                    self.assertGreater(min(row),0)

    def test_all_daily_comparisons(self):
        for year,r in self.r['scanRuns'].items():
            maps = self.grids[year]
            self.assertEqual(len(r['columns']),288)
            for k,v in enumerate(r['columns']):
                self.assertEqual((k,v['m']),(v['east'],7))
                for i,d in enumerate(v['daily']):
                    pairs = [(a[k-1],a[k],b[k-1],b[k]) for a,b in zip(maps[i],maps[i+1])]
                    self.assertEqual(d,dict(n=20,s2=sum(abs(w-e)+abs(x-y) for w,e,x,y in pairs),
                                           f=sum(abs(e-x) for w,e,x,y in pairs),
                                           r=sum(abs(w-y) for w,e,x,y in pairs)))
                self.assertAlmostEqual(v['score'],sum(d['s2']-2*d['f'] for d in v['daily'])/280)

    def test_location_and_omissions(self):
        for year,r in self.r['scanRuns'].items():
            g = r['grade']
            self.assertTrue(g['pass'])
            self.assertEqual((g['eligible'],g['rank'],g['tied'],g['wrap']['wins']),(288,1,1,7))
            self.assertEqual([x['east'] for x in r['columns'] if x['score']>0],[0])
            self.assertEqual(g['rival']['east'],120 if year=='1987' else 168)
            self.assertEqual(len(g['omit']),7)
            self.assertGreater(min(g['omit']),0)

    def test_all_order_costs_using_subsets(self):
        for year,run in self.r['orderRuns'].items():
            self.assertEqual(len(run['results']),288)
            for k,ref in enumerate(run['results']):
                costs = matrix(self.grids[year],k)
                first,second = best_two(costs)
                truth = sum(costs[i][i+1] for i in range(7))
                self.assertEqual([ref['first'],ref['second'],ref['trueCost']],[v/20 for v in (first,second,truth)])
                self.assertEqual(ref['hit'],first==truth and second>first)
                self.assertEqual(ref['minimum'],20)

    def test_order_ranks(self):
        for year,r in self.r['orderRuns'].items():
            self.assertTrue(r['pass'])
            self.assertEqual((r['eligible'],r['hits']),(287,0))
            w = r['wrap']
            self.assertEqual((w['rank'],w['ties'],w['directed']),(1,1,7))
            self.assertEqual([self.r['mix'][i] for i in w['best']],list(range(8)))
            self.assertEqual((w['first'],w['second']),(50.7,66.1) if year=='1984' else (32.45,65.4))
            costs = matrix(self.grids[year],0)
            values = [sum(costs[a][b] for a,b in zip(path,path[1:]))
                      for path in itertools.permutations(range(8))]
            self.assertEqual(len(values),40320)
            self.assertEqual(sorted(values)[:2],[w['first']*20,w['second']*20])

    def test_greedy_trap(self):
        row = matrix(self.grids['1984'],0)[5]
        self.assertEqual(min((v/20,i+10) for i,v in enumerate(row) if i!=5),(12.25,11))
        self.assertEqual(row[6]/20,16.3)

    def test_missing_support(self):
        run_js("""
const grid = () => Array.from({length:20},()=>Array(288).fill(155));
const a=grid(), b=grid();
for (let i=0;i<8;i++) a[i][287]=0;
assert.equal(s.transition(a,b,0).n,12);
assert.equal(s.transition(a,b,1).n,20);
const strips=s.edges([a,b,b,b,b,b,b,b],0);
assert.equal(s.linkMatrix(strips).minimum,12);
strips[0].W[8]=0;
assert.equal(s.linkMatrix(strips),null);
b[8][0]=0;
assert.equal(s.summarize([s.transition(a,b,0)]).m,0);
""")

    def test_ties_fail(self):
        run_js("""
const a=Array.from({length:20},()=>Array(288).fill(200));
const grids=Array(8).fill(a);
const grade=s.grade(s.scan(grids));
assert.equal(grade.tied,288);
assert.equal(grade.pass,false);
const tie=s.evaluate(s.edges(grids,0),[0,1,2,3,4,5,6,7]);
assert.equal(tie.ties,40320);
assert.equal(tie.hit,false);
""")

    def test_metadata_rejected(self):
        run_js("""
const f=s.load()[0].maps[1987][0];
assert.throws(()=>s.decode(f,1987,11));
assert.throws(()=>s.parse(Buffer.from('partial'),1987,10));
f.band[0]=f.band[0].slice(1);
assert.throws(()=>s.decode(f,1987,10));
f.header[0]=f.header[0].replace('NIMBUS','UNKNOWN');
assert.throws(()=>s.decode(f,1987,10));
""")

    def test_solver_does_not_require_fixed_shuffle(self):
        run_js("""
const maps=s.load()[1].maps[1984].map((f,i)=>s.decode(f,1984,i+10));
for (const perm of [[7,6,5,4,3,2,1,0],[3,4,1,0,6,2,7,5]]) {
  const strips=s.edges(perm.map(i=>maps[i]),0);
  const fit=s.solve(s.linkMatrix(strips).costs);
  assert.deepEqual(fit.best.map(i=>perm[i]),[0,1,2,3,4,5,6,7]);
}
""")

    def test_public_strips(self):
        js = (ROOT/'docs/ozone-seam.js').read_text()
        strips = json.loads(re.search(r'const samples = (.*);',js)[1])
        self.assertEqual(json.loads(re.search(r'const dates = (.*);',js)[1]),[v+10 for v in self.r['mix']])
        for year in ['1984','1990']:
            for i,k in enumerate(self.r['mix']):
                grid = self.grids[year][k]
                self.assertEqual(strips[year][i],dict(W=[v[-1] for v in grid],E=[v[0] for v in grid]))
        html = (ROOT/'docs/ozone-seam.html').read_text()
        self.assertIn('role="status"',html)
        self.assertNotRegex(html,r'<img|<iframe|data:image')
        for score in ('50.70','66.10','32.45','65.40','27.78','6.41','41.11','24.50','7.02','36.67'):
            self.assertIn(f'<td>{score}</td>',html)


if __name__=='__main__':
    unittest.main()
