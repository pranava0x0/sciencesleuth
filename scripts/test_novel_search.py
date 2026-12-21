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
if __name__=='__main__':unittest.main()
