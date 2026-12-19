"""Post-hoc same-grid control: upsample pilot RGB, preserve all native masks/poses.

This diagnoses resolution attribution after native outcomes; no fresh validation
claim. Native measurement parameters, support criteria and all30poses unchanged.
"""
from pathlib import Path
import json,datetime,hashlib
import numpy as np
from PIL import Image
from scipy.ndimage import affine_transform
import shred_met_native_texture as tex
B=Path(__file__).resolve().parents[1]/'data/raw/new/shred-met';N=B/'native/same-pose';O=N/'upsampled-control';O.mkdir(exist_ok=True)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
assert not (O/'freeze.json').exists(),'Existing control preserved'
f=json.loads((N/'freeze.json').read_text());F=f['common_grid_factor'];prepared=[]
for r in f['records']:
 row=[]
 for tr in r['transforms']:
  old=tex.load(B/tr['pilot_file']);new=tex.load(N/tr['output']);sh,sw=tr['pilot_scaled_shape'];h,w=new.shape[:2];cx=old.shape[1]/(F*sw);cy=old.shape[0]/(F*sh);rgb=np.stack([affine_transform(old[:,:,k],np.diag([cy,cx]),offset=[cy/2-.5,cx/2-.5],output_shape=(h,w),order=1,mode='nearest') for k in range(3)],2);dest=O/Path(tr['output']).name;Image.fromarray(np.dstack([rgb,new[:,:,3]]).astype(np.uint8)).save(dest);row.append(dict(file=dest.name,sha256=sha(dest),pilot_file=tr['pilot_file'],pilot_sha256=sha(B/tr['pilot_file']),native_mask_input=tr['output'],native_mask_input_sha256=sha(N/tr['output']),pilot_rgb_xy_coefficient=[cx,cy],pilot_rgb_xy_offset=[cx/2-.5,cy/2-.5]))
 prepared.append(dict(pilot_record_index=r['pilot_record_index'],role=r['role'],target_pair_index=r['target_pair_index'],a=r['a'],b=r['b'],native_pose=r['native_pose'],inputs=row))
protocol=dict(created_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),status='Post-hoc diagnostic after all native outcomes were known. No new geometry search, candidate selection, support/kernels or pose tuning.',question='How much of the changed measurement comes from common-grid resampling/contact support rather than new source RGB detail?',native_freeze_sha256=sha(N/'freeze.json'),native_assessment_sha256=sha(N/'assessment.json'),protocol='Upsample old pilot RGB to precisely the same common grid and comparison-area scale by pixel-center interpolation. Copy native-check alpha unchanged; use identical saved native pose and both prespecified bands. Report all30records.',source_sha256={Path(__file__).name:sha(Path(__file__)),Path(tex.__file__).name:sha(Path(tex.__file__))},records=prepared)
(O/'freeze.json').write_text(json.dumps(protocol,indent=2)+'\n');print('CONTROL_FROZEN',protocol['created_utc'],flush=True)
rows=[]
for r in prepared:
 ims=[tex.load(O/tr['file']) for tr in r['inputs']];variants={}
 for band,fine in [('physical-scale-matched',False),('native-fine-band',True)]:tex.FINE=fine;variants[band]=tex.measure(*ims,r['native_pose'])
 rows.append(dict(pilot_record_index=r['pilot_record_index'],role=r['role'],target_pair_index=r['target_pair_index'],a=r['a'],b=r['b'],variants=variants));print('CONTROL',r['pilot_record_index'],flush=True)
(O/'assessment.json').write_text(json.dumps(dict(created_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),freeze_sha256=sha(O/'freeze.json'),records=rows),indent=2)+'\n')
