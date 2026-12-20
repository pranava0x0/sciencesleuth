"""Tests for scripts/dc_dates.py. Run: python3 scripts/test_dc_dates.py"""
import json
import sys
import unittest
from collections import Counter
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import dc_dates as dd  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]


class Dates(unittest.TestCase):
    def test_shift_tracks_daylight_saving(self):
        # published 2025-07-01 13:00 New York -> placed 09:00; published 2025-01-15 14:00 -> placed 09:00
        summer = int(datetime(2025, 7, 1, 13, tzinfo=dd.NY).timestamp() * 1000)
        winter = int(datetime(2025, 1, 15, 14, tzinfo=dd.NY).timestamp() * 1000)
        self.assertEqual(dd.order_time(summer).hour, 9)
        self.assertEqual(dd.order_time(winter).hour, 9)

    def test_early_hours_move_to_previous_day(self):
        ms = int(datetime(2025, 10, 1, 2, 30, tzinfo=dd.NY).timestamp() * 1000)
        self.assertEqual(dd.order_day(ms), '2025-09-30')

    def test_bounds(self):
        self.assertEqual(dd.order_bound('2022-01-01'), "TIMESTAMP '2022-01-01 05:00:00'")
        self.assertEqual(dd.order_bound('2025-10-01'), "TIMESTAMP '2025-10-01 04:00:00'")
        self.assertEqual(dd.order_day(dd.published_ms('2025-10-01')), '2025-10-01')
        self.assertEqual(dd.order_day(dd.published_ms('2025-10-01') - 1), '2025-09-30')

    def test_frozen_orders_peak_in_office_hours(self):
        rows = json.loads((ROOT / 'data/evidence/dc-million-line/orders.json').read_text())['rows']
        hours = Counter(dd.order_time(r['ORDEREDDATE']).hour for r in rows)
        office = sum(hours[h] for h in range(8, 18))
        self.assertGreater(office / len(rows), 0.8)   # 84.7%; read as published, 8:00-17:59 holds 55%
        self.assertLess(sum(hours[h] for h in range(0, 6)) / len(rows), 0.01)


if __name__ == '__main__':
    unittest.main()
