"""Check the published arithmetic; this does not verify invoices or market prices."""
import json
import unittest
from decimal import Decimal
from pathlib import Path

class PriceAudit(unittest.TestCase):
    def test_extensions_and_totals(self):
        data = json.loads((Path(__file__).resolve().parents[1] / "docs/data/dc-school-price-audit.json").read_text())
        for case in ("bulk", "dunbar"):
            rows = data[case]["items"]
            for row in rows:
                self.assertEqual(Decimal(row["unit_usd"]) * row["quantity"], Decimal(row["extended_usd"]))
            self.assertEqual(sum(Decimal(row["extended_usd"]) for row in rows), Decimal(data[case]["total_usd"]))
        comparison = data["comparisons"][1]
        difference = Decimal(comparison["comparison_unit_usd"]) - Decimal(comparison["school_unit_usd"])
        self.assertEqual(difference, Decimal("10.03"))
        self.assertEqual((difference / Decimal("150") * 100).quantize(Decimal(".01")), Decimal("6.69"))

if __name__ == "__main__":
    unittest.main()
