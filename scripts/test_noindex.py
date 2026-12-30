"""Every page asks search engines to leave it out. Run: python3 scripts/test_noindex.py"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import noindex  # noqa: E402

DOCS = Path(__file__).resolve().parent.parent / 'docs'


class Hidden(unittest.TestCase):
    def test_every_page_has_one_tag_and_no_promotion(self):
        pages = list(DOCS.rglob('*.html'))
        self.assertGreater(len(pages), 80)
        for page in pages:
            text = page.read_text()
            with self.subTest(page=page.name):
                self.assertEqual(text.count(noindex.TAG), 1)
                self.assertEqual(noindex.hide(text), text)

    def test_no_crawler_files(self):
        self.assertEqual([p.name for p in DOCS.rglob('*') if p.name in noindex.FILES], [])

    def test_promotion_is_removed_and_the_rest_kept(self):
        keep = '<meta charset="utf-8"><title>T</title><link rel="stylesheet" href="style.css">'
        drop = ('<meta name="description" content="A > B, it\'s here"><meta property="og:title" content="T">'
                '<meta name="robots" content="index"><link rel="canonical" href="x">'
                '<script type="application/ld+json">{"a":1}</script>')
        body = '</head><body><p>&lt;meta name="description"&gt;</p></body>'
        once = noindex.hide('<head>' + drop + keep + body)
        self.assertEqual(once, '<head>' + noindex.TAG + keep + body)
        self.assertEqual(noindex.hide(once), once)
        self.assertEqual(noindex.hide('<svg></svg>'), '<svg></svg>')


if __name__ == '__main__':
    unittest.main()
