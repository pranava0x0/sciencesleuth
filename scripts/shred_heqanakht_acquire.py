"""Acquire authentic, historically identified financial papyrus fragments."""
from pathlib import Path
from urllib.request import urlopen
import json,hashlib,datetime
from PIL import Image
B=Path(__file__).resolve().parents[1]/'data/raw/new/shred-met/heqanakht';B.mkdir(exist_ok=True);obj=545452;api=f'https://collectionapi.metmuseum.org/public/collection/v1/objects/{obj}';p=B/f'{obj}.json'
if not p.exists():p.write_bytes(urlopen(api,timeout=60).read())
j=json.loads(p.read_bytes());assert j['isPublicDomain'];rows=[]
for i,u in enumerate([j['primaryImage']]+j['additionalImages']):
 d=B/f'{obj}-original-{i}.jpg'
 if not d.exists():d.write_bytes(urlopen(u,timeout=60).read())
 im=Image.open(d);r=dict(file=d.name,url=u,dimensions=list(im.size),sha256=hashlib.sha256(d.read_bytes()).hexdigest());rows.append(r);print(r,flush=True)
(B/'acquisition.json').write_text(json.dumps(dict(created_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),object_id=obj,title=j['title'],accession=j['accessionNumber'],isPublicDomain=True,object_page=j['objectURL'],api=api,api_sha256=hashlib.sha256(p.read_bytes()).hexdigest(),records=rows,scope='Source availability audit only. No join search, recovered text or novel historical claim. Catalog identifies grain/accounting and Heqanakht in the surviving signs.'),indent=2)+'\n')
