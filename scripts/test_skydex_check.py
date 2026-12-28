"""Tests for the SkyDex prior-work checker (standard library only, no network)."""
import unittest

import skydex_check as sc

ENTRY = """---
id: sample-entry
name: "Sample"
claim: 'A nova seen early in STEREO images.'
discoverer: "A Person (@someone)"
discovered_date: '2026-12-24'
identifiers:
  - V6345 Sgr
  - "Nova WISE"
coords:
  ra_deg: 274.6417
  dec_deg: -28.8221
known_check:
  result: "No match"
---

## Results

A stereoscopic view was not used.
"""


class SkydexCheckTest(unittest.TestCase):
    def test_front_matter_reads_scalars_lists_and_nested_values(self):
        fields, body = sc.front_matter(ENTRY)
        self.assertEqual(fields['discovered_date'], '2026-12-24')
        self.assertEqual(fields['identifiers'], ['V6345 Sgr', 'Nova WISE'])
        self.assertEqual(fields['coords.ra_deg'], '274.6417')
        self.assertIn('Results', body)

    def test_record_builds_links_for_entries_and_follow_ups(self):
        row = sc.record('findings/sample-entry.md', ENTRY)
        self.assertEqual(row['url'], 'https://skydex.org/sample-entry')
        self.assertAlmostEqual(row['dec'], -28.8221)
        follow = sc.record('findings/followups/parent-id/later-note.md', ENTRY.replace('id: sample-entry\n', ''))
        self.assertEqual(follow['followup_of'], 'parent-id')
        self.assertEqual(follow['url'], 'https://skydex.org/parent-id#followup-later-note')

    def test_phrases_match_whole_words_only(self):
        self.assertTrue(sc.finder('STEREO').search('seen in stereo images'))
        self.assertFalse(sc.finder('STEREO').search('a stereoscopic view'))
        self.assertTrue(sc.finder('nova wise').search('the nova wise source'))

    def test_object_names_ignore_spacing_and_case(self):
        low = ENTRY.lower()
        self.assertTrue(sc.name_finder('V6345Sgr').search(low))
        self.assertTrue(sc.name_finder('v6345 sgr').search(low))

    def test_object_names_do_not_match_longer_identifiers(self):
        self.assertTrue(sc.name_finder('NGC 12').search('seen in ngc-12 and ngc12'))
        self.assertFalse(sc.name_finder('NGC 12').search('only ngc 1234 here'))
        self.assertFalse(sc.name_finder('V63').search('the nova v6345 sgr'))

    def test_coordinate_signs_must_match(self):
        plus = sc.name_finder('2MASS J12345678+1234567')
        self.assertTrue(plus.search('source 2mass j12345678+1234567 was'))
        self.assertFalse(plus.search('source 2mass j12345678-1234567 was'))
        minus = sc.name_finder('WISE J181834.00-284919.6')
        self.assertTrue(minus.search('nova wise j181834.00-284919.6'))
        self.assertTrue(minus.search('nova wise j181834.00\u2212284919.6'))
        self.assertFalse(minus.search('nova wise j181834.00+284919.6'))


if __name__ == '__main__':
    unittest.main()
