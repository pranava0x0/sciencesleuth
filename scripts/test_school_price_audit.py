"""Check printed schedules separately from computed extensions and totals."""
import json
import unittest
from decimal import Decimal
from pathlib import Path

class PriceAudit(unittest.TestCase):
    def test_extensions_and_totals(self):
        data = json.loads((Path(__file__).resolve().parents[1] / "docs/data/dc-school-price-audit.json").read_text())
        for case in ("bulk", "dunbar"):
            rows = data[case]["items"]
            calculated = []
            for row in rows:
                amount = Decimal(row["unit_usd"]) * row["quantity"]
                calculated.append(amount)
                self.assertEqual(amount, Decimal(row.get("calculated_extended_usd", row["extended_usd"])))
            self.assertEqual(sum(calculated), Decimal(data[case]["total_usd"]))
        printed = sum(Decimal(row["extended_usd"]) for row in data["bulk"]["items"])
        self.assertEqual(printed, Decimal(data["bulk"]["printed_line_sum_usd"]))
        difference = Decimal(data["bulk"]["total_usd"]) - printed
        self.assertEqual(difference, Decimal(data["bulk"]["schedule_discrepancy_usd"]))
        self.assertEqual(difference, Decimal("18.00"))
        discrepant = [r for r in data["bulk"]["items"] if Decimal(r["unit_usd"]) * r["quantity"] != Decimal(r["extended_usd"])]
        self.assertEqual([r["part"] for r in discrepant], ["5MS1K09396"])
        self.assertEqual(discrepant[0]["extended_usd"], "362924.40")
        comparison = data["comparisons"][1]
        difference = Decimal(comparison["comparison_unit_usd"]) - Decimal(comparison["school_unit_usd"])
        self.assertEqual(difference, Decimal("10.03"))
        self.assertEqual((difference / Decimal("150") * 100).quantize(Decimal(".01")), Decimal("6.69"))

if __name__ == "__main__":
    unittest.main()
