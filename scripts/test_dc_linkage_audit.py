import unittest
from dc_linkage_audit import audit
from detectors.contracts import MASK, contract_key

class Linkage(unittest.TestCase):
    def test_ambiguous_ids_cannot_be_assigned_to_first_contract(self):
        self.assertIsNone(contract_key('CW12345 / CW67890'))
        self.assertEqual(contract_key('CW12345 / CW12345'), 'CW12345')
        self.assertEqual(contract_key('cw 12345 - Mod 2'), 'CW12345')

    def test_identical_multi_id_fields_still_excluded(self):
        field = 'CW12345 / CW67890'
        result = audit([dict(contract=field, vendor='Example LLC')],
                       [dict(contract=field, supplier='Example LLC', orders=1)])
        row = result['ledger'][0]
        self.assertEqual(row['basis'], 'excluded')
        self.assertEqual(row['contract_rows'], [])
        self.assertEqual(row['supplier_link'], 'unverified_no_contract_link')
        self.assertEqual(row['reason'], 'multiple_contract_ids')

    def test_independent_masks_and_multiple_contract_rows(self):
        c = [dict(contract='CW12345', vendor=MASK+' 1'), dict(contract='CW12345', vendor=MASK+' 1')]
        o = [dict(contract='CW12345', supplier=MASK+' 1', orders=2),
             dict(contract='CW12345', supplier=MASK+' 99', orders=3),
             dict(contract='CW12345 / CW67890', supplier='Example LLC', orders=1)]
        result = audit(c, o)
        self.assertEqual([r['supplier_link'] for r in result['ledger'][:2]], ['unverified_masked']*2)
        self.assertEqual(result['ledger'][0]['contract_rows'], [0, 1])
        self.assertEqual(result['ledger'][2]['basis'], 'excluded')
        self.assertEqual(result['ledger'][2]['previous_contract_rows'], [0, 1])
        self.assertEqual(result['counts']['formerly_matched_ambiguous_groups'], 1)
        self.assertEqual(result['coverage']['orders'], 6)
        self.assertEqual(result['counts']['exact_masked_strings_differ'], 1)

    def test_public_aliases_do_not_establish_identity(self):
        c = [dict(contract='CW12345', vendor='Example LLC'), dict(contract='CW67890', vendor='Other LLC')]
        o = [dict(contract='CW12345', supplier='EXAMPLE', orders=1), dict(contract='cw67890 mod 2', supplier='Other LLC', orders=1)]
        result = audit(c, o)
        self.assertEqual(result['ledger'][0]['supplier_link'], 'unverified_different_public_strings')
        self.assertEqual(result['ledger'][1]['basis'], 'normalised')
        self.assertEqual(result['ledger'][1]['supplier_link'], 'same_public_string_only')

if __name__ == '__main__': unittest.main()
