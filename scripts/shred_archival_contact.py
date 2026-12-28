"""Exploratory 2D boundary-contact search, calibrated first on a published join.

Only paper silhouettes enter search. No composite, transcription or OCR input.
Fits front, then applies identical placement to independently photographed back.
Coarse public derivative geometry cannot authenticate a historical document.
"""
import json,hashlib
from pathlib import Path
import numpy as np
from scipy.ndimage import zoom,rotate,binary_erosion,distance_transform_edt,binary_dilation,gaussian_filter
from scipy.signal import fftconvolve
import matplotlib;matplotlib.use('Agg')
import matplotlib.pyplot as plt
from shred_archival_join import canonical,PAIRS,OUT
UNIT=12.0

def down(m,s):return zoom(m.astype(float),(s[1]/UNIT,s[0]/UNIT),order=0)>.5

def contour(m):return m & ~binary_erosion(m)
def turn(m,angle,flip):return rotate(m[:,::-1] if flip else m,angle,reshape=True,order=0)>0

def evaluate(a,b,angle,flip,top=10,scale=1.,rank="diversity",exclude_original_top=False,edge_selector=None):
 a=zoom(a.astype(float),scale,order=0)>.5
 keep=np.indices(a.shape)[0]>=round(.12*a.shape[0])
 selected=contour(a)
 if edge_selector=="left":selected &= np.indices(a.shape)[1]<=np.argmax(a,axis=1)[:,None]+1
 a=turn(a,angle,flip);ae=contour(a);be=contour(b)
 if exclude_original_top:ae &= turn(keep,angle,flip)
 if edge_selector is not None:ae &= binary_dilation(turn(selected,angle,flip),iterations=1)
 # A one-grid-pixel tolerance handles coarse raster and independent photo masks.
 near=distance_transform_edt(~be)<=1.25
 contact=fftconvolve(near.astype(float),ae[::-1,::-1].astype(float),mode='full')
 # Penalize contact supported entirely by one straight direction. Broken corner
 # joins should provide contact over more than one tangent orientation.
 sm=gaussian_filter(a.astype(float),2);gy,gx=np.gradient(sm);theta=np.arctan2(gy,gx)%np.pi
 cosine=fftconvolve(near.astype(float),(ae*np.cos(2*theta))[::-1,::-1],mode='full')
 sine=fftconvolve(near.astype(float),(ae*np.sin(2*theta))[::-1,::-1],mode='full')
 diversity=contact-np.hypot(cosine,sine)
 overlap=fftconvolve(b.astype(float),a[::-1,::-1].astype(float),mode='full')
 allowed=(overlap<=max(3,.005*a.sum()))
 scores=np.where(allowed,diversity if rank=="diversity" else contact,-1.)
 candidates=[]
 for _ in range(top):
  y,x=np.unravel_index(scores.argmax(),scores.shape);value=float(scores[y,x])
  if value<0:break
  candidates.append(dict(scale=float(scale),angle_degrees=float(angle),reflection=bool(flip),translation_grid_xy=[int(x-a.shape[1]+1),int(y-a.shape[0]+1)],front_diverse_contact_pixels=float(diversity[y,x]),front_diverse_contact_fraction=float(diversity[y,x])/ae.sum(),front_contact_pixels=float(contact[y,x]),front_overlap_pixels=float(max(0,overlap[y,x])),front_contact_fraction=float(contact[y,x])/ae.sum(),a_boundary_pixels=int(ae.sum())))
  scores[max(0,y-5):y+6,max(0,x-5):x+6]=-1
 return candidates

def placed(a,b,c):
 a=zoom(a.astype(float),c['scale'],order=0)>.5;a=turn(a,c['angle_degrees'],c['reflection']);x,y=c['translation_grid_xy'];x0=min(0,x)-3;y0=min(0,y)-3;x1=max(b.shape[1],x+a.shape[1])+3;y1=max(b.shape[0],y+a.shape[0])+3
 aa=np.zeros((y1-y0,x1-x0),bool);bb=aa.copy();aa[y-y0:y-y0+a.shape[0],x-x0:x-x0+a.shape[1]]=a;bb[-y0:-y0+b.shape[0],-x0:-x0+b.shape[1]]=b
 return aa,bb

