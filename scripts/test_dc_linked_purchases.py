import unittest
import dc_linked_purchases as lp

class LinkedPurchases(unittest.TestCase):
    def row(self, po, amount, **changes):
        return dict(po=po, total=amount, date="2025-02-18", agency="DCPS",
                    title="One school supplies", contract="N/A", status="Received", **changes)

    def test_combined_requirement_does_not_need_near_threshold_prices(self):
        rows = [self.row("PO1", 10000), self.row("PO2", 8200), self.row("PO3", 6800)]
        self.assertEqual(lp.groups(rows, 10000)[0]["combined_amount"], "25000.00")

    def test_revisions_and_commodity_repeats_are_not_extra_orders(self):
        rows = [self.row("PO1", 9000), self.row("PO1-V2", 8000), self.row("PO1-V2", 8000)]
        self.assertEqual(len(lp.latest(rows)), 1)
        self.assertEqual(lp.groups(rows, 10000), [])

    def test_different_titles_and_cancelled_latest_are_excluded(self):
        a, b, c = self.row("PO1", 9000), self.row("PO2", 9000), self.row("PO1-V2", 9000)
        b["title"] = "Different school supplies"
        c["status"] = "Cancelled"
        self.assertEqual(lp.groups([a, b, c], 10000), [])

    def test_conflicting_same_version_fails_loudly(self):
        with self.assertRaises(ValueError):
            lp.latest([self.row("PO1", 9000), self.row("PO1", 8000)])

    def test_kramer_group_has_three_distinct_orders(self):
        data = lp.analyze()
        groups = data["vendors"][0]["groups"]
        group = next(g for g in groups if g["date"] == "2025-02-18" and g["comparison_amount"] == 10000)
        self.assertEqual(group["combined_amount"], "25000.00")
        self.assertEqual({r["po"] for r in group["orders"]}, {"PO722484", "PO722485", "PO722492"})

if __name__ == "__main__":
    unittest.main()
