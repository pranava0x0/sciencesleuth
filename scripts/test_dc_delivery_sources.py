"""Required source extraction cannot silently pass after preserving a PDF."""
import unittest
from dc_delivery_sources import complete
class CaptureStatus(unittest.TestCase):
    def test_pdf_without_valid_extraction_is_incomplete(self):
        self.assertFalse(complete({"original":"original/file.pdf","extraction_error":"pdftotext failed"},[1]))
        self.assertFalse(complete({"original":"original/file.pdf"},[1]))
    def test_acquisition_error_fails_even_without_pages(self):
        self.assertFalse(complete({"error":"HTTP 503"},[]))
    def test_saved_pdf_text_or_html_completes(self):
        self.assertTrue(complete({"original":"original/file.pdf","extracted":"extracted/file.txt"},[1]))
        self.assertTrue(complete({"original":"original/page.html"},[]))
if __name__=="__main__":unittest.main()
