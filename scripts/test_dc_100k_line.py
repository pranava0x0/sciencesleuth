"""Checks of the $100,000 page against its frozen inputs."""
import json,re,subprocess,sys,unittest
from decimal import Decimal
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];EVID=ROOT/'data/evidence/dc-100k-line'
NONE={'','N/A','NA','NONE','TBD','N/S','NTP','SMALL PURCHASE','N\\A','-','NOT APPLICABLE'}
def read(p):return json.loads(p.read_text())
def kind(r):
 c=(r['CONTRACTNUMBER'] or '').strip().upper()
 return 'none' if c in NONE else 'number' if re.search(r'\d{3}',c) else 'text'
class HundredKLine(unittest.TestCase):
 @classmethod
 def setUpClass(cls):cls.d=read(ROOT/'docs/data/dc-100k-line.json');cls.src=read(EVID/'orders.json');cls.rows=cls.src['rows'];cls.pay=read(EVID/'payments.json');cls.rules=read(EVID/'rules.json')
 def test_counts_recomputed(self):
  a=[r['POTOTAL'] for r in self.rows];h=self.d['heaping']
  self.assertEqual(sum(99000<=x<100000 for x in a),h['near_count']);self.assertEqual(h['near_count'],315)
  self.assertEqual(sum(x==100000 for x in a),h['exact_count']);self.assertEqual(h['exact_count'],633)
  self.assertEqual(sum(100000<x<=101000 for x in a),h['above_count']);self.assertEqual(h['above_count'],61)
  self.assertEqual(len({r['PONUMBER'] for r in self.rows}),len(self.rows))
  self.assertTrue(all(r['POTOTAL']>0 and r['STATUS'].lower() not in('cancelled','canceled') for r in self.rows))
  b={x['kind']+str(x['lo']):x['count'] for x in h['bins']}
  self.assertEqual(b['below99000'],315);self.assertEqual(b['exact100000'],633);self.assertEqual(b['above100000'],61)
  self.assertEqual(len(self.d['near_orders']),315);self.assertEqual(h['near_count'] + h['exact_count'], 948)
 def test_contract_field_split(self):
  near=[r for r in self.rows if 99000<=r['POTOTAL']<100000];ex=[r for r in self.rows if r['POTOTAL']==100000]
  for name,grp in(('near',near),('exact',ex)):
   c={k:sum(kind(r)==k for r in grp) for k in('number','none','text')};self.assertEqual(c,self.d['contract_field'][name]);self.assertEqual(sum(c.values()),len(grp))
 def test_repeat_groups(self):
  near=[r for r in self.rows if 99000<=r['POTOTAL']<100000 and kind(r)=='none'];g={}
  for r in near:g.setdefault((r['SUPPLIER'].strip(),r['AGENCY_NAME'],r['FISCALYEAR']),[]).append(r)
  g={k:v for k,v in g.items() if len(v)>=2 and sum(Decimal(str(r['POTOTAL'])) for r in v)>100000}
  rep=self.d['repeat'];self.assertEqual(len(g),rep['group_count']);self.assertEqual(sum(len(v) for v in g.values()),rep['order_count'])
  for grp in rep['groups']:
   v=g[(grp['vendor'],grp['agency'],grp['fiscal_year'])];self.assertEqual(Decimal(grp['total']),sum(Decimal(str(r['POTOTAL'])) for r in v))
   for o in grp['orders']:self.assertLess(Decimal(o['amount']),100000)
 def test_examples_and_payments(self):
  ex=self.d['examples']
  for o in ex['cityschools']['orders']:
   vs=self.pay['by_po'][o['po']];self.assertEqual(len(vs),1);self.assertEqual(vs[0]['voucherAmount'],'$99,900.00');self.assertEqual(o['contract'],'N/A')
  self.assertEqual(Decimal(ex['cityschools']['combined']),Decimal('199800'))
  names={v['vendorName'] for p in ex['cityschools']['other_po_under_both_names'] for v in self.pay['by_supplier']['citybridge']['payments']+self.pay['by_supplier']['cityschools']['payments'] if v['poNumber']==p}
  self.assertEqual(len(names),2)
  ap=ex['apco'];self.assertEqual(ap['seats'],13);self.assertEqual(Decimal(ap['unit'])*13,Decimal('99970'))
  for o in ap['orders']:
   vs=self.pay['by_po'][o['po']];self.assertEqual({v['voucherAmount'] for v in vs},{'$7,690.00'});self.assertEqual(len({v['voucherNumber'] for v in vs}),len(vs))
  self.assertEqual(ap['contracts_under_name'],0)
 def test_rule_text(self):
  r=self.rules;self.assertIn('not exceeding $100,000',r['dc_code_2_354_07']['a']);self.assertIn('$100,000 limitation',r['dc_code_2_354_07']['b'])
  self.assertIn('exceeding $100,000',r['dc_code_2_354_02']['a']);self.assertIn('does not exceed',r['dcmr_27_1800']['s1800_1']);self.assertIn('less than or equal to one hundred thousand dollars',r['dcmr_27_1800']['s1800_4'])
 def test_rebuild_is_stable(self):
  files=[ROOT/'docs/data/dc-100k-line.json',ROOT/'docs/dc-100k-line.html',ROOT/'docs/assets/dc-100k-line.svg',ROOT/'docs/assets/dc-100k-line-mobile.svg'];before=[p.read_bytes() for p in files]
  subprocess.run([sys.executable,'scripts/dc_100k_line.py'],cwd=ROOT,stdout=subprocess.DEVNULL,check=True);self.assertEqual(before,[p.read_bytes() for p in files])
if __name__=='__main__':unittest.main()
