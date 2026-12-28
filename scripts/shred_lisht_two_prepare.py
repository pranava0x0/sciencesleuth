"""Audit real Lisht source patches and known same-object recto/verso controls.

No inter-fragment join scoring or text reading occurs here. Border/support is
excluded by a frozen size/position rule, not by expected historical placement.
"""
from pathlib import Path
import json,hashlib,datetime
import numpy as np
from PIL import Image,ImageDraw
from scipy.ndimage import binary_closing,label,binary_fill_holes,binary_erosion
from scipy.spatial import cKDTree
from shred_met_prepare import brown
from shred_archival_geometry import similar,boundary
B=Path(__file__).resolve().parents[1]/'data/raw/new/shred-met';O=B/'lisht-two';O.mkdir(exist_ok=True)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def fit(a,b):
 best=None;tree=cKDTree(a)
 for degrees in [0,90,180,270]:
  t=np.deg2rad(degrees);rot=np.array([[np.cos(t),np.sin(t)],[-np.sin(t),np.cos(t)]]);scale=np.sqrt(np.sum((a-a.mean(0))**2)/len(a))/np.sqrt(np.sum((b-b.mean(0))**2)/len(b));mat=scale*rot;translation=a.mean(0)-b.mean(0)@mat
  for _ in range(100):
   q=b@mat+translation;dist,idx=tree.query(q);keep=dist<=np.quantile(dist,.85);delta,v=similar(q[keep],a[idx[keep]]);new=q@delta+v;mat=mat@delta;translation=translation@delta+v
   if np.max(np.abs(new-q))<.002:break
  q=b@mat+translation;dd=np.r_[tree.query(q)[0],cKDTree(q).query(a)[0]];err=float(dd.mean())
  if best is None or err<best['mean_outline_error_native_px']:best=dict(initial_rotation_degrees=degrees,matrix_row_xy=mat.tolist(),translation_xy=translation.tolist(),mean_outline_error_native_px=err,p90_outline_error_native_px=float(np.percentile(dd,90)),scale=float(np.sqrt(np.linalg.det(mat))))
 return best
def main():
 assert not (O/'prepared.json').exists(),'Existing segmentation retained'
 rows=[];masks=[];(O/'inputs').mkdir(exist_ok=True)
 for i in range(4):
  p=B/'native'/f'546510-original-{i}.jpg';im=np.asarray(Image.open(p).convert('RGB'));m=binary_closing(brown(im),iterations=2);lab,n=label(m);counts=np.bincount(lab.ravel());stats=[]
  for k in np.where(counts>=4000)[0]:
   if k==0:continue
   yy,xx=np.where(lab==k);box=[int(xx.min()),int(yy.min()),int(xx.max()+1),int(yy.max()+1)]
   if min(box[2]-box[0],box[3]-box[1])<100:continue
   stats.append(dict(label=int(k),area=int(len(xx)),box=box))
  stats.sort(key=lambda r:r['area'],reverse=True);photo=Image.fromarray(im);draw=ImageDraw.Draw(photo);ms=[]
  for j,r in enumerate(stats):
   x0,y0,x1,y1=r['box'];mask=lab==r['label'];ms.append(mask);crop=im[y0:y1,x0:x1];alpha=(mask[y0:y1,x0:x1]*255).astype(np.uint8);file=O/'inputs'/f'photo{i}-patch{j}.png';Image.fromarray(np.dstack([crop,alpha])).save(file);r.update(file=str(file.relative_to(O)),sha256=sha(file));draw.rectangle(r['box'],outline='red',width=5);draw.text(r['box'][:2],str(j),fill='blue',stroke_width=3)
  photo.thumbnail((900,1100));photo.save(O/f'segmentation-{i}.jpg');masks.append(ms);rows.append(dict(photo=str(p.relative_to(B)),sha256=sha(p),source_image_index=i,components=stats));print('PREPARED',i,len(stats),flush=True)
 controls=[]
 for recto,verso in [(0,1),(2,3)]:
  a=boundary(binary_fill_holes(masks[recto][0]),2000);b=boundary(binary_fill_holes(masks[verso][0]),2000);b[:,0]=masks[verso][0].shape[1]-1-b[:,0];r=fit(a,b);r.update(recto_photo_index=recto,verso_photo_index=verso,role='Known same physical main patch on both photographed faces; calibration only, not an inter-fragment discovery.',reflection='Verso x coordinate -> image_width−1−x, followed by fitted proper similarity transform.',mean_error_fraction_recto_width=r['mean_outline_error_native_px']/np.ptp(a[:,0]));controls.append(r);print('CONTROL',recto,r,flush=True)
 (O/'prepared.json').write_text(json.dumps(dict(created_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),source_script_sha256=sha(Path(__file__)),segmentation='Existing brown-or-dark color threshold; close2nativepixels; components>=4000px; minimum bounding-box side100px removes border strip. Hole-filled outlines only for same-object calibration; RGB crops preserve holes and native pixels.',records=rows,same_object_controls=controls,limitation='Catalog recto/verso filenames identify photographed faces, but a-verso omits the four detached a-recto patches. No reverse pixels are invented.'),indent=2)+'\n')
if __name__=='__main__':main()
