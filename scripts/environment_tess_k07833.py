"""Independent TESS coverage/precision check for K07833.01; no planet validation."""
import datetime as dt
import hashlib
import json
from pathlib import Path
import numpy as np
from astropy.io import fits
from astropy.time import Time

ROOT=Path(__file__).resolve().parents[1]
RAW=ROOT/'rawdata/raw/new/tess-k07833'

def measure(t,y,err,center,duration,window=1.,degree=3):
    good=np.isfinite(t)&np.isfinite(y)&np.isfinite(err)&(err>0)&(abs(t-center)<=window)
    x=t[good]-center; yy=y[good]; ee=err[good]
    inside=abs(x)<=duration/2
    if inside.sum()<30 or (x<-.3).sum()<30 or (x>.3).sum()<30:
        return None
    design=np.column_stack([*(x**i for i in range(degree+1)),-inside.astype(float)])
    a=design/ee[:,None];cov=np.linalg.inv(a.T@a);beta=cov@(a.T@(yy/ee));res=yy-design@beta
    scale=max(1,float(np.sum((res/ee)**2)/(len(x)-len(beta))))
    return dict(depth_ppm=float(beta[-1]/beta[0]*1e6),error_ppm=float(np.sqrt(cov[-1,-1]*scale)/beta[0]*1e6),
                n_in=int(inside.sum()),n_window=len(x),baseline=float(beta[0]),noise_scale=scale)

def main():
    koi=json.loads((RAW/'koi-cumulative.json').read_text())[0]
    tic=json.loads((RAW/'tic.json').read_text())['data'][0]
    assert koi['kepid']==tic['KIC']==7300182 and tic['ID']==272708009
    epoch=koi['koi_time0bk']+2454833;period=koi['koi_period'];duration=koi['koi_duration']/24
    records=[];events=[];source_files=[]
    for p in sorted(RAW.glob('tess*_lc.fits')):
        with fits.open(p) as hd:
            assert hd[0].header['TICID']==272708009
            d=hd[1].data;header=hd[1].header; sector=int(hd[0].header['SECTOR'])
            assert header['TIMESYS']=='TDB'
            t=d['TIME']+header['BJDREFI']+header.get('BJDREFF',0)
            good=d['QUALITY']==0
            records.append(dict(sector=sector,start_bjd=float(np.nanmin(t)),end_bjd=float(np.nanmax(t)),quality_zero=int(good.sum()),
                                crowding_fraction=float(header['CROWDSAP']),
                                median_point_error_ppm=float(np.nanmedian(d['PDCSAP_FLUX_ERR'][good])/np.nanmedian(d['PDCSAP_FLUX'][good])*1e6)))
            source_files.append(dict(file=p.name,url='https://mast.stsci.edu/api/v0.1/Download/file?uri=mast:TESS/product/'+p.name,sha256=hashlib.sha256(p.read_bytes()).hexdigest()))
            for n in range(18,40):
                c=epoch+n*period
                if not np.nanmin(t)<c<np.nanmax(t):continue
                sigma=np.hypot(koi['koi_time0bk_err1'],n*koi['koi_period_err1'])
                r=measure(t[good],d['PDCSAP_FLUX'][good],d['PDCSAP_FLUX_ERR'][good],c,duration)
                checks=[]
                for window,degree in [(.75,2),(1.,2),(1.,3),(1.5,3)]:
                    checks.append(dict(window_days=window,polynomial_degree=degree,**measure(t[good],d['PDCSAP_FLUX'][good],d['PDCSAP_FLUX_ERR'][good],c,duration,window,degree)))
                controls=[]
                for shift in np.arange(-5,5.01,.5):
                    if abs(shift)<.8:continue
                    m=measure(t[good],d['PDCSAP_FLUX'][good],d['PDCSAP_FLUX_ERR'][good],c+shift,duration)
                    if m:controls.append(dict(shift_days=float(shift),**m))
                event=dict(sector=sector,cycle=n,center_bjd_tdb=c,calendar_tdb=Time(c,format='jd',scale='tdb').iso,
                           uncorrelated_ephemeris_sigma_hours=float(sigma*24),ephemeris_covariance_available=False,
                           primary=r,baseline_checks=checks,shifted_controls=controls,
                           expected_276ppm_signal_to_formal_error=276/r['error_ppm'])
                events.append(event)
                plot(t[good],d['PDCSAP_FLUX'][good],d['PDCSAP_FLUX_ERR'][good],c,duration,sigma,r)
    out=dict(generated_utc=dt.datetime.now(dt.timezone.utc).isoformat(),target='K07833.01 / KIC7300182 / TIC272708009',
             conclusion='TESS covers one predicted transit but its precision is inadequate to test the shallow Kepler signal.',
             inventory=records,events=events,sources=source_files,
             limitations=['This is not a meaningful exclusion of a roughly276 ppm transit.','TESS has different bandpass and blending; PDCSAP crowding correction is model-dependent.',
                          'Catalog period and epoch covariance is unavailable; extrapolated uncertainty shown assumes zero covariance and no transit timing variations.',
                          'Fixed-center box estimates and white-noise errors are conditional on baseline/shape; overlapping shifted controls are not independent trials.',
                          'Full-frame products from the same TESS exposures are not independent additional observations.'])
    (RAW/'result.json').write_text(json.dumps(out,indent=2)+'\n')
    print(json.dumps({'inventory':records,'events':[{k:v for k,v in e.items() if k not in ['shifted_controls','baseline_checks']} for e in events]},indent=2))

def plot(t,y,err,c,duration,sigma,result):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    m=abs(t-c)<1.5;t=t[m]-c;y=y[m];err=err[m];med=np.nanmedian(y)
    edges=np.arange(-1.5,1.501,1/24);xx=[];yy=[];ee=[]
    for lo,hi in zip(edges[:-1],edges[1:]):
        sel=(t>=lo)&(t<hi)&np.isfinite(y)&np.isfinite(err)&(err>0)
        if sel.sum()<10:continue
        w=1/err[sel]**2;xx.append((lo+hi)/2*24);yy.append((np.sum(w*y[sel])/w.sum()/med-1)*1e6);ee.append(np.sqrt(1/w.sum())/med*1e6)
    fig,ax=plt.subplots(figsize=(9,4.5));ax.errorbar(xx,yy,yerr=ee,fmt='.',ms=5,color='#245c6a',alpha=.8)
    ax.axvspan(-duration*12,duration*12,color='#cc9d3d',alpha=.2,label='Published transit duration')
    ax.axhline(-276,color='#ad4c32',lw=1,label='276 ppm depth for scale')
    ax.set(xlabel='Hours from predicted mid-transit, 2024-01-10 (TDB)',ylabel='Relative flux (ppm)',title='TESS observed the expected window, but is too noisy to test the Kepler dip')
    ax.spines[['top','right']].set_visible(False);ax.legend(frameon=False,fontsize=8)
    fig.text(.11,.01,f'One-hour bins; quality-zero SPOC data. Fixed-center uncertainty: {result["error_ppm"]:.0f} ppm. Ephemeris σ ≈ {sigma*24:.1f} h (zero covariance assumed).',fontsize=8)
    fig.tight_layout(rect=[0,.05,1,1]);fig.savefig(RAW/'tess-precision.png',dpi=180);plt.close(fig)

if __name__=='__main__':main()
