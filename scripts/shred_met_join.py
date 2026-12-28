"""Frozen geometry-first search on authentic Met papyrus source patches.

Mask-only pose proposals are saved before any fiber/ink measurement. No words
are read or reconstructed. Unknown joins remain hypotheses, never ground truth.
"""
from pathlib import Path
import argparse,json,hashlib,datetime,itertools
import numpy as np
from PIL import Image
from scipy.ndimage import binary_fill_holes,binary_opening,binary_erosion,rotate,distance_transform_edt
from scipy.signal import fftconvolve
from shred_met_texture import load,measure
ROOT=Path(__file__).resolve().parents[1];BASE=ROOT/'data/raw/new/shred-met';OUT=BASE/'join-test';OUT.mkdir(exist_ok=True);SCRIPTS=Path(__file__).parent
ANGLES=[q+d for q in [0,90,180,270] for d in [-5,-2.5,0,2.5,5]]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def hashes():return {n:sha(SCRIPTS/n) for n in ['shred_met_join.py','shred_met_texture.py','shred_met_extract.py','shred_met_prepare.py']}
def mask(im):return binary_fill_holes(binary_opening(im[:,:,3]>127,iterations=1))
def edge(m):return m&~binary_erosion(m)
def check():
 f=json.loads((OUT/'freeze.json').read_text());
 if f['solver_sha256']!=hashes():
  repair=json.loads((OUT/'serialization-repair.json').read_text());assert repair['freeze_sha256']==sha(OUT/'freeze.json') and repair['corrected_solver_sha256']==hashes(),'Frozen algorithm changed'
 for name,h in f['input_sha256'].items():assert sha(BASE/name)==h,'Changed source patch'
 return f

def search(ar,br):
 a=mask(ar);b=mask(br);be=edge(b);near=distance_transform_edt(~be)<=1.25;pb=int(be.sum());candidates=[]
 for angle in ANGLES:
  aa=rotate(a.astype(float),angle,reshape=True,order=0,cval=0)>.5;ae=edge(aa);pa=int(ae.sum());contact=fftconvolve(near.astype(float),ae[::-1,::-1].astype(float),mode='full');overlap=fftconvolve(b.astype(float),aa[::-1,::-1].astype(float),mode='full');allowed=overlap<=max(2,.005*min(a.sum(),b.sum()));score=np.where(allowed,contact,-1.)
  for _ in range(2):
   y,x=np.unravel_index(score.argmax(),score.shape);n=float(contact[y,x]);candidates.append(dict(angle_degrees=float(angle),translation_xy=[int(x-aa.shape[1]+1),int(y-aa.shape[0]+1)],contact_pixels=n,overlap_pixels=float(max(0,overlap[y,x])),a_boundary_pixels=pa,b_boundary_pixels=pb,geometry_score=n/np.sqrt(pa*pb)));score[max(0,y-5):y+6,max(0,x-5):x+6]=-1
 return sorted(candidates,key=lambda r:r['geometry_score'],reverse=True)

def freeze():
 p=OUT/'freeze.json';assert not p.exists(),'Refusing to overwrite protocol';inputs=sorted((BASE/'inputs').glob('*/*.png'));provenance=json.loads((BASE/'prepared/extraction-provenance.json').read_text());calibration={r['file'] for r in provenance['records'] if r['source_photo'].startswith('546512') and r['source_component_audit_index'] in [0,4]};f=dict(created_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),question='Do any clearly separated Meketre papyrus patches support a direct physical join corroborated by held-back fiber/ink measurements, compared with Middle Kingdom papyrus from Lisht? The reference catalog does not specify pairwise placements.',solver_sha256=hashes(),measurement_controls_sha256=sha(BASE/'texture-controls.json'),calibration_fragments_excluded_from_comparisons=sorted(calibration),input_sha256={str(p.relative_to(BASE)):sha(p) for p in inputs},target=[str(p.relative_to(BASE)) for p in inputs if p.parent.name=='target'],decoys=[str(p.relative_to(BASE)) for p in inputs if p.parent.name=='decoy' and str(p.relative_to(BASE)) not in calibration],geometry=dict(angles_degrees=ANGLES,reflections=False,scale_within_target=1.,mask='Paper-alpha open1, fill internal holes; original RGB never altered for scoring.',contact_tolerance_source_pixels=1.25,maximum_small_area_overlap_fraction=.005,rank='Contact count divided by geometric mean of both contour pixel counts.',save='Best40 proposals per unordered pair, before texture computation; top5 pairs selected by geometry only.'),comparisons=dict(count_per_selected_pair=5,selection='Five closest external papyrus patches by absolute log area ratio, before their geometry/texture scores.',size_matching='Rescale each external B comparison to the target partner B area; retain scale range0.5–2.0 only.',caveat='Same material and broad historical period, different excavation site and photographic scale/lighting. Area matching does not calibrate fiber pitch.'),texture=dict(pose='Use the single highest geometry-scoring pose per pair; never optimize it with texture.',fiber='Adaptive paper brightness; dark-ink exclusion; anisotropic bandpass; sample1.5px inside each side along crossing fibers. Require30 unique transverse samples over40px. Report correlation and circular phase-shift diagnostics.',ink='Separate dark-stroke continuity diagnostic at the unchanged pose; no recognition or language model.',control='Digital cuts of a single Lisht comparison patch verify measurement behavior only; not physical reconstruction evidence.'),limitations=['Photographs are1200px public derivatives; fiber sampling is coarse.','Papyrus patches can include pre-existing compound mounts; an ambiguous target compound patch was excluded before scoring.','Only photographed-face compatibility is searched; unseen reverse faces are not synthesized.','No ground-truth physical join labels or novel textual recovery are assumed.'])
 p.write_text(json.dumps(f,indent=2)+'\n');print('FROZEN',f['created_utc'],flush=True)

