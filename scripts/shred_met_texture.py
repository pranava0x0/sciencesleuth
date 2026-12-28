"""Independent fiber/ink measurements at an already-saved geometric pose.

No words are recognized, synthesized or inferred. Does not optimize a pose.
Digitally split measurement controls are never physical recovery evidence.
"""
from pathlib import Path
import json,hashlib
import numpy as np
from PIL import Image
from scipy.ndimage import rotate,gaussian_filter,binary_fill_holes,binary_erosion,binary_dilation,map_coordinates
from scipy.spatial import cKDTree
FIBER_DEPTH=1.5;ALONG_SIGMA=.5
BASE=Path(__file__).resolve().parents[1]/'data/raw/new/shred-met'
def load(p):return np.asarray(Image.open(p).convert('RGBA'))
def turn(rgba,angle):
 rgb=np.stack([rotate(rgba[:,:,k],angle,reshape=True,order=1,cval=245) for k in range(3)],axis=2);alpha=rotate(rgba[:,:,3],angle,reshape=True,order=0,cval=0);return np.dstack([rgb,alpha]).astype(np.uint8)
def shape(rgba):return binary_fill_holes(rgba[:,:,3]>127)
def outline(m):return m & ~binary_erosion(m)
def fields(rgba):
 m=rgba[:,:,3]>127;g=rgba[:,:,:3].mean(2)/255;w=gaussian_filter(m.astype(float),8);field=gaussian_filter(g*m,8)/np.maximum(w,1e-6);norm=np.where(m,g/np.maximum(field,.05),1.);ink=(norm<.65)&m;nonink=m&~binary_dilation(ink,iterations=2)
 fx=gaussian_filter(norm,(.7,ALONG_SIGMA))-gaussian_filter(norm,(4,ALONG_SIGMA));fy=gaussian_filter(norm,(ALONG_SIGMA,.7))-gaussian_filter(norm,(ALONG_SIGMA,4));return dict(mask=m,nonink=nonink,ink=ink.astype(float),fibers=[fx,fy])
def sample(a,xy,order=1):return map_coordinates(a.astype(float),[xy[:,1],xy[:,0]],order=order,mode='constant',cval=0)
def corr(a,b):
 if len(a)<3 or np.std(a)<1e-8 or np.std(b)<1e-8:return None
 return float(np.corrcoef(a,b)[0,1])
def measure(ar,br,pose,shift_b_texture=(0,0)):
 ar=turn(ar,pose['angle_degrees']);am=shape(ar);bm=shape(br);ay,ax=np.where(outline(am));ap=np.column_stack([ax,ay]).astype(float);by,bx=np.where(outline(bm));bp=np.column_stack([bx,by]).astype(float);translation=np.array(pose['translation_xy']);global_a=ap+translation;dist,_=cKDTree(bp).query(global_a);keep=dist<=1.25;ap=ap[keep];gp=global_a[keep]
 sm=gaussian_filter(am.astype(float),2,mode='constant',cval=0);gy,gx=np.gradient(sm);normal=-np.column_stack([gx[ap[:,1].astype(int),ap[:,0].astype(int)],gy[ap[:,1].astype(int),ap[:,0].astype(int)]]);normal/=np.maximum(np.linalg.norm(normal,axis=1,keepdims=True),1e-8);af=fields(ar);bf=fields(br);axes=[];inkaxes=[]
 for axis in [0,1]:
  select=np.abs(normal[:,axis])>.65;p=ap[select];q=gp[select];sign=np.sign(normal[select,axis]);direction=np.zeros((len(p),2));direction[:,axis]=sign
  av=p-FIBER_DEPTH*direction;bv=q+FIBER_DEPTH*direction+np.array(shift_b_texture);valid=(sample(af['nonink'],av,0)>.5)&(sample(bf['nonink'],bv,0)>.5)
  aa=sample(af['fibers'][axis],av)[valid];bb=sample(bf['fibers'][axis],bv)[valid];coordinate=np.round(q[:,1-axis][valid]).astype(int)
  coords=np.unique(coordinate);va=np.array([np.median(aa[coordinate==k]) for k in coords]);vb=np.array([np.median(bb[coordinate==k]) for k in coords]);span=int(np.ptp(coords)) if len(coords) else 0;value=corr(va,vb) if len(coords)>=30 and span>=40 and np.std(va)>.001 and np.std(vb)>.001 else None
  shifted=[]
  if value is not None:
   for shift in range(10,len(coords)-9):
    z=corr(va,np.roll(vb,shift))
    if z is not None:shifted.append(z)
  axes.append(dict(axis='horizontal fibers' if axis==0 else 'vertical fibers',unique_transverse_samples=int(len(coords)),transverse_span_pixels=span,std_a=float(np.std(va)) if len(va) else 0.,std_b=float(np.std(vb)) if len(vb) else 0.,correlation=value,phase_shift_null_median=float(np.median(shifted)) if shifted else None,phase_shift_null_95=float(np.percentile(shifted,95)) if shifted else None,phase_shift_null_count=len(shifted)))
  # Dark-stroke continuity is a separate diagnostic, not part of fiber score.
  av=p-1.5*direction;bv=q+1.5*direction+np.array(shift_b_texture);valid=(sample(af['mask'],av,0)>.5)&(sample(bf['mask'],bv,0)>.5);aa=sample(af['ink'],av)[valid];bb=sample(bf['ink'],bv)[valid];coordinate=np.round(q[:,1-axis][valid]).astype(int);coords=np.unique(coordinate);va=np.array([np.mean(aa[coordinate==k]) for k in coords]);vb=np.array([np.mean(bb[coordinate==k]) for k in coords]);inkaxes.append(dict(axis='horizontal crossing' if axis==0 else 'vertical crossing',samples=int(len(coords)),correlation=corr(va,vb) if len(coords)>=30 else None,mean_ink_a=float(np.mean(va)) if len(va) else 0.,mean_ink_b=float(np.mean(vb)) if len(vb) else 0.))
 valid=[(x['correlation'],x['unique_transverse_samples']) for x in axes if x['correlation'] is not None];combined=sum(r*n for r,n in valid)/sum(n for _,n in valid) if valid else None
 return dict(contact_outline_pixels=int(len(ap)),fiber_axes=axes,fiber_combined_correlation=combined,ink_axes=inkaxes,interpretation='Measurement at fixed pose only; phase shifts are diagnostics, not a calibrated discovery probability.')
def controls():
 provenance=json.loads((BASE/'prepared/extraction-provenance.json').read_text());r=next(x for x in provenance['records'] if x['source_photo'].startswith('546512') and x['source_component_audit_index']==0);im=load(BASE/r['file']);records=[]
 for axis in [0,1]:
  mid=im.shape[1-axis]//2
  if axis==0:a=im[:,:mid];b=im[:,mid:];translation=[-mid,0];shift=[0,20]
  else:a=im[:mid];b=im[mid:];translation=[0,-mid];shift=[20,0]
  pose=dict(angle_degrees=0.,translation_xy=translation);records.append(dict(split_axis=axis,source=r['file'],role='Digitally cut measurement sanity control only, not naturally torn physical recovery.',aligned=measure(a,b,pose),displaced_texture=measure(a,b,pose,shift)))
 out=BASE/'texture-controls.json';out.write_text(json.dumps(dict(protocol='Fixed digital half-cuts of one blank Lisht comparison fragment, correct source-pixel adjacency versus20px transverse texture displacement. Not used as authentic-join performance.',records=records),indent=2)+'\n');print(json.dumps(records,indent=2))
if __name__=='__main__':controls()
