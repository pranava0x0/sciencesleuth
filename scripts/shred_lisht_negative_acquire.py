"""Acquire chronologically/geographically separate authentic papyrus controls.

Post-hoc source-pool audit only; preserve original frozen Lisht comparisons.
"""
from pathlib import Path
from urllib.request import urlopen
import json,hashlib,datetime
from PIL import Image
B=Path(__file__).resolve().parents[1]/'data/raw/new/shred-met/lisht-two/negative-sources';B.mkdir(exist_ok=True);rows=[]
for obj in [479343,479290,479249]:
 url=f'https://collectionapi.metmuseum.org/public/collection/v1/objects/{obj}';p=B/f'{obj}.json'
 if not p.exists():p.write_bytes(urlopen(url,timeout=60).read())
 j=json.loads(p.read_bytes());assert j['isPublicDomain'];u=j['primaryImage'];image=B/f'{obj}-original.jpg'
 if not image.exists():image.write_bytes(urlopen(u,timeout=60).read())
 im=Image.open(image);r=dict(object_id=obj,title=j['title'],accession=j['accessionNumber'],date=j['objectDate'],object_page=j['objectURL'],api=url,api_sha256=hashlib.sha256(p.read_bytes()).hexdigest(),isPublicDomain=True,image_url=u,image_file=image.name,image_dimensions=list(im.size),image_sha256=hashlib.sha256(image.read_bytes()).hexdigest());rows.append(r);print(r,flush=True)
(B/'acquisition.json').write_text(json.dumps(dict(created_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),status='Additional source pool acquired after target/comparison outcomes, not pristine validation. Coptic Thebes ca600–7thcentury versus Lisht Middle Kingdom ca1981–1640BCE. Different script/date/place; same physical papyrus material, not perfectly matched photographic/ink population.',records=rows),indent=2)+'\n')