def geometry():
 f=check();dest=OUT/'target-geometry.json';assert not dest.exists(),'Prediction retained';ims={p:load(BASE/p) for p in f['target']};records=[]
 for i,(an,bn) in enumerate(itertools.combinations(f['target'],2)):
  cs=search(ims[an],ims[bn]);records.append(dict(a=an,b=bn,proposals=cs));print('TARGET_PAIR',i+1,'of',len(f['target'])*(len(f['target'])-1)//2,flush=True)
 records.sort(key=lambda r:r['proposals'][0]['geometry_score'],reverse=True);dareas=[mask(load(BASE/p)).sum() for p in f['decoys']];eligible=[]
 for i,r in enumerate(records):
  barea=mask(ims[r['b']]).sum();r['eligible_size_matched_comparisons']=int(sum(.5<=np.sqrt(barea/x)<=2 for x in dareas))
  if r['eligible_size_matched_comparisons']>=5:eligible.append(i)
 dest.write_text(json.dumps(dict(created_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),freeze_sha256=sha(OUT/'freeze.json'),records=records,selected_for_texture=eligible[:5]),indent=2)+'\n')

def scaled(im,scale):
 size=(max(1,round(im.shape[1]*scale)),max(1,round(im.shape[0]*scale)));rgb=np.asarray(Image.fromarray(im[:,:,:3]).resize(size,Image.Resampling.LANCZOS));alpha=np.asarray(Image.fromarray(im[:,:,3]).resize(size,Image.Resampling.NEAREST));return np.dstack([rgb,alpha])
def comparisons():
 f=check();dest=OUT/'comparison-geometry.json';assert not dest.exists(),'Prediction retained';pos=json.loads((OUT/'target-geometry.json').read_text());ds={p:load(BASE/p) for p in f['decoys']};records=[]
 for i in pos['selected_for_texture']:
  row=pos['records'][i];a=load(BASE/row['a']);b=load(BASE/row['b']);area=int(mask(b).sum());names=sorted(ds,key=lambda n:abs(np.log(mask(ds[n]).sum()/area)));selected=[]
  for name in names:
   scale=float(np.sqrt(area/mask(ds[name]).sum()))
   if .5<=scale<=2.:selected.append((name,scale))
   if len(selected)==5:break
  assert len(selected)==5,'Minimum matched comparison count not met'
  for name,scale in selected:
   br=scaled(ds[name],scale);cs=search(a,br);records.append(dict(target_pair_index=i,a=row['a'],b=name,decoy_scale=scale,target_partner_area=area,proposals=cs));print('DECOY',i,name,flush=True)
 dest.write_text(json.dumps(dict(created_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),target_geometry_sha256=sha(OUT/'target-geometry.json'),records=records),indent=2)+'\n')

def assess():
 f=check();dest=OUT/'texture-assessment.json';assert not dest.exists(),'Assessment retained';pos=json.loads((OUT/'target-geometry.json').read_text());dec=json.loads((OUT/'comparison-geometry.json').read_text());records=[]
 for i in pos['selected_for_texture']:
  r=pos['records'][i];a=load(BASE/r['a']);b=load(BASE/r['b']);records.append(dict(role='unconfirmed within-object candidate',target_pair_index=i,a=r['a'],b=r['b'],pose=r['proposals'][0],texture=measure(a,b,r['proposals'][0])));print('TEXTURE_TARGET',i,flush=True)
 for r in dec['records']:
  a=load(BASE/r['a']);b=scaled(load(BASE/r['b']),r['decoy_scale']);records.append(dict(role='external comparison',target_pair_index=r['target_pair_index'],a=r['a'],b=r['b'],scale=r['decoy_scale'],pose=r['proposals'][0],texture=measure(a,b,r['proposals'][0])));print('TEXTURE_DECOY',r['target_pair_index'],r['b'],flush=True)
 dest.write_text(json.dumps(dict(created_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),geometry_hashes={p.name:sha(p) for p in [OUT/'target-geometry.json',OUT/'comparison-geometry.json']},records=records,interpretation='Exploratory candidate verification with separate measured features. Geometry selected candidates before texture, but all were searched among many possible pairs; correlations are not calibrated discovery probabilities. No words reconstructed.'),indent=2)+'\n')
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('mode',choices=['freeze','geometry','comparisons','assess']);a=p.parse_args();globals()[a.mode]()
