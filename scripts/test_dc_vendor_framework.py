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
        self.assertEqual([f.office(x) for x in ('Zed for Mayor', 'Zed Ward 5', 'Zed for Attorney General', 'Friends of Zed', 'Zed for State Board of Education Ward 2')],
                         ['mayor', 'council', 'attorney general', '', 'school board'])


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


class Favor(unittest.TestCase):
    def test_signs(self):
        orders = [order(str(i), 'Acme Paint LLC', 95_000, '2022' if i < 20 else '2023', con='') for i in range(40)]
        orders += [order('x%d' % i, f'Other {i}', 60_000 + i * 400, '2022' if i % 2 else '2023') for i in range(100)]
        cs = f.clean_contracts([contract('C%d' % y, 'Acme Paint', 6e5, f'{y}-01-01', f'{y}-12-31') for y in range(2020, 2025)])
        r = f.favor(orders, cs)[0]
        self.assertEqual(r['key'], 'ACME PAINT')
        self.assertEqual(set(r['flags']), {'large share of one agency, repeatedly', 'most contract value awarded without open competition', 'many orders just under $100,000', 'keeps winning contracts', 'most order value cites no contract'})

    def test_orders_deduplicated(self):
        a, b = order('1', 'A B', 5), order('1', 'A B', 5); a['AGENCY_ACRONYM'] = ''
        self.assertEqual([r['AGENCY_ACRONYM'] for r in f.clean_orders([a, b])], ['DGS'])


if __name__ == '__main__':
    unittest.main()
