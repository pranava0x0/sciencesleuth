"""Use the documented Met object API's original-image fields, separately cached."""
from pathlib import Path
from urllib.request import urlopen
import json,hashlib,datetime
from PIL import Image
BASE=Path(__file__).resolve().parents[1]/'data/raw/new/shred-met/native';BASE.mkdir(exist_ok=True);records=[]
for obj in [565440,546511,546512,546510]:
 u=f'https://collectionapi.metmuseum.org/public/collection/v1/objects/{obj}';p=BASE/f'{obj}.json'
 if not p.exists():p.write_bytes(urlopen(u,timeout=60).read())
 j=json.loads(p.read_bytes());assert j['isPublicDomain'];records.append(dict(url=u,file=p.name,sha256=hashlib.sha256(p.read_bytes()).hexdigest(),isPublicDomain=True))
 for i,url in enumerate([j['primaryImage']]+j.get('additionalImages',[])):
  if not url:continue
  dest=BASE/f'{obj}-original-{i}.jpg'
  if not dest.exists():dest.write_bytes(urlopen(url,timeout=60).read())
  im=Image.open(dest);records.append(dict(url=url,file=dest.name,sha256=hashlib.sha256(dest.read_bytes()).hexdigest(),dimensions=list(im.size)));print(dest.name,im.size,dest.stat().st_size,flush=True)
(BASE/'acquisition.json').write_text(json.dumps(dict(retrieved_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),source='Documented Met object API primaryImage/additionalImages fields; no UI access-gate bypass.',records=records),indent=2)+'\n')
