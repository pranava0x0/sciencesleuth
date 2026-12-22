import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import dc_four_years_fetch as four
import fetch_cases


class CachedPages(unittest.TestCase):
    def test_changed_date_bounds_do_not_reuse_saved_pages(self):
        calls = []

        def fetch(url, payload=None):
            calls.append(url)
            return json.dumps({"features": [{"attributes": {"n": len(calls)}}]}).encode()

        with tempfile.TemporaryDirectory() as folder, \
                mock.patch.object(fetch_cases, "RAW", Path(folder)), mock.patch.object(fetch_cases, "fetch", fetch):
            (Path(folder) / "dc-all-2023-000000.json").write_text('{"features": [{"attributes": {"n": "old"}}]}')
            self.assertEqual(four.chunk((2023, 0))[1], [{"n": 1}])
            self.assertEqual(four.chunk((2023, 0))[1], [{"n": 1}])  # same query: saved page reused
            with mock.patch.object(four, "order_between", return_value="other bounds"):
                self.assertEqual(four.chunk((2023, 0))[1], [{"n": 2}])

    def test_earlier_snapshot_is_kept(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "dc-all-2023.json"
            path.write_text("old")
            four.keep_earlier(path, "old")
            self.assertTrue(path.exists())
            four.keep_earlier(path, "new")
            kept = list(Path(folder).glob("dc-all-2023-earlier-*.json"))
            self.assertEqual([p.read_text() for p in kept], ["old"])


if __name__ == "__main__":
    unittest.main()
