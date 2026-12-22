import copy,json,unittest
from dc_school_reconciliation import ROOT,analyze
class Reconciliation(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source=json.loads((ROOT/"data/evidence/dc-school-reconciliation/sources.json").read_text())
        cls.prices=json.loads((ROOT/"docs/data/dc-school-price-audit.json").read_text())
    def test_total_match_does_not_clear_repeated_amount_or_missing_receipts(self):
        r=analyze(self.source,self.prices)
        self.assertTrue(r["bulk"]["totals_equal"])
        self.assertEqual(r["bulk"]["hypothetical_bundle_units"],"14576")
        self.assertEqual(len(r["duplicate_amount_candidates"]),1)
        self.assertEqual(r["invoice_check"]["missing_invoice_numbers"],11)
        self.assertEqual(r["actual_quantity_check"]["status"],"not established")
        self.assertIsNone(r["actual_quantity_check"]["received_quantities"])
    def test_duplicate_voucher_is_not_silently_added_or_dropped(self):
        s=copy.deepcopy(self.source);s["payment_snapshot"]["rows"].append(s["payment_snapshot"]["rows"][0])
        with self.assertRaises(ValueError):analyze(s,self.prices)
    def test_equal_values_with_different_formatting_are_grouped(self):
        s=copy.deepcopy(self.source)
        for row in s["payment_snapshot"]["rows"]:
            if row["VoucherNumber"]=="VOO94783":
                row["VoucherAmount"]="1848.8";row["PaymentDate"]="09/22/2025"
        groups=analyze(s,self.prices)["duplicate_amount_candidates"]
        self.assertEqual(len(groups),1)
        self.assertEqual(set(groups[0]["vouchers"]),{"VOO94780","VOO94783"})
    def test_quantity_mismatch_is_reported(self):
        s=copy.deepcopy(self.source);s["dunbar_deliverables"][0]-=1
        self.assertFalse(analyze(s,self.prices)["dunbar"]["quantities_equal"])
    def test_extra_payment_fails_total_match_without_inventing_units(self):
        s=copy.deepcopy(self.source);r=copy.deepcopy(s["payment_snapshot"]["rows"][0]);r["VoucherNumber"]="NEW";r["VoucherAmount"]="$1.00";s["payment_snapshot"]["rows"].append(r)
        out=analyze(s,self.prices)
        self.assertFalse(out["bulk"]["totals_equal"]);self.assertIsNone(out["bulk"]["hypothetical_bundle_units"])
    def test_distinct_purchase_scopes(self):
        r=analyze(self.source,self.prices)["dunbar"]
        self.assertEqual(r["computers"],104);self.assertEqual(r["installation_units"],r["windows_devices"])
        self.assertEqual(r["parent_contract"],"CW105702")
if __name__=="__main__":unittest.main()
