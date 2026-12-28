"""The home page must link every page directly (standard library only)."""
import re
import unittest

import site_index as si


class Directory(unittest.TestCase):
    def test_saved_directory_is_current(self):
        text = (si.DOCS / 'index.html').read_text()
        self.assertEqual(si.apply(text), text)

    def test_check_rejects_stale_runtime_menu_without_writing(self):
        from tempfile import TemporaryDirectory
        from pathlib import Path
        from unittest.mock import patch
        with TemporaryDirectory() as folder:
            docs = Path(folder)
            (docs / 'index.html').write_text(si.START + si.block() + si.END)
            (docs / 'navigation.js').write_text('// menu:start\nconst subjectNavigation = "stale";\n// menu:end')
            with patch.object(si, 'DOCS', docs):
                self.assertFalse(si.main(check=True))
                self.assertIn('"stale"', (docs / 'navigation.js').read_text())
                self.assertTrue(si.main())
                first = [(docs / p).read_bytes() for p in ('index.html', 'navigation.js')]
                self.assertTrue(si.main())
                self.assertEqual(first, [(docs / p).read_bytes() for p in ('index.html', 'navigation.js')])
                self.assertTrue(si.main(check=True))

    def test_every_page_is_one_click_from_home(self):
        linked = set(re.findall(r'href="([^"#?]+\.html)"', si.block()))
        self.assertEqual(linked, {p.name for p in si.pages()})

    def test_method_tests_share_one_page_and_keep_their_addresses(self):
        import method_tests_page as mt
        page = (si.DOCS / 'method-tests.html').read_text()
        self.assertEqual(mt.build(), page)
        listed = re.findall(r'<h4><a href="([^"]+)">', page)
        self.assertEqual(sorted(listed), sorted(si.METHOD_TESTS))
        for name in listed:
            self.assertIn('href="method-tests.html"', (si.DOCS / name).read_text())
            self.assertNotIn(f'href="{name}"', si.block())
        self.assertIn('href="method-tests.html"', si.block())

    def test_contributions_page_covers_every_page_once(self):
        text = (si.DOCS / 'contributions.html').read_text()
        listed = re.findall(r'<h3><a href="([^"]+)">', text)
        self.assertEqual(sorted(listed), sorted(p.name for p in si.DOCS.glob('*.html') if p.name not in {'index.html', 'contributions.html'} | si.METHOD_TESTS))
        self.assertIn(f'>{len(listed)} investigations<', text)

    def test_planet_search_summary_matches_recorded_coverage_and_outcome(self):
        import json
        root = si.DOCS.parent
        searches = ('104-fresh', '105-fresh', '106-expanded', '107-expanded')
        targets = {
            str(row['tic'])
            for search in searches
            for row in json.loads((root / 'data/research' / f'planet-search-{search}.json').read_text())['ranked']
        }
        text = (si.DOCS / 'contributions.html').read_text()
        section = text.split('<section aria-labelledby="planet-search">', 1)[1].split('</section>', 1)[0]
        self.assertIn(f'{len(targets)} distinct stars', section)
        self.assertIn('No new planet is established', section)
        self.assertIn('others remain unvalidated', section)
        self.assertIn('expanded-investigation-results.md', section)
        self.assertIn('fresh-star-results.md', section)
        self.assertNotIn('29 eligible TESS light curves', section)

    def test_paused_ppp_is_available_from_backlog_not_active_menu(self):
        self.assertNotIn('href="ppp.html"', si.block())
        self.assertIn('href="ppp.html"', (si.DOCS / 'ideas.html').read_text())

    def test_each_page_is_listed_once_with_a_title(self):
        names = re.findall(r'<li><a href="([^"]+)">([^<]+)</a>', si.block())
        self.assertEqual(len(names), len({n for n, _ in names}))
        self.assertTrue(all(title.strip() for _, title in names))


if __name__ == '__main__':
    unittest.main()
