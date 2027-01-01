"""Independent checks of published evidence against downloaded source records."""
import hashlib,json,unittest,re
import sys
from pathlib import Path
from decimal import Decimal
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'scripts'))
from dc_dates import order_day
RAW=ROOT/'data/raw/new';OUT=ROOT/'docs/data'
from dc_four_years import RAW as ORDER_RAW, verified_orders
def read(p):return json.loads(p.read_text())
def need(*paths):
 """Skip a check whose saved source files are not in this checkout."""
 missing=[str(p.relative_to(ROOT)) for p in paths if not p.exists()]
 if missing:raise unittest.SkipTest('saved source files absent: '+', '.join(missing[:3]))
def money(s):return Decimal(str(s).replace('$','').replace(',',''))
class DCReviewTests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.inv=read(OUT/'dc-report-inventory.json')['reports'];cls.e=read(OUT/'dc-review-evidence.json');cls.d=read(OUT/'dc-four-years.json')
  # The raw downloads are not committed. Skip, rather than error, where they are absent.
  if not (ORDER_RAW/'dc-all-2022.json').exists():raise unittest.SkipTest('Verified order snapshot absent, raw-record checks skipped')
  cls.raw=[r for y in range(2022,2026) for r in read(ORDER_RAW/f'dc-all-{y}.json')];cls.pos={(r['PONUMBER'] or '').strip():r for r in cls.raw if (r['PONUMBER'] or '').strip()}
 def test_report_files_and_scope(self):
  need(*(RAW/r['raw_file'] for r in self.inv))
  for r in self.inv:
   p=RAW/r['raw_file'];self.assertEqual(hashlib.sha256(p.read_bytes()).hexdigest(),r['sha256'])
   self.assertTrue('2022'<=r['date'][:4]<='2025' or ('FY2025' in r.get('scope_note','') and r['date'].startswith('2026')))
   self.assertGreater(r['pages'],0)
   self.assertEqual(r.get('unprocessed_pages',[]),[],r['title'])
  self.assertEqual(sum(r['family']=='auditor' for r in self.inv),70)
 def test_population_and_groups(self):
  # Validate provenance before comparing totals: a newer or altered cache is not the published snapshot.
  for y in self.d['years']:
   source=ORDER_RAW/f"dc-all-{y['year']}.json"
   self.assertEqual(hashlib.sha256(source.read_bytes()).hexdigest(),y['sha256'],
                    f"{source.name}: local bytes differ from the published snapshot; preserve and verify before rebuilding")
  self.assertEqual(len(self.raw),sum(y['raw_rows'] for y in self.d['years']))
  self.assertEqual(sum(y['orders'] for y in self.d['years']),len(self.pos))
  # Order dates are corrected local days (scripts/dc_dates.py), all inside 2022-2025.
  self.assertTrue(all('2022-01-01'<=order_day(r['ORDEREDDATE'])<='2025-12-31' for r in self.raw if r.get('ORDEREDDATE')))
  for g in self.d['groups']:
   self.assertTrue(all(order_day(self.pos[o['po']]['ORDEREDDATE'])==g['date'] for o in g['orders']),g.get('id'))
   self.assertEqual(sum(money(self.pos[o['po']]['POTOTAL']) for o in g['orders']),money(g['total']))
   self.assertTrue(all(0<money(o['amount'])<=10000 for o in g['orders']))
 def test_contract_payment_crossmatch(self):
  expected={'PO666063':'GAGA-2022-C-0132','PO666822':'GAGA-2022-C-0217'}
  need(*(RAW/f'dc-payments-{po}.json' for po in expected),RAW/'dc-report-4b7a2985f97fbdd8.pages.json')
  for po,contract in expected.items():
   self.assertEqual(self.pos[po]['CONTRACTNUMBER'],contract)
   vs=read(RAW/f'dc-payments-{po}.json')['results']
   self.assertEqual(len(vs),5);self.assertTrue(all(v['poNumber']==po and v['vendorName']=='MVS INC' for v in vs))
   self.assertEqual(sum(money(v['voucherAmount']) for v in vs),money(self.pos[po]['POTOTAL']))
  self.assertEqual(sum(money(r['total']) for r in self.e['mvs_payments']),Decimal('11412382.10'))
  report=read(RAW/'dc-report-4b7a2985f97fbdd8.pages.json')[51]
  for contract in expected.values():self.assertIn(contract,report)
 def test_voucher_subset_and_small_orders(self):
  named=self.e['bobb_named_vouchers'];self.assertEqual({v['voucherNumber'] for v in named},{'VOM44343','VOM44339'})
  self.assertEqual(sum(money(v['voucherAmount']) for v in named),Decimal('69940'))
  need(*(RAW/f"dc-payments-{p['po']}.json" for g in self.e['order_priorities'] for p in g['payment_records']))
  for g in self.e['order_priorities']:
   vs=[v for p in g['payment_records'] for v in read(RAW/f"dc-payments-{p['po']}.json")['results']]
   self.assertEqual(len({v['voucherNumber'] for v in vs}),len(vs))
   self.assertEqual(sum(money(v['voucherAmount']) for v in vs),money(g['paid_total']))
   self.assertTrue(all(v['poNumber'] in {p['po'] for p in g['payment_records']} for v in vs))
  ad=next(g for g in self.e['order_priorities'] if g['vendor'].startswith('AD BOX'))
  self.assertEqual(money(ad['ordered_total'])-money(ad['paid_total']),Decimal('720'))
 def test_no_unjustified_relay_join(self):
  rows=[r for r in self.pos.values() if 'RELAY' in (r['SUPPLIER'] or '').upper()]
  self.assertEqual(len(rows),30);self.assertFalse(any(money(r['POTOTAL'])==30000 for r in rows))
