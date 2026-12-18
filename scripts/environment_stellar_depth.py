#!/usr/bin/env python3
"""Frozen follow-up: new DASCH plates registered with target and validation stars masked.
Run .venv-kepler/bin/python scripts/environment_stellar_depth.py [--fetch].
Pixels are photographic density proxies, NOT calibrated fluxes or magnitudes.
"""
import sys,json,csv,base64,hashlib
from pathlib import Path
import numpy as np
from astropy.io import fits
from astropy.wcs import WCS
from scipy.ndimage import gaussian_filter, maximum_filter
from scipy.signal import fftconvolve
import matplotlib;matplotlib.use('Agg')
import matplotlib.pyplot as plt
from fetch_cases import fetch
from stellar_outburst import centroid
P=Path('rawdata/raw/new/stellar-depth');P.mkdir(parents=True,exist_ok=True)
R=Path('data/raw/new');api='https://api.starglass.cfa.harvard.edu/public/'
coords=dict(ra_deg=357.2163264,dec_deg=51.4608792)
if '--fetch' in sys.argv or not (P/'v630-exposures.json').exists():
 (P/'v630-exposures.json').write_bytes(fetch(api+'dasch/dr7/queryexps',coords))
exps=list(csv.DictReader(json.loads((P/'v630-exposures.json').read_bytes())))
window=sorted([x for x in exps if '1982-11'<=x['expdate']<'1983-02'],key=lambda r:r['expdate'])
(P/'window-exposures.json').write_text(json.dumps(window,indent=2))
for plate in ['dnb03329','dnb03344']:
 if '--fetch' in sys.argv or not (P/(plate+'.fits.gz')).exists():
  b=fetch(api+'dasch/dr7/cutout',dict(plate_id=plate,solution_number=0,center_ra_deg=coords['ra_deg'],center_dec_deg=coords['dec_deg']))
  (P/(plate+'-cutout.json')).write_bytes(b);(P/(plate+'.fits.gz')).write_bytes(base64.b64decode(json.loads(b)))
 if '--fetch' in sys.argv or not (P/(plate+'-meta.json')).exists():
  (P/(plate+'-meta.json')).write_bytes(fetch(api+'plates/p/'+plate))
base=fits.getdata(R/'v630-dnb03343.fits.gz').astype(float);w=WCS(fits.getheader(R/'v630-dnb03343.fits.gz'))
cats=json.loads((R/'v630-controls-catalog.json').read_text())
xy=np.array([w.world_to_pixel_values(float(c['ra_deg']),float(c['dec_deg'])) for c in cats]);target=np.array(w.world_to_pixel_values(coords['ra_deg'],coords['dec_deg']))
yy,xx=np.indices(base.shape);mask=np.ones(base.shape)
# Exclude target and all four validation-star patches from template optimization.
for x,y in [target,*xy]:mask[(xx-x)**2+(yy-y)**2<40**2]=0
mask[:30]=0;mask[-30:]=0;mask[:,:30]=0;mask[:,-30:]=0

def hp(a):
 h=a-gaussian_filter(a,15);c=np.percentile(np.abs(h),99);return np.clip(h,-c,c)
b=hp(base)*mask

def register(a):
 h=hp(a);dot=fftconvolve(h,b[::-1,::-1],mode='full')
 aa=fftconvolve(h*h,mask[::-1,::-1],mode='full');bb=fftconvolve(np.ones_like(h),(b*b)[::-1,::-1],mode='full')
 overlap=fftconvolve(np.ones_like(h),mask[::-1,::-1],mode='full')
 corr=dot/np.sqrt(np.maximum(aa*bb,1));corr[overlap<mask.sum()*.50]=-np.inf
 cy,cx=np.indices(corr.shape);corr[(abs(cx-834)>300)|(abs(cy-834)>300)]=-np.inf
 py,px=np.unravel_index(np.argmax(corr),corr.shape);best=float(corr[py,px]);other=corr.copy();other[(cx-px)**2+(cy-py)**2<30**2]=-np.inf
 qy,qx=np.unravel_index(np.argmax(other),other.shape)
 return np.array([px-834,py-834]),dict(masked_normalized_correlation=best,runnerup_correlation=float(other[qy,qx]),runnerup_shift_xy=[int(qx-834),int(qy-834)],search_bounds_pixels=300,minimum_overlap_fraction=.5,excluded_validation_stars=4,target_mask_radius_pixels=40)

