"""Offline independent geometry, pressure, eligibility and UI checks. Requires Node 20+."""
import itertools
import json
from math import atan2, cos, hypot, radians, sin, sqrt
from pathlib import Path
import re
from statistics import mean
import subprocess
import unittest

ROOT = Path(__file__).resolve().parents[1]
ARCHIVE = ROOT/'data/research'
TARGETS = ['wtl','wdb','wfd','wti','vto']
AREAS = {'North':['mla','pos'],'McMurdo':['fer','lda'],'Shelf':['gil','ema']}
REFS = sum(AREAS.values(),[])


def js(test):
    subprocess.run(['node','--input-type=module','-e',"""
import assert from 'node:assert/strict';
import * as s from './scripts/ice_barometers.mjs';
"""+test],cwd=ROOT,check=True)


def distance(p,q):
    a,b,c,d = map(radians,(*p,*q))
    east = cos(c)*sin(d-b)
    north = cos(a)*sin(c)-sin(a)*cos(c)*cos(d-b)
    up = sin(a)*sin(c)+cos(a)*cos(c)*cos(d-b)
    return 6371*atan2(hypot(north,east),up)


def correlation(pairs):
    if len(pairs)<40:
        return None
    x,y = zip(*pairs)
    n = len(x)
    dx = n*sum(v*v for v in x)-sum(x)**2
    dy = n*sum(v*v for v in y)-sum(y)**2
    if dx<=0 or dy<=0:
        return None
    return (n*sum(a*b for a,b in pairs)-sum(x)*sum(y))/sqrt(dx*dy)


