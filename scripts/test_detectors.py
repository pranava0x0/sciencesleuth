"""Tests for the DC spending detectors: synthetic cases for each rule, then checks that the frozen
inputs give the counts the pages quote. Run: python3 scripts/test_detectors.py"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from detectors import (ALL, card_awards, card_bunching, card_cap, card_food, card_identical, card_over_limit, card_splits,  # noqa: E402
                       common, contract_ceilings, contract_series, contract_spend, contracts, order_digits, order_duplicates, order_outsize, rules, order_council, order_labels, order_revisions, vendor_share, weekend_holiday)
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


CF = ['contract', 'period', 'title', 'vendor', 'agency', 'start', 'end', 'award', 'amount']


class ContractSynthetic(unittest.TestCase):
    def test_keys(self):
        self.assertEqual(contracts.contract_key('cw 119312 - Mod 2'), 'CW119312')
        self.assertEqual(contracts.vendor_key('Acme Co., Inc.'), contracts.vendor_key('ACME'))
        self.assertTrue(contracts.is_schedule('DCSS - IT equipment'))

    def test_ceilings_count_the_pile_under_the_line(self):
        rows = [[f'CW{i}', 'Base Period', 'Work', 'V', 'A', '2024-01-01', '2024-12-31', '2024-01-01', 300_000 + 25_000 * (i % 68)] for i in range(680)]
        rows += [[f'CX{i}', 'Base Period', 'Work', 'V', 'A', '2024-01-01', '2024-12-31', '2024-01-01', 990_000] for i in range(100)]
        r = contract_ceilings.analyze({'contracts': frozen(CF, rows)}, contract_ceilings.PARAMS)
        self.assertGreater(r['bunching']['ratio'], 3)
        self.assertEqual(r['repeated_amounts'][0]['amount'], 990_000)
        self.assertTrue(all(pl['ratio'] < 2 for pl in r['placebos']))

    def test_series_needs_three_contracts_inside_a_year(self):
        def row(c, start, amount, vendor='Acme Inc', title='Shelter staffing'):
            return [c, 'Base Period', title, vendor, 'A', start, start[:8] + '28', start, amount]
        rows = [row('CW1', '2024-01-01', 400_000), row('CW2', '2024-02-01', 400_000), row('CW3', '2024-03-01', 400_000),
                row('CW4', '2024-01-01', 600_000, 'Other LLC'), row('CW5', '2024-02-01', 600_000, 'Other LLC'),       # two contracts only
                row('CW6', '2022-01-01', 400_000, 'Slow LLC'), row('CW7', '2023-06-01', 400_000, 'Slow LLC'), row('CW8', '2024-12-01', 400_000, 'Slow LLC'),  # too far apart
                row('CW9', '2024-01-01', 400_000, 'Sched LLC', 'DCSS supplies'), row('CW10', '2024-02-01', 400_000, 'Sched LLC', 'DCSS supplies'), row('CW11', '2024-03-01', 400_000, 'Sched LLC', 'DCSS supplies')]
        council = {'by_contract': {'CW1': [{'number': 'B1', 'introduced': '2024-01-02'}], 'CW2': [], 'CW3': []}, 'by_vendor': {}, 'vendor_of': {}}
        r = contract_series.analyze({'contracts': frozen(CF, rows), 'council': council}, contract_series.PARAMS)
        self.assertEqual([g['vendor'] for g in r['groups']], ['Acme Inc'])
        g = r['groups'][0]
        self.assertEqual((g['contracts'], g['total'], g['one_month_or_less'], g['contracts_with_council_filing_by_number']), (3, 1_200_000, 3, 1))
        self.assertEqual(len(r['flags']), 1)

    def test_spend_compares_one_fiscal_year_with_the_largest_listed_amount(self):
        rows = [['CW10001', 'Base Period', 'Shelter', 'Acme', 'A', '2024-01-01', '2024-12-31', '2024-01-01', 800_000],
                ['CW10002', 'Base Period', 'Big', 'Acme', 'A', '2024-01-01', '2024-12-31', '2024-01-01', 2_000_000],
                ['CW10003', 'Base Period', 'Small', 'Acme', 'A', '2024-01-01', '2024-12-31', '2024-01-01', 800_000]]
        orders = frozen(['contract', 'fiscal_year', 'supplier', 'agency', 'orders', 'total'],
                        [['CW10001 mod 1', '2024', 'ACME', 'A', 3, 700_000.0], ['cw10001', '2024', 'ACME', 'A', 2, 600_000.0],   # 1.3m in one year
                         ['CW10002', '2024', 'ACME', 'A', 1, 1_900_000.0],                                                  # listed over the line
                         ['CW10003', '2024', 'ACME', 'A', 1, 600_000.0], ['CW10003', '2025', 'ACME', 'A', 1, 600_000.0]])      # never over in one year
        council = {'by_contract': {'CW10001': []}, 'by_vendor': {'ACME': [{'number': 'CA1', 'introduced': '2023-01-01'}]}, 'vendor_of': {'CW10001': 'ACME'}}
        r = contract_spend.analyze({'contracts': frozen(CF, rows), 'orders': orders, 'council': council}, contract_spend.PARAMS)
        self.assertEqual([(x['contract'], x['fiscal_year'], x['orders'], x['orders_total'], x['council']) for x in r['rows']],
                         [('CW10001', '2024', 5, 1_300_000.0, 'names the vendor only')])

    def test_bootstrap_and_false_discovery(self):
        self.assertEqual(contract_ceilings.benjamini_hochberg([0.001, 0.02, 0.04, 0.9], 0.05), {0, 1})
        self.assertAlmostEqual(contract_ceilings.binom_upper(2, 2, 0.5), 0.25)
        rows = [[f'CW{i}', 'Base Period', 'Work', 'V', 'A' if i % 2 else 'B', '2024-01-01', '2024-12-31', '2024-01-01', 600_000 + 20_000 * (i % 60)] for i in range(120)]
        rows += [[f'CX{i}', 'Base Period', 'Work', 'V', 'A', '2024-01-01', '2024-12-31', '2024-01-01', 950_000] for i in range(40)]
        r = contract_ceilings.analyze({'contracts': frozen(CF, rows)}, contract_ceilings.PARAMS)
        self.assertEqual([a['agency'] for a in r['flags']], ['A'])
        lo, hi = r['bunching']['interval_95']
        self.assertLessEqual(lo, hi)

    def orders(self, rows, names):
        return {'fields': ['agency', 'supplier', 'fiscal_year', 'day', 'total', 'cites_contract'], 'suppliers': names, 'rows': rows}

    def test_digits(self):
        self.assertEqual([order_digits.first_two(x) for x in (99_500, 9.95, 1234.5, 0.5)], [99, 99, 12, 50])
        rows = [['A', 0, '2024', '2024-01-01', float(f'{d}{k:03d}'), 1] for d in range(10, 100) for k in range(0, 1000, 37)]
        rows += [['B', 0, '2024', '2024-01-01', 99_000.0 + k, 1] for k in range(1200)] + [['B', 0, '2024', '2024-01-01', 12_000.0 + k, 1] for k in range(300)]
        r = order_digits.analyze({'orders': self.orders(rows, ['Acme Inc'])}, order_digits.PARAMS)
        self.assertEqual(r['lead_pair'], 99)
        self.assertEqual([a['agency'] for a in r['flags']], ['B'])

    def test_duplicates_need_same_agency_supplier_day_and_total(self):
        rows = [['A', 0, '2024', '2024-03-01', 950_000.0, 1], ['A', 0, '2024', '2024-03-01', 950_000.0, 1],   # a set, each just under the line
                ['A', 0, '2024', '2024-03-02', 950_000.0, 1],                                               # another day
                ['A', 1, '2024', '2024-03-01', 20_000.0, 0], ['A', 1, '2024', '2024-03-01', 20_000.0, 0],     # a set, not near a threshold
                ['A', 1, '2024', '2024-03-05', 4_000.0, 0], ['A', 1, '2024', '2024-03-05', 4_000.0, 0]]       # under the minimum
        r = order_duplicates.analyze({'orders': self.orders(rows, ['Acme Inc', 'Jane Roe'])}, order_duplicates.PARAMS)
        self.assertEqual((r['sets'], r['orders'], r['flag_count']), (2, 4, 1))
        self.assertEqual({x['supplier'] for x in r['rows']}, {'Acme Inc', 'Payee that may be an individual (name not shown)'})

    def test_outsize_ratio(self):
        rows = [['A', 0, '2024', '2024-03-01', 500_000.0, 0]] + [['A', 0, '2024', '2024-03-02', 10_000.0, 1]] * 4      # 50 times, no contract cited
        rows += [['A', 1, '2024', '2024-03-01', 500_000.0, 1]] + [['A', 1, '2024', '2024-03-02', 100_000.0, 1]] * 4    # 5 times
        rows += [['A', 2, '2024', '2024-03-01', 500_000.0, 1]] + [['A', 2, '2024', '2024-03-02', 10_000.0, 1]] * 3     # too few orders
        r = order_outsize.analyze({'orders': self.orders(rows, ['Acme Inc', 'Beta LLC', 'Gamma Corp'])}, order_outsize.PARAMS)
        self.assertEqual([(x['supplier'], x['ratio']) for x in r['rows']], [('Acme Inc', 50.0)])
        self.assertEqual(r['flag_count'], 1)

    def test_names_without_a_company_word_are_not_printed(self):
        self.assertEqual(contracts.public_name('FORT MYER CONSTRUCTION CORP'), 'FORT MYER CONSTRUCTION CORP')
        self.assertEqual(contracts.public_name('Jane Q. Roe', 7), 'Payee that may be an individual 7')
        self.assertEqual(contracts.public_name('218 Example St NW', 3), 'Payee that may be an individual 3')    # a bare street address used as a name
        self.assertEqual(contracts.public_name('441 Example Street Kitchen LLC'), '441 Example Street Kitchen LLC')
        self.assertEqual(contracts.no_phone('202-555-0100'), '')
        self.assertEqual(contracts.no_phone('CW12345 call (202) 555-0100'), 'CW12345 call')
        self.assertTrue(all(contracts.person_like(n) for n in ('Jane Q. Roe', 'Roe, Jane', 'MARY ROE', 'J Example Roe PhD')))
        self.assertFalse(any(contracts.person_like(n) for n in ('Friendship Place', 'Samu First Response', 'ACME INC', 'Mary Roe Consulting LLC')))

    def test_saved_contract_files_hold_no_phone_numbers_or_person_like_vendors(self):
        import json
        folder = run_detectors.ROOT / 'data/evidence/dc-contract-list'
        for name in ('contracts.json', 'orders-by-contract.json', 'order-amounts.json'):
            self.assertIsNone(contracts.PHONE.search((folder / name).read_text()), name)
        rows = json.loads((folder / 'contracts.json').read_text())['rows']
        self.assertFalse([r[3] for r in rows if contracts.person_like(r[3])])

    def test_thresholds_come_from_the_jurisdiction_file(self):
        self.assertEqual((contracts.LINE, contracts.SMALL), (1_000_000, 100_000))
        self.assertEqual([rules.amount('dc', 'card_single_purchase', d) for d in ('2013-06-01', '2024-06-01', '2025-10-29')], [2500, 5000, 10000])
        self.assertEqual(rules.amount('us_federal_child_nutrition', 'small_purchase'), 250_000)   # same key, different government
        self.assertEqual(rules.band_under(100_000), [90_000, 100_000])
        with self.assertRaises(KeyError):
            rules.amount('va', 'council_approval')           # no borrowed lines for a jurisdiction with no entry
        self.assertEqual(rules.amount('dc', 'quotes_required'), 10_000)   # 27 DCMR 1800.4, read 2026-12-21
        unread = {'dc': {'thresholds': [{'key': 'quotes_required', 'amount': 10_000, 'from': None, 'to': None, 'verified': False}]}}
        with self.assertRaises(ValueError):
            rules.amount('dc', 'quotes_required', rules=unread)   # an entry whose source was not opened cannot drive a check
        self.assertEqual(card_cap.PARAMS['limits'][1][1], rules.amount('dc', 'card_single_purchase', '2024-06-01'))
        self.assertEqual(card_splits.PARAMS['max_charge'], rules.amount('dc', 'card_single_purchase', '2024-06-01'))
        self.assertEqual(order_council.PARAMS['line'], rules.amount('dc', 'council_approval'))

    def test_council_states(self):
        c = {'by_contract': {'CW1': [{'number': 'B1', 'introduced': '2024-01-02'}], 'CW2': []}, 'by_vendor': {}, 'vendor_of': {}}
        self.assertEqual([contracts.council_state(contracts.council_filings(c, k)) for k in ('CW1', 'CW2', 'CW3')],
                         ['names the contract', 'none found', 'not searched'])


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


    def test_contract_ceilings(self):
        r = self.out['contract_ceilings']
        self.assertEqual((r['records'], r['near_line'], r['repeated_amounts'][0]['amount'], r['repeated_amounts'][0]['records']), (6743, 1281, 950000, 659))

    def test_contract_series(self):
        r = self.out['contract_series']
        self.assertEqual((r['pairs'], r['with_three_or_more_short_contracts'], r['flags'][0]['contracts']), (68, 3, 23))

    def test_contract_spend(self):
        r = self.out['contract_spend']
        self.assertEqual((r['contracts'], r['contract_years'], r['council_counts']['none found']), (59, 77, 14))

    def test_order_amount_checks(self):
        self.assertEqual((self.out['order_digits']['orders'], self.out['order_digits']['pairs'][0]['digits'], self.out['order_digits']['pairs'][0]['orders']), (83595, 99, 1992))
        self.assertEqual((self.out['order_duplicates']['sets'], self.out['order_duplicates']['flag_count']), (716, 26))
        self.assertEqual((self.out['order_outsize']['pairs_tested'], self.out['order_outsize']['pairs_listed']), (4082, 32))

    def test_saved_order_files_hold_no_unmasked_person_like_names(self):
        import json
        names = json.loads((run_detectors.ROOT / 'data/evidence/dc-contract-list/order-amounts.json').read_text())['suppliers']
        self.assertTrue(all(contracts.public_name(n) == n for n in names))


if __name__ == '__main__':
    unittest.main()
