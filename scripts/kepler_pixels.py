"""Local polynomial transit photometry and calibrated-PRF difference imaging.

Run with .venv-kepler/bin/python scripts/kepler_pixels.py. Inputs: cached MAST FITS.
No parameter is tuned to maximize a centroid offset or detection significance.
"""
from pathlib import Path
import json
import warnings
import numpy as np
from astropy.io import fits
from astropy.wcs import WCS
from scipy.interpolate import RectBivariateSpline
from scipy.optimize import least_squares, minimize

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / 'data/raw/kepler'
PERIOD, EPOCH, DURATION = 172.820248, 302.0399, 7.343 / 24


def matrix(dt, half_window=1., degree=3, duration=DURATION):
    return np.column_stack([*( (dt / half_window) ** k for k in range(degree + 1)),
                            -(np.abs(dt) <= duration / 2).astype(float)])


def regression(dt, flux, error, half_window=1., degree=3):
    """Weighted LS per series; preserve time-correlated residuals for controls."""
    x = matrix(dt, half_window, degree)
    y = np.asarray(flux).reshape(len(dt), -1)
    err = np.asarray(error).reshape(y.shape)
    coefficients, uncertainties, residuals = [], [], []
    for yy, ee in zip(y.T, err.T):
        good = np.isfinite(yy) & np.isfinite(ee) & (ee > 0)
        if good.sum() < x.shape[1] + 5:
            coefficients.append(np.full(x.shape[1], np.nan))
            uncertainties.append(np.nan)
            residuals.append(np.full(len(dt), np.nan))
            continue
        a = x[good] / ee[good, None]
        beta = np.linalg.lstsq(a, yy[good] / ee[good], rcond=None)[0]
        res = yy - x @ beta
        # Include excess scatter, but these errors are still white-noise errors.
        scale = max(1., np.sum((res[good] / ee[good]) ** 2) / (good.sum() - x.shape[1]))
        uncertainty = np.sqrt(np.linalg.inv(a.T @ a)[-1, -1] * scale)
        coefficients.append(beta); uncertainties.append(uncertainty); residuals.append(res)
    return np.array(coefficients).T, np.array(uncertainties), np.array(residuals).T


class PRF:
    """MAST oversampled calibration, inverse-distance interpolated across detector.

    Grid convention follows Lightkurve's documented KeplerPRF implementation.
    Coordinates exposed here are zero-index pixel centers, matching Astropy WCS.
    """
    def __init__(self, primary, aperture):
        self.shape = aperture.data.shape
        self.yy, self.xx = np.indices(self.shape)
        column = aperture.header['CRVAL1P']
        row = aperture.header['CRVAL2P']
        p = RAW / f"kplr{primary['MODULE']:02}.{primary['OUTPUT']}_2011265_prf.fits"
        with fits.open(p) as hs:
            arrays = []; weights = []
            for h in hs[1:6]:
                arrays.append(h.data.astype(float))
                weights.append(1 / max(.001, np.hypot(column + self.shape[1]/2 - h.header['CRVAL1P'],
                                                     row + self.shape[0]/2 - h.header['CRVAL2P'])))
            prf = np.average(arrays, axis=0, weights=weights)
            dx, dy = hs[1].header['CDELT1P'], hs[1].header['CDELT2P']
        prf /= prf.sum() * dx * dy
        ys = (np.arange(prf.shape[0]) + .5 - prf.shape[0]/2) * dy
        xs = (np.arange(prf.shape[1]) + .5 - prf.shape[1]/2) * dx
        self.spline = RectBivariateSpline(ys, xs, prf)

    def image(self, x, y):
        return self.spline.ev((self.yy-y).ravel(), (self.xx-x).ravel()).reshape(self.shape)

    def fit(self, image, error, initial):
        good = np.isfinite(image) & np.isfinite(error) & (error > 0)
        def residual(p):
            return ((p[2] * self.image(p[0],p[1]) + p[3] - image) / error)[good]
        # A fitted constant absorbs small residual sky/background errors.
        p0 = [*initial, np.nansum(image), 0.]
        result = least_squares(residual, p0, bounds=([-2,-2,-np.inf,-np.inf],
                                                    [self.shape[1]+1,self.shape[0]+1,np.inf,np.inf]),
                               x_scale='jac', max_nfev=150)
        cov = np.linalg.pinv(result.jac.T @ result.jac)
        return result.x, cov, float(np.sum(result.fun**2) / max(1,good.sum()-4))


def offset(wcs, source, reference):
    ra, dec = wcs.all_pix2world([source[:2], reference[:2]], 0).T
    return np.array([(ra[0]-ra[1])*np.cos(np.radians(dec[1]))*3600, (dec[0]-dec[1])*3600])


def load_events():
    events = []
    for path in sorted(RAW.glob('*llc.fits')):
        with fits.open(path) as h:
            lc = h[1].data.copy(); primary = h[0].header.copy()
        ppath = path.with_name(path.name.replace('_llc.fits','_lpd-targ.fits.gz'))
        with fits.open(ppath) as h:
            pix = h[1].data.copy(); aperture = h[2].copy()
        assert np.array_equal(lc['CADENCENO'],pix['CADENCENO'])
        good = np.isfinite(lc['TIME']) & (lc['SAP_QUALITY']==0) & (pix['QUALITY']==0)
        for n in range(8):
            center = EPOCH+n*PERIOD
            if not np.any(good & (abs(lc['TIME']-center)<DURATION/2)):
                continue
            events.append(dict(n=n,quarter=primary['QUARTER'],center=center,lc=lc,pix=pix,good=good,
                               aperture=aperture,prf=PRF(primary,aperture),wcs=WCS(aperture.header)))
    return events


