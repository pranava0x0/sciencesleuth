"""The home page must link every page directly (standard library only)."""
import re
import unittest

import site_index as si


class Directory(unittest.TestCase):
    def test_saved_directory_is_current(self):
        text = (si.DOCS / 'index.html').read_text()
        self.assertEqual(si.apply(text), text)

    def test_every_page_is_one_click_from_home(self):
        linked = set(re.findall(r'href="([^"#?]+\.html)"', si.block()))
        self.assertEqual(linked, {p.name for p in si.pages()})

    def test_each_page_is_listed_once_with_a_title(self):
        names = re.findall(r'<li><a href="([^"]+)">([^<]+)</a>', si.block())
        self.assertEqual(len(names), len({n for n, _ in names}))
        self.assertTrue(all(title.strip() for _, title in names))


if __name__ == '__main__':
    unittest.main()
