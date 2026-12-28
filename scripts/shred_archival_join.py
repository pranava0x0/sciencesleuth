"""Test a published probable Genizah join against a documented positive control.

Geometric edge-profile search on independent recto/verso photographs. No OCR,
transcription, text filling, or claim of an original historical discovery.
The profile tilt correction is a small-angle approximation, not a final mosaic.
"""
from pathlib import Path
import json
import numpy as np
from scipy.ndimage import affine_transform
from scipy.stats import linregress
import matplotlib;matplotlib.use('Agg')
import matplotlib.pyplot as plt
from shred_archival_geometry import mask,BASE,OUT
PAIRS=[('documented_control','MS-TS-AS-00146-00092','MS-TS-NS-00324-00111'),('published_probable_join','MS-TS-AS-00155-00259','MS-TS-00020-00137')]
STEP=5.;MIN_SPAN=500.;MIN_FRACTION=.4;MAX_TILT=np.tan(np.deg2rad(2));ORIENT=['identity','rotate180','mirrorX','mirrorY','rotate90','rotate270','mirror90','mirror270']
def orient(m,o):
 return m if o=='identity' else m[::-1,::-1] if o=='rotate180' else m[:,::-1] if o=='mirrorX' else m[::-1,:] if o=='mirrorY' else np.rot90(m,1) if o=='rotate90' else np.rot90(m,3) if o=='rotate270' else np.rot90(m[:,::-1],1) if o=='mirror90' else np.rot90(m[:,::-1],3)
def canonical(item):
 cal=json.loads((OUT/'front-back-calibration.json').read_text());fit=next(r for r in cal['records'] if r['item']==item);r=mask(BASE/'fragments'/item/'1r.jpg');v=mask(BASE/'fragments'/item/'1v.jpg')[:,::-1]
 mat=np.array(fit['matrix']);t=np.array(fit['translation']);inv=np.linalg.inv(mat.T);p=np.array([[0,1],[1,0]])
 v=affine_transform(v.astype(float),p@inv@p,offset=-p@inv@t,output_shape=r.shape,order=0)>0.5
 manifest=json.loads((BASE/(item+'.json')).read_text());canvas=manifest['sequences'][0]['canvases'][0];scale=np.array([canvas['width']/r.shape[1],canvas['height']/r.shape[0]])
 # Bound both faces in the same recto coordinate frame, with no fit at a join.
 yy,xx=np.where(r);box=(slice(yy.min(),yy.max()+1),slice(xx.min(),xx.max()+1))
 return r[box],v[box],scale

def profile(m,scale,edge):
 horizontal=edge in ['top','bottom'];work=m if horizontal else m.T;sc=scale if horizontal else scale[::-1]
 valid=work.any(0);xs=np.flatnonzero(valid)*sc[0]
 vals=(np.argmax(work,axis=0) if edge in ['top','left'] else work.shape[0]-1-np.argmax(work[::-1,:],axis=0))[valid]*sc[1]
 return xs,vals

def search(a,b,sa,sb,av,bv):
 candidates=[]
 for o in ORIENT:
  aa=orient(a,o);aav=orient(av,o);oscale=sa[::-1] if o in ['rotate90','rotate270','mirror90','mirror270'] else sa
  for ea,eb in [('bottom','top'),('top','bottom'),('right','left'),('left','right')]:
   ax,ay=profile(aa,oscale,ea);bx,by=profile(b,sb,eb);vax,vay=profile(aav,oscale,ea);vbx,vby=profile(bv,sb,eb)
   minspan=max(MIN_SPAN,MIN_FRACTION*min(np.ptp(ax),np.ptp(bx)))
   for shift in np.arange(bx[0]-ax[-1]+minspan,bx[-1]-ax[0]-minspan+STEP,STEP):
    lo=max(bx[0],ax[0]+shift);hi=min(bx[-1],ax[-1]+shift)
    if hi-lo<minspan:continue
    x=np.arange(lo,hi+STEP,STEP);ap=np.interp(x-shift,ax,ay);bp=np.interp(x,bx,by);diff=bp-ap
    mid=x-x.mean();slope=float(np.dot(mid,diff-diff.mean())/np.dot(mid,mid))
    if abs(slope)>MAX_TILT:continue
    fitted=diff.mean()+slope*mid;err=diff-fitted
    # Ordinary straight page edges are not distinctive torn-edge matches.
    adet=ap-np.polyval(np.polyfit(mid,ap,1),mid);bdet=bp-np.polyval(np.polyfit(mid,bp,1),mid)
    variation=min(float(np.std(adet)),float(np.std(bdet)))
    if variation<25:continue
    valid=(x-shift>=vax.min())&(x-shift<=vax.max())&(x>=vbx.min())&(x<=vbx.max())
    if valid.mean()<.95:continue
    vdiff=np.interp(x[valid],vbx,vby)-np.interp(x[valid]-shift,vax,vay);verr=vdiff-fitted[valid]
    score=float(np.sqrt(np.mean(err**2)));second=float(np.sqrt(np.mean(verr**2)))
    candidates.append(dict(orientation=o,a_edge=ea,b_edge=eb,offset_native_px=float(shift),span_native_px=float(hi-lo),tilt_degrees=float(np.rad2deg(np.arctan(slope))),rms_front_native_px=score,rms_transferred_back_native_px=second,outline_variation_native_px=variation,normalized_front_rms=score/variation,normalized_transferred_back_rms=second/variation,front_y_translation_at_overlap_mean=float(diff.mean()),overlap_mean_x=float(x.mean()),max_abs_gap_deviation_native_px=float(np.max(np.abs(err)))))
 return sorted(candidates,key=lambda r:r['normalized_front_rms'])

