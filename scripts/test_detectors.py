"""Tests for the DC spending detectors: synthetic cases for each rule, then checks that the frozen
inputs give the counts the pages quote. Run: python3 scripts/test_detectors.py"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from detectors import (ALL, card_awards, card_bunching, card_cap, card_food, card_identical, card_over_limit, card_splits,  # noqa: E402
                       common, order_council, order_labels, order_revisions, vendor_share, weekend_holiday)
import run_detectors  # noqa: E402


def frozen(fields, rows):
    return {'fields': fields, 'rows': rows}


class Synthetic(unittest.TestCase):
    def test_bunching_flags_pile_up(self):
        bins = [[b, 100] for b in range(10, 55)]
        bins[49 - 10][1] = 300
        near = [['A', 'near', 30], ['A', 'base', 80], ['B', 'near', 30], ['B', 'base', 240]]
        r = card_bunching.analyze({'bins': frozen(['bin100', 'n'], bins), 'agency_near': frozen(['agency', 'band', 'n'], near)}, card_bunching.PARAMS)
        five = r['limits'][-1]
        self.assertEqual(five['ratio'], 3.0)
        self.assertTrue(five['flag'])
        self.assertEqual([f['agency'] for f in r['flags']], ['A'])  # A: 8*30/80 = 3.0; B: 1.0

    def test_splits_sets_hotels_apart(self):
        rows = [['A', 'HOTEL ARBORETUM', 0, 5, 21000, 4000], ['A', 'METROPOLITAN', 0, 5, 21000, 4000],
                ['A', 'SMALL', 0, 5, 19999, 3000], ['A', 'DISPUTE REBILL', 0, 5, 30000, 3000]]
        r = card_splits.analyze({'same_day': frozen(['agency', 'vendor', 'day_ms', 'n', 't', 'lo'], rows)}, card_splits.PARAMS)
        self.assertEqual([f['vendor'] for f in r['flags']], ['METROPOLITAN'])
        self.assertEqual(r['explained'][0]['kind'], 'lodging')
        self.assertEqual(card_splits.kind('UNITED RENTALS'), '')

    def test_identical_marks_round_amounts(self):
        rows = [['A', 'IN *EDCONNECTIVE', 0, 2500.0, 8], ['A', 'HOTEL X', 0, 2646.0, 9], ['A', 'Y', 0, 2500.0, 4]]
        r = card_identical.analyze({'groups': frozen(['AGENCY', 'VENDOR_NAME', 'TRANSACTION_DATE', 'TRANSACTION_AMOUNT', 'N'], rows)}, card_identical.PARAMS)
        self.assertEqual(len(r['flags']), 1)
        self.assertTrue(r['flags'][0]['round_amount'])
        self.assertEqual(r['lodging_groups'], 1)

    def test_over_limit_totals(self):
        rows = [['A', 'S', 2, 60000.0, 40000.0], ['B', 'T', 1, 11000.0, 11000.0]]
        r = card_over_limit.analyze({'pairs': frozen(['agency', 'vendor', 'n', 't', 'mx'], rows)}, card_over_limit.PARAMS)
        self.assertEqual((r['charges'], r['total'], len(r['flags'])), (3, 71000.0, 1))

    def test_weekend_share(self):
        p = dict(weekend_holiday.PARAMS, min_charges=10)
        wk = frozen(['agency', 'n', 't'], [['A', 5, 1.0], ['B', 1, 1.0]])
        alld = frozen(['agency', 'n', 't'], [['A', 20, 1.0], ['B', 80, 1.0]])
        r = weekend_holiday.analyze({'weekend': wk, 'all_days': alld}, p)
        self.assertAlmostEqual(r['citywide_share'], 0.06)
        self.assertEqual([f['agency'] for f in r['flags']], ['A'])

    def test_weekend_days_2025(self):
        self.assertEqual(len(common.weekend_and_holidays(2025, weekend_holiday.PARAMS['holidays'])), 116)

    def test_revision_parse(self):
        self.assertEqual(order_revisions.revisions('PO584810-V12'), 12)
        self.assertEqual(order_revisions.revisions('PO1'), 1)

    def test_revision_lists_prefer_fresh_fetch(self):
        f = ['ponumber', 'pototal', 'ordereddate', 'agency', 'supplier', 'contract']
        band = {'fields': ['revisions', 'size', 'n', 't'], 'rows': [['v10plus', '1m', 1, 2e6], ['v1', '1m', 9, 9e6]]}
        old = {'fields': f, 'rows': [['PO1-V10', 2e6, 0, 'OLD', 'S', 'C']]}
        new = {'fields': f, 'rows': [['PO2-V11', 3e6, 0, 'NEW', 'S', 'C']]}
        empty = {'fields': f, 'rows': []}
        out = order_revisions.analyze({'by_band': band, 'largest': old, 'largest_v10': new, 'largest_v5to9': empty}, order_revisions.PARAMS)
        self.assertEqual([x['order'] for x in out['flags']], ['PO2-V11'])
        out = order_revisions.analyze({'by_band': band, 'largest': old}, order_revisions.PARAMS)
        self.assertEqual([x['order'] for x in out['flags']], ['PO1-V10'])

    def test_dedupe_mayor_offices(self):
        rows = [{'agency': a, 'n': 4, 't': 35308.13} for a in ['EOM', 'MONC', 'MOTA']] + [{'agency': 'DGS', 'n': 4, 't': 1.0}]
        out, groups = common.dedupe_identical(rows, ['agency'], ['n', 't'])
        self.assertEqual(len(out), 2)
        self.assertEqual(groups, [['EOM', 'MONC', 'MOTA']])

    def test_rows_from_features_maps_plain_queries_by_name(self):
        q = common.Query(layer='x', where='1=1', fields=['a', 'b'], out_fields=['a', 'b'])
        rows = common.rows_from_features(q, [{'attributes': {'b': 2, 'a': 'one  two'}}])
        self.assertEqual(rows, [['one two', 2]])

    def test_dedupe_two_copies_and_zero_values(self):
        rows = [{'agency': a, 'n': 2, 't': 10.0} for a in ['OCA', 'ORE']] + [{'agency': a, 'n': 0, 't': 0} for a in ['X', 'Y', 'Z']]
        out, groups = common.dedupe_identical(rows, ['agency'], ['n', 't'], min_copies=2)
        self.assertEqual(groups, [['OCA', 'ORE']])
        self.assertEqual(len(out), 4)

    def test_keyword_rows_collapse_for_copied_agencies(self):
        rows = [{'agency': 'OCA', 'n': 1, 't': 5.0}, {'agency': 'ORE', 'n': 1, 't': 5.0}, {'agency': 'DGS', 'n': 1, 't': 5.0}]
        out, groups = order_labels.collapse_pairs(rows, [['OCA', 'ORE']])
        self.assertEqual([r['agency'] for r in out], ['OCA', 'DGS'])
        self.assertEqual(groups, [['OCA', 'ORE']])

    def test_partial_run_keeps_latest(self):
        import tempfile, json as _j
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            (out / 'latest.json').write_text(_j.dumps({'run_date': '2000-01-01', 'folder': 'detectors/2000-01-01/'}))
            old = run_detectors.OUT
            run_detectors.OUT = out
            try:
                run_detectors.main(['--only', 'card_splits', '--date', '2099-01-01'])
            finally:
                run_detectors.OUT = old
            self.assertEqual(_j.loads((out / 'latest.json').read_text())['run_date'], '2000-01-01')
            self.assertTrue((out / '2099-01-01' / 'card_splits.json').exists())

    def test_vendor_share_uses_all_buckets(self):
        raw = frozen(['agency', 'bucket', 'n', 't'], [['A', 'k', 1, 60.0], ['A', 'nc', 1, 20.0], ['A', 'none', 1, 20.0]])
        pairs = frozen(['agency', 'supplier', 'n', 't'], [['A', 'S', 1, 80.0]])
        r = vendor_share.analyze({'by_agency_raw': raw, 'top_pairs': pairs}, dict(vendor_share.PARAMS, min_pair_total=1))
        self.assertEqual(r['pairs'][0]['share'], 0.8)

    def test_query_urls_build(self):
        for m in ALL:
            for q in m.queries(m.PARAMS).values():
                self.assertTrue(q.url().startswith('https://maps2.dcgis.dc.gov/'))
        self.assertIn('OBJECT_ID', order_labels.queries(order_labels.PARAMS)['title_keywords'].url())

    def test_rows_from_features_keeps_order(self):
        q = common.Query('x', '1=1', ['bin100', 'n'], ['FLOOR(TRANSACTION_AMOUNT/100)'], [('count', 'OBJECTID', 'n')])
        self.assertEqual(common.rows_from_features(q, [{'attributes': {'EXPR1': 49, 'N': 1509}}]), [[49, 1509]])


    def test_rows_from_features_collapses_spaces(self):
        q = common.Query('x', '1=1', ['agency', 'n'], ['AGENCY'], [('count', 'OBJECTID', 'n')])
        self.assertEqual(common.rows_from_features(q, [{'attributes': {'AGENCY': 'Department of  Youth Rehabilitation Services', 'N': 2}}]),
                         [['Department of Youth Rehabilitation Services', 2]])

    def test_category_query_allows_doubled_spaces(self):
        from detectors import card_merchant_categories as c
        self.assertIn("LIKE '%GIFT%CARD%'", c.queries(c.PARAMS)['by_category'].where)

    def test_no_contract_query_counts_placeholders(self):
        where = order_labels.queries(order_labels.PARAMS)['by_agency_raw'].group_by[1]
        self.assertIn("UPPER(CONTRACTNUMBER) IN ('N/A'", where)

    def test_cap_limit_in_effect(self):
        expr = card_cap.over_expr(card_cap.PARAMS)
        self.assertIn("TRANSACTION_DATE < TIMESTAMP '2014-09-02 00:00:00' AND TRANSACTION_AMOUNT > 2500", expr)
        self.assertIn("TRANSACTION_DATE >= TIMESTAMP '2014-09-02 00:00:00' AND TRANSACTION_DATE < TIMESTAMP '2025-10-29 00:00:00' "
                      "AND TRANSACTION_AMOUNT > 5000", expr)
        self.assertTrue(expr.endswith("TRANSACTION_DATE >= TIMESTAMP '2025-10-29 00:00:00' AND TRANSACTION_AMOUNT > 10000)"))

    def test_cap_flags_and_shares(self):
        caps = {'sources': {'s': {'name': 'x'}}, 'caps': [{'id': 'card_limit', 'cap': '', 'why': '', 'lawful_exceedance': '',
                                                             'who_approves': '', 'public_record': '', 'audits': [['s', 'f']]}]}
        data = {'caps': caps,
                'by_year': frozen(['year', 'band', 'n', 't'], [[2022, 'over', 30, 200000.0], [2022, 'within', 970, 800000.0], [2016, 'over', 1, 9.0]]),
                'by_agency': frozen(['agency', 'n', 't', 'mx'], [['A', 26, 50000.0, 9000.0], ['B', 4, 150000.0, 90000.0], ['C', 1, 6000.0, 6000.0]]),
                'snow_2016': frozen(['vendor', 'n', 't', 'mx', 'first', 'last'], [['SNOW', 1, 9.0, 9.0, 0, 0]])}
        r = card_cap.analyze(data, card_cap.PARAMS)
        self.assertEqual((r['charges'], r['share_of_dollars']), (30, 0.2))
        self.assertEqual([f['agency'] for f in r['flags']], ['B', 'A'])
        self.assertEqual(r['by_year'][0]['emergency_total'], 9.0)

    def test_food_flags_large_and_context(self):
        caps = {'sources': {}, 'caps': [{'id': 'food', 'cap': '', 'why': '', 'lawful_exceedance': '', 'who_approves': '',
                                          'public_record': '', 'audits': []}]}
        data = {'caps': caps, 'context': {'card_charges': {'7': {'note': 'event'}}},
                'by_category': frozen(['mcc', 'n', 't', 'mx'], [['CATERERS', 2, 30000.0, 20000.0]]),
                'by_agency': frozen(['agency', 'n', 't', 'mx'], [['A', 2, 30000.0, 20000.0]]),
                'large': frozen(['id', 'agency', 'vendor', 'date_ms', 'amount'], [[7, 'A', 'X', 1743739200000, 20000.0], [8, 'A', 'Y', 0, 10000.0]])}
        r = card_food.analyze(data, card_food.PARAMS)
        self.assertEqual([f['public_context'] for f in r['flags']], ['event', 'none found'])
        self.assertEqual(r['flags'][0]['date'], '2025-04-04')

    def test_food_query_allows_doubled_spaces(self):
        self.assertIn("LIKE 'EATING%PLACES%'", card_food.queries(card_food.PARAMS)['by_agency'].where)

    def test_awards_near_and_over(self):
        caps = {'sources': {}, 'caps': [{'id': 'awards', 'cap': '', 'why': '', 'lawful_exceedance': '', 'who_approves': '',
                                          'public_record': '', 'audits': []}]}
        big = [[1, 'A', 'MINT', 0, 24960.0], [2, 'B', 'TROPHY', 0, 4998.2], [3, 'B', 'TROPHY', 0, 4400.0]]
        data = {'caps': caps, 'by_agency': frozen(['agency', 'n', 't', 'mx'], [['A', 1, 24960.0, 24960.0], ['B', 2, 9398.2, 4998.2]]),
                'large': frozen(['id', 'agency', 'vendor', 'date_ms', 'amount'], big)}
        r = card_awards.analyze(data, card_awards.PARAMS)
        self.assertEqual((len(r['over_card_limit']), r['near_limit']['charges'], len(r['flags'])), (1, 1, 1))
        self.assertIn("NOT LIKE '%MINTON%'", card_awards.queries(card_awards.PARAMS)['by_agency'].where)

    def test_council_kind_by_order(self):
        caps = {'sources': {}, 'caps': [{'id': 'council_1m', 'cap': '', 'why': '', 'lawful_exceedance': '', 'who_approves': '',
                                          'public_record': '', 'audits': []}]}
        largest = frozen(['ponumber', 'pototal', 'ordereddate', 'agency', 'supplier', 'contract'],
                         [['PO1-V10', 2e6, 0, 'X', 'S', 'C1'], ['PO2-V10', 2e6, 0, 'X', 'S', 'C1'], ['PO3-V5', 5e5, 0, 'X', 'S', 'C2']])
        lims = frozen(['contract', 'kind', 'records', 'note', 'by_order', 'order_notes'],
                      [['C1', 'each_step', [], '', {'PO2-V10': 'filed_amount_exceeded'}, {'PO2-V10': 'late'}]])
        data = {'caps': caps, 'largest': largest, 'lims': lims, 'council': {'by_contract': {'K': []}},
                'line_orders': {'rows': [{'CONTRACTNUMBER': 'K', 'POTOTAL': 995000}]}}
        r = order_council.analyze(data, order_council.PARAMS)
        self.assertEqual([o['kind'] for o in r['orders']], ['each_step', 'filed_amount_exceeded'])
        self.assertEqual(r['orders'][1]['note'], 'late')
        self.assertEqual(r['line_comparison']['just_under'], {'orders': 1, 'searched': 1, 'found': 0})


class Frozen(unittest.TestCase):
    """The frozen inputs reproduce the figures the pages quote."""
    @classmethod
    def setUpClass(cls):
        cls.out = {m.NAME: run_detectors.run(m)['result'] for m in ALL}

    def test_over_limit(self):
        self.assertEqual((self.out['card_over_limit']['charges'], self.out['card_over_limit']['total']), (87, 2438729.91))

    def test_bunching(self):
        self.assertEqual(self.out['card_bunching']['limits'][-1]['charges'], 1509)

    def test_weekend(self):
        self.assertEqual(round(self.out['weekend_holiday']['citywide_share'], 3), 0.088)

    def test_revisions(self):
        r = self.out['order_revisions']
        self.assertEqual((r['large']['orders'], r['large']['heavily_revised']), (2134, 78))
        self.assertEqual(r['flags'][0]['order'], 'PO584810-V12')

    def test_identical(self):
        self.assertIn('IN *EDCONNECTIVE', [f['vendor'] for f in self.out['card_identical']['flags']])

    def test_mayor_duplicates_collapsed(self):
        self.assertIn('EOM', self.out['order_labels']['duplicate_listings'][0])

    def test_merchant_categories(self):
        self.assertEqual(self.out['card_merchant_categories']['total'], 358554.36)

    def test_no_contract_agencies(self):
        self.assertEqual(len(self.out['order_labels']['no_contract']), 16)

    def test_shares_are_fractions(self):
        for p in self.out['vendor_share']['pairs']:
            self.assertLessEqual(p['share'], 1)

    def test_cap(self):
        r = self.out['card_cap']
        self.assertEqual((r['charges'], r['total']), (548, 5834219.44))
        self.assertEqual((r['emergency_2016']['charges'], r['emergency_2016']['total']), (117, 22570829.82))

    def test_food(self):
        self.assertEqual((self.out['card_food']['charges'], self.out['card_food']['total']), (1839, 1617985.94))

    def test_awards(self):
        r = self.out['card_awards']
        self.assertEqual((r['charges'], r['total'], r['near_limit']['charges']), (531, 676586.43, 15))

    def test_council(self):
        self.assertEqual(self.out['order_council']['counts'],
                         {'each_step': 4, 'after_the_fact': 3, 'filed_amount_exceeded': 1, 'term_unclear': 3, 'none_found': 3, 'not_a_contract': 1})


if __name__ == '__main__':
    unittest.main()
