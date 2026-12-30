"""Checks that catalog titles keep the case number and drop the person."""
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
from case_titles import CATALOGS, FAMILIES, mask, neutral


class CaseTitles(unittest.TestCase):
    def test_person_is_dropped(self):
        for old, new in (('24-0001-P A. Example Negotiated Disposition', 'Case 24-0001-P Negotiated Disposition'),
                         ('24-0073 A. Example Negotiated Disposition', 'Case 24-0073 Negotiated Disposition'),
                         ('A. Example Negotiated Disposition', 'Negotiated Disposition'),
                         ('DC Superior Court Order Case No. 2014 CA 918 B - Example v. District', 'Case 2014-CA-918-B Superior Court Order'),
                         ('24-00012-P A. Example Negotiated Disposition', 'Case 24-00012-P Negotiated Disposition'),
                         ('1060-001 Example Amended NOV', 'Case 1060-001 Amended NOV')):
            self.assertEqual(neutral(old, 'bega-dispositions', ''), new)
            self.assertEqual(neutral(new, 'bega-dispositions', ''), new)

    def test_other_reports_are_unchanged(self):
        self.assertEqual(neutral('Quarterly Complaint Report', 'bega-reports', ''), 'Quarterly Complaint Report')

    def test_catalogs_are_masked(self):
        for name in CATALOGS:
            text = (ROOT / 'docs' / name).read_text()
            self.assertEqual(mask(ROOT / 'docs', name, text), text)
        for r in json.loads((ROOT / 'docs' / CATALOGS[0]).read_text())['reports']:
            if r['family'] in FAMILIES:
                self.assertEqual(r['title'], neutral(r['title'], r['family'], r['official_url']))


if __name__ == '__main__':
    unittest.main()