def transfer(av,bv,c,exclude_original_top=False,edge_selector=None):
 a,b=placed(av,bv,c);edge=contour(a)
 if exclude_original_top:
  keep=np.indices(av.shape)[0]>=round(.12*av.shape[0]);mapped,_=placed(keep,bv,c);edge &= mapped
 if edge_selector=="left":
  selected=contour(av)&(np.indices(av.shape)[1]<=np.argmax(av,axis=1)[:,None]+1);mapped,_=placed(selected,bv,c);edge &= binary_dilation(mapped,iterations=1)
 near=distance_transform_edt(~contour(b))<=1.25
 return dict(back_contact_pixels=int((edge&near).sum()),back_contact_fraction=float((edge&near).sum()/edge.sum()),back_overlap_pixels=int((a&b).sum()))

def main():
 results=[]
 # Search documented control first. Target search is deliberately separate.
 for name,ai,bi in PAIRS[:1]:
  a,av,sa=canonical(ai);b,bv,sb=canonical(bi);a=down(a,sa);av=down(av,sa);b=down(b,sb);bv=down(bv,sb)
  cs=[]
  for scale in np.arange(.4,1.61,.1):
   for flip in [False,True]:
    for angle in range(0,360,10):cs.extend(evaluate(a,b,angle,flip,top=2,scale=scale))
   print(name,'scale',round(scale,2),'coarse complete',flush=True)
  cs.sort(key=lambda c:c['front_diverse_contact_fraction'],reverse=True)
  seeds=[]
  for c in cs:
   if all(c['reflection']!=s['reflection'] or abs(c['scale']-s['scale'])>.11 or abs((c['angle_degrees']-s['angle_degrees']+180)%360-180)>12 for s in seeds):seeds.append(c)
   if len(seeds)>=8:break
  refined=[]
  for s in seeds:
   for scale in np.arange(max(.3,s['scale']-.1),s['scale']+.101,.025):
    for angle in np.arange(s['angle_degrees']-10,s['angle_degrees']+10.01,1):refined.extend(evaluate(a,b,angle,s['reflection'],top=2,scale=scale))
  refined.sort(key=lambda c:c['front_diverse_contact_fraction'],reverse=True)
  for c in refined[:30]:c.update(transfer(av,bv,c))
  fig,axs=plt.subplots(2,3,figsize=(12,12))
  for ax,c in zip(axs.ravel(),refined[:6]):
   aa,bb=placed(a,b,c);rgb=np.ones((*aa.shape,3));rgb[aa]=[.88,.5,.2];rgb[bb]=[.2,.55,.8];rgb[aa&bb]=[.8,.1,.2];ax.imshow(rgb);ax.set_title(f"scale {c['scale']:.3f}, rotation {c['angle_degrees']:.1f}°, reflection {c['reflection']}\ncontact {c['front_contact_pixels']:.0f}, back {c['back_contact_pixels']}");ax.axis('off')
  fig.suptitle('Known-join positive-control calibration: source silhouettes only');fig.tight_layout();fig.savefig(OUT/'contact-control.png',dpi=150);plt.close(fig)
  results.append(dict(name=name,a=ai,b=bi,top_candidates=refined[:30],coarse_top=cs[:10],seeds=seeds))
 (OUT/'contact-control.json').write_text(json.dumps(dict(method='Exploratory 2D silhouette contact search; relative scan scale searched .4–1.6 because control lacks physical dimensions; fit front only then transfer same rigid transform to calibrated back; rank by total contact minus circular resultant of doubled contour-normal angles to penalize straight-edge false matches; maximum 0.5% small-fragment area overlap; 1.25 grid pixel contact tolerance.',native_pixels_per_grid_pixel=UNIT,results=results),indent=2)+'\n')
 print(json.dumps(results[0]['top_candidates'][:3]),flush=True)
if __name__=='__main__':main()
