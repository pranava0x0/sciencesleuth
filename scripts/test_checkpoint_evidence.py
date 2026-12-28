"""Offline checks. Pixel tests also need numpy and Pillow."""
from collections import Counter
import json
from pathlib import Path
import unittest
from unittest.mock import patch
import zlib

import dc_repeat_reconcile as dc
import gaia_response_check as gaia

try:
    import numpy as np
    from PIL import Image  # noqa: F401
except ModuleNotFoundError:
    np = None
else:
    import print_neighbors as prints
    import robert_support as ice

ROOT = Path(__file__).resolve().parents[1]


def read(file):
    return json.loads((ROOT / file).read_text())


class Sources(unittest.TestCase):
    def test_gaia_scope_and_controls(self):
        checks = gaia.verify()
        self.assertEqual((checks['photometry'], checks['periods']), (4,2))
        self.assertEqual(checks['cone_id_conflicts'], ['K02770.01'])
        self.assertEqual(checks['four_stars_empty_tables'],
                         ['gaia_exoplanet_candidates','nss_multiplicity','nss_two_body_orbit'])
        self.assertIn('box',checks['unavailable'])
        ids = {r['name']:r['source_id'] for r in read('docs/data/gaia-koi-wobble.json')['targets']}
        self.assertEqual(checks['five_star_rows'], {'nss_acceleration_astro':[[ids['K01192.01']]],
                         'nss_non_linear_spectro':[], 'gaia_exoplanet_candidates':[]})
        old = gaia.read('gaia-koi-wobble/table_recheck_capture.json')['requests']
        self.assertEqual(old[0]['source_ids'], [ids['K05833.01']])
        for r in old:
            for name in ('K00422.01','K01375.01','K03811.01','K01192.01','K05833.01'):
                self.assertIn(ids[name], r['query'])
        public = read('docs/data/gaia-dr4.json')['recheck']
        self.assertEqual(public['conflicting_cones'],checks['cone_id_conflicts'])
        self.assertFalse(public['complete'])
        for name in ['gaia-dr4','gaia-dr4-transits','gaia-koi-wobble']:
            page = (ROOT/'docs'/f'{name}.html').read_text()
            self.assertIn('gaia-dr4/response-check.json',page)
            self.assertIn('ESA/Gaia/DPAC',page)
            self.assertIn(gaia.TERMS,page)

    def test_transit_page_limits(self):
        page = (ROOT/'docs/gaia-dr4-transits.html').read_text()
        meta = page.split('<meta name="description" content="')[1].split('"')[0]
        self.assertIn('matched two Gaia transit rows',meta)
        self.assertIn('could not verify the original 214-row search',meta)
        self.assertIn('did not repeat the Kepler',meta)
        self.assertNotIn('Not as planets',page)
        self.assertNotIn('known Kepler false positive',(ROOT/'docs/contributions.html').read_text())
        self.assertIn('The Kepler classification applies to the Kepler signal',page)


    def test_corrupt_response_is_not_empty(self):
        for raw in (b'', b'<html>busy</html>', b'source_id\ntruncated', b'source_id\n1,2'):
            with self.assertRaises(ValueError):
                gaia.parse(raw,['source_id'])
        ledger = gaia.read('gaia-dr4/response-check.json')
        next(r for r in ledger['responses'] if 'csv' in r)['csv'] += '0\n'
        real = gaia.read
        with patch.object(gaia,'read',side_effect=lambda name: ledger if name.endswith('response-check.json') else real(name)):
            with self.assertRaisesRegex(ValueError,'bad receipt'):
                gaia.verify()

    def test_counting_and_reversals(self):
        row = dict(poNumber='P', paymentDate='5/1/2024', voucherAmount='$25', paymentAmount='$50',
                   voucherNumber='A', paymentNumber='B')
        other = {k[0].upper()+k[1:]:v for k,v in row.items()}
        other['PONumber'] = other.pop('PoNumber')
        other['ACHChequeNumber'] = other.pop('PaymentNumber')
        other['PaymentType'] = 'Check'
        self.assertEqual(dc.match([row,row],[other]),Counter(voucher=1,missing=1))
        rows = [other,dict(other,VoucherNumber='C'),dict(other,VoucherNumber='D',VoucherAmount='($25.00)')]
        result = dc.summarize(2500,rows)
        self.assertEqual(result['negative_rows'],1)
        self.assertFalse(result['face_sum_above_order'])
        self.assertFalse(result['full_face_twice'])
        self.assertEqual(result['differing_payment_total'],3)
        with self.assertRaises(ValueError):
            dc.cents('0.005')

    def test_payment_units(self):
        d = read('data/research/dc-repeat-reconciliation.json')
        stats = d['stats']
        self.assertEqual(d['selected_groups'], d['current_selection']+d['legacy_groups'])
        self.assertEqual((d['screen_groups'],d['current_selection'],d['legacy_groups']), (417,25,4))
        self.assertEqual(stats['selected_rows'],sum(stats[k] for k in ('voucher','payment_only','missing')))
        self.assertEqual(stats['selected_rows'],61)
        self.assertEqual(d['orders'],stats['order_missing_or_ambiguous']+len(d['matched_orders']))
        self.assertEqual(stats['portal_invoice_present'],0)
        flagged = [x for x in d['matched_orders'] if x['full_face_twice']]
        self.assertEqual([(x['order'],x['legacy_missing_voucher_group']) for x in flagged],
                         [('PO665777', False),('PO732267', True)])
        self.assertTrue(all(x['channel_change'] and x['complete_crosscheck'] for x in flagged))

    def test_held_out_rows(self):
        d = read('data/research/print-neighbors.json')
        for field in ('object','accession','image','sha256'):
            self.assertEqual(len({s[field] for s in d['sources']}),10)
        pools = [{s['object'] for s in group} for group in (d['sources'][:6],d['sources'][6:])]
        for pool,tests in zip(pools,(d['trials'],d['held_out'])):
            for t in tests:
                self.assertEqual({r[0] for r in t['rows']},pool)
                self.assertRegex(t['matrix_sha256'],r'^[0-9a-f]{64}$')
                self.assertEqual(len(t['distances']),len(t['rows']))
                for row,(cost,outgoing,incoming) in zip(t['rows'],t['distances']):
                    self.assertTrue(0 <= cost <= outgoing and incoming >= 0)
                    self.assertEqual(row[5],cost < t.get('ratio',1.0)*min(outgoing,incoming))

        self.assertTrue(all(s['public_domain'] for s in d['sources']))
        for t in d['trials'] + d['held_out']:
            pairs = {tuple(r[:2]) for r in t['rows']}
            self.assertEqual(len(pairs),len(t['rows']))
            votes = Counter()
            for obj,i,other,j,status,accepted,correct in t['rows']:
                self.assertIn((other,j),pairs)
                self.assertEqual(correct, obj==other and j==i+1)
                self.assertEqual(status,'terminal' if i==11 else 'present' if (obj,i+1) in pairs else 'withheld')
                votes[status] += 1
                votes['top_correct'] += correct
                votes['top_other_print'] += obj!=other
                votes['accepted'] += accepted
                votes['accepted_correct'] += accepted and correct
                votes['accepted_false_'+status] += accepted and not correct
            self.assertEqual(dict(votes),t['counts'])
        ordinary, strict = d['held_out']
        self.assertEqual(ordinary['matrix_sha256'],strict['matrix_sha256'])
        self.assertEqual(ordinary['distances'],strict['distances'])
        self.assertEqual((ordinary['counts']['accepted_correct'],ordinary['counts']['accepted']),(19,21))
        self.assertFalse(ordinary['passed'])
        self.assertEqual([r[:4] for r in strict['rows'] if r[5] and not r[6]],[[45257,11,45257,0]])
        self.assertEqual(strict['counts']['accepted_correct'],12)
        self.assertEqual(strict['counts']['accepted_false_terminal'],1)
        self.assertFalse(strict['passed'])

    def test_papyrus_matches_have_independent_layout_support(self):
        data = read('data/research/heqanakht-faces.json')
        self.assertNotEqual(data['visual_key'],data['initial_key'])
        for t in data['trials']:
            self.assertEqual(t['components'],[6,3])
            self.assertEqual(t['layout_check'],{'1':3,'3':2,'4':1})
            self.assertEqual(t['mirror']['calls'],t['layout_check'])
            self.assertFalse(t['unreflected']['complete'])
            self.assertFalse(t['area']['complete'])
            for row in t['mirror']['drop_one']:
                self.assertEqual((row['calls'],row['false_fronts']),(2,[]))

    def test_scene_selection_and_bounds(self):
        d = read('data/research/robert-support.json')
        self.assertEqual([len(s['candidates']) for s in d['sources']],[8,8,9])
        for s in d['sources']:
            self.assertEqual(s['scene_choice'],min(s['candidates'])[1])
            self.assertEqual(s['local_choice'],min(s['candidates'],
                             key=lambda x:(-s['local_support'][x[1]]['cells'],x))[1])
        masks = d['classification_20m']
        self.assertEqual(masks['union_by_year'],[169,377,4837])
        self.assertEqual(masks['all_years'],0)
        for key in ('checks','local_checks'):
            for trial in d[key]:
                self.assertEqual(sum(x['eligible'] for x in trial['common']),0)
                for pair,bound in zip(trial['paired'],masks['pairs']):
                    self.assertLessEqual(pair['eligible'],4*bound['cells'])


