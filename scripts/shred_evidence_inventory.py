"""Small source inventory, before choosing a new physical-fragment experiment.

Official Met object API originals only. This makes no join predictions and does
not open scholarly transcriptions. Every source response and photo is hashed.
"""
from pathlib import Path
from urllib.request import urlopen
from PIL import Image,ImageDraw
import datetime,hashlib,json
B=Path(__file__).resolve().parents[1]/'data/raw/new/shred-evidence-next';B.mkdir(exist_ok=True)
IDS=[474957,474959,474962,474963,474670,474671]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
rows=[];panels=[]
for obj in IDS:
 u=f'https://collectionapi.metmuseum.org/public/collection/v1/objects/{obj}';p=B/f'{obj}-object.json'
 if not p.exists():p.write_bytes(urlopen(u,timeout=60).read())
 j=json.loads(p.read_bytes());assert j['isPublicDomain'];photos=[]
 for k,url in enumerate(([j['primaryImage']]+j['additionalImages'])[:2]):
  dest=B/f'{obj}-original-{k}.jpg'
  if not dest.exists():dest.write_bytes(urlopen(url,timeout=60).read())
  im=Image.open(dest).convert('RGB');photos.append(dict(url=url,file=dest.name,sha256=sha(dest),size=list(im.size)))
  panel=Image.new('RGB',(650,500),'white');preview=im.copy();preview.thumbnail((640,450));panel.paste(preview,((650-preview.width)//2,30+(450-preview.height)//2));ImageDraw.Draw(panel).text((6,5),f'{obj} / {j["accessionNumber"]} / photo {k} / {im.size}',fill='black');panels.append(panel)
 rows.append(dict(object_id=obj,title=j['title'],date=j['objectDate'],accession=j['accessionNumber'],page=j['objectURL'],api=u,api_sha256=sha(p),rights='Public Domain: isPublicDomain true in official Met response; CC0 Open Access policy.',photos=photos))
 print(obj,j['title'],[(x['file'],x['size']) for x in photos],flush=True)
sheet=Image.new('RGB',(1300,500*((len(panels)+1)//2)),'white')
for k,panel in enumerate(panels):sheet.paste(panel,((k%2)*650,(k//2)*500))
sheet.save(B/'met-inventory-contact.png')
(B/'met-inventory.json').write_text(json.dumps(dict(created_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),purpose='Source screening only; no join score, candidate pose, new transcription or novelty claim.',rights_source='https://www.metmuseum.org/hubs/open-access',objects=rows),indent=2)+'\n')
