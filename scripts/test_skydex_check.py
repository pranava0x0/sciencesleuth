"""Tests for the SkyDex prior-work checker (standard library only, no network)."""
import contextlib
import datetime
import gzip
import io
import json
import pathlib
import tempfile
import unittest
from unittest import mock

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

    def found(self, name, text):
        return bool(sc.name_finder(name).search(sc.plain(text)))

    def test_front_matter_reads_the_other_yaml_forms_in_the_ledger(self):
        fields, _ = sc.front_matter("""---
claim: >-
  A star faded
  in 2026.
name: 'Barnard''s star'  # a comment
kind: plain text
  on two lines
identifiers:
- BD+20 307
- "C/2025 N1"
uat: [Stars, "Novae, dwarf"]
coords: {ra_deg: 185.99, dec_deg: -3.13, epoch_mjd: null}
---
Body""")
        self.assertEqual(fields['claim'], 'A star faded in 2026.')
        self.assertEqual(fields['name'], "Barnard's star")
        self.assertEqual(fields['kind'], 'plain text on two lines')
        self.assertEqual(fields['identifiers'], ['BD+20 307', 'C/2025 N1'])
        self.assertEqual(fields['uat'], ['Stars', 'Novae, dwarf'])
        self.assertEqual((fields['coords.ra_deg'], fields['coords.dec_deg']), ('185.99', '-3.13'))

    def test_windows_line_endings(self):
        row = sc.record('findings/sample-entry.md', ENTRY.replace('\n', '\r\n'))
        self.assertEqual((row['ra'], row['identifiers']), (274.6417, ['V6345 Sgr', 'Nova WISE']))

    def test_signs_count_after_letters_too(self):
        self.assertTrue(self.found('BD+20 307', 'the star BD+20 307'))
        self.assertTrue(self.found('BD+20 307', 'the star BD +20\u00b0307'))
        self.assertFalse(self.found('BD+20 307', 'the star BD-20 307'))
        self.assertFalse(self.found('BD-20 307', 'the star BD+20 307'))
        self.assertTrue(self.found('BD-20 307', 'the star BD\u221220 307'))

    def test_names_with_punctuation_and_greek_letters(self):
        for name, text in (('C/2025 N1', 'comet C/2025 N1 (ATLAS)'), ('3I/ATLAS', 'of 3I/ATLAS'),
                           ("Barnard's star", 'near Barnard\u2019s Star'), ('\u03b1 Cen', 'near Alpha Cen'),
                           ('alpha Cen', 'near \u03b1 Cen')):
            self.assertTrue(self.found(name, text), name)
        self.assertFalse(self.found('\u03b1 Cen', 'near Beta Cen'))

    def test_number_endings(self):
        self.assertTrue(self.found('WASP-12', 'the planet WASP-12b'))
        self.assertFalse(self.found('GJ 1', 'the star GJ 1.2'))
        self.assertTrue(self.found('GJ 1', 'the star GJ 1.'))

    def test_decimal_points_and_gaps_between_numbers_count(self):
        for name, text in (('KOI-7833.01', 'KOI-783301'), ('GJ 1.2', 'GJ 12'), ('KOI-7833.01', 'KOI-7833 01'),
                           ('BD+20 307', 'BD+20307')):
            self.assertFalse(self.found(name, text), name)
        for name, text in (('KOI-7833.01', 'the signal koi 7833.01'), ('GJ 1.2', 'GJ1.2'),
                           ('J123456.7+012345.6', 'SDSS J123456.7+012345.6')):
            self.assertTrue(self.found(name, text), name)

    def run_cli(self, *argv):
        """Run main() on a two-entry local copy; return (exit code, printed text)."""
        with tempfile.TemporaryDirectory() as folder:
            index = pathlib.Path(folder) / 'index.json.gz'
            stamp = datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%MZ')
            other = ENTRY.replace('sample-entry', 'other').replace('274.6417', '10.5').replace('V6345 Sgr', 'V1 Cyg')
            with gzip.open(index, 'wt', encoding='utf-8') as handle:
                json.dump({'format': getattr(self, 'format', sc.FORMAT), 'synced': stamp, 'entries': [
                    sc.record('findings/sample-entry.md', ENTRY), sc.record('findings/other.md', other)]}, handle)
            out = io.StringIO()
            with mock.patch.object(sc, 'INDEX', index), mock.patch('sys.argv', ['skydex_check.py', *argv]), \
                    contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
                return sc.main(), out.getvalue()

    def test_commands_return_3_for_a_match_and_0_for_none(self):
        self.assertEqual(self.run_cli('object', 'V6345 Sgr')[0], 3)
        self.assertEqual(self.run_cli('object', 'V9999 Sgr')[0], 0)
        self.assertEqual(self.run_cli('search', 'nova', '--limit', '0')[0], 3)
        self.assertEqual(self.run_cli('search', '--all', 'nova', 'pulsar')[0], 0)
        self.assertEqual(self.run_cli('search', 'nova', '--since', '2027-01-01')[0], 0)
        code, text = self.run_cli('cone', '274.6418', '-28.8221', '--radius', '1')
        self.assertEqual(code, 3)
        self.assertIn('sample-entry', text)
        self.assertNotIn('/other', text)
        self.assertEqual(self.run_cli('cone', '100', '40')[0], 0)

    def test_an_empty_name_or_an_old_local_copy_stops_with_an_error(self):
        with self.assertRaises(SystemExit):
            self.run_cli('object', '+')
        self.format = 1
        with self.assertRaises(SystemExit):
            self.run_cli('object', 'V6345 Sgr')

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
        self.assertTrue(minus.search(sc.plain('nova wise j181834.00\u2212284919.6')))
        self.assertFalse(minus.search('nova wise j181834.00+284919.6'))


if __name__ == '__main__':
    unittest.main()
