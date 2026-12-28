import json,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
import dc_spending_followup_fetch as f
class Followup(unittest.TestCase):
    def row(self,po,title,amount=381888):
        return dict(PONUMBER=po,POTITLE=title,POTOTAL=amount,FISCALYEAR="2025",AGENCY_ACRONYM="OCFO",CONTRACTNUMBER="CFOPD-22-C-021",STATUS="Received")
    def test_mixed_label_and_revisions_do_not_create_pairs(self):
        self.assertEqual(f.funding_pairs([self.row("PO1","T016 Capital and Local")]),[])
        self.assertEqual(f.funding_pairs([self.row("PO1","T016 Capital"),self.row("PO1-V2","T016 Local")]),[])
    def test_distinct_orders_with_same_role_and_amount(self):
        rows=[self.row("PO1","T016 Capital"),self.row("PO2","T016 Local")]
        self.assertEqual(len(f.funding_pairs(rows+rows)),1)
        rows[1]["POTOTAL"]=100
        self.assertEqual(f.funding_pairs(rows),[])
    def test_failed_payment_capture_retains_previous_snapshot(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder);(root/"original").mkdir()
            p=root/"original/PO1-payments-redacted.json";p.write_text('{"rows":[]}')
            with patch.object(f,"ROOT",root),patch.object(f.urllib.request,"urlopen",side_effect=TimeoutError("timeout")):
                result=f.payments("PO1")
            self.assertIn("error",result)
            self.assertEqual(p.read_text(),'{"rows":[]}')
            self.assertTrue((root/"original/PO1-payments-error.json").exists())
    def test_out_of_scope_payment_response_is_failure(self):
        from io import BytesIO
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder);(root/"original").mkdir()
            response=BytesIO(b'[{"PONumber":"WRONG"}]')
            with patch.object(f,"ROOT",root),patch.object(f.urllib.request,"urlopen",return_value=response):
                result=f.payments("PO1")
            self.assertIn("error",result)
            self.assertFalse((root/"original/PO1-payments-redacted.json").exists())
if __name__=="__main__":unittest.main()
