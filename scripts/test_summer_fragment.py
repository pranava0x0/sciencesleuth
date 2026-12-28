"""Offline regressions. Run with .venv-kepler/bin/python3 -B."""
import base64
from collections import Counter
from copy import deepcopy
import hashlib
import json
from pathlib import Path
from unittest.mock import patch
import summer_evidence_pages as pages
import unittest
import zlib

import dc_two_rows as dc

try:
    import numpy as np
    import scipy
    from PIL import Image
except ImportError:
    np = None
else:
    import fragment_borders as frag
    import robert_reference as ref
    import robert_summer as summer
    import papyrus_labels as paper

DATA = Path(__file__).resolve().parents[1]/'data/research'


def read(name):
    return json.loads((DATA/(name+'.json')).read_text())


def digest(b):
    return hashlib.sha256(b).hexdigest()


class Payments(unittest.TestCase):
    def setUp(self):
        a = dict(paymentDate='1/2/2024',agencyName='Test',vendorName='Example',
                 paymentNumber='1',voucherAmount='20',paymentAmount='20',voucherNumber='A')
        self.pair = [a,dict(a,paymentDate='2/5/2024',paymentNumber='2')]
        self.order = ('PO1',20,'RECEIVED','TEST','EXAMPLE','AA')

    def test_calendar_day_and_response_id(self):
        # 02:00 UTC on January 3 is still January 2 in Washington.
        rows = [dict(r,id=i) for i,r in enumerate(self.pair)]
        self.assertEqual(dc.sensitivity(rows,{1704247200000}),
                         dict(response='different',chronology='consistent'))
        rows[0]['id'] = 1
        self.assertEqual(dc.sensitivity(rows,{1704333600000}),
                         dict(response='same',chronology='early'))
        rows[1]['id'] = None
        for dates in ({None},set(),{1704247200000,1704333600000}):
            self.assertEqual(dc.sensitivity(rows,dates),dict(response='unknown',chronology='unknown'))

    def test_sensitivity_denominators(self):
        d = read('dc-two-rows')
        for name,early,same,different,both in [('full',8,(171,173),(4,15),(4,14)),
                                               ('half',57,(1,7),(0,792),(0,735))]:
            a = d['diagnostics'][name]
            self.assertEqual(a['chronology']['early']['n'],early)
            for test,expected in [(a['response']['same'],same),(a['response']['different'],different),
                                  (a['both_checks'],both)]:
                self.assertEqual((test['repeated'],test['n']),expected)
                self.assertEqual(test['repeated']+test['distinct']+test['missing'],test['n'])
            for group in ('response','chronology'):
                for key in ('n','repeated','distinct','missing'):
                    total = sum(g[key] for g in a[group].values())
                    self.assertEqual(total,d['comparisons'][name].get('pairs' if key=='n' else key,0))

    def test_units_and_order_versions(self):
        self.assertEqual(dc.base_po('PO1-V2'),'PO1')
        self.assertEqual(dc.base_po('PO1-V2a'),'PO1-V2a')
        for amount,expected in [(20,'full'),(40,'half'),(30,'other'),(20.001,'subcent_order')]:
            self.assertEqual(dc.category(self.pair,{('PO1',amount,*self.order[2:])}),expected)
        self.assertEqual(dc.category(self.pair,set()),'order_absent')
        self.assertEqual(dc.category(self.pair,{self.order,('PO2',*self.order[1:])}),'ambiguous_order')
        self.assertEqual(dc.category(self.pair,{('PO1',20,'CANCELED','','','')}),
                         'cancelled_unknown_or_nonpositive')

    def test_confounders(self):
        for changes,expected in [({'paymentNumber':'1'},'missing_or_reused_payment_ref'),
                                 ({'paymentAmount':40},'payment_total_differs'),
                                 ({'vendorName':'different'},'mixed_or_blank_vendorName'),
                                 ({'paymentDate':'1/2/2024'},'same_date'),
                                 ({'voucherAmount':'($20)'},'nonpositive')]:
            a,b = self.pair
            self.assertEqual(dc.category([a,dict(b,**changes)],{self.order}),expected)
        for placeholder in ('N/A','NONE','NA','0000','',None):
            self.assertFalse(dc.contract_id(placeholder))

    def test_voucher_not_payment(self):
        rows = [dict(r,contractNumber='N/A') for r in self.pair]
        for v,key in [('A','repeated'),('B','distinct'),(None,'missing')]:
            rows[1]['voucherNumber'] = v
            flags = dc.traits(rows,self.order,True,False,False)
            self.assertEqual(flags[key],1)
            self.assertEqual(flags['same_contract'],0)
            self.assertEqual(flags['clean_labels_distinct_unshared'],0)

    def test_counts_and_privacy(self):
        data = read('dc-two-rows')
        self.assertEqual(sum(data['exclusive_outcomes'].values()),data['two_row_orders'])
        self.assertEqual(data['two_row_orders'],18748)
        for key,expected in [('full',(175,7,6)),('half',(1,798,0))]:
            c = data['comparisons'][key]
            self.assertEqual(tuple(c.get(k,0) for k in ('repeated','distinct','missing')),expected)
            self.assertEqual(sum(expected),data['exclusive_outcomes'][key])
            for suffix in ('_without_prior','_outside_both'):
                self.assertLessEqual(data['comparisons'][key+suffix]['pairs'],sum(expected))
        # No string values except SHA-256 digests, including nested statistics.
        def visit(obj):
            if isinstance(obj,dict):
                for item in obj.values():
                    visit(item)
            elif isinstance(obj,list):
                for item in obj:
                    visit(item)
            elif isinstance(obj,str):
                self.assertRegex(obj,r'^[a-f0-9]{64}$')
            else:
                self.assertIsInstance(obj,int)
        visit(data)