def plot_candidate(ax,ar,br,sa,sb,av,bv,c,title):
 aa=orient(ar,c['orientation']);aav=orient(av,c['orientation']);oscale=sa[::-1] if c['orientation'] in ['rotate90','rotate270','mirror90','mirror270'] else sa;ea,eb=c['a_edge'],c['b_edge'];ax0,ay=profile(aa,oscale,ea);bx,by=profile(br,sb,eb);vax,vay=profile(aav,oscale,ea);vbx,vby=profile(bv,sb,eb);shift=c['offset_native_px'];lo=max(bx[0],ax0[0]+shift);hi=min(bx[-1],ax0[-1]+shift);x=np.arange(lo,hi+STEP,STEP);tilt=np.tan(np.deg2rad(c['tilt_degrees']));fitted=c['front_y_translation_at_overlap_mean']+tilt*(x-c['overlap_mean_x'])
 front=np.interp(x,bx,by)-np.interp(x-shift,ax0,ay)-fitted;back=np.interp(x,vbx,vby)-np.interp(x-shift,vax,vay)-fitted
 ax.plot(x-x.min(),front,label='recto profile residual');ax.plot(x-x.min(),back,label='transferred verso residual',alpha=.8);ax.axhline(0,color='gray',lw=.7);ax.set_title(title+'\n'+c['orientation']+' '+ea+' → '+eb,fontsize=10);ax.set_xlabel('Along compared edge (native scan pixels)');ax.set_ylabel('Gap deviation (native scan pixels)');ax.legend(fontsize=7)

def main():
 results=[];fig,axs=plt.subplots(2,1,figsize=(10,7))
 for ax,(name,ai,bi) in zip(axs,PAIRS):
  a,av,sa=canonical(ai);b,bv,sb=canonical(bi);cs=search(a,b,sa,sb,av,bv)
  if not cs:raise RuntimeError('No candidates '+name)
  result=dict(name=name,a=ai,b=bi,protocol='Fit recto-facing edge profiles only, transfer pose to independent verso scans using same-fragment reflection calibration. Rank front RMS divided by non-linear contour variation; no refit on verso. Four cardinal edge pairs and eight quarter-turn/reflection orientations; native-coordinate scale from institutional manifests.',candidate_count=len(cs),top_candidates=cs[:20]);results.append(result);plot_candidate(ax,a,b,sa,sb,av,bv,cs[0],name.replace('_',' '));print(name,json.dumps(cs[:3]),flush=True)
 fig.suptitle('Exploratory direct-edge test — a low silhouette residual alone does not establish a historical join',fontsize=11);fig.tight_layout();fig.savefig(OUT/'join-profile-residuals.png',dpi=160);plt.close(fig)
 (OUT/'join-profile-results.json').write_text(json.dumps(dict(assumptions=dict(step_native_px=STEP,minimum_span_native_px=MIN_SPAN,minimum_shorter_edge_fraction=MIN_FRACTION,maximum_tilt_degrees=2,minimum_detrended_outline_std_native_px=25),results=results),indent=2)+'\n')
if __name__=='__main__':main()
