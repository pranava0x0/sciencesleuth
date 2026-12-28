"""Unit tests for the Roman Kepler-field companion check.

    .venv-roman/bin/python scripts/test_roman.py

Synthetic tests always run. Tests that need the downloaded Roman files skip when
the files are absent (default location: the session scratchpad; override with
ROMAN_DATA=/path).
"""
import json
import math
import os
import sys
import unittest
import tempfile
from unittest import mock

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import roman_fetch as rf  # noqa: E402
import roman_kepler_field as rk  # noqa: E402

DATA = os.environ.get("ROMAN_DATA", rk.DATA)


def gaussian_psf(sigma=1.0):
    def f(dx, dy):
        dx = np.asarray(dx, float); dy = np.asarray(dy, float)
        v = np.exp(-(dx ** 2 + dy ** 2) / (2 * sigma ** 2)) / (2 * math.pi * sigma ** 2)
        v[(np.abs(dx) > rk.EPSF_HALF) | (np.abs(dy) > rk.EPSF_HALF)] = 0
        return v
    return f


def synthetic_star(psf, xc, yc, flux, half, rng, noise, halo=True):
    n = 2 * half + 1
    yy, xx = np.mgrid[0:n, 0:n].astype(float)
    r = np.hypot(xx - xc, yy - yc)
    img = flux * psf(xx - xc, yy - yc)
    if halo:  # broad wings so that reference subtraction has something to remove
        img = img + flux * 1e-3 / (1 + (r / 3.0) ** 3)
    img = img + 10.0 + rng.normal(0, noise, img.shape)
    return img


class Footprint(unittest.TestCase):
    def test_contains(self):
        sq = np.array([[10.0, 0.0], [10.1, 0.0], [10.1, 0.1], [10.0, 0.1]])
        inside, edge = rf.contains(sq, 10.05, 0.05)
        self.assertTrue(inside)
        self.assertAlmostEqual(edge, 180.0, delta=1.0)
        self.assertFalse(rf.contains(sq, 10.2, 0.05)[0])

    def test_dkp_max(self):
        # 276 ppm observed = 0.5 x F_eb / (F_target + F_eb)  ->  F_eb / F_target = 5.5e-4, 8.15 mag
        self.assertAlmostEqual(rk.DKP_MAX, 8.145, delta=0.005)


class Propagation(unittest.TestCase):
    def test_proper_motion(self):
        g = {k: np.array([v]) for k, v in dict(ra=10.0, dec=60.0, pmra=100.0, pmdec=-50.0, ra_error=0.1,
                                                 dec_error=0.1, pmra_error=0.1, pmdec_error=0.1).items()}
        ra, dec, err = rk.propagate(g, 2026.0)
        self.assertAlmostEqual((dec[0] - 60.0) * 3.6e6, -500.0, places=6)
        self.assertAlmostEqual((ra[0] - 10.0) * math.cos(math.radians(60.0)) * 3.6e6, 1000.0, places=6)


class InjectionRecovery(unittest.TestCase):
    """Reference subtraction + matched filter on synthetic stars."""

    def setUp(self):
        self.rng = np.random.default_rng(1)
        self.psf = gaussian_psf(1.0)
        self.half = 30
        self.flux = 1e6
        self.noise = 3.0

    def make(self, xc, yc, companion=None):
        img = synthetic_star(self.psf, xc, yc, self.flux, self.half, self.rng, self.noise)
        if companion:
            dx, dy, f = companion
            n = img.shape[0]
            yy, xx = np.mgrid[0:n, 0:n].astype(float)
            img += f * self.psf(xx - xc - dx, yy - yc - dy)
        bad = np.zeros(img.shape, bool)
        yy, xx = np.mgrid[0:img.shape[0], 0:img.shape[1]]
        bad[np.hypot(xx - xc, yy - yc) < 1.5] = True   # saturated core
        img[bad] = np.nan
        return {"d": img, "bad": bad, "dq": bad.astype(np.uint32), "xc": xc, "yc": yc, "x0": 0, "y0": 0,
                "xc_wcs": xc, "yc_wcs": yc}

    def run_case(self, companion):
        c = self.half
        tgt = self.make(c + 0.3, c - 0.2, companion)
        refs = [self.make(c + self.rng.uniform(-0.5, 0.5), c + self.rng.uniform(-0.5, 0.5)) for _ in range(8)]
        for s in [tgt] + refs:
            s["filled"], s["amp"], s["bg"] = rk.fill_core(s, self.psf)
        V, B = rk.aligned_refs(tgt, refs)
        res, _ = rk.subtract(tgt["d"], tgt["bad"], tgt["xc"], tgt["yc"], V, B)
        snr, _ = rk.snr_map(res, tgt["xc"], tgt["yc"], rk.kernel_from(self.psf))
        return tgt, snr

    def test_recovers_injected_companion(self):
        dx, dy = 8.0, 3.0
        tgt, snr = self.run_case((dx, dy, 3000.0))
        yy, xx = np.mgrid[0:snr.shape[0], 0:snr.shape[1]]
        near = np.hypot(xx - tgt["xc"] - dx, yy - tgt["yc"] - dy) <= 1.0
        self.assertGreater(np.nanmax(snr[near]), rk.THRESHOLD)
        det = rk.detect_max(snr, tgt["xc"], tgt["yc"], 2, 25)
        self.assertLess(math.hypot(det[1] - tgt["xc"] - dx, det[2] - tgt["yc"] - dy), 1.5)

    def test_no_false_detection_without_companion(self):
        tgt, snr = self.run_case(None)
        det = rk.detect_max(snr, tgt["xc"], tgt["yc"], 2, 25)
        self.assertLess(det[0], rk.THRESHOLD + 1.0)

    def test_limit_curve_monotone(self):
        dm = np.arange(0, 5, 1.0)
        arr = [[20, 10, 6, 4, 1], [20, 10, 5, 3, 1]]
        self.assertEqual(rk.limit_curve(arr, dm, 0.9), 2.0)
        self.assertEqual(rk.limit_curve(arr, dm, 0.5), 2.0)


