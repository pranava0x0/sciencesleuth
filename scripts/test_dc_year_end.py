"""Checks of the year-end page against its frozen inputs."""
import json,re,subprocess,sys,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];EVID=ROOT/'data/evidence/dc-year-end'
def read(p):return json.loads(p.read_text())
class YearEnd(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.d=read(ROOT/'docs/data/dc-year-end.json');c=read(EVID/'cells.json');cls.cols=c['columns'];cls.cells=[dict(zip(cls.cols,r)) for r in c['rows']];cls.foc=read(EVID/'focus-orders.json');cls.html=(ROOT/'docs/dc-year-end.html').read_text()
 def tot(self,key='orders',**kw):return sum(r[key] for r in self.cells if all(r[k]==v for k,v in kw.items()))
 def test_citywide_counts_recomputed(self):
  self.assertEqual(self.tot(),self.d['population']['orders_fy2023_2025']);self.assertEqual(self.tot(revision=0),self.d['population']['first_orders'])
  p=self.d['citywide']['first']['pooled'];self.assertEqual(p['final14_orders'],self.tot(revision=0,final14=1));self.assertEqual(p['order_share'],round(100*p['final14_orders']/p['orders'],1))
  for y in (2023,2024,2025):
   s=self.d['citywide']['all'][str(y)]['september'];self.assertEqual(s['orders'],self.tot(fiscal_year=y,month=9))
   self.assertEqual(s['dollar_share'],round(100*self.tot('cents',fiscal_year=y,month=9)/self.tot('cents',fiscal_year=y),1))
  self.assertEqual([self.d['citywide']['all'][str(y)]['september']['dollar_share'] for y in (2023,2024,2025)],[13.9,15.8,14.9])
  self.assertTrue(all(self.cells[i]['fiscal_year'] in (2023,2024,2025) for i in range(len(self.cells))))
 def test_final14_window_is_17_to_30_september(self):
  self.assertTrue(all(r['month']==9 for r in self.cells if r['final14']))
  for y in (2023,2024,2025):
   m=self.d['monthly']['all'][str(y)]['months'];self.assertEqual([x['month'] for x in m],'Oct Nov Dec Jan Feb Mar Apr May Jun Jul Aug Sep'.split());self.assertEqual(sum(x['orders'] for x in m),self.tot(fiscal_year=y))
 def test_agency_ranking(self):
  a=self.d['agencies_first_orders'];self.assertEqual([x['agency'] for x in a[:3]],['FEMS','DGS','OCTO']);self.assertEqual([x['rank'] for x in a],list(range(1,len(a)+1)))
  for x in a:
   for y in (2023,2024,2025):
    n=self.tot(revision=0,fiscal_year=y,agency=x['agency']);self.assertGreaterEqual(n,100);self.assertEqual(x['years'][str(y)]['orders'],n)
   self.assertEqual(x['final14_orders'],self.tot(revision=0,agency=x['agency'],final14=1))
  self.assertEqual([x['order_share'] for x in a],sorted((x['order_share'] for x in a),reverse=True))
  self.assertEqual(self.d['agencies_all_orders'][0]['agency'],'DDS');self.assertGreater(self.d['agencies_all_orders'][0]['revision_share_of_final14_rows'],90)
 def test_revisions_drive_the_september_dollar_peak(self):
  self.assertTrue(all(v>50 for v in self.d['september_dollars_in_revisions'].values()));self.assertGreater(self.d['final14_rows_that_are_revisions_dollars'],self.d['final14_rows_that_are_revisions'])
 def test_payment_records(self):
  rows=self.foc['rows'];self.assertEqual(len({r['po'] for r in rows}),len(rows))
  by={r['po']:r for r in rows}
  for r in rows:self.assertFalse(re.search(r'-V\d+$',r['po']));self.assertEqual(r['group']=='final14',r['date'][5:7]=='09' and int(r['date'][8:])>=17)
  for ag in ('FEMS','DGS','OCTO'):
   f=[r for r in rows if r['agency']==ag and r['group']=='final14'];c=[r for r in rows if r['agency']==ag and r['group']=='comparison'];self.assertEqual(len(f),len(c))
   self.assertEqual(self.d['focus'][ag]['final14']['without_payment'],sum(not r['payments'] for r in f));self.assertEqual(self.tot(revision=0,agency=ag,final14=1),len(f))
  tri=[by[p] for p in ('PO695469','PO695489','PO695492')];self.assertEqual({r['date'] for r in tri},{'2023-09-27'});self.assertEqual({r['vendor'] for r in tri},{'TRICORE SYSTEMS  LLC'})
  for r in tri:self.assertEqual(r['payments'],[['2023-10-17',r['cents']]])
 def test_hetra_example(self):
  s=self.foc['supplier_check'];o={x['po']:x for x in s['orders']};v={x['po']:x for x in s['vouchers']}
  self.assertEqual(by_po(self.foc,'PO713764')['payments'],[]);self.assertEqual(o['PO713764']['cents'],8440800);self.assertEqual(v['PO721366']['cents'],8440800);self.assertEqual(v['PO721366']['date'],'2025-02-20');self.assertNotIn('PO713764',v)
  self.assertIn('URGENT FY24 YEAR END',o['PO713764']['title']);self.assertEqual(self.d['example_hetra']['days_year_end_to_later_payment'],150)
 def test_dgs_service_periods(self):
  for x in self.d['example_dgs_service']:self.assertIn(x['period_text'],x['title']);self.assertGreater(x['days_after_period_end'],0)
 def test_page_follows_writing_rules(self):
  h=self.html;self.assertIn('<strong>New check.</strong>',h);self.assertIn('<strong>What this does not show.</strong>',h);self.assertIn(self.d['title'],h);self.assertTrue(self.d['title'].endswith('?'))
  self.assertLess(h.index('<figure>'),h.index('<strong>New check.</strong>'))
  self.assertNotRegex(h.lower(),r'fraud(ulent)? (was|is|found)|wasted');self.assertIn('Timing alone does not show that anything is wrong',h);self.assertNotRegex(h,r'[\w.]+@[\w.]+\.\w+')
  outside=re.sub(r'<details>.*?</details>','',h,flags=re.S)
  for t in re.findall(r'<table>.*?</table>',outside,flags=re.S):self.assertLessEqual(t.count('<th>'),4)
  self.assertGreaterEqual(h.count('<details>'),5)
 def test_evidence_is_compact(self):
  self.assertLess(sum(p.stat().st_size for p in EVID.iterdir()),1_000_000)
 def test_rebuild_is_stable(self):
  files=[ROOT/'docs/data/dc-year-end.json',ROOT/'docs/dc-year-end.html',ROOT/'docs/assets/dc-year-end.svg',ROOT/'docs/assets/dc-year-end-mobile.svg'];before=[p.read_bytes() for p in files]
  subprocess.run([sys.executable,'scripts/dc_year_end.py'],cwd=ROOT,stdout=subprocess.DEVNULL,check=True);self.assertEqual(before,[p.read_bytes() for p in files])
def by_po(foc,po):return next(r for r in foc['rows'] if r['po']==po)
if __name__=='__main__':unittest.main()
