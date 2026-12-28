"""Check acquisition and mixed-document blind spots without network access."""
import unittest
from dc_document_search import require_pdf,case_count,unreadable
class DocumentCapture(unittest.TestCase):
    def test_html_error_cannot_become_pdf_success(self):
        with self.assertRaises(ValueError):require_pdf('https://example.test/bundle.pdf',b'<html>Maintenance</html>')
        require_pdf('https://example.test/bundle.pdf',b'%PDF-1.7')
    def test_search_response_must_identify_results(self):
        self.assertEqual(case_count(b'<b>0 results found</b>'),0)
        self.assertEqual(case_count(b'<b>1 result found</b>'),1)
        with self.assertRaises(ValueError):case_count(b'<html>Try again later</html>')
    def test_readable_cover_does_not_hide_scanned_page(self):
        pages=['Readable cover text. '*20,'','Bad text '*30+'\x01'*11]
        self.assertEqual([i+1 for i,p in enumerate(pages) if unreadable(p)],[2,3])
if __name__=='__main__':unittest.main()
