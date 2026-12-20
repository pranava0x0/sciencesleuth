"""Tests for the DC spending detectors: synthetic cases for each rule, then checks that the frozen
inputs give the counts the pages quote. Run: python3 scripts/test_detectors.py"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from detectors import (ALL, card_bunching, card_identical, card_over_limit, card_splits, common, order_labels, order_revisions,  # noqa: E402
                       vendor_share, weekend_holiday)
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

    def test_dedupe_mayor_offices(self):
        rows = [{'agency': a, 'n': 4, 't': 35308.13} for a in ['EOM', 'MONC', 'MOTA']] + [{'agency': 'DGS', 'n': 4, 't': 1.0}]
        out, groups = common.dedupe_identical(rows, ['agency'], ['n', 't'])
        self.assertEqual(len(out), 2)
        self.assertEqual(groups, [['EOM', 'MONC', 'MOTA']])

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


if __name__ == '__main__':
    unittest.main()
