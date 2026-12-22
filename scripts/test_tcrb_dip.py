"""Checks of the T Coronae Borealis page against its frozen inputs."""
import hashlib, json, math, subprocess, sys, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
EVID = ROOT / 'data/evidence/tcrb-dip'
sys.path.insert(0, str(ROOT / 'scripts'))
import tcrb_dip as td


def read(p):
    return json.loads(p.read_text())


def row(**kw):
    base = dict(date_jd='2431600.0', series='ac', plate_number='1', exposure_number='0', limiting_mag_local='13.0',
                magcal_magdep='11.0', magcal_local_rms='0.15', aflags='0', reject_flag='0', ra_deg=str(td.RA), dec_deg=str(td.DEC))
    base.update(kw)
    return base


STAR = dict(ra=td.RA, dec=td.DEC)


class QualityCuts(unittest.TestCase):
    def test_clean_row_is_used(self):
        self.assertEqual(td.judge(row(), STAR), [])

    def test_flag_bits_are_one_based(self):
        # bit 14 (close to the plate limit) is 1 << 13 in the daschlab numbering
        self.assertEqual(td.judge(row(aflags=str(1 << 13)), STAR), ['flag: close to the plate limit'])
        self.assertEqual(td.judge(row(aflags=str(1 << 13)), STAR, keep_close=True), [])
        # bit 20 (uncertain catalogue magnitude) is set for any variable star and must not reject it
        self.assertEqual(td.judge(row(aflags=str(1 << 19)), STAR), [])
        for b in td.STANDARD_AFLAGS + (26,):
            self.assertTrue(td.judge(row(aflags=str(1 << (b - 1))), STAR), b)

    def test_series_position_and_calibration_cuts(self):
        self.assertIn('meteor-series plate (low resolution)', td.judge(row(series='ai'), STAR))
        self.assertEqual(td.judge(row(series='ai'), STAR, keep_meteor=True), [])
        self.assertIn('red or yellow series', td.judge(row(series='dnr'), STAR))
        self.assertTrue(td.judge(row(series='zz'), STAR))
        self.assertTrue(td.judge(row(reject_flag='4'), STAR))
        self.assertTrue(td.judge(row(magcal_local_rms='0.6'), STAR))
        self.assertTrue(td.judge(row(magcal_local_rms=''), STAR))
        self.assertTrue(td.judge(row(dec_deg=str(td.DEC + 20 / 3600)), STAR))
        self.assertEqual(td.judge(row(dec_deg=str(td.DEC + 10 / 3600)), STAR), [])
        self.assertEqual(td.judge(row(magcal_magdep=''), STAR), ['not detected'])


class DipStatistic(unittest.TestCase):
    def synth(self, base_mag, dip_mag, n=4):
        pts = []
        for name, mag in (('baseline', base_mag), ('dip', dip_mag)):
            a, b = td.WINDOWS[name]
            for k in range(b, a):
                mid = td.ERUPTION_JD - (k + 0.5) * td.HALF
                pts += [(mid + d, mag + (0.1 if i % 2 else -0.1)) for i, d in enumerate(range(n))]
        return pts

    def test_levels_and_bins(self):
        pts = self.synth(10.5, 11.5)
        d, b = td.level(pts, 'dip'), td.level(pts, 'baseline')
        self.assertAlmostEqual(d['level'] - b['level'], 1.0)
        self.assertEqual((d['bins'], b['bins']), (3, 6))
        # a bin with fewer than MIN_PER_BIN plates is not used
        self.assertIsNone(td.level([(td.ERUPTION_JD - 10, 11.0)] * (td.MIN_PER_BIN - 1), 'dip'))
        # plates within END_GAP of the eruption peak are outside every window
        self.assertEqual(td.binned([(td.ERUPTION_JD - 0.5, 9.0)], 'dip'), {})

    def test_windows_are_whole_half_orbits(self):
        for name, (a, b) in td.WINDOWS.items():
            lo, hi = td.window_bounds(name)
            self.assertAlmostEqual(lo, td.ERUPTION_JD - a * td.HALF)
            self.assertEqual(td.bin_of(lo + 1e-6), a - 1)

    def stars(self, base, dip, comp_shift=0.0):
        def make(ref, mag_base, mag_dip, ra):
            pts = []
            for i, (jd, m) in enumerate(self.synth(mag_base, mag_dip)):
                pts.append(row(date_jd=repr(jd), plate_number=str(i), magcal_magdep=repr(m), ra_deg=repr(ra)))
            return dict(ref_text=ref, apass_b=11.0, apass_bv=0.9, sep_arcsec=600.0, ra=ra, dec=td.DEC, points=pts)
        return [make('t', base, dip, td.RA)] + [make('c%d' % i, 11.0, 11.0 + comp_shift, td.RA + 0.1 * (i + 1)) for i in range(3)]

    def test_verdicts(self):
        self.assertEqual(td.compare(self.stars(10.5, 11.5))['verdict'], 'fade')
        self.assertEqual(td.compare(self.stars(10.5, 10.5))['verdict'], 'no fade')
        # a calibration drift that moves every star by the same amount does not pass as a fade
        r = td.compare(self.stars(10.5, 11.0, comp_shift=0.5))
        self.assertAlmostEqual(r['differential'], 0.0)
        self.assertNotEqual(r['verdict'], 'fade')


