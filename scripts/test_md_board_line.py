"""Checks of the Maryland $200,000 Board of Public Works page against its frozen inputs."""
import json,re,subprocess,sys,unittest
from decimal import Decimal
from html.parser import HTMLParser
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];EVID=ROOT/'data/evidence/md-board-line'
def read(p):return json.loads(p.read_text())
class Tables(HTMLParser):
 """Records the number of header cells of each table that is not inside a details block."""
 def __init__(s):super().__init__();s.depth=0;s.intable=False;s.cols=[];s.cur=0
 def handle_starttag(s,t,a):
  if t=='details':s.depth+=1
  if t=='table':s.cur=0;s.intable=True
  if t=='th' and s.intable:s.cur+=1
  if t=='tr' and s.intable and s.cur:s.intable=False;s.cols.append((s.depth,s.cur))
 def handle_endtag(s,t):
  if t=='details':s.depth-=1
class MdBoardLine(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.d=read(ROOT/'docs/data/md-board-line.json');b=read(EVID/'band.json')
  cls.rows=[(r[0],Decimal(r[3]),b['vendors'][r[2]]) for r in b['rows']];cls.bins=read(EVID/'bins.json')['fiscal_years'];cls.band=b
  cls.html=(ROOT/'docs/md-board-line.html').read_text()
 def test_counts_recomputed(self):
  a=[x[1] for x in self.rows];h=self.d['headline']
  self.assertEqual(sum(190000<=x<200000 for x in a),h['near_count']);self.assertEqual(sum(x==200000 for x in a),h['exactly_200k'])
  self.assertEqual(sum(200000<x<210000 for x in a),h['just_above_count'])
  self.assertEqual(sum(b['count']+b['exact'] for b in h['bins'] if 150000<=b['floor']<250000),sum(150000<=x<250000 for x in a))
  self.assertEqual(len(a),self.d['population']['records_150k_to_250k'])
  self.assertEqual(len(self.d['headline']['by_year']),8);self.assertEqual(sum(y['near'] for y in h['by_year']),h['near_count'])
 def test_records_agree_with_bins(self):
  for y in range(2019,2027):
   c={}
   for fy,x,_ in self.rows:
    if fy==y and x<250000:c[int(x//1000)*1000]=c.get(int(x//1000)*1000,0)+1
   for k,n in c.items():self.assertEqual(self.bins[str(y)][str(k)],n,(y,k))
 def test_thresholds_present(self):
  t={r['rule']:r for r in self.d['thresholds']}
  self.assertEqual(t['Board of Public Works approval']['amount'],200000)
  sm=t['Small procurement, general'];self.assertEqual((sm['amount_before'],sm['amount_after'],sm['changed']),(50000,100000,'2023-10-01'))
  for x in self.d['thresholds']:self.assertTrue(x['source'].startswith('https://'))
 def test_ratio_and_placebo(self):
  h=self.d['headline'];n=h['near_count']
  self.assertAlmostEqual(h['ratio_to_adjacent'],n/h['adjacent_mean'],places=2)
  r=[p for p in h['placebo'] if p['line']==200000][0];self.assertEqual(r['below'],n)
  self.assertEqual(h['placebo_rank']['boundaries_with_higher_ratio'],sum(p['ratio']>r['ratio'] for p in h['placebo'] if p['line']!=200000))
 def test_no_personal_names_or_contacts(self):
  blob=self.html+json.dumps(self.d)+(EVID/'band.json').read_text()
  self.assertNotIn('SALKIN',blob.upper());self.assertNotIn('ERIC J LANE',blob.upper())
  self.assertFalse(re.search(r'@[a-z0-9-]+\.[a-z]{2,}',blob,re.I));self.assertNotIn('buyer',blob.lower())
  self.assertGreater(sum(v is None for v in self.band['vendors']),0)
 def test_page_rules(self):
  h=self.html
  for s in ('Maryland spending · State contracts','This page was drafted with an AI assistant (Claude). Every figure on it is computed by the reproduction script from the frozen inputs, not typed by hand.','<a href="./">← All investigations</a>','<strong>New check.</strong>','<strong>What this does not show.</strong>','Board of Public Works (the Governor, the Comptroller and the Treasurer)'):self.assertIn(s,h)
  p=Tables();p.feed(h);self.assertTrue(p.cols);self.assertTrue(all(d>=1 or c<=4 for d,c in p.cols),p.cols)
  menu=(ROOT/'docs/dc-million-line.html').read_text();m=lambda t:t[t.index('<header'):t.index('</header>')]
  self.assertEqual(m(h),m(menu))
  self.assertLess(sum(f.stat().st_size for f in EVID.iterdir()),1_500_000)
 def test_examples_and_scan(self):
  scan=read(EVID/'agenda-scan.json');self.assertEqual(self.d['agenda_scan']['meetings'],sum(m['characters']>0 for m in scan['meetings']))
  for x in self.d['examples']:
   self.assertEqual(x['agenda_search']['matches'],sum(m['matches'][x['agenda_search']['term']] for m in scan['meetings']))
   self.assertEqual(sorted(y['fiscal_year'] for y in x['series'] if 190000<=Decimal(y['amount'])<200000),x['years_just_under'])
 def test_row_structure_from_evidence(self):
  rs=read(EVID/'row-structure.json');self.assertEqual(self.d['row_structure'],rs);pop={y['fiscal_year']:y['records'] for y in read(EVID/'population.json')['by_fiscal_year']}
  for y,x in rs['repeated_pairs'].items():
   self.assertEqual(x['all_rows'],pop[int(y)]);self.assertGreaterEqual(x['rows'],2*x['pairs']);self.assertIn(f"({x['rows']} of {x['all_rows']:,} rows)",self.html)
  for y,g in rs['placeholders'].items():self.assertEqual([(x['fiscal_period'],x['date']) for x in g],[('1',y+'-01-01')])
 def test_rebuild_is_stable(self):
  files=[ROOT/'docs/data/md-board-line.json',ROOT/'docs/md-board-line.html',ROOT/'docs/assets/md-board-line.svg',ROOT/'docs/assets/md-board-line-mobile.svg'];before=[p.read_bytes() for p in files]
  subprocess.run([sys.executable,'scripts/md_board_line.py'],cwd=ROOT,stdout=subprocess.DEVNULL,check=True);self.assertEqual(before,[p.read_bytes() for p in files])
if __name__=='__main__':unittest.main()
