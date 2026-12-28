"""Measure front/back silhouette consistency for authentic Genizah fragments.

No reading/transcription model; masks and reflected rigid/similarity registration
are geometric measurements only. A fitted outline is not proof of a join.
"""
from pathlib import Path
import json,hashlib
import numpy as np
from PIL import Image
from scipy.ndimage import binary_closing,binary_fill_holes,binary_erosion,label
from scipy.spatial import cKDTree
import matplotlib;matplotlib.use('Agg')
import matplotlib.pyplot as plt
ROOT=Path(__file__).resolve().parents[1];BASE=ROOT/'data/raw/new/shred-archival';OUT=BASE/'geometry';OUT.mkdir(exist_ok=True)
ITEMS=['MS-TS-NS-00324-00111','MS-TS-AS-00146-00092','MS-TS-AS-00155-00259','MS-TS-00020-00137']
def mask(path):
 a=np.asarray(Image.open(path).convert('RGB')).astype(float);r,g,b=a.transpose(2,0,1)
 m=(r>1.12*b)&(g>1.04*b)&(r>80)&(g>60)
 m=binary_closing(m,iterations=2);components,n=label(m);counts=np.bincount(components.ravel());counts[0]=0;m=components==counts.argmax();m=binary_fill_holes(m)
 return m

def boundary(m,n=800):
 y,x=np.where(m & ~binary_erosion(m));pts=np.stack([x,y],axis=1).astype(float)
 return pts[np.linspace(0,len(pts)-1,min(n,len(pts))).astype(int)]
def similar(x,y):
 xc=x.mean(0);yc=y.mean(0);a=x-xc;b=y-yc;u,s,vt=np.linalg.svd(a.T@b);rot=u@vt
 if np.linalg.det(rot)<0:u[:,-1]*=-1;s[-1]*=-1;rot=u@vt
 scale=np.sum(s)/np.sum(a*a)
 return scale*rot,yc-xc@(scale*rot)
def icp(a,b):
 # Fit b to a; one horizontal reflection expresses physical front/back pairing.
 best=None
 for angle in [0,np.pi]:
  rot=np.array([[np.cos(angle),np.sin(angle)],[-np.sin(angle),np.cos(angle)]])
  scale=np.sqrt(np.sum((a-a.mean(0))**2)/len(a))/np.sqrt(np.sum((b-b.mean(0))**2)/len(b));mat=scale*rot;translation=a.mean(0)-b.mean(0)@mat;tree=cKDTree(a)
  for _ in range(60):
   current=b@mat+translation;dist,idx=tree.query(current);keep=dist<=np.quantile(dist,.8)
   delta,t=similar(current[keep],a[idx[keep]]);current2=current@delta+t
   mat=mat@delta;translation=translation@delta+t
   if np.max(np.abs(current2-current))<.002:break
  aligned=b@mat+translation;d1=tree.query(aligned)[0];d2=cKDTree(aligned).query(a)[0];err=np.mean(np.r_[d1,d2]);candidate=dict(mean_error_px=float(err),p90_error_px=float(np.percentile(np.r_[d1,d2],90)),matrix=mat.tolist(),translation=translation.tolist(),initial_angle_degrees=round(angle*180/np.pi),source_scale=float(np.sqrt(np.linalg.det(mat))))
  if best is None or err<best['mean_error_px']:best=candidate
 return best

def main():
 records=[];fig,axs=plt.subplots(2,4,figsize=(14,8))
 for i,item in enumerate(ITEMS):
  paths=[BASE/'fragments'/item/(f+'.jpg') for f in ['1r','1v']];ms=[mask(p) for p in paths];ps=[boundary(m) for m in ms]
  np.savez_compressed(OUT/(item+'-masks.npz'),recto=ms[0],verso=ms[1]);b=ps[1].copy();b[:,0]=ms[1].shape[1]-1-b[:,0]
  result=icp(ps[0],b);width=np.ptp(ps[0][:,0]);result.update(item=item,paper_width_px=float(width),mean_error_fraction_width=result['mean_error_px']/width,p90_error_fraction_width=result['p90_error_px']/width,input_sha256={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in paths},actual_image_sizes={p.name:list(Image.open(p).size) for p in paths})
  records.append(result);q=b@np.array(result['matrix'])+result['translation'];ax=axs[0,i];ax.scatter(ps[0][:,0],ps[0][:,1],s=2,label='recto outline');ax.scatter(q[:,0],q[:,1],s=2,label='reflected verso fit');ax.invert_yaxis();ax.set_aspect('equal');ax.set_title(item.replace('MS-','')+'\nmean '+f"{result['mean_error_fraction_width']:.1%}"+' of width',fontsize=9);ax.axis('off')
  ax=axs[1,i];ax.imshow(Image.open(paths[0]));ax.contour(ms[0],levels=[.5],colors=['#e34432'],linewidths=.6);ax.set_title('source recto + estimated paper outline',fontsize=8);ax.axis('off')
 axs[0,0].legend(fontsize=6,loc='upper left');fig.suptitle('Same-fragment recto/verso calibration — silhouette fit, not a proposed inter-fragment join',fontsize=12);fig.tight_layout();fig.savefig(OUT/'front-back-calibration.png',dpi=160);plt.close(fig)
 (OUT/'front-back-calibration.json').write_text(json.dumps(dict(method='RGB paper/background mask; largest component; hole-filled outer contour; reflected similarity ICP trimmed80%; mean and90th-percentile symmetric nearest-outline error. No text recognized or generated.',records=records),indent=2)+'\n');print(json.dumps(records,indent=2))
if __name__=='__main__':main()
