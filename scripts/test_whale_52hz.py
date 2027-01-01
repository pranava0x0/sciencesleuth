"""Offline checks on the saved candidate windows, including UTC date boundaries."""
import csv
import unittest
import whale_52hz as w


class Windows(unittest.TestCase):
    def test_start_time_and_overlap(self):
        def row(day, seconds, n):
            return dict(date=day, start_s=seconds, pitch_hz=52, tones=n)
        first = row("20200101", 85500, 20)
        strongest = row("20200102", 0, 25)
        adjacent = row("20200102", 1800, 22)
        self.assertEqual(w.separate_windows([first, adjacent, strongest]), [strongest, adjacent])
        self.assertEqual(w.local_start(strongest).isoformat(), "2020-01-01T16:00:00")

    def test_saved_coverage(self):
        with open(w.EVIDENCE / 'clusters.csv', newline='') as source:
            rows = list(csv.DictReader(source))
        times = sorted(w.local_start(r) for r in w.separate_windows(rows))
        self.assertTrue(all((b - a).total_seconds() >= 1800 for a, b in zip(times, times[1:])))
        c = w.coverage()
        self.assertEqual((len(rows), len(times)), (3120, 2617))
        self.assertEqual(c['busy_days'], len(set(c['busy_days_list'])))
        self.assertEqual((c['full_local_days'], c['full_local_weekends']), (700, 197))
        self.assertEqual((c['full_local_busy_days'], c['full_local_busy_weekends']), (45, 6))
        self.assertTrue(w.main(check=True))


if __name__ == '__main__':
    unittest.main()