class Ledger(unittest.TestCase):
    def test_cut_first_joins(self):
        native = read('fragment-native')
        self.assertEqual(digest((DATA/'fragment-native.json').read_bytes()),
                         '4c30390d98aea76781dfa1b202d5dd717ae92a4564ee60e9735b7f12bd256508')
        expected = {'fragment-borders':dict(aligned_full=44,shifted_full=31),
                    'fragment-alignment':dict(aligned_full=44,aligned_trim=41,aligned_search=38,
                                              shifted_full=27,shifted_trim=26,shifted_search=37)}
        self.assertEqual(native.keys(),expected.keys())
        for file,modes in expected.items():
            objects = {s['object'] for s in read(file)['sources']}
            available = {(obj,i) for obj in objects for i in (0,1,4,5,6,9,10)}
            self.assertEqual(native[file].keys(),modes.keys())
            for mode,n in modes.items():
                row = native[file][mode]
                joins = set(map(tuple,row['joins']))
                self.assertTrue(joins<=available)
                self.assertEqual((row['correct'],len(joins),len(row['joins']),row['errors']),(n,n,n,[]))

    def test_rendered_pages(self):
        for path,content in pages.build():
            self.assertEqual(path.read_text(),content)
            self.assertIn('navigation.js',content)
            self.assertIn('href="#main"',content)
            listings = ('method-tests.html',) if 'method-tests.html' in content else ('index.html','contributions.html')
            for name in listings:
                self.assertIn(path.name,(pages.DOCS/name).read_text())
            self.assertNotIn('<img',content)
            self.assertNotIn('mailto:',content)
        self.assertIn('4 of 14',(pages.DOCS/'dc-voucher-pairs.html').read_text())

    def test_interior_controls_and_abstentions(self):
        t = read('papyrus-interiors')['tests']
        self.assertEqual([q['object'] for q in t],[545445,545445,545446])
        for q in t:
            self.assertEqual([s['object'] for s in q['scores']],list(range(545445,545453)))
            for s in q['scores']:
                self.assertEqual(s['ncc'] is None,s['pixels']<500)
        self.assertEqual([q['scores'][0]['pixels'] for q in t[:2]],[0,0])
        self.assertEqual(t[2]['scores'][1]['ncc'],.481189)
        self.assertEqual(sum(s['ncc'] is not None for s in t[2]['scores']),4)


