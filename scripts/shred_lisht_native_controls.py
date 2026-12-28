"""Unchanged native measurement sanity checks on excluded development pieces.

Digital cuts validate measurements only; they are never physical join recovery.
No parameter changes follow these controls; report every source/direction/band.
"""
from pathlib import Path
import json,hashlib,datetime
import numpy as np
from PIL import Image
from scipy.ndimage import affine_transform
import shred_met_native_texture as tex
B=Path(__file__).resolve().parents[1]/'data/raw/new/shred-met';O=B/'lisht-two';F=3.
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
assert not (O/'native-control-freeze.json').exists(),'Existing control protocol retained'
provenance=json.loads((B/'prepared/extraction-provenance.json').read_text());rows=[r for r in provenance['records'] if r['source_photo'].startswith('546512') and r['source_component_audit_index'] in [0,4]];inputs=[]
for r in rows:
 old=tex.load(B/r['file']);src=B/'native/546512-original-0.jpg';im=np.asarray(Image.open(src).convert('RGB'));photo=Image.open(B/r['source_photo']);sx=im.shape[1]/photo.width;sy=im.shape[0]/photo.height;x0,y0,_,_=r['source_box'];h,w=old.shape[:2];nh,nw=round(sx*h),round(sx*w);coeff=[1.,sy/sx];offset=[sx*x0,sy*y0+sy/(2*sx)-.5];rgb=np.stack([affine_transform(im[:,:,k],np.diag(coeff[::-1]),offset=offset[::-1],output_shape=(nh,nw),order=1,mode='nearest') for k in range(3)],2);alpha=affine_transform(old[:,:,3],np.diag([1/sx,1/sx]),offset=[.5/sx-.5,.5/sx-.5],output_shape=(nh,nw),order=0,mode='constant',cval=0);dest=O/f'control-component{r["source_component_audit_index"]}.png';Image.fromarray(np.dstack([rgb,alpha]).astype(np.uint8)).save(dest);inputs.append(dict(file=dest.name,sha256=sha(dest),source=src.name,source_sha256=sha(src),old_frozen_alpha=r['file']))
f=dict(created_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),purpose='Measurement validation at unchanged frozen Lisht parameters; no physical-recovery accuracy. Both sources were development pieces excluded from all final comparator pools.',protocol='Both half-cut axes of both source pieces; correct exact native-pixel adjacency and60nativepixel transverse texture displacement; both prespecified bands retained. Native factor3, support bins remain geometry-grid units. No tuning after outcomes.',source_sha256={Path(__file__).name:sha(Path(__file__)),Path(tex.__file__).name:sha(Path(tex.__file__))},inputs=inputs)
(O/'native-control-freeze.json').write_text(json.dumps(f,indent=2)+'\n');print('CONTROL_FROZEN',f['created_utc'],flush=True)
tex.PXF=F;tex.FIBER_DEPTH=1.5*F;records=[]
for r in inputs:
 im=tex.load(O/r['file'])
 for axis in [0,1]:
  mid=im.shape[1-axis]//2
  if axis==0:a=im[:,:mid];b=im[:,mid:];translation=[-mid,0];shift=[0,60]
  else:a=im[:mid];b=im[mid:];translation=[0,-mid];shift=[60,0]
  variants={}
  for band,fine in [('physical-scale-matched',False),('native-fine-band',True)]:tex.FINE=fine;pose=dict(angle_degrees=0.,translation_xy=translation);variants[band]=dict(aligned=tex.measure(a,b,pose),displaced=tex.measure(a,b,pose,shift))
  records.append(dict(file=r['file'],split_axis=axis,variants=variants));print('CONTROL',r['file'],axis,flush=True)
(O/'native-controls.json').write_text(json.dumps(dict(created_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),freeze_sha256=sha(O/'native-control-freeze.json'),records=records),indent=2)+'\n')
