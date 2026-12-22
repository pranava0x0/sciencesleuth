import unittest
from dc_supplier_years import analyze

class SupplierYears(unittest.TestCase):
    def fixture(self):
        return dict(source="https://example.org/orders",retrieved="2026-12-20",where="all",
                    fields=["agency","supplier","fiscal_year","day","total","cites_contract"],
                    suppliers=["Company A","Company B","Payee that may be an individual 1"],rows=[])
    def test_denominator_keeps_other_suppliers_and_masked_payees(self):
        d=self.fixture()
        for y in ("2024","2025"):
            d["rows"] += [["X",0,y,"",400000,1] for _ in range(3)]
            d["rows"] += [["X",1,y,"",1800000,1],["X",2,y,"",1000000,1]]
        result=analyze(d)
        a=result["pairs"][0]
        self.assertEqual(a["supplier"],"Company A")
        self.assertEqual([y["share_percent"] for y in a["years"]],["30.00","30.00"])
        self.assertEqual(a["years"][0]["agency_order_total_usd"],"4000000.00")
    def test_one_year_and_separate_agencies_do_not_make_a_repeat(self):
        d=self.fixture()
        d["rows"]=[["X",0,"2024","",500000,1] for _ in range(3)]+[["Y",0,"2025","",500000,1] for _ in range(3)]
        self.assertEqual(analyze(d)["pairs"],[])
    def test_missing_agency_does_not_enter_named_denominators(self):
        d=self.fixture();d["rows"]=[["",0,"2024","",500000,1]]
        c=analyze(d)["coverage"]
        self.assertEqual(c["missing_agency_orders"],1);self.assertEqual(c["agency_years"],0)
    def test_nonpositive_or_nonfinite_amount_rejected(self):
        for value in (0,-1,"NaN"):
            d=self.fixture();d["rows"]=[["X",0,"2024","",value,1]]
            with self.assertRaises(ValueError):analyze(d)
if __name__=="__main__":unittest.main()
