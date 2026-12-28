"""Separate exploratory physical-fragment case, frozen before join scores.

Four actual detached a-recto patches versus its main compound patch. Mounting
coordinates are never candidate poses. Same-object backs are calibration only.
"""
from pathlib import Path
import argparse,json,hashlib,datetime
import numpy as np
from PIL import Image
from scipy.ndimage import affine_transform
from shred_met_join import search,scaled,mask
import shred_met_native_texture as tex
B=Path(__file__).resolve().parents[1]/'data/raw/new/shred-met';O=B/'lisht-two';F=3.
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_text())
def stamp():return datetime.datetime.now(datetime.timezone.utc).isoformat()
def pad3(im):
 h,w=im.shape[:2];out=np.zeros(((h+2)//3*3,(w+2)//3*3,4),dtype=np.uint8);out[:,:,:3]=245;out[:h,:w]=im;return out
def hashes():
 return {n:sha(Path(__file__).parent/n) for n in ['shred_lisht_two_test.py','shred_met_join.py','shred_met_texture.py','shred_met_native_texture.py']}
def freeze():
 assert not (O/'freeze.json').exists(),'Existing freeze retained';p=read(O/'prepared.json');prov=read(B/'prepared/extraction-provenance.json');exclusions=read(B/'join-test/freeze.json')['calibration_fragments_excluded_from_comparisons'];decoys=[];(O/'external-inputs').mkdir(exist_ok=True)
 for r in prov['records']:
  if '/decoy/' not in r['file'] or r['file'] in exclusions:continue
  old=tex.load(B/r['file']);obj=r['source_photo'].split('-')[0];src=B/'native'/f'{obj}-original-0.jpg';im=np.asarray(Image.open(src).convert('RGB'));photo=Image.open(B/r['source_photo']);sx=im.shape[1]/photo.width;sy=im.shape[0]/photo.height;x0,y0,_,_=r['source_box'];h,w=old.shape[:2];nh,nw=round(sx*h),round(sx*w);coeff=[1.,sy/sx];offset=[sx*x0,sy*y0+sy/(2*sx)-.5]
  rgb=np.stack([affine_transform(im[:,:,k],np.diag(coeff[::-1]),offset=offset[::-1],output_shape=(nh,nw),order=1,mode='nearest') for k in range(3)],2);alpha=affine_transform(old[:,:,3],np.diag([1/sx,1/sx]),offset=[.5/sx-.5,.5/sx-.5],output_shape=(nh,nw),order=0,mode='constant',cval=0);dest=O/'external-inputs'/Path(r['file']).name;Image.fromarray(np.dstack([rgb,alpha]).astype(np.uint8)).save(dest);decoys.append(dict(file=str(dest.relative_to(O)),sha256=sha(dest),source=str(src.relative_to(B)),source_sha256=sha(src),frozen_pilot_mask=r['file'],source_box=r['source_box'],output_to_native_xy_coefficient=coeff,output_to_native_xy_offset=offset))
 targets=[];anchor=p['records'][0]['components'][0]['file'];a=tex.load(O/anchor)
 for r in p['records'][0]['components'][1:]:
  ar=tex.load(O/r['file']);area=int(mask(ar).sum());eligible=[]
  for d in decoys:
   da=int(mask(tex.load(O/d['file'])).sum());scale=float(np.sqrt(area/da))
   if .5<=scale<=2:eligible.append(dict(file=d['file'],scale=scale,log_area_distance=float(abs(np.log(da/area)))))
  eligible.sort(key=lambda x:x['log_area_distance']);assert len(eligible)>=5,f'Not enough size-matched comparisons for {r["file"]}'
  targets.append(dict(anchor=anchor,partner=r['file'],partner_sha256=sha(O/r['file']),comparisons=eligible[:5],eligible_comparison_count=len(eligible)))
 f=dict(created_utc=stamp(),question='Do any of the four detached pieces photographed with Met09.180.537a directly join its main compound patch, with independent fiber or ink support compared with matched external Lisht material?',status='Separate exploratory authentic-fragment case. Earlier Meketre outcomes and comparator measurements already seen; not a pristine independent validation.',source_hashes=hashes(),preparation_sha256=sha(O/'prepared.json'),anchor=anchor,anchor_sha256=sha(O/anchor),external_inputs=decoys,targets=targets,protocol=dict(geometry_grid_native_pixels_per_unit=F,search='Native crops padded transparently bottom/right to multiples of3 before downsampling. Unchanged pilot silhouette method: quarter turns±5degrees, all translations, tolerance1.25gridpx, overlap≤0.5%small area; save top40poses before texture.',selection='Evaluate all four detached-to-main pairs, not only strongest target. For each, five closest eligible external areas chosen before scores; scales0.5–2.',texture='Transfer each saved best pose analytically to native source crops; no texture pose fitting. Both physical-band and finer-native-band variants retained. Physical supports/depth scale3, support bins remain geometry-grid units.',calibration='Known main a/b patches on both photographed faces calibrate reflected registration; not discoveries or held-out join truth.'),limitations=['a-verso omits detached pieces, so proposed joins cannot receive full reverse-face corroboration.','Compound patches are not separated into invented physical fragments.','Native-source segmentation is approximate, and comparison masks were fixed in the earlier1200px pilot.','Comparison photographic scale and fiber pitch are not physically calibrated; area matching only.','No reference catalog pairwise placements or historical language interpretation enters the solver.','Limited catalog searching does not establish that possible joins are unknown to scholars.'])
 (O/'freeze.json').write_text(json.dumps(f,indent=2)+'\n');print('FROZEN',f['created_utc'],flush=True)
def check():
 f=read(O/'freeze.json');assert f['source_hashes']==hashes();assert sha(O/f['anchor'])==f['anchor_sha256']
 for r in f['external_inputs']:assert sha(O/r['file'])==r['sha256']
 for r in f['targets']:assert sha(O/r['partner'])==r['partner_sha256']
 return f
def geometry():
 f=check();assert not (O/'geometry.json').exists();records=[];a=pad3(tex.load(O/f['anchor']));ag=scaled(a,1/F)
 for i,r in enumerate(f['targets']):
  for role,name,s in [('target',r['partner'],1.)]+[('external comparison',d['file'],d['scale']) for d in r['comparisons']]:
   b=pad3(scaled(tex.load(O/name),s));bg=scaled(b,1/F);cs=search(ag,bg);records.append(dict(target_index=i,role=role,anchor=f['anchor'],partner=name,partner_scale=s,geometry_a_shape=list(ag.shape[:2]),geometry_b_shape=list(bg.shape[:2]),proposals=cs));print('GEOMETRY',i,role,name,flush=True)
 (O/'geometry.json').write_text(json.dumps(dict(created_utc=stamp(),freeze_sha256=sha(O/'freeze.json'),records=records),indent=2)+'\n')
def assess():
 f=check();g=read(O/'geometry.json');assert not (O/'assessment.json').exists();a=pad3(tex.load(O/f['anchor']));ag=scaled(a,1/F);records=[];center=lambda x:np.array([(x.shape[1]-1)/2,(x.shape[0]-1)/2]);d=np.ones(2)*(F-1)/2
 # Transparent bottom/right padding makes each native dimension divisible by3.
 # Geometry and native grids then have an exact3pixel-center relationship.
 for r in g['records']:
  b=pad3(scaled(tex.load(O/r['partner']),r['partner_scale']));pose=r['proposals'][0];angle=pose['angle_degrees'];oldrot=tex.turn(ag,angle);newrot=tex.turn(a,angle);t=np.deg2rad(angle);R=np.array([[np.cos(t),np.sin(t)],[-np.sin(t),np.cos(t)]]);nt=F*(center(oldrot)+pose['translation_xy'])+d-center(newrot)+R@(center(a)-d-F*center(ag));npse=dict(angle_degrees=angle,translation_xy=nt.tolist());variants={};tex.PXF=F;tex.FIBER_DEPTH=1.5*F
  for name,fine in [('physical-scale-matched',False),('native-fine-band',True)]:tex.FINE=fine;variants[name]=tex.measure(a,b,npse)
  records.append(dict(target_index=r['target_index'],role=r['role'],anchor=r['anchor'],partner=r['partner'],partner_scale=r['partner_scale'],saved_geometry_pose=pose,native_pose=npse,variants=variants));print('MEASURED',r['target_index'],r['role'],flush=True)
 (O/'assessment.json').write_text(json.dumps(dict(created_utc=stamp(),geometry_sha256=sha(O/'geometry.json'),records=records,no_words_reconstructed=True),indent=2)+'\n')
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('mode',choices=['freeze','geometry','assess']);args=p.parse_args();globals()[args.mode]()
