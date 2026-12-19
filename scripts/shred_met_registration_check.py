"""Reproduce same-photo resize diagnostics without fitting a fragment pose."""
from pathlib import Path
import json,hashlib,datetime
import numpy as np
from PIL import Image
B=Path(__file__).resolve().parents[1]/'data/raw/new/shred-met';rows=[]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
for derivative,original in [('565440-1217094.jpg','565440-original-0.jpg'),('546511-1213723.jpg','546511-original-0.jpg'),('546512-1213726.jpg','546512-original-0.jpg')]:
 d=B/derivative;n=B/'native'/original;old=np.asarray(Image.open(d).convert('RGB')).astype(float);native=Image.open(n).convert('RGB');resized=np.asarray(native.resize((old.shape[1],old.shape[0]),Image.Resampling.LANCZOS)).astype(float);rows.append(dict(derivative=derivative,original=original,mean_absolute_RGB_difference=float(np.abs(resized-old).mean()),derivative_shape=list(old.shape[:2]),native_size=list(native.size),derivative_sha256=sha(d),original_sha256=sha(n)))
prior=B/'native/same-photo-registration.json'
if prior.exists():
 archived=json.loads(prior.read_text());assert len(archived)==len(rows)
 for a,b in zip(archived,rows):assert a['derivative']==b['derivative'] and abs(a['mean_absolute_RGB_difference']-b['mean_absolute_RGB_difference'])<1e-10,'Changed source or resize behavior'
out=dict(recorded_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),method='Resize full API original to derivative dimensions with Pillow LANCZOS; mean absolute RGB difference. No alignment search or pose tuning.',comparison_to_archive='Matches historical recorded diagnostics where available.',records=rows)
(B/'native/registration-check-reproduced.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps(out,indent=2))
