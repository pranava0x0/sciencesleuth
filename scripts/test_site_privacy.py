"""The site shows no phone numbers or street addresses. Run: python3 scripts/test_site_privacy.py"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import site_privacy as sp  # noqa: E402


class Rules(unittest.TestCase):
    def test_phone_and_address_are_hidden(self):
        self.assertEqual(sp.scrub('call 202-555-0100 or (202) 555-0100'), 'call [phone not shown] or [phone not shown]')
        self.assertEqual(sp.scrub('lease at 2201 Example Place, SE for ten years'), 'lease at [address not shown] for ten years')
        self.assertEqual(sp.scrub('at 12 New Example Avenue NW.'), 'at [address not shown].')

    def test_years_numbers_and_names_are_kept(self):
        for text in ('In 2017 Superior Court ruled', 'contract CW103879 for $992,874.51', 'KIC 7300182', '2022-04-19', 'Jane Roe Consulting', 'D.C. Code 1-204.51'):
            self.assertEqual(sp.scrub(text), text)

    def test_served_files_are_clean(self):
        self.assertEqual(sp.main(check=True), 0)

    def test_run_log_is_not_published(self):
        self.assertFalse((sp.DOCS / 'RUNLOG.md').exists())


if __name__ == '__main__':
    unittest.main()
