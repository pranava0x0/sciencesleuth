"""Offline aggregate and synthetic checks. No register details in fixtures."""
from copy import deepcopy
from dataclasses import replace
from datetime import date
import json
import re
import unittest

import surfside_registers as s


def example(amount=100, when=date(2024,6,7), number='alpha'):
    return s.Row('synthetic',number,when,amount,'fixture','Regular',False)


class Matching(unittest.TestCase):
    def setUp(self):
        self.pos = example()
        self.neg = example(-100,date(2024,7,2))

    def test_require_every_key(self):
        for field,value in [('amount',-101),('vendor','other'),('number','other'),('bank','other'),
                            ('when',self.pos.when),('when',date(2024,6,6))]:
            self.assertEqual(s.matches([self.pos],[replace(self.neg,**{field:value})]),[])
        self.assertEqual(s.matches([self.pos],[self.neg]),[(self.pos,self.neg)])

    def test_no_reuse_or_arbitrary_choice(self):
        with self.assertRaises(ValueError):
            s.matches([self.pos,self.pos],[self.neg])
        with self.assertRaises(ValueError):
            s.matches([self.pos],[self.neg,replace(self.neg,when=date(2024,7,3))])

    def test_month_window_and_same_day_alternative(self):
        other = example(100,self.neg.when,'beta')
        rows = (self.pos,other,self.neg)
        result = s.screen(rows)
        self.assertEqual((result['before_groups'],result['after_groups'],result['one_left']),(1,0,1))
        self.assertEqual(result['offset_count'],1)
        self.assertEqual(s.controls(rows)['groups_after_same_month'],1)
        self.assertEqual(s.screen(tuple(reversed(rows))),result)

    def test_small_group_counts_are_independent_of_amounts(self):
        def two_groups(a,b):
            rows = [example(a,number='alpha'),example(a,number='beta'),
                    example(a,number='gamma'),example(b,number='delta'),example(b,number='epsilon')]
            rows += [replace(rows[i],when=date(2024,7,2),amount=-rows[i].amount) for i in (0,1,3)]
            return s.screen(rows),s.controls(rows)
        first = two_groups(101,223)
        second = two_groups(971,409)
        self.assertEqual(first,second)
        outcome,checks = first
        self.assertEqual((outcome['eliminated_groups'],outcome['eliminated_checks'],
                          outcome['offset_count'],outcome['one_left']),(2,5,3,2))
        self.assertFalse(any('cents' in k for k in (*outcome,*checks)))
        self.assertTrue(all(type(v)==int and 0<=v<=8 for v in outcome.values()))

    def test_third_check_prevents_elimination(self):
        rows = [self.pos,example(number='beta'),example(number='gamma'),self.neg]
        result = s.screen(rows)
        self.assertEqual(result['after_groups'],1)
        self.assertEqual(result['after_checks'],2)
        self.assertEqual(result['eliminated_groups'],0)
        self.assertEqual(s.controls(rows)['ambiguous_without_number'],1)

    def test_draft_and_unmatched(self):
        rows = [replace(self.pos,kind='Bank Draft'),self.neg]
        result = s.screen(rows)
        self.assertEqual((result['unmatched'],result['regular_positive']),(1,0))

    def test_void_marker_requires_zero(self):
        for amount,code,marker in [('0.00','',False),('1.00','',True),('0.00','1',True)]:
            with self.assertRaises(ValueError):
                s.row('synthetic',code,'06/01/2024','Regular','0.00',amount,'alpha',marker)

    def test_summary_separates_negatives_and_zero(self):
        zero = s.row('synthetic','','06/01/2024','Regular','0.00','0.00','other',True)
        rows = (self.pos,replace(self.neg,when=date(2024,6,20)),zero)
        summary = [(1,100),(0,0),(2,-100),(0,0),(0,0),(3,0)]
        audit = s.reconcile(rows,s.WINDOWS[0],summary)
        self.assertEqual(audit['regular_negative'],1)
        self.assertEqual(audit['marked_zero'],1)
        for index,bad in [(2,(1,-100)),(2,(2,100)),(5,(3,1))]:
            invalid = list(summary)
            invalid[index] = bad
            with self.assertRaises(ValueError):
                s.reconcile(rows,s.WINDOWS[0],invalid)
        with self.assertRaises(ValueError):
            s.reconcile(rows,s.WINDOWS[1],summary)

    def test_cents(self):
        self.assertEqual(s.cents('-1,234.50'),-123450)
        for bad in ['1,2.00','1.1','--1.50','1.005','1.00 trailing']:
            with self.assertRaises(ValueError):
                s.cents(bad)

    def test_overlap_checks_sign_multiplicity_and_identity(self):
        first = example(-100,date(2024,8,8))
        tail = example(500,date(2024,8,27),'beta')
        result = s.overlap([first],[tail,first])
        self.assertEqual(result['later_cents'],500)
        self.assertEqual(result['overcount_cents'],-100)
        for wrong in [[first,first],[replace(first,amount=100)],[replace(first,vendor='other')]]:
            with self.assertRaises(ValueError):
                s.overlap([first],wrong)

    def test_reject_changed_inputs_before_extraction(self):
        with self.assertRaises(ValueError):
            s.parse(0,b'%PDF-unknown')