def analyze(event, half_window=1., degree=3, shift=0.):
    lc, pix = event['lc'],event['pix']
    dt = lc['TIME'] - event['center'] - shift
    selected = event['good'] & (abs(dt)<half_window)
    dt = dt[selected]
    if (abs(dt)<DURATION/2).sum()<8 or (dt<-.25).sum()<8 or (dt>.25).sum()<8:
        return None
    output = dict(quarter=event['quarter'],n=event['n'],center=event['center']+shift,
                  half_window=half_window,degree=degree,n_in=int((abs(dt)<=DURATION/2).sum()),n_total=len(dt))
    for field in ['SAP_FLUX','PDCSAP_FLUX']:
        beta, err, residual = regression(dt, lc[field][selected],lc[field+'_ERR'][selected],half_window,degree)
        output[field] = dict(depth_ppm=float(beta[-1,0]/beta[0,0]*1e6),white_error_ppm=float(err[0]/beta[0,0]*1e6))
    beta, error, residual = regression(dt,pix['FLUX'][selected],pix['FLUX_ERR'][selected],half_window,degree)
    shape = event['aperture'].data.shape
    ref, diff, differr = beta[0].reshape(shape), beta[-1].reshape(shape), error.reshape(shape)
    with warnings.catch_warnings():
        warnings.simplefilter('ignore', RuntimeWarning)  # uncollected corner pixels
        referr = np.nanmedian(pix['FLUX_ERR'][selected],axis=0)/np.sqrt(len(dt))
    initial = np.array([event['aperture'].header['CRPIX1']-1,event['aperture'].header['CRPIX2']-1])
    rp, rc, rchi = event['prf'].fit(ref,referr,initial)
    dp, dc, dchi = event['prf'].fit(diff,differr,rp[:2])
    output.update(reference_fit=rp.tolist(),difference_fit=dp.tolist(),difference_chi2_dof=dchi,
                  offset_arcsec=offset(event['wcs'],dp,rp).tolist(),
                  catalog_offset_arcsec=offset(event['wcs'],dp,initial).tolist())
    arrays = dict(dt=dt,ref=ref,diff=diff,differr=differr,beta=beta,residual=residual,
                  pixelerr=pix['FLUX_ERR'][selected],selected=selected,fit=dp,ref_fit=rp)
    return output, arrays


def joint_source(events, arrays, images=None, fixed_offset=None):
    """One sky offset, independent amplitudes/backgrounds for each quarter.

    Sky offsets are relative to the fitted reference star, in east/north arcsec.
    No astrometric claim is made from the internal optimizer covariance.
    """
    matrices=[]
    for e,a in zip(events,arrays):
        r=a['ref_fit'][:2]
        matrices.append(np.linalg.inv(np.column_stack([
            offset(e['wcs'],r+[1,0],r),offset(e['wcs'],r+[0,1],r)])))
    if images is None:
        images=[a['diff'] for a in arrays]
    def objective(sky, return_amplitudes=False):
        chisq=0.; amplitudes=[]
        for e,a,inv,img in zip(events,arrays,matrices,images):
            pos=a['ref_fit'][:2]+inv@sky
            model=e['prf'].image(*pos)
            good=np.isfinite(img)&np.isfinite(a['differr'])&(a['differr']>0)
            x=np.column_stack([model[good],np.ones(good.sum())])/a['differr'][good,None]
            y=img[good]/a['differr'][good]
            b=np.linalg.lstsq(x,y,rcond=None)[0]
            chisq+=np.sum((y-x@b)**2);amplitudes.append(b[0])
        return amplitudes if return_amplitudes else chisq
    if fixed_offset is not None:
        return float(objective(np.asarray(fixed_offset))), objective(np.asarray(fixed_offset),True)
    result=minimize(objective,[0.,0.],method='L-BFGS-B',bounds=[(-5,5),(-5,5)],options={'ftol':1e-10})
    return result.x,float(result.fun),float(objective(np.zeros(2))),objective(result.x,True)


if __name__ == '__main__':
    events = load_events()
    rows=[]
    for event in events:
        for window, degree in [(.6,2),(1.,2),(1.,3),(1.5,3),(2.,4)]:
            result=analyze(event,window,degree)
            if result:
                rows.append(result[0])
                r=result[0]
                print(f"Q{r['quarter']:2} w{window:.1f} d{degree}: depth {r['PDCSAP_FLUX']['depth_ppm']:7.0f} ± {r['PDCSAP_FLUX']['white_error_ppm']:4.0f} ppm; offset {np.round(r['offset_arcsec'],2)}; chi2 {r['difference_chi2_dof']:.1f}")
    (RAW/'measurements.json').write_text(json.dumps(rows,indent=2,allow_nan=False)+'\n')
