"""Checks of the $1 million page against its frozen inputs."""
import json,re,subprocess,sys,unittest
from decimal import Decimal
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];EVID=ROOT/'data/evidence/dc-million-line'
def read(p):return json.loads(p.read_text())
class MillionLine(unittest.TestCase):
 @classmethod
 def setUpClass(cls):cls.d=read(ROOT/'docs/data/dc-million-line.json');cls.rows=read(EVID/'orders.json')['rows'];cls.council=read(EVID/'council.json')
 def test_counts_recomputed(self):
  a=[r['POTOTAL'] for r in self.rows];h=self.d['heaping']
  self.assertEqual(sum(990000<=x<1000000 for x in a),h['near_count']);self.assertEqual(h['near_count'],215)
  self.assertEqual(sum(x==1000000 for x in a),h['exactly_1m']);self.assertEqual(sum(1000000<x<=1010000 for x in a),h['just_above_count'])
  self.assertEqual(sum(b['count'] for b in h['bins']),sum(800000<=x<1200000 for x in a))
  self.assertEqual(len(self.d['near_orders']),215);self.assertEqual(len({o['po'] for o in self.d['near_orders']}),215)
 def test_samu_orders_and_payments(self):
  s=self.d['samu'];pay=read(EVID/'samu-payments.json')['rows']
  self.assertEqual(len({v['voucherNumber'] for v in pay}),len(pay))
  for o in s['monthly_orders']:
   vs=[v for v in pay if v['poNumber']==o['po']];self.assertEqual(len(vs),1);self.assertEqual(vs[0]['voucherAmount'],'$992,874.51');self.assertEqual(vs[0]['contractNumber'],o['contract'])
  self.assertEqual(len({o['contract'] for o in s['monthly_orders']}),4)
  for y in ('2024','2025'):
   a=[o for o in s['orders'] if o['fiscal_year']==y];self.assertEqual(sum(Decimal(o['amount']) for o in a),Decimal(s['fiscal_years'][y]['ordered']))
   self.assertTrue(all(Decimal(o['amount'])<1000000 for o in a))
 def test_council_matches_are_exact(self):
  for c,hits in self.council['by_contract'].items():self.assertTrue(re.search(r'\d{3}',c))
  for c in ('CW115239','CW115321','CW116144','CW116146','CW119312'):self.assertEqual(self.council['by_contract'][c],[])
  self.assertEqual({h['number'] for h in self.council['name_searches'] if h['search']=='samu-foundation'},{'B25-0458','PR25-0378'})
  self.assertIn('CW103879',self.council['samu_2023_act']['enrolled_excerpt'])
  cs=self.d['council_search'];self.assertEqual(cs['with_record']+cs['without_record'],cs['contract_numbers'])
 def test_samu_contract_list(self):
  rows=read(EVID/'samu-contracts.json')['rows'];cl=self.d['samu']['contract_list'];late=[c for c in rows if c['start']>='2023-10-01']
  self.assertEqual(len(rows),cl['records']);self.assertEqual(len(late),cl['from_october_2023']['records']);self.assertEqual(sum(Decimal(c['amount']) for c in late),Decimal(cl['from_october_2023']['total']))
  self.assertEqual([c['contract'] for c in rows if c['council_records']],['CW103879'])
  self.assertEqual([c['contract'] for c in late if Decimal(c['amount'])>1000000],['CW113915'])
  orders={o['po']:o for o in self.d['samu']['orders']}
  for x in cl['not_listed_numbers_matched_by_amount']:
   self.assertEqual(orders[x['po']]['contract'],'CW103897');self.assertEqual([c['contract'] for c in rows if c['amount']==x['amount']],[x['listed_contract']])
 def test_contract_list_check(self):
  src=read(ROOT/'data/evidence/dc-contract-list/contracts.json');a=[r[-1] or 0 for r in src['rows']];c=self.d['contract_list']
  self.assertEqual(sum(990000<=x<1000000 for x in a),c['near_periods']);self.assertEqual(sum(x==1000000 for x in a),c['exactly_1m'])
  self.assertEqual(sum(1000000<x<=1010000 for x in a),c['just_above']);self.assertEqual(sum(b['count'] for b in c['bins']),sum(800000<=x<1200000 for x in a))
  self.assertEqual(sum(1 for x in a if 990000<=x<1000000 and x%10000),c['unround']['near'])
 def test_rebuild_is_stable(self):
  files=[ROOT/'docs/data/dc-million-line.json',ROOT/'docs/dc-million-line.html',ROOT/'docs/assets/dc-million-line.svg',ROOT/'docs/assets/dc-million-line-mobile.svg'];before=[p.read_bytes() for p in files]
  subprocess.run([sys.executable,'scripts/dc_million_line.py'],cwd=ROOT,stdout=subprocess.DEVNULL,check=True);self.assertEqual(before,[p.read_bytes() for p in files])
if __name__=='__main__':unittest.main()
