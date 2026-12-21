"""Regression fixtures for observed search-acquisition failures; no network."""
import io,json,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
import novel_search as search
class SearchIntegrity(unittest.TestCase):
    def row(self,oid=1,**kw):
        return dict(dict(OBJECT_ID=oid,PONUMBER='PO1',POTOTAL=9999,SUPPLIER='Example LLC',
            REQUISTIONNUMBER='RK1',STATUS='Ordered',CONTRACTNUMBER='CW1',POTITLE='Equipment',
            ORDEREDDATE=1700000000000,FISCALYEAR='2026',AGENCY_ACRONYM='FEMS'),**kw)
    def test_confirmed_only_tic_matches_numeric_target(self):
        self.assertEqual(search.canonical_tic('TIC 000123'),search.canonical_tic('123'))
        self.assertEqual(search.canonical_tic(123.0),'123')
        self.assertIsNone(search.canonical_tic('not a TIC'))
    def test_named_agency_wins_in_both_orders(self):
        a=self.row();b=self.row(2,AGENCY_ACRONYM='')
        for rows in [[a,b],[b,a]]:
            found,conflicts=search.deduplicate(rows)
            self.assertEqual(found['PO1']['AGENCY_ACRONYM'],'FEMS')
            self.assertEqual(conflicts,[])
    def test_substantive_conflicts_excluded(self):
        for field,value in [('AGENCY_ACRONYM','DGS'),('STATUS','Cancelled'),('CONTRACTNUMBER','CW2')]:
            found,conflicts=search.deduplicate([self.row(),self.row(2,**{field:value})])
            self.assertFalse(found);self.assertEqual(conflicts,['PO1'])
    def test_latest_version_not_extra_purchase(self):
        found,conflicts=search.deduplicate([self.row(),self.row(2,PONUMBER='PO1-V2',POTOTAL=0,STATUS='Cancelled')])
        self.assertEqual(len(found),1);self.assertEqual(found['PO1']['POTOTAL'],0)
    def test_overlapping_pages_cannot_fake_coverage(self):
        with self.assertRaises(ValueError):search.check_inventory([1,2,3],[1,2,3],[self.row(1),self.row(2),self.row(2)])
        search.check_inventory([1,2],[2,1],[self.row(1),self.row(1),self.row(2)])
    def test_changed_request_cannot_relabel_cached_bytes(self):
        with tempfile.TemporaryDirectory() as tmp,patch.object(search,'BASE',Path(tmp)),patch.object(search,'MANIFEST',[]):
            with patch('urllib.request.urlopen',return_value=io.BytesIO(b'[]')):
                search.save('catalog.json','https://example.test/old')
            with self.assertRaises(ValueError):search.save('catalog.json','https://example.test/new')
    def test_existing_date_correction_used(self):
        from dc_dates import published_ms
        self.assertEqual(search.order_day(published_ms('2026-08-04')),'2026-08-04')
class HardwareCapture(unittest.TestCase):
    def test_missing_response_is_not_empty_search(self):
        from hardware_lead import matching_contracts,required_list
        for obj in [{},{'results':None},{'results':{}}]:
            with self.assertRaises(ValueError):matching_contracts(obj,'C14711')
        self.assertEqual(matching_contracts({'results':[]},'C14711'),[])
        with self.assertRaises(ValueError):required_list({},'documents')
    def test_versioned_contract_is_preserved(self):
        from hardware_lead import matching_contracts
        rows=[{'contractNumber':'C14711-V2'},{'contractNumber':'C14711'},{'contractNumber':'C147110'}]
        for query in ['C14711','C14711-V2']:
            self.assertEqual(len(matching_contracts({'results':rows},query)),2)
    def test_unread_capture_fails(self):
        from hardware_lead import validate_capture
        for record in [{'error':'download failed'},{'original':'saved.pdf','extraction_error':'OCR failed'},{'original':'saved.pdf'}]:
            with self.assertRaises(ValueError):validate_capture(record)
        self.assertEqual(validate_capture({'extracted':'ocr/result.txt'})['extracted'],'ocr/result.txt')
    def test_long_corrupt_text_layer_needs_ocr(self):
        from dc_school_source_check import needs_ocr
        self.assertTrue(needs_ocr('words '*100+'\x01'*12))
        self.assertFalse(needs_ocr('Words and lines.\n\t'*100))
if __name__=='__main__':unittest.main()