class Barometers(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = json.loads((ARCHIVE/'ice-barometers.json').read_text())['rows']
        cls.others = json.loads((ARCHIVE/'ice-barometers-years.json').read_text())['samples']
        cls.result = json.loads(subprocess.check_output(
            ['node','scripts/ice_barometers.mjs','--full'],cwd=ROOT))

    def test_provenance(self):
        all_rows = {'2022':self.rows,**self.others}
        seen = set()
        for y,rows in all_rows.items():
            for code,r in rows.items():
                self.assertEqual(r['label'],self.rows[code]['name'])
                self.assertTrue(r['url'].endswith('10min-'+code+y+'01q10.txt'))
                self.assertRegex(r['sha256'],'^[0-9a-f]{64}$')
                self.assertNotIn(r['doi'],seen)
                seen.add(r['doi'])
        self.assertEqual(len(seen),70)
        self.assertEqual(len(self.rows),48)
        self.assertEqual(sum(r['read'] for r in self.rows.values()),3051600)
        self.assertEqual({k for k,v in self.rows.items() if 'pressure' in v},set(TARGETS+REFS))
        for k,r in self.rows.items():
            self.assertEqual(r['read'],r['bytes'] if k in TARGETS+REFS else 160)

    def test_geojson_and_header(self):
        for r in self.result['locations']:
            station = self.rows[r['code']]
            self.assertAlmostEqual(r['km'],distance(station['position'],station['geo']),7)
        self.assertEqual(self.result['over50'],5)
        self.assertEqual([r['code'] for r in self.result['locations'][:5]],TARGETS)
        self.assertEqual([round(r['km'],1) for r in self.result['locations'][:6]],
                         [982.4,816.3,805.1,779.4,683.1,44.3])
        self.assertEqual(self.rows['wtl']['geo'],[-84.429,-171.477])
        self.assertEqual(self.rows['wtl']['position'],[-76.14,168.4])

    def test_receipt_scope(self):
        full = [r for r in self.rows.values() if 'pressure' in r]
        self.assertEqual(len(full),11)
        self.assertEqual(sum(r['bytes'] for r in full),3045680)
        self.assertEqual(sum(len(r['pressure']) for r in full),1364)
        self.assertEqual(sum(r['read']==160 for r in self.rows.values())+
                         sum(map(len,self.others.values())),59)

    def test_header_attribution(self):
        page = (ROOT/'docs/ice-barometers.html').read_text()
        entries = json.loads((ROOT/'docs/data/contributions.json').read_text())['records']
        entry, = [x for x in entries if x['id']=='ice-barometers']
        rendered = (ROOT/'docs/contributions.html').read_text()
        for field in ('title','known','work','limit'):
            self.assertIn(entry[field],rendered)
        self.assertIn('January 2022 file header',entry['work'])
        self.assertIn('within 13.5 km',entry['work'])
        self.assertIn('cannot establish instrument movement',entry['limit'])
        self.assertIn('January 2022 header coordinates',page)
        self.assertIn('file header coordinates',re.search(r"get\('plot-desc'\).textContent=.*",page)[0])
        self.assertNotRegex(page+entry['work'],r'Each station stayed|Whitlock and Vito are about|stations? moved')

    def test_proximity(self):
        for field,expected in [('geo',10),('position',3)]:
            gaps = [distance(self.rows[a][field],self.rows[b][field])
                    for a,b in itertools.combinations(TARGETS,2)]
            self.assertEqual(sum(x<=50 for x in gaps),expected)
        self.assertAlmostEqual(max(gaps),345.293605,6)
        self.assertEqual(self.rows['mpt']['geo'],self.rows['mp2']['geo'])
        self.assertEqual(self.rows['mpt']['position'],self.rows['mp2']['position'])

    def test_years(self):
        ctl = self.result['followup']
        self.assertTrue(ctl['pass'])
        self.assertEqual(set(ctl['controls']),set(REFS))
        self.assertEqual(set(ctl['hits']),set(TARGETS))
        for year,rows in self.others.items():
            self.assertEqual(set(rows),set(REFS+TARGETS))
            for k,x in rows.items():
                v = ctl['result'][year][k]
                self.assertAlmostEqual(v['own'],distance(x['position'],self.rows[k]['position']),7)
                self.assertLess(v['own'],13.5)
                self.assertEqual(v['offset']>50,k in TARGETS)
                if k in TARGETS:
                    self.assertEqual(x['geo'],self.rows['wtl']['geo'])
                    self.assertEqual(v['others'],4)
                    self.assertTrue(v['closest'] and not v['tie'])
                    self.assertGreater(v['remote'],680)
                    self.assertEqual(min(TARGETS,key=lambda j:distance(self.rows[k]['position'],rows[j]['position'])),k)

    def test_site_assignments(self):
        for k in TARGETS:
            nearest = min(REFS,key=lambda j:distance(self.rows[k]['position'],self.rows[j]['position']))
            self.assertEqual(nearest,self.result['headers'][k]['code'])
        self.assertEqual(self.result['point']['code'],'ema')
        a,b = self.result['exploratory']['vito']
        self.assertAlmostEqual(a['gil']-a['fer'],.083047,6)
        self.assertLess(b['gil'],b['fer'])
        self.assertEqual(round(a['lat'],2),round(b['lat'],2))
        self.assertAlmostEqual(distance([-76.133,168.383],self.rows['wtl']['position']),.900557,6)

    def test_pressure_independent(self):
        for start,w in zip([0,68],self.result['windows']):
            diff = {}
            for k in TARGETS+REFS:
                p = self.rows[k]['pressure'][start:start+56]
                self.assertEqual(len(p),56)
                diff[k] = {i:round((b-a)*10) for i,(a,b) in enumerate(zip(p,p[1:]))
                           if 444 not in (a,b) and None not in (a,b)}
            common = {i:mean(diff[k][i] for k in REFS) for i in set.intersection(*(set(diff[k]) for k in REFS))}
            self.assertEqual(w['commonCount'],len(common))
            for mode,lag in [('base',0),('later',4),('adjusted',0)]:
                for k,case in w['cases'].items():
                    self.assertEqual(case['copies'],[])
                    for area,refs in AREAS.items():
                        scores = []
                        for j in refs:
                            points = []
                            for i,a in diff[k].items():
                                if i+lag not in diff[j]:
                                    continue
                                b = diff[j][i+lag]
                                if mode=='adjusted':
                                    if i not in common:
                                        continue
                                    a,b = a-common[i],b-common[i]
                                points.append((a,b))
                            value = correlation(points)
                            record = case[mode]['byRef'][j]
                            self.assertEqual(record['n'],len(points))
                            if value is None:
                                self.assertIsNone(record['r'])
                            else:
                                self.assertAlmostEqual(value,record['r'],10)
                                scores.append(value)
                        found = case[mode]['areas'][area]
                        if scores:
                            self.assertAlmostEqual(mean(scores),found,10)
                        else:
                            self.assertIsNone(found)

    def test_failures_preserved(self):
        for i,w in enumerate(self.result['windows']):
            self.assertFalse(w['pass'])
            self.assertEqual(w['hits'],[['wdb'],['wfd']][i])
            self.assertEqual(w['catalogHits'],[])
            self.assertEqual(len(w['joint']),3-i)
            self.assertEqual(len(w['adjustedHits']),3-i)
            choices = [v['base']['winner'] for v in w['cases'].values()]
            self.assertEqual(choices.count(None),2)
            self.assertEqual(choices.count('McMurdo'),3)

    def test_synthetic_missing_and_eligibility(self):
        js(r"""
assert.deepEqual(s.changes([900,901,444,902,904,null,905,'duplicate',906]),
                 [10,null,null,20,null,null,null,null]);
const a=Array.from({length:40},(_,i)=>i);
assert.equal(s.correlation(a,a).r,1);
assert.equal(s.correlation(a,a,1).r,null);
assert.equal(s.correlation(a,a.map(()=>4)).r,null);
const t=Object.fromEntries([...s.refs,'wtl'].map(k=>[k,a]));
assert.equal(s.scores(t,'wtl').winner,null);
const d=s.load();
d.rows.wtl.pressure=d.rows.mla.pressure;
const test=s.windowTest(d.rows,1);
assert(test.cases.wtl.disqualified && !test.hits.includes('wtl'));
""")

    def test_reject_bad_identity_and_duplicate(self):
        js(r"""
const head='Year: 2022  Month: 01  ID: ABC  Name: Test\nLat: 75.00S  Lon: 179.50W  Elev: 0m\n';
const row='2022 1 1 1 0000 -10 970.8 0 0 0 0\n';
const src=Buffer.from(head+row+row);
assert.deepEqual(s.header(src,'abc').position,[-75,-179.5]);
assert.throws(()=>s.header(src,'xyz'));
assert.throws(()=>s.header(src,'abc',2021));
assert.equal(s.extract(src,'abc')[0],'duplicate');
assert.equal(s.extract(src,'abc')[1],null);
assert.throws(()=>s.extract(Buffer.from(head+row.replace('0000','2460')),'abc'));
assert.throws(()=>s.catalog('{"success":true,"result":{"count":0}}'));
""")

    def test_public_data(self):
        html = (ROOT/'docs/ice-barometers.html').read_text()
        data = json.loads(re.search('const data = (.*);',html)[1])
        self.assertEqual(set(data),{'2021','2022','2023'})
        for year,entries in data.items():
            source = self.rows if year=='2022' else self.others[year]
            self.assertEqual(set(entries),set(TARGETS))
            for k,v in entries.items():
                self.assertEqual(v['position'],source[k]['position'])
                self.assertEqual(v['km'],f"{distance(source[k]['geo'],source[k]['position']):.1f}")
                self.assertIn(self.rows[k]['doi'],html)
        self.assertIn('aria-live="polite"',html)
        self.assertNotRegex(html,r'<img|<iframe|data:image')


if __name__=='__main__':
    unittest.main()
