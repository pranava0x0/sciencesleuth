"""Scientific sanity and publication integrity for the four new cases."""
import unittest,json,hashlib,csv
from pathlib import Path
from decimal import Decimal
import numpy as np
from stellar_outburst import centroid
ROOT=Path(__file__).resolve().parents[1]
def data(name):return json.loads((ROOT/'docs/data'/name).read_text())
class Cases(unittest.TestCase):
 def test_centroid_on_known_source_with_sloping_background(self):
  y,x=np.mgrid[:101,:101];z=40+0.2*x-0.1*y+100*np.exp(-.5*(((x-53)/6)**2+((y-48)/5)**2))
  r=centroid(z,50,50);self.assertAlmostEqual(r['x'],53,places=2);self.assertAlmostEqual(r['y'],48,places=2);self.assertFalse(r['at_boundary'])
 def test_dc_distinct_orders_and_source_crosscheck(self):
  if not (ROOT/'data/raw/new').exists():self.skipTest('raw downloads not present')
  d=data('dc-purchases.json');source=json.loads((ROOT/'data/raw/new/dc-selected-live.json').read_text())
  source={r['attributes']['PONUMBER']:r['attributes'] for r in source['features']}
  rows=d['laser']+d['dunbar']+d['oig_match'];self.assertEqual(len({r['po'] for r in rows}),14)
  for r in rows:self.assertEqual(r['amount'],source[r['po']]['POTOTAL']);self.assertEqual(r['requisition'],source[r['po']]['REQUISTIONNUMBER'])
  self.assertEqual(sum(Decimal(str(r['amount'])) for r in d['laser']),Decimal('99997.40'))
 def test_ppp_unique_first_draws_and_no_street_addresses(self):
  rows=list(csv.DictReader((ROOT/'docs/data/ppp-examples.csv').read_text().splitlines()));self.assertEqual(len({r['LoanNumber'] for r in rows}),6)
  for r in rows:
   self.assertEqual(r['ProcessingMethod'],'PPP');self.assertTrue(r['DateApproved'].endswith('/2020'));self.assertNotIn('BorrowerAddress',r)
   self.assertGreaterEqual(Decimal(r['ForgivenessAmount']),Decimal(r['CurrentApprovalAmount']))
 def test_stellar_dates_and_original_bytes(self):
  if not (ROOT/'data/raw/new').exists():self.skipTest('raw downloads not present')
  d=data('stellar-outburst.json');pair=[r for r in d['measurements'] if r['magnitude'] is not None]
  self.assertEqual([r['date'] for r in pair],['1982-12-08','1982-12-14'])
  self.assertNotEqual(pair[0]['detector_x'],pair[1]['detector_x'])
  for name,h in d['input_sha256'].items():self.assertEqual(hashlib.sha256((ROOT/'data/raw/new'/name).read_bytes()).hexdigest(),h)
 def test_shred_assistance_and_failed_baseline_remain_explicit(self):
  d=data('shredded.json');self.assertEqual(len(d['registration']),d['scored_strips']);self.assertEqual(d['correct_best_neighbors'],0)
  self.assertEqual(len(d['withheld_ids']),3);self.assertLess(d['erased_reference_ink_pixels'],d['total_reference_ink_pixels'])
  self.assertIn('not blind',d['registration_assistance'])
if __name__=='__main__':unittest.main()
