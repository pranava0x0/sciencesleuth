"""Transfer frozen pilot poses to API original pixels, without re-searching.

Source boxes and alpha are frozen pilot masks. Native RGB is sampled directly;
never substitute an upsampled pilot raster for original photographic detail.
"""
from pathlib import Path
import argparse,json,hashlib,datetime
import numpy as np
from PIL import Image
from scipy.ndimage import affine_transform
import shred_met_native_texture as texture
from shred_met_join import scaled
ROOT=Path(__file__).resolve().parents[1]; BASE=ROOT/'data/raw/new/shred-met'
OUT=BASE/'native/same-pose'; F=1.85
SOURCES={'565440-1217094.jpg':'565440-original-0.jpg','546511-1213723.jpg':'546511-original-0.jpg','546512-1213726.jpg':'546512-original-0.jpg'}
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def stamp():return datetime.datetime.now(datetime.timezone.utc).isoformat()
def read(p):return json.loads(p.read_text())
def prepare():
 assert not (OUT/'freeze.json').exists(),'Existing protocol retained'
 OUT.mkdir(parents=True,exist_ok=True); (OUT/'inputs').mkdir(exist_ok=True)
 prov={r['file']:r for r in read(BASE/'prepared/extraction-provenance.json')['records']}
 pilot=read(BASE/'join-test/texture-assessment.json'); records=[]
 for i,r in enumerate(pilot['records']):
  ims=[];transforms=[];oldims=[]
  for side,name in [('a',r['a']),('b',r['b'])]:
   pr=prov[name];old=texture.load(BASE/name);old_scaled=scaled(old,r['scale']) if side=='b' and 'scale' in r else old
   src=BASE/'native'/SOURCES[pr['source_photo']];native=np.asarray(Image.open(src).convert('RGB'));photo=Image.open(BASE/pr['source_photo']);sx=native.shape[1]/photo.width;sy=native.shape[0]/photo.height
   h,w=old_scaled.shape[:2];nh,nw=round(F*h),round(F*w);ex=w/old.shape[1];ey=h/old.shape[0];x0,y0,_,_=pr['source_box']
   # New-grid pixel centers -> native photo pixel centers (xy coordinates).
   coeff=[sx/(F*ex),sy/(F*ey)];offset=[sx*x0+sx/(2*F*ex)-.5,sy*y0+sy/(2*F*ey)-.5]
   rgb=np.stack([affine_transform(native[:,:,k],np.diag(coeff[::-1]),offset=offset[::-1],output_shape=(nh,nw),order=1,mode='nearest') for k in range(3)],2)
   alpha=affine_transform(old[:,:,3],np.diag([1/(F*ey),1/(F*ex)]),offset=[.5/(F*ey)-.5,.5/(F*ex)-.5],output_shape=(nh,nw),order=0,mode='constant',cval=0)
   im=np.dstack([rgb,alpha]).astype(np.uint8);dest=OUT/'inputs'/f'{i:02d}-{side}.png';Image.fromarray(im).save(dest)
   ims.append(im);oldims.append(old_scaled);transforms.append(dict(side=side,pilot_file=name,native_source=str(src.relative_to(BASE)),native_sha256=sha(src),pilot_source_box=pr['source_box'],pilot_scaled_shape=list(old_scaled.shape[:2]),native_common_grid_shape=[nh,nw],native_source_xy_coefficient=coeff,native_source_xy_offset=offset,output=str(dest.relative_to(OUT)),output_sha256=sha(dest)))
  angle=r['pose']['angle_degrees'];oldrot=texture.turn(oldims[0],angle);newrot=texture.turn(ims[0],angle)
  center=lambda im:np.array([(im.shape[1]-1)/2,(im.shape[0]-1)/2])
  t=np.deg2rad(angle);R=np.array([[np.cos(t),np.sin(t)],[-np.sin(t),np.cos(t)]]);d=np.ones(2)*(F-1)/2
  nt=F*(center(oldrot)+np.array(r['pose']['translation_xy']))+d-center(newrot)+R@(center(ims[0])-d-F*center(oldims[0]))
  pose=dict(angle_degrees=angle,translation_xy=nt.tolist())
  records.append(dict(pilot_record_index=i,role=r['role'],target_pair_index=r['target_pair_index'],a=r['a'],b=r['b'],pilot_pose=r['pose'],native_pose=pose,transforms=transforms))
  print('PREPARED',i,flush=True)
 f=dict(created_utc=stamp(),pilot_assessment_sha256=sha(BASE/'join-test/texture-assessment.json'),common_grid_factor=F,protocol='Same saved candidates, comparator identities, scale and angle; translation analytically transfers pixel centers and rotation-canvas origins. No new geometry search, segmentation or pose fitting. Native RGB sampled directly; pilot alpha transformed by nearest neighbor. Two prespecified texture bands, both retained.',variants={'physical-scale-matched':'All physical supports/kernels scaled1.85; transverse support bins remain in pilot pixels.','native-fine-band':'Same contact/depth/ink/normal supports; only fiber bandpass widths stay at native1px scale, to inspect newly resolved detail.'},limitations=['Native originals have different JPEG processing from derivatives; resize RGB MAE approximately3–5/255.','Upscaling frozen masks does not improve boundary precision.','Phase shifts are diagnostics, not discovery probabilities.','Pixel resolution is higher, but target image remains only2220px wide.'],source_hashes={p.name:sha(p) for p in [Path(__file__),Path(texture.__file__)]},records=records)
 (OUT/'freeze.json').write_text(json.dumps(f,indent=2)+'\n');print('FROZEN',f['created_utc'],flush=True)
def assess():
 f=read(OUT/'freeze.json');assert f['source_hashes']=={p.name:sha(p) for p in [Path(__file__),Path(texture.__file__)]};assert not (OUT/'assessment.json').exists()
 rows=[]
 for r in f['records']:
  ims=[]
  for tr in r['transforms']:
   p=OUT/tr['output'];assert sha(p)==tr['output_sha256'];ims.append(texture.load(p))
  variants={}
  for name,fine in [('physical-scale-matched',False),('native-fine-band',True)]:
   texture.FINE=fine;variants[name]=texture.measure(*ims,r['native_pose'])
  rows.append(dict(pilot_record_index=r['pilot_record_index'],role=r['role'],target_pair_index=r['target_pair_index'],a=r['a'],b=r['b'],variants=variants));print('MEASURED',r['pilot_record_index'],flush=True)
 (OUT/'assessment.json').write_text(json.dumps(dict(created_utc=stamp(),freeze_sha256=sha(OUT/'freeze.json'),records=rows),indent=2)+'\n')
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('mode',choices=['prepare','assess']);a=p.parse_args();globals()[a.mode]()
