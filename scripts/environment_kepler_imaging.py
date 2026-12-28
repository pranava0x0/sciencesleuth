"""Frozen PS1 close-companion recovery diagnostic; no public/site edits.

Science FITS cutouts are linear; masks are read from original integer images.
The companion search profiles out a linear primary/centroid/background model.
No Gaussian false-alarm probability or Kepler-band contrast is inferred.
"""
from pathlib import Path
import json, hashlib, warnings
import numpy as np
import pandas as pd
from astropy.io import fits
from astropy.wcs import WCS, FITSFixedWarning
from scipy.ndimage import map_coordinates, shift
from scipy.optimize import least_squares
from scipy.spatial.distance import cdist
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
warnings.simplefilter('ignore',FITSFixedWarning)
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'rawdata/raw/new/kepler-imaging'
SCALE=.25; HALF=20
YY,XX=np.mgrid[-HALF:HALF+1,-HALF:HALF+1]; RR=np.hypot(XX,YY)

def write(name,obj): (OUT/name).write_text(json.dumps(obj,indent=2,allow_nan=False)+'\n')
def prepare_catalog():
 d=pd.read_csv(OUT/'gaia-field.csv',dtype={'source_id':str})
 xy=np.c_[(d.ra-296.785543)*np.cos(np.radians(42.880287))*3600,(d.dec-42.880287)*3600]
 dist=cdist(xy,xy);np.fill_diagonal(dist,np.inf)
 chosen=[]
 for i in np.flatnonzero((d.phot_g_mean_mag>=14)&(d.phot_g_mean_mag<=16.5)&(abs(xy).max(axis=1)<115)&(np.linalg.norm(xy,axis=1)>15)):
  if not np.any((dist[i]<8)&(d.phot_g_mean_mag<d.phot_g_mean_mag[i]+4)):chosen.append(i)
 r=d.iloc[chosen].sort_values(['phot_g_mean_mag','source_id']).copy();r['role']=['train' if i%2==0 else 'holdout' for i in range(len(r))]
 t=d[d.source_id=='2077210462561453952'].copy();t['role']='target';r=pd.concat([r,t],ignore_index=True)
 r['ra_image']=r.ra+r.pmra.fillna(0)*(2011.6-2016)/3.6e6/np.cos(np.radians(r.dec));r['dec_image']=r.dec+r.pmdec.fillna(0)*(2011.6-2016)/3.6e6
 r.to_csv(OUT/'reference-selection.csv',index=False);return r

def sample_stamp(data,x,y):
 # Local spline prefilter: unrelated NaNs elsewhere must not contaminate it.
 ix,iy=int(round(x)),int(round(y));pad=HALF+8
 cut=data[iy-pad:iy+pad+1,ix-pad:ix+pad+1]
 if not np.isfinite(cut).all():return np.full(XX.shape,np.nan)
 return map_coordinates(cut,[YY+y-(iy-pad),XX+x-(ix-pad)],order=3,mode="constant",cval=np.nan)

def extract(data,wcs,mask,mw,row):
 x,y=map(float,wcs.world_to_pixel_values(row.ra_image,row.dec_image))
 gx,gy=XX+x,YY+y
 ra,de=wcs.pixel_to_world_values(gx,gy);mx,my=mw.world_to_pixel_values(ra,de)
 vals=mask[np.rint(my).astype(int),np.rint(mx).astype(int)]
 if np.any(vals!=0):return None,dict(reason='nonzero original mask',flagged_pixels=int(np.sum(vals!=0)),flags=np.unique(vals).tolist())
 raw=sample_stamp(data,x,y)
 if not np.isfinite(raw).all():return None,dict(reason='nonfinite science stamp')
 small=RR<7.5;bg=np.median(raw[RR>16]);peak=raw.max()-bg
 def model(p):
  return p[0]*np.exp(-((XX-p[1])**2+(YY-p[2])**2)/(2*p[3]**2))+p[4]
 fit=least_squares(lambda p:(model(p)-raw)[small]/peak,[peak,0,0,2,bg],bounds=([0,-2.5,-2.5,.5,-np.inf],[np.inf,2.5,2.5,6,np.inf]))
 a,dx,dy,sigma,b=fit.x
 if not fit.success or abs(dx)>2.49 or abs(dy)>2.49:return None,dict(reason='failed centroid fit')
 x+=dx;y+=dy
 ra,de=wcs.pixel_to_world_values(XX+x,YY+y);mx,my=mw.world_to_pixel_values(ra,de)
 vals=mask[np.rint(my).astype(int),np.rint(mx).astype(int)]
 if np.any(vals!=0):return None,dict(reason='nonzero recentered original mask')
 raw=sample_stamp(data,x,y)
 bg=np.median(raw[RR>16]);norm=np.sum((raw-bg)[RR<=16])
 if not np.isfinite(raw).all() or norm<=0:return None,dict(reason='invalid normalized stamp')
 return (raw-bg)/norm,dict(x=x,y=y,normalization=float(norm),gaussian_fwhm_arcsec=float(2.35482*sigma*SCALE),center_adjustment_arcsec=[float(dx*SCALE),float(dy*SCALE)],mask_flags=[0])

