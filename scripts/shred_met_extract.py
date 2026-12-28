"""Freeze transparent source-pixel patches; mounting coordinates stay separate."""
from pathlib import Path
import json,hashlib,datetime
import numpy as np
from PIL import Image
from scipy.ndimage import binary_closing,label
from shred_met_prepare import BASE,OUT,brown
P=BASE/'inputs';P.mkdir(exist_ok=True)
audit=json.loads((OUT/'component-audit.json').read_text());rng=np.random.default_rng(20261219);records=[]
for r in audit['records']:
 name=r['source'];im=np.asarray(Image.open(BASE/r['file']).convert('RGB'));lab,n=label(binary_closing(brown(im),iterations=1));components=r['components']
 # Exclude visually ambiguous compound/frayed patches before any join score.
 excluded={7} if name=='meketre' else {0} if name=='lisht9' else {1}
 kept=[(i,c) for i,c in enumerate(components) if i not in excluded];order=rng.permutation(len(kept));case='target' if name=='meketre' else 'decoy';folder=P/case;folder.mkdir(exist_ok=True)
 for new_id,j in enumerate(order):
  i,c=kept[j];x0,y0,x1,y1=c['box'];x0=max(0,x0-3);y0=max(0,y0-3);x1=min(im.shape[1],x1+3);y1=min(im.shape[0],y1+3);m=(lab==c['component'])[y0:y1,x0:x1];rgba=np.dstack([im[y0:y1,x0:x1],m.astype(np.uint8)*255]);dest=folder/f'{name}-{new_id:02d}.png';Image.fromarray(rgba).save(dest);records.append(dict(file=str(dest.relative_to(BASE)),sha256=hashlib.sha256(dest.read_bytes()).hexdigest(),source_photo=r['file'],source_component_audit_index=i,source_box=[x0,y0,x1,y1],area=int(m.sum())))
(OUT/'extraction-provenance.json').write_text(json.dumps(dict(created_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),protocol='Segmentation audit before join search; target excludes Meketre ambiguous compound patch7; decoys exclude enormous frayed Lisht9patch0 and Lisht7patch1. Transparent pixels denote excluded support/holes, not missing-text generation. Random labels seed20261219; solver receives cropped RGBA pixels only, no mounting coordinates.',records=records),indent=2)+'\n');print('Prepared',len([x for x in records if '/target/' in '/'+x['file']]),'target patches and',len([x for x in records if '/decoy/' in '/'+x['file']]),'decoy patches')
