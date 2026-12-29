"""Checks for dc_vendor_framework.py on made-up vendors and donors."""
import unittest
from datetime import date, datetime, timezone
import dc_vendor_framework as f


def ms(s):
    return int(datetime.fromisoformat(s).replace(tzinfo=timezone.utc).timestamp() * 1000)


def order(n, sup, amt, fy='2024', ag='DGS', con='C1', cat='Paint'):
    return dict(PONUMBER=n, STATUS='Ordered', CONTRACTNUMBER=con, SUPPLIER=sup, POTOTAL=amt, FISCALYEAR=fy, AGENCY_ACRONYM=ag, COMMODITYNAME=cat)


def contract(n, sup, amt, award, end, ag='DGS', method='Sole Source'):
    return dict(CONTRACTNUMBER=n, SUPPLIER=sup, TITLE='t', AGENCY_ACRONYM=ag, AWARDDATE=ms(award), STARTDATE=None, ENDDATE=ms(end), CONTRACTAMOUNT=amt, PROCUREMENTMETHODDESCRIPTION=method, MARKETTYPE='Open')


def gift(name, amt, when, kind='Individual', employer='', com='Zed for Mayor'):
    return dict(COMMITTEENAME=com, CANDIDATENAME='Z', ELECTIONYEAR=2026, CONTRIBUTORNAME=name, CONTRIBUTORTYPE=kind, CONTRIBUTIONTYPE='Check', EMPLOYER=employer, AMOUNT=amt, DATEOFRECEIPT=ms(when))


class Years(unittest.TestCase):
    def test_new_fiscal_year_starts_in_october(self):
        self.assertEqual(f.fiscal_years(date(2026, 9, 30))[-1], '2026')
        self.assertEqual(f.fiscal_years(date(2026, 10, 1)), ['2022', '2023', '2024', '2025', '2026', '2027'])


class Names(unittest.TestCase):
    def test_company(self):
        self.assertEqual(f.company_key('The Acme Paint Co., Inc.'), f.company_key('ACME PAINT, L.L.C.'))
        self.assertNotEqual(f.company_key('Acme Paint'), f.company_key('Acme Painting'))
        self.assertEqual(f.company_keys('Acme Paint LLC d/b/a Bright Walls'), {'ACME PAINT', 'BRIGHT WALLS'})

    def test_person(self):
        self.assertTrue(f.same_person(f.person_key('Doe, Jane Q.'), f.person_key('Jane Doe')))
        self.assertFalse(f.same_person(f.person_key('Jane Q Doe'), f.person_key('Jane R Doe')))
        self.assertTrue(f.same_person(f.person_key('John Doe, Jr.'), f.person_key('Doe, John')))
        self.assertIsNone(f.person_key('Acme Paint LLC'))

    def test_office(self):
        self.assertEqual([f.office(x) for x in ('Zed for Mayor', 'Zed Ward 5', 'Zed for Attorney General', 'Friends of Zed', 'Zed for State Board of Education Ward 2', 'Ward 4 Democrats', 'DC Proud 2023', 'Example DC IEC', 'Zed Constituent Services Fund', "Mayor Bowser's Constituent Service Fund")],
                         ['mayor', 'council', 'attorney general', '', 'school board', 'party', 'exempt', 'independent', 'council', 'mayor'])

    def test_trade_names_stay_with_the_legal_name(self):
        for name in ('Acme Paint LLC d/b/a Bright Walls', 'ACME PAINT DBA BRIGHT WALLS', 'Acme Paint, Inc. D.B.A. Bright Walls', 'Acme Paint T/A Bright Walls'):
            self.assertEqual(f.company_key(name), 'ACME PAINT', name)
        self.assertEqual(f.company_key('DBA Systems Inc'), 'SYSTEMS')

    def test_short_names(self):
        self.assertEqual(f.employer_match('F3', f.company_keys('F3, Inc.')), 'exact')
        self.assertEqual(f.company_keys('N/A') & {'NA'} | f.company_keys('NA'), set())

    def test_party_words_do_not_hide_the_office(self):
        self.assertEqual([f.office(x) for x in ('Democrats for Zed for Mayor', 'Democrats for Zed Ward 5', 'Ward Three Democratic Committee', 'Democrats for Example Reform-DC', 'Zed for US Senator')],
                         ['mayor', 'council', 'party', 'party', 'other'])

    def test_wording_of_no_competition(self):
        for m in ('Not Competed', 'Without Competition', 'Not Openly Competed', 'Without Full and Open Competition', 'Non-Competitive', 'Noncompetitive'):
            self.assertIs(f.noncompetitive(m), True, m)
        for m in ('Competitive Sealed Proposal (RFP)', 'Full and Open Competition', 'Small Purchase'):
            self.assertIs(f.noncompetitive(m), False, m)

    def test_method(self):
        self.assertEqual([f.noncompetitive(m) for m in ('Sole Source', 'Exempt From Competition', 'Competitive Sealed Bid (IFB)', 'Human Care Agreements', '')], [True, True, False, None, None])
        self.assertEqual(f.company_key('A &amp; B Paint, Inc.'), f.company_key('A and B Paint'))


