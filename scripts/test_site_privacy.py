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

    def test_staff_email_and_mailto_are_removed(self):
        for value in ('person@example.gov', 'person&#64;example.gov', 'person%40example.gov'):
            self.assertNotIn('example.gov', sp.scrub(value))
        text = sp.scrub('<a href="mailto:person@example.gov?subject=Test">person@example.gov</a>')
        self.assertNotIn('mailto:', text)
        self.assertNotIn('example.gov', text)
    def test_years_numbers_and_names_are_kept(self):
        for text in ('In 2017 Superior Court ruled', 'contract CW103879 for $992,874.51', 'KIC 7300182', '2022-04-19', 'Jane Roe Consulting', 'D.C. Code 1-204.51'):
            self.assertEqual(sp.scrub(text), text)

    def test_served_files_are_clean(self):
        self.assertEqual(sp.main(check=True), 0)

    def test_run_log_is_not_published(self):
        self.assertFalse((sp.DOCS / 'RUNLOG.md').exists())


class Repository(unittest.TestCase):
    def tracked(self):
        import subprocess
        root = sp.DOCS.parent
        names = subprocess.run(['git', 'ls-files'], cwd=root, capture_output=True, text=True).stdout.split('\n')
        return root, [n for n in names if n]

    def test_no_run_log_is_tracked_and_the_pattern_is_ignored(self):
        root, names = self.tracked()
        self.assertEqual([n for n in names if 'runlog' in n.lower().replace('-', '').replace('_', '')], [])
        self.assertIn('RUNLOG*', (root / '.gitignore').read_text())

    def test_no_local_home_path_in_tracked_text(self):
        import re
        root, names = self.tracked()
        local = re.compile(r'/Users/[A-Za-z]|/home/(?!user/)[a-z]\w*/|[A-Z]:\\\\Users')
        hits = []
        for n in names:
            if n.endswith(('.py', '.md', '.html', '.json', '.csv', '.js', '.css', '.txt', '.svg')) and n != 'scripts/test_site_privacy.py':
                try:
                    text = (root / n).read_text(errors='ignore')
                    # A public source URL can contain /home/ without being a local path.
                    text = re.sub(r"""https?://[^\s<>"']+""", "", text)
                    if local.search(text):
                        hits.append(n)
                except FileNotFoundError:
                    pass
        self.assertEqual(hits, [])


if __name__ == '__main__':
    unittest.main()