class DCReviewPublishedTests(unittest.TestCase):
 """Checks that need only the published files in docs/data."""
 @classmethod
 def setUpClass(cls):
  cls.inv=read(OUT/'dc-report-inventory.json')['reports'];cls.e=read(OUT/'dc-review-evidence.json')
 def test_wrong_snapshot_cannot_replace_published_data(self):
  from unittest.mock import patch
  with patch.object(Path, 'is_file', return_value=True), patch.object(Path, 'read_bytes', return_value=b'[]'):
   with self.assertRaisesRegex(ValueError, 'Wrong 2022'):
    verified_orders(ORDER_RAW)
 def test_recheck_provenance_matches_published_snapshot_hashes(self):
  d=read(ROOT/'data/research/dc-snapshot-recheck.json')
  years=read(OUT/'dc-four-years.json')['years']
  self.assertFalse(d['later_original_capture_recovered'])
  self.assertFalse(d['published_values_changed'])
  self.assertEqual(len(d['captures']),80)
  self.assertEqual(len(d['years']),4)
  self.assertEqual(len(years),4)
  for actual,saved in zip(years,d['years']):
   self.assertEqual(actual['year'],saved['year'])
   self.assertEqual(actual['sha256'],saved['current_sha256'])
   self.assertEqual(actual['raw_rows'],saved['current_rows'])
   self.assertEqual(saved['previous_published_rows'],saved['current_rows'])
   self.assertEqual(sum(c['rows'] for c in d['captures'] if c['year']==actual['year']),actual['raw_rows'])
 def test_inventory_scope(self):
  self.assertEqual(sum(r['family']=='auditor' for r in self.inv),70)
  for r in self.inv:self.assertTrue('2022'<=r['date'][:4]<='2025' or ('FY2025' in r.get('scope_note','') and r['date'].startswith('2026')),r['title'])
 def test_published_payment_totals(self):
  vs=[v for r in self.e['mvs_payments'] for v in r['vouchers']]
  self.assertEqual(len(vs),10);self.assertEqual(len({v['voucherNumber'] for v in vs}),10)
  for r in self.e['mvs_payments']:self.assertEqual(sum(money(v['voucherAmount']) for v in r['vouchers']),money(r['total']))
  self.assertEqual(sum(money(v['voucherAmount']) for v in vs),Decimal('11412382.10'));self.assertEqual(money(self.e['mvs_total']),Decimal('11412382.10'))
  self.assertEqual(sum(money(v['voucherAmount']) for v in self.e['bobb_named_vouchers']),Decimal('69940'))
  self.assertEqual(sum(money(v['voucherAmount']) for v in self.e['bobb_payments']['vouchers']),money(self.e['bobb_payments']['total']))
 def test_prior_investigations_are_labelled(self):
  self.assertTrue(all(r['status']=='Previously investigated' and r['url'].startswith('https://') for r in self.e['report_priorities']))
  self.assertTrue(all('unresolved' in g['status'].lower() or 'lead' in g['status'].lower() for g in self.e['order_priorities']),[g['status'] for g in self.e['order_priorities']])
 def test_federal_cohort_counts(self):
  import csv
  f=read(OUT/'federal-epa-lab.json');rows=list(csv.DictReader((OUT/'federal-epa-lab.csv').read_text().splitlines()))
  non=lambda r:r['extent_competed'].startswith('NOT COMPETED');mine=lambda r:r['recipient_uei']==f['recipient_uei']
  self.assertEqual(len(rows),f['cohort_orders']);self.assertEqual(len({r['award_id_piid'] for r in rows}),len(rows));self.assertEqual(len(f['orders']),len(rows))
  self.assertEqual(sum(mine(r) for r in rows),f['recipient_orders']);self.assertEqual(sum(mine(r) and non(r) for r in rows),f['recipient_noncompetitive'])
  self.assertEqual(sum(not mine(r) for r in rows),f['other_orders']);self.assertEqual(sum(non(r) and not mine(r) for r in rows),f['other_noncompetitive'])
  self.assertEqual((f['cohort_orders'],f['recipient_orders'],f['recipient_noncompetitive'],f['other_noncompetitive'],f['other_orders']),(218,60,55,130,158))
  self.assertEqual(sum(c['prime_transactions'] for c in f['coverage']),48938)
  html=(ROOT/'docs/federal.html').read_text()
  for s in ('60 of 218','55 were recorded as noncompetitive','130 noncompetitive orders out of 158','48,938'):self.assertIn(s,html)
if __name__=='__main__':unittest.main()