def contrast(a,x,y):
 d=(xx-x)**2+(yy-y)**2;core=d<=8**2;ann=(d>=18**2)&(d<=30**2)
 return float(np.mean(a[core])-np.median(a[ann]))

records=[];images={};shifts={}
for plate in ['dnb03329','dnb03315','dnb03343','dnb03344','dnb03373','dnb03400']:
 path=P/(plate+'.fits.gz') if plate in ['dnb03329','dnb03344'] else R/('v630-'+plate+'.fits.gz')
 a=fits.getdata(path).astype(float);images[plate]=a
 shift,reg=register(a);shifts[plate]=shift
 cf=[centroid(a,*(v+shift)) for v in xy]
 offsets=np.array([[f['x']-v[0],f['y']-v[1]] for f,v in zip(cf,xy)])
 # Global masked correlation already freezes alignment; validation offsets are reported separately.
 pred=target+shift;tf=centroid(a,*pred)
 contrast_target=contrast(a,*pred);cs=[contrast(a,*(v+shift)) for v in xy]
 # Conservative empirical pixel-contrast scatter: fixed random positions, known validation stars
 # and target excluded. Unknown field sources remain, broadening noise; no Gaussian sigma claim.
 rng=np.random.default_rng(7345);random=[]
 for x,y in rng.uniform(45,790,(500,2)):
  if min(np.linalg.norm(np.array([x,y])-(v+shift)) for v in [target,*xy])>45:random.append(contrast(a,x,y))
 noise=float(np.std(random));q=np.percentile(random,[16,50,84,95,99]).tolist()
 records.append(dict(plate=plate,input_file=str(path),sha256=hashlib.sha256(path.read_bytes()).hexdigest(),global_shift_xy=shift.tolist(),registration=reg,validation_offsets_xy=offsets.tolist(),validation_residuals_from_global_xy=(offsets-shift).tolist(),validation_median_offset_xy=np.median(offsets,axis=0).tolist(),validation_radial_scatter_arcsec=float(np.sqrt(np.mean(np.sum((offsets-np.median(offsets,axis=0))**2,axis=1)))*1.44),target_uncorrected_xy=target.tolist(),target_registered_xy=pred.tolist(),target_centroid=tf,target_offset_from_validation_median_arcsec=((np.array([tf['x'],tf['y']])-target-np.median(offsets,axis=0))*1.44).tolist(),aperture_mean_minus_annulus_median=contrast_target,validation_aperture_contrasts=cs,normalized_contrast=contrast_target/float(np.median(cs)),random_contrast_std=noise,random_contrast_percentiles=q,normalized_noise_proxy=noise/float(np.median(cs))))
result=dict(method='Target and four validation stars masked before global normalized correlation; validation positions independently measured afterward. Shift search +/-300 pixels; fixed aperture8px, background annulus18–30px. All pixel statistics photographic contrast only.',exposure_rows=len(exps),window=window,records=records,limits='Same telescope, third physical plate on same night. No independent-instrument confirmation. Contrast uncertainties are empirical background scatter, not photon-counting error or calibrated magnitude. Large WCS shifts make catalog non-detection uninterpretable without image registration.')
(P/'registration-result.json').write_text(json.dumps(result,indent=2)+'\n')
fig,axs=plt.subplots(2,3,figsize=(12,8))
for ax,r in zip(axs.flat,records):
 x,y=np.rint(target+np.array(r['global_shift_xy'])).astype(int);a=images[r['plate']][y-90:y+90,x-90:x+90]
 ax.imshow(a,origin='lower',cmap='gray_r',vmin=np.percentile(a,5),vmax=np.percentile(a,99.5),extent=[-129.6,129.6,-129.6,129.6]);ax.set_title(r['plate']+' | shift '+str(r['global_shift_xy']))
 for sign in [-1,1]:ax.plot([sign*18,sign*35],[0,0],color='tomato');ax.plot([0,0],[sign*18,sign*35],color='tomato')
 ax.set_xlabel('arcsec; independently scaled contrast')
fig.tight_layout();fig.savefig(P/'registered-validation.png',dpi=140)
print(json.dumps([{k:r[k] for k in ['plate','global_shift_xy','registration','target_offset_from_validation_median_arcsec','normalized_contrast','normalized_noise_proxy']} for r in records],indent=2))
