"""Scientific integrity and coordinate checks using the actual downloaded data."""
import json
import gzip
import unittest
import warnings
import numpy as np
from astropy.io import fits
from kepler_pixels import ROOT, RAW, load_events, regression, joint_source, analyze


class KeplerTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # The 38 FITS files are downloaded, not committed. Without them the
        # tests that read pixels are skipped and the published-file tests run.
        cls.have_raw=len(list(RAW.glob('*.fits*')))==38
        cls.events=load_events() if cls.have_raw else []
        cls.result=json.loads((ROOT/'docs/data/kepler-analysis.json').read_text())

    def test_fits_checksums(self):
        if not self.have_raw:self.skipTest('Kepler FITS files not downloaded')
        paths=list(RAW.glob('*.fits*'))
        self.assertEqual(len(paths),38)
        for p in paths:
            raw=gzip.decompress(p.read_bytes()) if p.suffix=='.gz' else p.read_bytes()
            with fits.open(p) as h:
                for ext in h:
                    if 'CHECKSUM' in ext.header:
                        # These MAST files omit DATASUM. Astropy's verifier then
                        # assumes data sum zero; verify the complete raw HDU instead.
                        info=ext.fileinfo()
                        block=raw[info['hdrLoc']:info['datLoc']+info['datSpan']]
                        total=int(np.frombuffer(block,dtype='>u4').sum(dtype=np.uint64))
                        while total>>32:total=(total&0xffffffff)+(total>>32)
                        self.assertEqual(total,0xffffffff,p.name)
                    if 'DATASUM' in ext.header:self.assertEqual(ext.verify_datasum(),1,p.name)

    def test_pixels_reproduce_aperture_flux(self):
        if not self.have_raw:self.skipTest('Kepler FITS files not downloaded')
        for e in self.events:
            ap=(e['aperture'].data&2)>0
            measured=np.sum(e['pix']['FLUX'][:,ap],axis=1)
            m=e['good']&np.isfinite(measured)&np.isfinite(e['lc']['SAP_FLUX'])
            np.testing.assert_allclose(measured[m],e['lc']['SAP_FLUX'][m],rtol=1e-6)

    def test_gap_exclusion_is_data_driven(self):
        if not self.have_raw:self.skipTest('Kepler FITS files not downloaded')
        q5=next(e for e in self.events if e['quarter']==5)
        self.assertIsNone(analyze(q5))
        self.assertEqual([q['quarter'] for q in self.result['quarters']],[3,7,9,10,12,14,16])

    def test_signed_depth_and_polynomial_recovery(self):
        t=np.linspace(-1,1,97);star=30000+80*t-50*t*t+25*t**3
        for depth in [9.,-9.]:
            flux=star-depth*(abs(t)<=7.343/48)
            beta,_,_=regression(t,flux,np.ones(len(t)))
            self.assertAlmostEqual(beta[-1,0],depth,places=8)

    def test_sky_rotation_injection(self):
        for row in self.result['injection_checks']:
            np.testing.assert_allclose(row['injected_arcsec'],row['recovered_arcsec'],atol=1e-5)
        if not self.have_raw:self.skipTest('Kepler FITS files not downloaded')
        # Fresh fit from real pixels checks stored position against the analysis.
        events=[e for e in self.events if e['quarter']!=5]
        pos,*_=joint_source(events,[analyze(e)[1] for e in events])
        np.testing.assert_allclose(pos,self.result['offset_east_north_arcsec'],atol=1e-5)

    def test_measurement_products(self):
        r=self.result
        self.assertTrue(all(q['PDCSAP_FLUX']['depth_ppm']>0 for q in r['quarters']))
        self.assertLess(abs(r['sap_depth_ppm']-r['pdcsap_depth_ppm']),2)
        self.assertEqual(len(r['phase_controls']),17)
        self.assertEqual(len(r['files']),38)
        self.assertEqual(len({x['file'] for x in r['files']}),38)
        for p in (ROOT/'docs/data').glob('kepler-*.json'):
            json.loads(p.read_text(),parse_constant=lambda s:self.fail(f'Invalid JSON number {s}'))


if __name__=='__main__':unittest.main()
