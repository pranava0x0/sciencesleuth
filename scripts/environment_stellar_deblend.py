#!/usr/bin/env python3
"""Constrained Gaia-position photographic morphology test; not calibrated photometry.
Each plate: free nonnegative Gaussian amplitudes for all Gaia G<18 sources within
90arcsec, one shared circular Gaussian width, and background plane. Positions use
four independent validation stars' median translation. Compare target included /
omitted after independently selecting width4..12px for each model. Treat as a
limited model sensitivity test: photographic nonlinearity, color, PSF variation,
and catalog incompleteness are not fully modeled.
"""
import json,csv,sys
from pathlib import Path
import numpy as np
from astropy.io import fits
from astropy.wcs import WCS
from scipy.optimize import nnls
P=Path('rawdata/raw/new/stellar-depth');r=json.loads((P/'registration-result.json').read_text())
w=WCS(fits.getheader('data/raw/new/v630-dnb03343.fits.gz'))
cats=[c for c in csv.DictReader((P/'gaia-dr3-neighbors.csv').open()) if float(c['phot_g_mean_mag'])<(20 if '--faint' in sys.argv else 18)]
targetid='1944248097659113088';positions=np.array([w.world_to_pixel_values(float(c['ra']),float(c['dec'])) for c in cats]);targetindex=next(i for i,c in enumerate(cats) if c['source_id']==targetid)
result=[]
for row in r['records']:
 a=fits.getdata(row['input_file']).astype(float);shift=np.array(row['validation_median_offset_xy']);pos=positions+shift
 cx,cy=np.rint(np.array([417,417])+shift).astype(int);y,x=np.mgrid[cy-40:cy+41,cx-40:cx+41];z=a[cy-40:cy+41,cx-40:cx+41].ravel();background=np.column_stack([np.ones(z.size),(x.ravel()-cx)/40,(y.ravel()-cy)/40])
 models={}
 for include in [True,False]:
  ids=[i for i in range(len(cats)) if include or i!=targetindex];trials=[]
  for sigma in range(4,17) if '--wide' in sys.argv else range(4,13):
   psfs=np.column_stack([np.exp(-((x.ravel()-pos[i,0])**2+(y.ravel()-pos[i,1])**2)/(2*sigma*sigma)) for i in ids]);design=np.column_stack([psfs,background]);n=len(ids)
   q,_=np.linalg.qr(background,mode='reduced'); projected=psfs-q@(q.T@psfs); projected_z=z-q@(q.T@z)
   amplitudes,_=nnls(projected,projected_z,maxiter=10000); bg=np.linalg.lstsq(background,z-psfs@amplitudes,rcond=None)[0]; coefficients=np.r_[amplitudes,bg]
   residual=z-design@coefficients
   trials.append(dict(sigma_pixels=sigma,rss=float(residual@residual),rms=float(np.sqrt(np.mean(residual**2))),target_amplitude=float(coefficients[ids.index(targetindex)]) if include else None,amplitudes={cats[i]['source_id']:float(coefficients[j]) for j,i in enumerate(ids)}))
  models['target_present' if include else 'target_omitted']=min(trials,key=lambda t:t['rss'])
  models[('present' if include else 'omitted')+'_width_trials']=[{k:v for k,v in t.items() if k!='amplitudes'} for t in trials]
 assert models['target_present']['rss'] <= models['target_omitted']['rss']*(1+1e-8), 'Nested model numerical consistency failure'
 result.append(dict(plate=row['plate'],catalog_sources=len(cats),**models,fraction_rss_reduction=1-models['target_present']['rss']/models['target_omitted']['rss']))
(P/('deblend-result'+('-faint' if '--faint' in sys.argv else '')+('-wide' if '--wide' in sys.argv else '')+'.json')).write_text(json.dumps(dict(method=__doc__,rows=result,catalog=cats),indent=2)+'\n')
print(json.dumps([dict(plate=x['plate'],target_amplitude=x['target_present']['target_amplitude'],sigma_pixels=x['target_present']['sigma_pixels'],omitted_sigma=x['target_omitted']['sigma_pixels'],fraction_rss_reduction=x['fraction_rss_reduction']) for x in result],indent=2))