class SavedData(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d = read(ROOT / 'docs/data/tcrb-dip.json')
        cls.html = (ROOT / 'docs/tcrb-dip.html').read_text()

    def test_inputs_hashed_and_small(self):
        self.assertLess(sum(p.stat().st_size for p in EVID.iterdir()), 1_000_000)
        for n, h in self.d['input_sha256'].items():
            self.assertEqual(hashlib.sha256((EVID / n).read_bytes()).hexdigest(), h)
        src = read(EVID / 'sources.json')
        for name, m in src['manifest'].items():
            self.assertTrue(m['url'].startswith('https://api.starglass.cfa.harvard.edu/public/'))
            self.assertEqual(len(m['sha256']), 64)

    def test_result_recomputed_from_frozen_rows(self):
        ev = td.load_evidence()
        self.assertEqual(len(ev['stars']), 5)
        self.assertEqual(ev['stars'][0]['ref_text'], 'APASS_J155930.2+255513')
        r = td.compare(ev['stars'])
        self.assertAlmostEqual(r['delta'], self.d['main']['delta'], places=5)
        self.assertEqual(r['verdict'], self.d['main']['verdict'])
        self.assertGreaterEqual(r['dip']['plates'], td.MIN_DIP_PLATES)

    def test_page_matches_results(self):
        m = self.d['main']
        self.assertIn('fade of %.2f magnitudes (± %.2f)' % (m['delta'], m['sigma']), self.html)
        self.assertIn('blue magnitude %.2f' % m['dip']['level'], self.html)
        for t in ('Reproduction, not a new finding.', 'arXiv:2303.04933', 'This work has made use of data provided by Digital Access to a Sky Century @ Harvard (DASCH)',
                  'We make no prediction.', 'How the check works', 'Space · Stellar outbursts', '<a href="./">← All investigations</a>'):
            self.assertIn(t, self.html)
        self.assertNotIn('AAVSO International Database', self.html)
        self.assertNotIn('Co-Authored', self.html)

    def test_page_dates_are_those_of_the_plates_averaged(self):
        ev = td.load_evidence()
        pts = list(td.accepted(ev['stars'][0]).values())
        for name in ('baseline', 'dip'):
            lo, hi = td.window_bounds(name)
            inside = [jd for jd, _ in pts if lo <= jd < hi]
            used = [jd for jd in inside if sum(td.bin_of(x) == td.bin_of(jd) for x in inside) >= td.MIN_PER_BIN]
            m = self.d['main'][name]
            self.assertEqual(len(used), m['plates'])
            self.assertEqual((td.jd_date(min(used)).isoformat(), td.jd_date(max(used)).isoformat()), (m['first_plate'], m['last_plate']))
            self.assertIn('from %s to %s' % (td.long_date(m['first_plate']), td.long_date(m['last_plate'])), self.html)
        self.assertEqual(self.d['main']['dip']['last_plate'], '1945-08-05')

    def test_rebuild_is_stable(self):
        files = [ROOT / 'docs/data/tcrb-dip.json', ROOT / 'docs/tcrb-dip.html', ROOT / 'docs/assets/tcrb-dip.svg', ROOT / 'docs/assets/tcrb-dip-mobile.svg']
        before = [p.read_bytes() for p in files]
        subprocess.run([sys.executable, '-I', 'scripts/tcrb_dip.py'], cwd=ROOT, stdout=subprocess.DEVNULL, check=True)
        self.assertEqual(before, [p.read_bytes() for p in files])


class FetchCoversFreeze(unittest.TestCase):
    def test_fetch_requests_every_catalogue_freeze_reads(self):
        src = (Path(__file__).resolve().parent / 'tcrb_dip_fetch.py').read_text()
        self.assertIn("td.FIRST_RULE['radius_arcsec']", src)   # the abandoned first rule's catalogue
        self.assertIn('td.CATALOG_RADIUS', src)


class FetchResume(unittest.TestCase):
    def test_file_without_manifest_entry_is_fetched_again(self):
        src = (Path(__file__).resolve().parent / 'tcrb_dip_fetch.py').read_text()
        self.assertIn('name not in manifest', src)   # an interrupted run leaves a file with no entry
        self.assertLess(src.index("mpath.write_text"), src.index("if fresh:"))   # manifest saved before the pause


if __name__ == '__main__':
    unittest.main()
