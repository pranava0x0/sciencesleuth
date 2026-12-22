"""Privacy checks must fail on contacts and unreadable images without rewriting input."""
import contextlib, hashlib, io, json, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
import contact_privacy_audit as audit

class PrivacyAudit(unittest.TestCase):
    def test_clean_and_contact_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); (root/'docs').mkdir(); (root/'data').mkdir()
            p=root/'docs/index.html'; p.write_text('Contract CW103879')
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(audit.audit(root), 0)
                p.write_text('staff@example.gov'); self.assertEqual(audit.audit(root), 1)
            self.assertEqual(p.read_text(), 'staff@example.gov')
    def test_addresses_and_ocr_errors_fail(self):
        self.assertEqual(audit.contact_counts('12 Example Street NW', addresses=True)['address'], 1)
        self.assertEqual(audit.contact_counts('In 2017 Superior Court ruled', addresses=True)['address'], 0)
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); (root/'docs').mkdir(); p=root/'docs/page.png'; p.touch()
            with patch.object(audit, 'scan_image', return_value=dict(path=str(p), error='OCR failed')):
                with contextlib.redirect_stdout(io.StringIO()):
                    self.assertEqual(audit.audit(root), 1)
    def test_scanner_reports_failure_without_document_text(self):
        with patch.object(audit.subprocess, 'run', side_effect=OSError('private details')):
            result=audit.scan_image(Path('page.png'))
        self.assertEqual(result, dict(path='page.png', error='OCR unavailable or timed out'))
    def test_reviewed_document_passes_until_it_changes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); (root/'docs').mkdir(); (root/'data/evidence').mkdir(parents=True)
            p=root/'docs/a.pdf'; p.write_bytes(b'masked copy')
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(audit.audit(root), 1)
                (root/'data/evidence/reviewed-documents.json').write_text(json.dumps(dict(files={'docs/a.pdf': hashlib.sha256(b'masked copy').hexdigest()})))
                self.assertEqual(audit.audit(root), 0)
                p.write_bytes(b'new copy'); self.assertEqual(audit.audit(root), 1)
if __name__ == '__main__': unittest.main()