@unittest.skipUnless(os.path.exists(os.path.join(DATA, "manifest.json")), "Roman downloads absent")
class Downloads(unittest.TestCase):
    def test_hashes(self):
        m = json.load(open(os.path.join(DATA, "manifest.json")))
        for f in m["files"]:
            with self.subTest(file=f["file"]):
                p = os.path.join(DATA, f["file"])
                if not os.path.exists(p):
                    self.skipTest("original input absent: " + f["file"])
                self.assertEqual(os.path.getsize(p), f["bytes"], f["file"])
                self.assertEqual(rk.sha256(p), f["sha256"], f["file"])

    def test_target_on_detector(self):
        try:
            import roman_datamodels  # noqa: F401  (registers the ASDF tags)
        except ImportError:
            self.skipTest("roman_datamodels not installed")
        p = os.path.join(DATA, "r0108702036001001010_0001_wfi05_f146_wcs.asdf")
        if not os.path.exists(p):
            self.skipTest("wcs file absent")
        import asdf
        with asdf.open(p) as f:
            w = f["roman"]["wcs_l2"]
            x, y = w.invert(296.78555, 42.880291)
        self.assertTrue(0 < x < 4088 and 0 < y < 4088)


class DownloadValidationRegression(unittest.TestCase):
    def run_inventory(self, entries, present=None):
        with tempfile.TemporaryDirectory() as folder:
            with open(os.path.join(folder, 'manifest.json'), 'w') as f:
                json.dump({'files': entries}, f)
            for name, body in (present or {}).items():
                with open(os.path.join(folder, name), 'wb') as f:
                    f.write(body)
            result = unittest.TestResult()
            with mock.patch.object(sys.modules[__name__], 'DATA', folder), mock.patch.object(Downloads, '__unittest_skip__', False, create=True):
                Downloads('test_hashes').run(result)
            return result

    def test_absent_input_is_reported_as_skipped(self):
        result = self.run_inventory([{'file': 'missing.asdf', 'bytes': 3, 'sha256': 'not-used'}])
        self.assertEqual(len(result.skipped), 1)
        self.assertIn('original input absent', result.skipped[0][1])

    def test_large_declared_input_cannot_silently_bypass_validation(self):
        result = self.run_inventory([{'file': 'large.asdf', 'bytes': 6000000, 'sha256': 'not-used'}],
                                    {'large.asdf': b'abc'})
        self.assertEqual(len(result.failures), 1)
        self.assertEqual(result.skipped, [])


@unittest.skipUnless(os.path.exists(rk.OUT_JSON), "result JSON absent")
class ResultFile(unittest.TestCase):
    def test_structure(self):
        d = json.load(open(rk.OUT_JSON))
        self.assertEqual(len(d["exposures"]), 2)
        self.assertGreaterEqual(d["null_test"]["comparison_stars_in_both_exposures"], 10)
        for c in d["contrast_curves"]["both"]:
            if c["dmag_90"] is not None and c["dmag_50"] is not None:
                self.assertLessEqual(c["dmag_90"], c["dmag_50"] + 1e-9)


if __name__ == "__main__":
    unittest.main(verbosity=2)
