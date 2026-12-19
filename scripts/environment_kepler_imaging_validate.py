"""Independent algebra and original-mask QA for PS1 diagnostic."""
from pathlib import Path
import json,warnings
import numpy as np
from astropy.io import fits
from astropy.wcs import WCS,FITSFixedWarning
import environment_kepler_imaging as main
warnings.simplefilter('ignore',FITSFixedWarning)
O=main.OUT; r=json.loads((O/'result.json').read_text());checks={}
refs=main.prepare_catalog()
for band in ['g','r']:
 data,h=fits.getdata(O/f'ps1-{band}-stack.fits',header=True);w=WCS(h)
 cut=fits.getdata(O/f'ps1-{band}-stack.mask.fits')
 with fits.open(O/f'ps1-{band}-full-mask.fits') as hs:full=hs[1].data.copy();fw=WCS(hs[1].header)
 yy,xx=np.indices(cut.shape);ra,dec=w.pixel_to_world_values(xx,yy);x,y=fw.world_to_pixel_values(ra,dec);original=full[np.rint(y).astype(int),np.rint(x).astype(int)]
 finite=np.isfinite(cut);assert np.array_equal(cut[finite],original[finite]);assert np.all(original[~finite]==0)
 ims=[];roles=[]
 for row in refs.itertuples():
  im,_=main.extract(data,w,full,fw,row)
  if im is not None:ims.append(im);roles.append(row.role)
 train=[a for a,b in zip(ims,roles) if b=='train'];hold=[a for a,b in zip(ims,roles) if b=='holdout'];target=next(a for a,b in zip(ims,roles) if b=='target')
 psf=np.median(train,axis=0).astype(float);psf/=psf.sum();py,px=np.gradient(psf)
 base=np.c_[psf.ravel(),px.ravel(),py.ravel(),np.ones(psf.size),main.XX.ravel()/20,main.YY.ravel()/20]
 direct=[]
 # Refit all nuisance terms jointly with each selected secondary, using lstsq,
 # independently of the QR projection used by the full-search implementation.
 for image,fit in zip([target,*hold],[r['bands'][band]['target_fit'],*r['bands'][band]['holdout_fits']]):
  x,y=np.array(fit['offset_arcsec'])/.25;comp=main.shift(psf,(y,x),order=3,mode='constant',cval=0).ravel()
  v=image.ravel();a=np.linalg.lstsq(base,v,rcond=None)[0];b=np.linalg.lstsq(np.c_[base,comp],v,rcond=None)[0]
  improvement=np.sum((v-base@a)**2)-np.sum((v-np.c_[base,comp]@b)**2)
  assert np.isclose(improvement,fit['score'],rtol=1e-7,atol=1e-12)
  assert np.isclose(b[-1],fit['amplitude'],rtol=1e-7,atol=1e-12)
  direct.append(float(improvement))
 for c in r['bands'][band]['recovery']:
  q=[x for x in r['bands'][band]['injections'] if x['separation_arcsec']==c['separation_arcsec'] and x['contrast_mag']==c['contrast_mag']]
  assert len(q)==12 and sum(x['recovered'] for x in q)==c['recovered']
 checks[band]=dict(mask_pixels_checked=int(cut.size),nonfinite_cutout_mask_original_zero=int((~finite).sum()),direct_least_squares_refits=len(direct),summary_cells_checked=len(r['bands'][band]['recovery']))
(O/'validation.json').write_text(json.dumps(checks,indent=2)+'\n');print(checks)