def estimator(psf):
 py,px=np.gradient(psf)
 base=np.column_stack([psf.ravel(),px.ravel(),py.ravel(),np.ones(psf.size),XX.ravel()/HALF,YY.ravel()/HALF])
 q,_=np.linalg.qr(base)
 axis=np.arange(-18,18.01,.5);xx,yy=np.meshgrid(axis,axis);rad=np.hypot(xx,yy);ok=(rad>=.5)&(rad<=18);positions=np.c_[xx[ok],yy[ok]]
 templates=np.array([shift(psf,(p[1],p[0]),order=3,mode='constant',cval=0).ravel() for p in positions]).T
 templates-=q@(q.T@templates)
 norms=np.sum(templates**2,axis=0)
 return q,positions,templates,np.sqrt(norms)

def search_many(images,q,positions,templates,norms):
 vec=np.array(images).reshape(len(images),-1).T;res=vec-q@(q.T@vec)
 score=(templates.T@res)/norms[:,None]
 score=np.maximum(score,0)**2
 indices=np.argmax(score,axis=0)
 return [dict(offset_arcsec=(positions[j]*SCALE).tolist(),score=float(score[j,i]),amplitude=float(np.sqrt(score[j,i])/norms[j])) for i,j in enumerate(indices)],res.T.reshape((-1,2*HALF+1,2*HALF+1))