@unittest.skipIf(np is None,'use the project pixel environment')
class Fragments(unittest.TestCase):
    def test_protocol_and_disjoint(self):
        old = read('print-neighbors')['sources']
        for file,protocol,group in [('fragment-borders','summer-fragment',frag.IDS),
                                    ('fragment-alignment','alignment',frag.NEW_IDS)]:
            result = read(file)
            self.assertEqual(result['protocol'],digest((DATA/(protocol+'-protocol-2026-12-26.md')).read_bytes()))
            new = result['sources']
            frag.disjoint(old,new,group)
            for field in ('image','accession','sha256'):
                corrupted = deepcopy(new)
                corrupted[0][field] = old[-1][field]
                with self.assertRaises(ValueError):
                    frag.disjoint(old,corrupted,group)
            old += new

    def test_no_hidden_pixels_and_side_independence(self):
        page = np.random.default_rng(1).integers(0,256,(400,960),dtype='u1')
        tokens,_ = frag.prepare({7:page},True)
        page[:,240:320] = 0
        page[:,76:84] = 0
        after,_ = frag.prepare({7:page},True)
        self.assertEqual(set(tokens),set(after))
        piece = next(iter(tokens.values())).copy()
        piece[:,:4] = 10
        self.assertEqual(frag.uniform(piece),[True,False])
        piece[:,4:] = 255
        self.assertEqual(frag.uniform(piece),[True,True])

    def test_shift_direction_and_ties(self):
        rng = np.random.default_rng(24)
        a,b,c = [rng.integers(0,256,(320,72),dtype='u1') for _ in range(3)]
        b[5:,0] = a[:-5,-1]
        offsets = {}
        scores = frag.rank(dict(a=a,b=b,c=c),'search',offsets)
        self.assertEqual((offsets['a'],scores['a'][:2]),(5,('b',0)))
        tied = frag.rank(dict(a=a,b=b,c=b),'search')
        self.assertEqual(tied['a'][1:3],(0,0))

    def test_all_receipts(self):
        for file in ('fragment-borders','fragment-alignment'):
            d = read(file)
            for condition,trial in d['trials'].items():
                for mode,run in (trial.items() if 'full' in trial else [('full',trial)]):
                    rows = run['rows']
                    by_key = {(r[0],r[1]):r for r in rows}
                    self.assertEqual(len(by_key),100)
                    self.assertEqual(Counter(r[11] for r in rows),dict(available=70,terminal=10,withheld=20))
                    flags = {r[3]:r[4:6] for r in rows}
                    self.assertEqual(digest(json.dumps(flags,sort_keys=True,separators=(',',':')).encode()),
                                     run['flags_sha256'])
                    exact = 0
                    for r in rows:
                        obj,i,shift,k,low,high,other,j,cost,out,inc,kind,correct,*rest = r
                        winner = by_key[other,j]
                        self.assertNotEqual((obj,i),(other,j))
                        self.assertEqual(correct,(obj,i+1)==(other,j))
                        self.assertEqual(kind,'terminal' if i==11 else 'available' if (obj,i+1) in by_key else 'withheld')
                        self.assertLessEqual(cost,out)
                        strict = cost*5 < 4*min(out,inc)
                        self.assertEqual(rest[:4],[cost<min(out,inc),strict,strict and not(high or winner[4]),
                                                   strict and i!=11 and j!=0])
                        if len(rest)>4 and correct and rest[2]:
                            exact += rest[4]==shift-winner[2]
                    if 'exact_offsets' in run:
                        self.assertEqual(exact,run['exact_offsets'])
                    for col,rule in enumerate(('ordinary','strict','veto','ideal'),13):
                        scores = run['rules'][rule]
                        accepted = [r for r in rows if r[col]]
                        hits = sum(r[12] for r in accepted)
                        self.assertEqual(scores['correct'],hits)
                        for kind in ('available','terminal','withheld'):
                            self.assertEqual(scores.get('false_'+kind,0),
                                             sum(r[11]==kind and not r[12] for r in accepted))
                        self.assertEqual(scores['passed'],hits>=35 and hits==len(accepted))

    def test_papyrus_fit_uses_left_only(self):
        a,b = np.random.default_rng(17).normal(size=(2,320,480))
        fit = paper.fit(a,b)
        a[:,240:] = 0
        b[:,240:] = 0
        self.assertEqual(fit[1],paper.fit(a,b)[1])
        result = read('papyrus-labels')
        winner = max(result['tests'],key=lambda d:d['right_ncc'])
        self.assertEqual(winner['object'],545446)
        self.assertTrue(all(d['public_domain'] for d in result['sources']))
        self.assertEqual(len(result['tests']),8)


