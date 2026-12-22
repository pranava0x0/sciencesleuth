"""Checks of the vanished-stars page against its frozen inputs."""
import json,math,re,subprocess,sys,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];EVID=ROOT/'data/evidence/vanished-stars'
sys.path.insert(0,str(ROOT/'scripts'))
import vanished_stars as vs
def read(p):return json.loads(p.read_text())
class VanishedStars(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.d=read(ROOT/'docs/data/vanished-stars.json');cls.c=read(EVID/'candidates.json');cls.html=(ROOT/'docs/vanished-stars.html').read_text()
  cls.by={r['id']:r for r in cls.d['candidates']}
 def test_palomar_dates_match_the_header_check(self):
  p=read(EVID/'plate-dates.json')
  for t in list(p['targets'].values())+p['control_plates']:
   r=t['residual_seconds'];logged=t['date_obs'][:10];same,nxt=abs(r['header_date|HA reversed']),abs(r['next_date|HA reversed'])
   if min(same,nxt)>60:continue
   self.assertEqual(vs.ut_date(logged)==logged,same<nxt,t['plate'])
 def test_candidate_set(self):
  self.assertEqual([x['group'] for x in self.c].count('1950'),6);self.assertEqual([x['group'] for x in self.c].count('1952'),3);self.assertEqual([x['group'] for x in self.c].count('2020'),10)
  rows=read(EVID/'list-2020.json');self.assertEqual(len(rows),self.d['list2020_rows']);self.assertEqual(len(rows),99)
  top=sorted(r['mag'] for r in rows)[:10];self.assertEqual(top,sorted(x['mag'] for x in self.c if x['group']=='2020'))
  self.assertEqual(len({x['id'] for x in self.c}),19)
 def test_gaia_recomputed(self):
  g=read(EVID/'gaia.json')
  for c in self.c:
   t=vs.year_frac(c['poss_date'])-2016;static=moved=0
   for sid,ra,dec,G,pmra,pmdec in g[c['id']]:
    xi=(ra-c['ra'])*math.cos(math.radians(c['dec']))*3600;eta=(dec-c['dec'])*3600
    static+=math.hypot(xi,eta)<=5
    if pmra is not None:moved+=math.hypot(xi+pmra*t/1000,eta+pmdec*t/1000)<=3
   r=self.by[c['id']]['gaia'];self.assertEqual(len(r['static']),static);self.assertEqual(len(r['moved']),moved)
  self.assertEqual(self.d['summary']['gaia_absent'],sum(1 for r in self.by.values() if not r['gaia']['static'] and not r['gaia']['moved']))
 def test_harvard_depth_recomputed(self):
  ex=read(EVID/'dasch-exposures.json');tested=[]
  for c in self.c:
   rows=vs.read_exposures_rows(ex[c['id']]['rows']);use=[e for e in rows if vs.usable(e,c)];deep=[e for e in use if e['lim']>=c['mag_used']+vs.DEEP_MARGIN]
   r=self.by[c['id']]['dasch'];self.assertEqual(r['deep_enough'],len(deep));self.assertEqual(r['usable'],len(use))
   self.assertEqual(r['max_limit'],max(e['lim'] for e in use));self.assertEqual(r['status']=='untestable',not deep)
   if deep:tested.append(c['id'])
   self.assertEqual(len(r['plates']),min(vs.MAX_PLATES,len({(vs.plate_id(e),e['solnum']) for e in deep})))
   for p in r['plates']:self.assertGreaterEqual(p['limit'],c['mag_used']+vs.DEEP_MARGIN)
  self.assertEqual(tested,self.d['summary']['harvard_tested'])
 def test_stamps_and_counts(self):
  ev=vs.load_evidence();s=self.d['summary']
  red=blue=0
  for c in self.c:
   m=vs.measure(ev['dss'][c['id']]['red']);red+=m['found']
   b=ev['dss'][c['id']]['blue']
   if b:blue+=vs.measure(b)['found']
  self.assertEqual(red,s['red_found']);self.assertEqual(blue,s['blue_found']);self.assertEqual(s['blue_available'],sum(1 for c in self.c if ev['dss'][c['id']]['blue']))
  self.assertEqual(s['harvard_plates_found'],sum(p['found'] for r in self.by.values() for p in r['dasch']['plates']))
  self.assertEqual(s['n'],19)
 def test_page_matches_results(self):
  s=self.d['summary']
  for pat in (r'<td>%d</td><td>of %d</td>'%(s['red_found'],s['n']),r'<td>%d</td><td>of %d</td>'%(s['blue_found'],s['blue_available']),r'<td>%d</td><td>of %d</td>'%(len(s['harvard_tested']),s['n']),r'<td>%d</td><td>of %d</td>'%(len(s['harvard_seen']),len(s['harvard_tested']))):
   self.assertRegex(self.html,pat)
  self.assertEqual(self.html.count('<tr><td>1950 transient')+self.html.count('<tr><td>1952 source')+self.html.count('<tr><td>2020 list'),19)
 def test_required_text(self):
  h=self.html
  for t in ('Space · Archive check','<strong>Earlier work.</strong>','<strong>What this does not show.</strong>','This page was drafted with an AI assistant (Claude). Every figure on it is computed by the reproduction script from the frozen inputs, not typed by hand.','<a href="./">← All investigations</a>','Hambly and Blair','Villarroel','photographic plates','limiting magnitude','transient'):
   self.assertIn(t,h)
  self.assertTrue(h.count('<details>')>=3);self.assertNotIn('Co-Authored',h)
 def test_inputs_small_and_hashed(self):
  self.assertLess(sum(p.stat().st_size for p in EVID.iterdir()),1_500_000)
  import hashlib
  for n,hx in self.d['input_sha256'].items():self.assertEqual(hashlib.sha256((EVID/n).read_bytes()).hexdigest(),hx)
 def test_rebuild_is_stable(self):
  files=[ROOT/'docs/data/vanished-stars.json',ROOT/'docs/vanished-stars.html',ROOT/'docs/assets/vanished-stars.svg',ROOT/'docs/assets/vanished-stars-mobile.svg'];before=[p.read_bytes() for p in files]
  subprocess.run([sys.executable,'-I','scripts/vanished_stars.py'],cwd=ROOT,stdout=subprocess.DEVNULL,check=True);self.assertEqual(before,[p.read_bytes() for p in files])
  self.assertIn(b'width="720" height="420"',before[2]);self.assertIn(b'width="420" height="470"',before[3])
if __name__=='__main__':unittest.main()
