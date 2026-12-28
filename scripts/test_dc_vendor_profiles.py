"""Checks on the vendor profile page's published files. Run: python3 scripts/test_dc_vendor_profiles.py"""
import csv
import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EV = ROOT / 'data/evidence/dc-vendor-profiles'
PUB = json.loads((ROOT / 'docs/data/dc-vendor-profiles.json').read_text())
PAGE = (ROOT / 'docs/dc-vendor-profiles.html').read_text()


class VendorProfiles(unittest.TestCase):
    def test_every_configured_vendor_is_published(self):
        keys = [v['key'] for v in json.loads((EV / 'vendors.json').read_text())['vendors']]
        self.assertEqual(keys, [v['key'] for v in PUB['vendors']])
        for k in keys:
            self.assertIn(f'id="{k}"', PAGE)

    def test_order_totals_match_the_csv(self):
        rows = list(csv.DictReader((ROOT / 'docs/data/dc-vendor-orders.csv').read_text().splitlines()))
        for v in PUB['vendors']:
            mine = [r for r in rows if r['vendor'] == v['name']]
            self.assertEqual(len(mine), v['orders']['rows'], v['key'])
            self.assertAlmostEqual(sum(float(r['total']) for r in mine), v['orders']['total'], delta=0.05)
            self.assertEqual(len({r['purchase_order'] for r in mine}), len(mine), 'one row per order number')
            self.assertAlmostEqual(sum(c['total'] for c in v['categories']), v['orders']['total'], delta=0.05)

    def test_background_facts_have_an_opened_source_and_a_quote(self):
        for f in (EV / 'background').glob('*.json'):
            d = json.loads(f.read_text())
            for x in d['facts']:
                self.assertTrue(x['source_url'].startswith('http'), f.name)
                if x.get('confidence') != 'search-snippet-only':
                    self.assertTrue(x.get('quote'), f'{f.name}: {x["statement"][:60]}')

    def test_unopened_sources_are_not_in_the_text(self):
        for f in (EV / 'background').glob('*.json'):
            for x in json.loads(f.read_text())['facts']:
                if x.get('confidence') == 'search-snippet-only':
                    self.assertNotIn(x['statement'].rstrip('.')[:80].replace('&', '&amp;').replace("'", '&#x27;'), PAGE)

    def test_document_notes_point_at_posted_documents(self):
        notes = json.loads((EV / 'contract-notes.json').read_text())
        for n in notes['notes']:
            listed = {d['url'] for r in json.loads((EV / n['vendor_key'] / 'contracts.json').read_text())['rows'] for d in r['documents']}
            for x in n['facts']:
                if x.get('url'):
                    self.assertIn(x['url'], listed, f'{n["contract"]}: {x.get("document")}')

    def test_no_staff_contact_details_published(self):
        for text in (PAGE, json.dumps(PUB), (ROOT / 'docs/data/dc-vendor-orders.csv').read_text()):
            self.assertIsNone(re.search(r'[\w.]+@dc\.gov', text))
            self.assertNotIn('REQUESTER', text)

    def test_page_says_what_it_is(self):
        self.assertIn('Nothing here is a finding against a vendor', PAGE)
        self.assertIn('new work by this site', PAGE)


if __name__ == '__main__':
    unittest.main()