@unittest.skipIf(np is None,'use the project pixel environment')
class Summer(unittest.TestCase):
    def test_all_dates_and_counts(self):
        d = read('robert-summer')
        self.assertEqual(summer.analyze(d['sources']),d['results'])
        saved = d['results']['summer']
        years = []
        for season in d['sources']:
            days = {}
            for s in season['scenes']:
                bits = zlib.decompress(base64.b64decode(s['packed']))
                indices = {8*i+j for i,b in enumerate(bits) if b for j in range(8) if b & (128>>j)}
                days.setdefault(s['time'][:10],set()).update(indices)
            years.append(days)
        def common(skip=None):
            totals = [sum((Counter(m) for day,m in y.items() if day!=skip),Counter()) for y in years]
            return set.intersection(*[{i for i,n in c.items() if n>=2} for c in totals])
        self.assertEqual(len(common()),111)
        self.assertEqual(len(common('2023-01-06')),saved['without_day']['2023-01-06'])
        self.assertEqual(d['results']['interior']['common'],[419,6,0])

    def test_duplicate_day_and_corruption(self):
        season = read('robert-summer')['sources'][0]
        row = season['scenes'][0]
        season['scenes'] = [row,dict(row,id=row['id']+'_other')]
        self.assertEqual(len(summer.unpack(season)),1)
        season['scenes'][1]['id'] = row['id']
        with self.assertRaises(ValueError):
            summer.unpack(season)
        season['scenes'] = [dict(row,mask_sha256='0'*64)]
        with self.assertRaises(ValueError):
            summer.unpack(season)

    def test_neighborhood_and_leave_one_out(self):
        layer = np.ones((5,5),bool)
        days = [{str(i)+str(j):layer for j in range(2)} for i in range(3)]
        counts = summer.summarize(days,True)
        self.assertEqual(counts['common'],[9,9,0])
        self.assertEqual(set(counts['without_day'].values()),{0})

    def test_reference_offline(self):
        masks = read('robert-reference-masks')
        with patch.object(ref.subprocess,'check_output',side_effect=AssertionError):
            rows = ref.replay(masks)
        self.assertEqual(rows,read('robert-reference')['comparisons'])
        self.assertEqual([r['tests'][0]['cells'] for r in rows],[2735,2793,2677,2780,2691])
        self.assertEqual([r['tests'][0]['february'] for r in rows],[1,0,2,2,0])
        self.assertEqual([r['repeat_inside'] for r in rows],[47]*5)
        # Recount every threshold and placement by set intersection.
        annual = []
        for season in read('robert-summer')['sources']:
            dates = {}
            for scene in season['scenes']:
                dates.setdefault(scene['time'][:10],set()).update(pages.bits(scene))
            count = Counter(i for day in dates.values() for i in day)
            annual.append({i for i,k in count.items() if k>=2})
        common = set.intersection(*annual)
        for m,row in zip(masks['placements'],rows):
            self.assertEqual(len(pages.bits(m['inside'])&common),row['repeat_inside'])
            for t,r in zip(m['thresholds'],row['tests']):
                selected = pages.bits(t)
                self.assertEqual(len(selected),r['cells'])
                self.assertEqual(len(selected&common),0)
                self.assertEqual(len(selected&annual[0]),0)

    def test_reference_rejects_corruption(self):
        for variant in ('missing','hashed','shifted','wrong_counts'):
            m = read('robert-reference-masks')
            p = m['placements']
            if variant=='missing':
                p.pop()
            if variant=='hashed':
                p[0]['inside']['sha256'] = '0'*64
            if variant=='shifted':
                p.reverse()
            if variant=='wrong_counts':
                p[0]['thresholds'][0] = p[1]['thresholds'][0]
            with self.assertRaises(ValueError):
                ref.replay(m)

    def test_registration_and_class_mass(self):
        # A 20 m translation moves a center exactly one column or row.
        centers = (np.array([500]),np.array([2200]))
        pos = []
        for dx,dy in ((0,0),(20,0),(0,20)):
            hits,inside = ref.bin_centers(centers,dx,dy)
            pos.append(np.argwhere(hits & inside)[0])
        np.testing.assert_array_equal(pos[1]-pos[0],[0,1])
        np.testing.assert_array_equal(pos[2]-pos[0],[-1,0])
        d = read('robert-reference')
        self.assertTrue(all(t['all_summers']==0 for r in d['comparisons'] for t in r['tests']))
        audit = read('robert-classes')
        self.assertEqual(audit['common2'],111)
        for s in audit['audits']:
            self.assertEqual(len(s['classes_on_reference']),s['tile_scenes'])
            self.assertEqual(sum(s['reference_by_days']),2735)
            self.assertTrue(all(len(h)==12 and sum(h)==2735 for h in s['classes_on_reference'].values()))
            self.assertEqual(sum(i*n for i,n in enumerate(s['reference_by_days'])),
                             sum(h[4]+h[5] for h in s['classes_on_reference'].values()))


if __name__=='__main__':
    unittest.main()
