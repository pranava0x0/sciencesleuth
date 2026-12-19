"""Private research source screening; no reconstruction or publication of images.

Duke permits noncommercial research copies with attribution. Its publication
permission is not assumed. Public output may contain our own measurements only.
"""
from pathlib import Path
from urllib.request import urlopen
from urllib.parse import urljoin
from html.parser import HTMLParser
from PIL import Image,ImageDraw
import json,hashlib,datetime
B=Path(__file__).resolve().parents[1]/'data/raw/new/shred-evidence-next/duke';B.mkdir(parents=True,exist_ok=True)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
class Links(HTMLParser):
 def __init__(self):super().__init__();self.links=[]
 def handle_starttag(self,tag,attrs):
  if tag=='a':self.links.extend(v for k,v in attrs if k=='href')
def get(u,p):
 if not p.exists():p.write_bytes(urlopen(u,timeout=60).read())
 return dict(url=u,file=p.name,sha256=sha(p))
rows=[];panels=[]
for case in ['300','29','30']:
 u=f'https://library.duke.edu/papyrus/records/{case}.html';p=B/f'{case}-catalog.html';record=get(u,p);parser=Links();parser.feed(p.read_text());images=[]
 for href in parser.links:
  if '/150dpi/' not in href:continue
  url=urljoin(u,href);dest=B/url.rsplit('/',1)[-1];photo=get(url,dest);im=Image.open(dest).convert('RGB');photo['dimensions']=list(im.size);images.append(photo)
  panel=Image.new('RGB',(650,600),'white');preview=im.copy();preview.thumbnail((640,550));panel.paste(preview,((650-preview.width)//2,40+(550-preview.height)//2));ImageDraw.Draw(panel).text((5,6),f'Duke {dest.name} {im.size} / PRIVATE RESEARCH COPY',fill='black');panels.append(panel)
 rows.append(dict(case=case,catalog=record,images=images));print(case,[x['dimensions'] for x in images],flush=True)
sources=[]
for name,u in [('reuse-policy.html','https://library.duke.edu/about/reuse-attribution'),('imaging.html','https://library.duke.edu/papyrus/texts/imaging.html'),('acquisitions.html','https://library.duke.edu/papyrus/texts/acquisitions.html'),('acquisition-history.pdf','https://sites.fhi.duke.edu/manuscriptmigration/files/2022/05/Duke-Acquisition-history.pdf')]:sources.append(get(u,B/name))
sheet=Image.new('RGB',(1300,600*((len(panels)+1)//2)),'white')
for k,panel in enumerate(panels):sheet.paste(panel,((k%2)*650,(k//2)*600))
sheet.save(B/'private-screen.png')
(B/'source-screen.json').write_text(json.dumps(dict(created_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),question='Source screening only: do the two unjoined P.Duk.inv.300 fragments have a potentially testable surviving ink seam? Four existing joins are prior knowledge and cannot be discoveries.',publication='No Duke photographs or their derivatives are authorized for public redistribution by this research copy. Do not publish images.',scope='No scores, poses or transcription; 150 dpi public derivatives, not 600 dpi archival masters.',objects=rows,primary_sources=sources),indent=2)+'\n')