class Links(unittest.TestCase):
    def run_links(self, gifts, contracts=None):
        cs = f.clean_contracts(contracts or [contract('C1', 'Acme Paint LLC', 3e5, '2024-01-01', '2024-12-31')])
        return {r['key']: r for r in f.links([order('1', 'Acme Paint LLC', 3e5)], cs, gifts,
                [dict(NAME='Jane Doe', BUSINESSNAME='ACME PAINT, L.L.C.', STATUS='Active')], [])}

    def test_grades(self):
        r = self.run_links([gift('Acme Paint, LLC', 500, '2024-05-01', 'Limited Liability Company'), gift('Doe, Jane', 500, '2024-05-01', employer='Acme Paint'),
                            gift('Sam Roe', 50, '2024-05-01', employer='ACME PAINT LLC'), gift('Jane Doe', 70, '2024-05-01', employer='Hospital')])['ACME PAINT']
        self.assertEqual({k: v['gifts'] for k, v in r['sums'].items()}, dict(A=1, B=1, C=1, D=1))
        self.assertEqual(r['rule_checks'], 2)
        self.assertNotIn('Roe', str(r)); self.assertNotIn('70', str(r['named']))

    def test_spacing(self):
        r = self.run_links([gift('Doe, Jane', 5, '2024-05-01', employer='AcmePaint'), gift('ACMEPAINT LLC', 5, '2024-05-01', 'Corporation')])['ACME PAINT']
        self.assertEqual([r['sums'][g]['gifts'] for g in 'ABCD'], [1, 1, 0, 0])
        self.assertEqual(f.employer_match('A B Co', {'AB'}), '')

    def test_refunds(self):
        g = [gift('Acme Paint LLC', 500, '2024-05-01', 'Corporation'), gift('Acme Paint LLC', 300, '2024-05-02', 'Corporation'), gift('ACME PAINT LLC', -400, '2024-06-01', 'Corporation')]
        self.assertEqual(self.run_links(g)['ACME PAINT']['sums']['A'], dict(gifts=1, usd=400))
        self.assertEqual(self.run_links(g[:1] + [gift('Acme Paint LLC', -500, '2024-06-01', 'Corporation')]), {})
        self.assertEqual(g[0]['AMOUNT'], 500)
        self.assertEqual(self.run_links([gift('Acme Paint LLC', -500, '2024-04-01', 'Corporation'), g[0]])['ACME PAINT']['sums']['A']['usd'], 500)

    def test_blank_donor_type(self):
        def run(name, employer=''):
            return f.links([order('1', 'Jane Doe LLC', 3e5)], [], [gift(name, 70, '2024-05-01', '', employer)], [dict(NAME='Jane Doe', BUSINESSNAME='Jane Doe LLC', STATUS='Active')], [])[0]
        self.assertEqual((run('Jane Doe')['sums']['A']['gifts'], run('Jane Doe')['sums']['D']['gifts'], run('Jane Doe')['named']), (0, 1, []))
        self.assertEqual(self.run_links([gift('Acme Paint LLC', 70, '2024-05-01', '')])['ACME PAINT']['sums']['A']['gifts'], 1)

    def test_agency_not_recorded(self):
        for rows, covered, unnamed in ((['', ''], 0, 1), (['', 'DGS'], 1, 0), (['DGS', ''], 1, 0), (['OCP', 'OAG'], 0, 0), (['OAG', 'OCP'], 0, 0)):
            cs = [contract('C1', 'Acme Paint LLC', 3e5, '2024-01-01', '2024-12-31', ag=a) for a in rows]
            r = self.run_links([gift('Acme Paint LLC', 500, '2024-05-01', 'Corporation')], cs)['ACME PAINT']
            self.assertEqual((r['rule_checks'], r['unnamed_checks']), (covered, unnamed), rows)

    def test_contract_without_end_date(self):
        c = contract('C1', 'Acme Paint LLC', 3e5, '2024-01-01', '2024-12-31'); c['ENDDATE'] = None
        r = self.run_links([gift('Acme Paint LLC', 500, '2026-05-01', 'Corporation')], [c])['ACME PAINT']
        self.assertEqual(r['named'][0]['covered_by'][0][3], 'no end date')

    def test_confirmed_officer(self):
        g = [gift('Jane Doe', 70, '2024-05-01', employer='Self')]
        args = [order('1', 'Acme Paint LLC', 3e5)], [], g, [], []
        self.assertEqual(f.links(*args), [])
        r = f.links(*args, officers={'ACME PAINT': ['Doe, Jane']})[0]
        self.assertEqual(r['named'][0]['employer_match'], 'confirmed officer')
        self.assertEqual([x['key'] for x in f.links(*args, officers={'ACME PAINT T A BRIGHT WALLS': ['Doe, Jane']})], ['ACME PAINT'])

    def test_rule_edges(self):
        c = lambda *a, **k: f.clean_contracts([contract('C1', 'A B', *a, **k)])
        ok = c(3e5, '2024-01-01', '2024-12-31')
        self.assertTrue(f.rule_window(ok, date(2025, 12, 31), 'mayor'))
        self.assertFalse(f.rule_window(ok, date(2026, 1, 1), 'mayor'))
        self.assertFalse(f.rule_window(ok, date(2023, 12, 31), 'mayor'))
        self.assertFalse(f.rule_window(ok, date(2024, 5, 1), 'council'))
        self.assertFalse(f.rule_window(ok, date(2024, 5, 1), ''))
        self.assertFalse(f.rule_window(c(2.4e5, '2024-01-01', '2024-12-31'), date(2024, 5, 1), 'mayor'))
        self.assertFalse(f.rule_window(c(3e5, '2022-11-08', '2024-12-31'), date(2024, 5, 1), 'mayor'))
        self.assertFalse(f.rule_window(c(3e5, '2024-01-01', '2024-12-31', ag='OAG'), date(2024, 5, 1), 'mayor'))


    def test_only_overlapping_contracts_add_up(self):
        def covered(second_award, second_end):
            cs = f.clean_contracts([contract('C1', 'A B', 1.5e5, '2024-01-01', '2024-03-31'), contract('C2', 'A B', 1.5e5, second_award, second_end)])
            return len(f.rule_window(cs, date(2024, 12, 1), 'mayor'))
        self.assertEqual((covered('2024-03-01', '2024-09-30'), covered('2024-04-01', '2024-09-30')), (2, 0))

    def test_doubts(self):
        c = lambda *a: f.clean_contracts([contract('C1', 'A B', *a)])
        self.assertEqual(f.doubts(c(2e6, '2024-01-01', '2024-12-31'), 'council'), [])
        self.assertEqual(len(f.doubts(c(1.5e6, '2024-01-01', '2026-12-31'), 'council')), 1)
        self.assertEqual(f.doubts(c(1.5e6, '2024-01-01', '2026-12-31'), 'mayor'), [])
        self.assertEqual(len(f.doubts(c(2e6, '2022-12-19', '2023-12-18'), 'mayor')), 1)
        self.assertEqual(f.doubts([], 'council'), [])
        big = f.clean_contracts([contract('C2', 'A B', 2e6, '2024-01-01', '2024-12-31')])
        self.assertTrue(f.doubts(c(1.5e6, '2024-01-01', '2026-12-31') + big, 'council')[0].startswith('C1:'))

    def test_option_years_keep_their_own_amount(self):
        rows = [dict(contract('C1', 'A B', usd, '2024-07-02', end), STARTDATE=ms(start)) for usd, start, end in
                ((1.1e6, '2024-07-02', '2025-07-01'), (1.2e6, '2026-07-02', '2027-07-01'))]
        c = f.clean_contracts(rows)
        self.assertEqual((c[0]['award'], c[0]['end'], c[0]['year_usd']), (date(2024, 7, 2), date(2027, 7, 1), 1.2e6))
        self.assertEqual(f.doubts(c, 'council'), [])
        spread = f.clean_contracts([dict(rows[0], ENDDATE=ms('2027-07-01'))])
        self.assertEqual(len(f.doubts(spread, 'council')), 1)

    def test_orders_only(self):
        rows = [(date(2026, 3, 1), 3e5, 'DGS', 'X1'), (date(2026, 3, 1), 9e5, 'OAG', 'X2')]
        self.assertEqual(f.rule_orders(rows, date(2026, 11, 20), 'mayor')['usd'], 300_000)
        self.assertIsNone(f.rule_orders(rows, date(2026, 2, 1), 'mayor'))
        self.assertIsNone(f.rule_orders(rows, date(2027, 3, 2), 'mayor'))
        self.assertIsNone(f.rule_orders(rows, date(2026, 11, 20), 'exempt'))


    def test_order_dates_use_the_order_layer_correction(self):
        stamp = 1708478025000                                   # PO684329-V3: 21 Feb 2024 in UTC, placed 20 Feb
        self.assertEqual(f.day(stamp), date(2024, 2, 21))
        self.assertEqual(f.order_date(stamp), date(2024, 2, 20))
        self.assertIsNone(f.order_date(None))