class Evidence(unittest.TestCase):
    def setUp(self):
        self.d = json.loads(s.RECEIPT.read_text())
        self.page = (s.ROOT/'docs/surfside.html').read_text()

    def test_headline(self):
        d = s.validate(self.d)
        sample = d['sample']
        self.assertEqual([sample[k] for k in ('rows','regular_positive','negative','matched',
                         'before_checks','before_groups','after_checks','after_groups',
                         'eliminated_checks','offset_count')],
                         [625,608,11,8,71,27,66,25,5,3])
        self.assertEqual((sample['june_to_august'],sample['august_other_same_day'],
                          sample['after_groups_with_same_date']),(4,2,0))
        self.assertEqual((d['calendar_days'],d['covered_days'],d['entry_days']),(92,84,20))
        self.assertEqual(d['controls'],dict(later_positive_pairs=0,one_cent_off_pairs=0,
            same_month_matches=3,groups_after_same_month=27,cross_month_matches=5,ignore_number_pairs=10,ambiguous_without_number=2))
        self.assertEqual(d['august'],dict(key_matches=148,full_field_matches=148,later_rows=22,
            later_cents=15486039,reused_numbers=0,naive_cents=208493117,overcount_cents=96503539))

    def test_mutations(self):
        for section,field in [('sample','offset_count'),('sample','matched'),('august','key_matches')]:
            d = deepcopy(self.d)
            d[section][field] += 1
            with self.assertRaises(ValueError):
                s.validate(d)
        self.d['reports'][0]['summary_void_count'] -= 1
        with self.assertRaises(ValueError):
            s.validate(self.d)

    def test_reject_wrong_windows_and_signs(self):
        for field in ('covered_days','entry_days','calendar_days'):
            d = deepcopy(self.d)
            d[field] += 1
            with self.assertRaises(ValueError):
                s.validate(d)
        for field in ('same_month_matches','cross_month_matches','groups_after_same_month'):
            d = deepcopy(self.d)
            d['controls'][field] += 1
            with self.assertRaises(ValueError):
                s.validate(d)
        d = deepcopy(self.d)
        d['controls'].update(same_month_matches=4,cross_month_matches=4)
        with self.assertRaises(ValueError):
            s.validate(d)
        for i in range(4):
            d = deepcopy(self.d)
            for field in ('negative_cents','summary_void_cents'):
                d['reports'][i][field] *= -1
            with self.assertRaises(ValueError):
                s.validate(d)

    def test_no_subgroup_amounts_in_output(self):
        self.assertEqual([k for k in self.d['sample'] if k.endswith('_cents')],['net_cents'])
        table = self.page.split('<div class="balance">',1)[1].split('</div>',1)[0]
        self.assertEqual(re.findall(r'<td>(.*?)</td>',table),['5','3','2'])
        for part in ('sample','controls','august'):
            d = deepcopy(self.d)
            d[part]['small_group_cents'] = 101
            with self.assertRaises(ValueError):
                s.validate(d)

    def test_only_aggregate_output(self):
        self.assertEqual(set(self.d),{'reports','archive','sample','august','controls',
                                     'calendar_days','covered_days','entry_days'})
        for section in ('sample','august','controls'):
            self.assertTrue(all(type(v)==int for v in self.d[section].values()))
        for r in self.d['reports']:
            self.assertEqual(set(r),set('url sha256 bytes pages start end rows net_cents regular_positive drafts regular_negative negative_cents marked_zero summary_void_count summary_void_cents'.split()))
            self.assertTrue(all(type(v)==int for k,v in r.items() if k not in ('url','sha256','start','end')))
        self.assertFalse(re.search(r'mailto:|tel:|[\w.-]+@[\w.-]+\.[a-z]+',self.page))

    def test_page_and_sources(self):
        for report in self.d['reports']:
            self.assertIn(report['url'],self.page)
            self.assertIn(f"{report['rows']} rows · ${report['net_cents']/100:,.2f}",self.page)
        self.assertEqual(self.page.count('name="window"'),3)
        for value in ('none: [27','month: [27','all: [25','−$10,618.54',
                      '$2,084,931.17','86.17%'):
            self.assertIn(value,self.page)
        for path in ['index.html','navigation.js','contributions.html']:
            self.assertIn('surfside.html',(s.ROOT/'docs'/path).read_text())


if __name__=='__main__':
    unittest.main()