def run():
 refs=prepare_catalog();results={};plots={}
 for band in ['g','r']:
  data,header=fits.getdata(OUT/f'ps1-{band}-stack.fits',header=True);wcs=WCS(header)
  with fits.open(OUT/f'ps1-{band}-full-mask.fits') as hh:mask=hh[1].data.copy();mw=WCS(hh[1].header)
  accepted=[];rejected=[];images=[]
  for row in refs.itertuples():
   im,meta=extract(data,wcs,mask,mw,row);meta.update(source_id=row.source_id,role=row.role,g_mag=float(row.phot_g_mean_mag))
   if im is None:rejected.append(meta)
   else:accepted.append(meta);images.append(im)
  train=[im for im,r in zip(images,accepted) if r['role']=='train'];hold=[im for im,r in zip(images,accepted) if r['role']=='holdout'];target=[im for im,r in zip(images,accepted) if r['role']=='target']
  info=dict(accepted=accepted,rejected=rejected,training_count=len(train),holdout_count=len(hold),target_accepted=bool(target),pixel_scale_arcsec=SCALE,exposure_sum_seconds=float(header['EXPTIME']),stack_header_mjd_not_single_epoch=float(header['MJD-OBS']))
  results[band]=info
  if len(train)<3 or len(hold)<3 or len(target)!=1:info['status']='failed data gate';continue
  psf=np.median(train,axis=0).astype(float);psf/=psf.sum();q,positions,templates,norms=estimator(psf)
  fit,residuals=search_many([target[0],*hold],q,positions,templates,norms);threshold=max(r['score'] for r in fit[1:]);info.update(target_fit=fit[0],holdout_fits=fit[1:],threshold=threshold,threshold_definition='maximum blind search score over withheld field stars; no false-alarm probability',target_above_threshold=fit[0]['score']>threshold)
  injs=[];design=[]
  for sep in [.25,.5,1,2,4]:
   for contrast in [3,5,7,9]:
    for a in range(12):
     angle=2*np.pi*a/12;dx=sep*np.cos(angle)/SCALE;dy=sep*np.sin(angle)/SCALE;source=hold[a%len(hold)]
     injs.append(target[0]+10**(-.4*contrast)*shift(source,(dy,dx),order=3,mode='constant',cval=0));design.append(dict(separation_arcsec=sep,contrast_mag=contrast,angle_deg=a*30,injected_offset_arcsec=[float(dx*SCALE),float(dy*SCALE)],holdout_template_index=a%len(hold)))
  fitsout,_=search_many(injs,q,positions,templates,norms)
  for row,f in zip(design,fitsout):
   row.update(f);row['distance_arcsec']=float(np.linalg.norm(np.array(f['offset_arcsec'])-row['injected_offset_arcsec']));row['recovered']=bool(f['score']>threshold and row['distance_arcsec']<=.25 and f['amplitude']>0)
  recovery=[]
  for sep in [.25,.5,1,2,4]:
   for contrast in [3,5,7,9]:
    rs=[r for r in design if r['separation_arcsec']==sep and r['contrast_mag']==contrast];n=sum(r['recovered'] for r in rs);recovery.append(dict(separation_arcsec=sep,contrast_mag=contrast,recovered=n,total=len(rs),passes_90pct=n/len(rs)>=.9))
  info.update(status='conditional injection diagnostic completed',recovery=recovery,injections=design)
  plots[band]=(target[0],psf,residuals[0],residuals[1:],recovery)
  print(band,len(train),len(hold),'target score',fit[0]['score'],'threshold',threshold,'recovery',[(r['separation_arcsec'],r['contrast_mag'],r['recovered']) for r in recovery],flush=True)
 result=dict(target='K07833.01 / KIC 7300182',methods_plan='.private/kepler-imaging-plan.md',bands=results,limitations=['Conditional additive mean injections use empirical held-out PSFs but add no new photon-noise realization.','Primary centroid nuisance is first-order via PSF derivatives.','g and r are one independent telescope relative to Kepler, not independent instruments from each other.','No PS1-to-Kepler color conversion or unresolved binary exclusion.','The search threshold is empirical among few controls, not a calibrated false-alarm probability.'])
 write('result.json',result)
 if plots:
  fig,axs=plt.subplots(len(plots),3,figsize=(12,4*len(plots)),squeeze=False,layout='constrained')
  for ax,(band,(target,psf,res,holds,recovery)) in zip(axs,plots.items()):
   ax[0].imshow(np.arcsinh(target/.0001),origin='lower',extent=[-5.125,5.125,-5.125,5.125],cmap='magma');ax[0].set(title=f'PS1 {band}: actual target',xlabel='Arcsec in image x',ylabel='Arcsec in image y')
   lim=max(abs(np.percentile(res,[1,99])));ax[1].imshow(res,origin='lower',extent=[-5.125,5.125,-5.125,5.125],vmin=-lim,vmax=lim,cmap='RdBu_r');ax[1].set(title='Residual after primary + centroid fit',xlabel='Arcsec in image x')
   vals=np.array([r['recovered']/r['total'] for r in recovery]).reshape(5,4).T
   ax[2].imshow(vals,origin='lower',vmin=0,vmax=1,aspect='auto',cmap='viridis');ax[2].set(xticks=range(5),xticklabels=['0.25','0.5','1','2','4'],yticks=range(4),yticklabels=['3','5','7','9'],xlabel='Injected separation (arcsec)',ylabel=f'Delta {band} magnitude',title='Recovery above held-out residual threshold')
   for y in range(4):
    for x in range(5):ax[2].text(x,y,f'{round(vals[y,x]*12)}/12',ha='center',va='center',color='white' if vals[y,x]<.6 else 'black')
  fig.suptitle('K07833.01: independent images do not by themselves validate a planet')
  fig.savefig(OUT/'ps1-recovery.png',dpi=160);plt.close(fig)
 if len(plots)==2:
  a=results['g']['target_fit'];b=results['r']['target_fit'];result['band_peak_separation_arcsec']=float(np.linalg.norm(np.array(a['offset_arcsec'])-b['offset_arcsec']));result['two_band_source_gate']=bool(results['g']['target_above_threshold'] and results['r']['target_above_threshold'] and result['band_peak_separation_arcsec']<=.25);write('result.json',result)
if __name__=='__main__':run()