class Favor(unittest.TestCase):
    def test_signs(self):
        orders = [order(str(i), 'Acme Paint LLC', 95_000, '2022' if i < 20 else '2023', con='') for i in range(40)]
        orders += [order('x%d' % i, f'Other {i}', 60_000 + i * 400, '2022' if i % 2 else '2023') for i in range(100)]
        cs = f.clean_contracts([contract('C%d' % y, 'Acme Paint', 6e5, f'{y}-01-01', f'{y}-12-31') for y in range(2020, 2025)])
        r = f.favor(orders, cs)[0]
        self.assertEqual(r['key'], 'ACME PAINT')
        self.assertEqual(set(r['flags']), {'large share of one agency, repeatedly', 'most contract value awarded without open competition', 'many orders just under $100,000', 'keeps winning contracts', 'most order value cites no contract'})

    def test_unfinished_year_is_not_a_yearly_share(self):
        orders = [order(y, 'Acme Paint LLC', 2e6, y) for y in ('2026', '2027')]
        sign = 'large share of one agency, repeatedly'
        self.assertIn(sign, f.favor(orders, [])[0]['flags'])
        self.assertNotIn(sign, f.favor(orders, [], unfinished='2027')[0]['flags'])

    def test_order_shared_by_offices(self):
        rows = [order('1', 'A B', 5, ag=a) for a in ('MOAA', 'EOM', '')]
        self.assertEqual([r['AGENCY_ACRONYM'] for r in f.clean_orders(rows)], ['EOM/MOAA'])
        self.assertEqual(f.clean_orders(rows), f.clean_orders(rows[::-1]))
        self.assertEqual([f.mayoral(a) for a in ('EOM/MOAA', 'OCP/OAG', '')], [True, False, None])

    def test_compare(self):
        scored, linked = [], []
        for total, some, n1, few, n0 in ((2e6, 4, 10, 20, 100), (6e6, 6, 20, 10, 100), (3e7, 0, 0, 3, 10)):   # made-up counts
            for signs, gave, n in ((2, some, n1), (0, few, n0)):
                for i in range(n):
                    k = f'{total}{signs}{i}'
                    scored.append(dict(key=k, total=total, signs=signs)); linked.append(dict(key=k, named=[1] * (i < gave)))
        r = f.compare(scored, linked)
        # by hand: (4*80/110 + 6*90/120) / (6*20/110 + 14*10/120) = 7.409 / 2.258
        self.assertAlmostEqual(r['odds_ratio'], 3.282, 3); self.assertTrue(0.01 < r['p'] < 0.05)
        self.assertEqual(f.compare([], [])['p'], 1)

    def test_orders_deduplicated(self):
        a, b = order('1', 'A B', 5), order('1', 'A B', 5); a['AGENCY_ACRONYM'] = ''
        self.assertEqual([r['AGENCY_ACRONYM'] for r in f.clean_orders([a, b])], ['DGS'])


if __name__ == '__main__':
    unittest.main()