@unittest.skipUnless(np is not None,'requires numpy and Pillow')
class PixelChecks(unittest.TestCase):
    def test_papyrus_grading_independent_of_coordinates(self):
        try:
            import heqanakht_faces as faces
        except ModuleNotFoundError:
            self.skipTest('needs scipy')
        for t in read('data/research/heqanakht-faces.json')['trials']:
            self.assertEqual(faces.layout_key(t['bounds']), faces.VISIBLE)
            matrix = np.asarray(t['mirror']['scores'])
            self.assertEqual(faces.decide(matrix),faces.VISIBLE)
            self.assertFalse(faces.decide(np.ones((6,3))))

    def test_metadata_drift_is_separate_from_image_integrity(self):
        old = dict(sources=[dict(object=1,metadata_sha256='a',sha256='b')])
        fresh = dict(sources=[dict(object=1,metadata_sha256='c',sha256='b')])
        self.assertEqual(prints.verify_replay(old,fresh),[1])
        fresh['sources'][0]['sha256'] = 'z'
        with self.assertRaises(ValueError):
            prints.verify_replay(old,fresh)

    def test_score_only_changes_fail_replay(self):
        pages = {1: np.random.default_rng(13).integers(0,256,(400,960),dtype=np.uint8)}
        old = dict(sources=[],held_out=list(prints.held_out(pages)))
        for key in ('distances','matrix_sha256'):
            fresh = dict(sources=[],held_out=list(prints.held_out(pages)))
            self.assertEqual(prints.verify_replay(old,fresh),[])
            if key == 'distances':
                fresh['held_out'][0][key][0][0] += 0.001
            else:
                fresh['held_out'][0][key] = '0'*64
            with self.assertRaisesRegex(ValueError,'different scores'):
                prints.verify_replay(old,fresh)
            del fresh['held_out'][0][key]
            with self.assertRaisesRegex(ValueError,'different scores'):
                prints.verify_replay(old,fresh)

    def test_relabel_and_ties(self):
        base = np.random.default_rng(7).integers(0,256,(320,12),dtype=np.uint8)
        a,b = base.copy(),base.copy()
        a[:,-1] = b[:,0]
        pieces = {'a':a, 'b':b, 'c':255-b}
        self.assertEqual(prints.rank(pieces,'tone',0.8)['a'],('b',True))
        self.assertEqual(prints.rank({'x':255-b,'z':b,'w':a},'tone',0.8)['w'],('z',True))
        self.assertFalse(prints.rank(dict(pieces,c=b),'tone')['a'][1])

    def test_pixel_intersection_rejects_moving_denominator(self):
        red = np.full((2,4),1000)
        a = dict(red=red,nir=red*2,scl=np.array([[4,9]]))
        b = dict(red=red,nir=red*3,scl=np.array([[9,5]]))
        trial = ice.compare([a,b,a],0)
        self.assertEqual(trial['common'][0]['eligible'],0)
        self.assertEqual(trial['per_scene'][0]['above'],[4,4,0])
        self.assertEqual(ice.overlap([a['scl']==4,b['scl']==5,a['scl']==4])['all_years'],0)
        self.assertEqual(ice.measure(a,1000)[0].sum(),0)

    def test_tiff_predictor_wrap_resets_each_row(self):
        for bits,dtype in [(8,'u1'),(16,'<u2')]:
            diff = np.array([[2,2**bits-1],[3,1]],dtype=dtype)
            blob = zlib.compress(diff.tobytes())
            self.assertEqual(ice.unpack_block(blob,2,bits).tolist(),[[2,1],[3,4]])
            with self.assertRaises(ValueError):
                ice.unpack_block(blob[:-2],2,bits)


if __name__=='__main__':
    unittest.main()
