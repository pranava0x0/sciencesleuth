"""Post-hoc distinct-date/place controls; preserve original target poses/results.

Approximate framed-photo density normalization precedes area matching. Lower
source resolution and different date/script remain explicit control limitations.
"""
from pathlib import Path
import argparse,json,hashlib,datetime
import numpy as np
from PIL import Image,ImageDraw
from scipy.ndimage import binary_closing,label
from shred_met_prepare import brown
from shred_met_join import mask,search,scaled
from shred_met_texture import load
import shred_lisht_two_test as fixed
B=Path(__file__).resolve().parents[1]/'data/raw/new/shred-met';D=B/'lisht-two';O=D/'negative-controls';O.mkdir(exist_ok=True)
ORIGINAL_HASHES=fixed.hashes
TARGET_PX_CM=3620/20.3;FRAME_H_CM={479343:23.,479290:28.5,479249:28.5}
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_text())
def stamp():return datetime.datetime.now(datetime.timezone.utc).isoformat()
def hashes():return {**ORIGINAL_HASHES(),Path(__file__).name:sha(Path(__file__))}
def prepare():
 assert not (O/'prepared.json').exists();(O/'inputs').mkdir(exist_ok=True);records=[]
 for obj,hcm in FRAME_H_CM.items():
  src=D/'negative-sources'/f'{obj}-original.jpg';im=np.asarray(Image.open(src).convert('RGB'));m=binary_closing(brown(im),iterations=2);lab,n=label(m);counts=np.bincount(lab.ravel());factor=TARGET_PX_CM/(im.shape[0]/hcm);photo=Image.fromarray(im);draw=ImageDraw.Draw(photo);pieces=[]
  for k in np.where(counts>=4000)[0]:
   if k==0:continue
   yy,xx=np.where(lab==k);x0,y0,x1,y1=int(xx.min()),int(yy.min()),int(xx.max()+1),int(yy.max()+1)
   if min(x0,y0,im.shape[1]-x1,im.shape[0]-y1)<20 or min(x1-x0,y1-y0)<30:continue
   crop=np.dstack([im[y0:y1,x0:x1],((lab[y0:y1,x0:x1]==k)*255).astype(np.uint8)]);native=O/'inputs'/f'{obj}-component{k}-native.png';normalized=O/'inputs'/f'{obj}-component{k}.png';Image.fromarray(crop).save(native);Image.fromarray(scaled(crop,factor)).save(normalized);piece=dict(file=str(normalized.relative_to(O)),sha256=sha(normalized),native_file=str(native.relative_to(O)),native_sha256=sha(native),object_id=obj,source_photo=str(src.relative_to(D)),source_sha256=sha(src),source_box=[x0,y0,x1,y1],native_area=int(counts[k]),approximate_photo_density_normalization_factor=factor);pieces.append(piece);draw.rectangle([x0,y0,x1,y1],outline='red',width=3);draw.text((x0,y0),str(k),fill='blue',stroke_width=2)
  photo.thumbnail((1000,800));photo.save(O/f'{obj}-segmentation.jpg');records.extend(pieces);print('PATCHES',obj,len(pieces),flush=True)
 (O/'prepared.json').write_text(json.dumps(dict(created_utc=stamp(),source_sha256=hashes(),segmentation='Unchanged brown-or-dark mask; close2nativepx; area>=4000; bbox sides>=30; exclude components within20px of photograph border to remove frame.',photo_density='Approximate full-frame image-height/catalog framed-height normalization to target3620px/20.3cm. Not precise camera or fiber-pitch calibration; source originals only1709–1777px high, so enlarged raster adds no detail.',records=records),indent=2)+'\n')
def freeze():
 assert not (O/'freeze.json').exists();prepared=read(O/'prepared.json');old=read(D/'freeze.json');targets=[]
 for r in old['targets']:
  area=int(mask(load(D/r['partner'])).sum());eligible=[]
  for d in prepared['records']:
   da=int(mask(load(O/d['file'])).sum());s=float(np.sqrt(area/da))
   if .5<=s<=2:eligible.append(dict(file=d['file'],scale=s,log_area_distance=float(abs(np.log(da/area)))))
  eligible.sort(key=lambda x:x['log_area_distance']);assert len(eligible)>=5,'Insufficient controls';targets.append(dict(partner='../'+r['partner'],partner_sha256=r['partner_sha256'],comparisons=eligible[:5],eligible_comparison_count=len(eligible)))
 f=dict(created_utc=stamp(),status='Post-hoc source-provenance correction after all original target/Lisht outcomes were known; no fresh validation. Target poses and measurements remain exactly as frozen in the original case.',question='Do distinct-date/place papyrus pieces also obtain silhouette/fiber values comparable to the four unverified Lisht candidates?',source_hashes=hashes(),original_target_assessment_sha256=sha(D/'assessment.json'),original_geometry_sha256=sha(D/'geometry.json'),prepared_sha256=sha(O/'prepared.json'),anchor='../'+old['anchor'],anchor_sha256=old['anchor_sha256'],targets=targets,external_inputs=prepared['records'],protocol='Five nearest eligible normalized areas per target, before scoring these new controls; same0.5–2linear area matching, original silhouette search and native fixed-pose measurement functions unchanged. Original four target poses are not searched again.',limitations=['Coptic Thebes ca600–7thcentury differs from Middle Kingdom Lisht ca1981–1640BCE, providing much stronger negative provenance but different script/date/photographic processing.','Approximate framed-photo density normalization is not fiber-pitch calibration or exact physical metrology.','Control source originals are lower resolution and are enlarged before area matching; no new physical detail is created.','This small, post-hoc control population cannot calibrate discovery probabilities.'])
 (O/'freeze.json').write_text(json.dumps(f,indent=2)+'\n');print('FROZEN',f['created_utc'],flush=True)
def check():
 f=read(O/'freeze.json');assert f['source_hashes']==hashes();assert f['original_target_assessment_sha256']==sha(D/'assessment.json');assert sha(O/f['anchor'])==f['anchor_sha256']
 for r in f['external_inputs']:assert sha(O/r['file'])==r['sha256']
 return f
def geometry():
 f=check();assert not (O/'geometry.json').exists();a=fixed.pad3(load(O/f['anchor']));ag=scaled(a,1/3);rows=[]
 for i,r in enumerate(f['targets']):
  for d in r['comparisons']:
   b=fixed.pad3(scaled(load(O/d['file']),d['scale']));bg=scaled(b,1/3);cs=search(ag,bg);rows.append(dict(target_index=i,role='distinct-date/place external control',anchor=f['anchor'],partner=d['file'],partner_scale=d['scale'],proposals=cs));print('GEOMETRY',i,d['file'],flush=True)
 (O/'geometry.json').write_text(json.dumps(dict(created_utc=stamp(),freeze_sha256=sha(O/'freeze.json'),records=rows),indent=2)+'\n')
def assess():
 check();fixed.O=O;fixed.hashes=hashes;fixed.assess()
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('mode',choices=['prepare','freeze','geometry','assess']);a=p.parse_args();globals()[a.mode]()
