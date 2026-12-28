"""Recover Council packets to resolve vendor-title false joins by exact contract IDs."""
from pathlib import Path
import json,urllib.request,hashlib,datetime,re,fitz
RAW=Path(__file__).resolve().parents[1]/'data/raw/new/contract-depth'
def get(url):return urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'Mozilla/5.0'}),timeout=90).read()
manifest=[]
for number in ['CA25-0197','CA25-0619','CA25-0689','CA25-0904']:
 url='https://lims.dccouncil.gov/api/Search/GetLegislationDetails/'+number;p=RAW/(number+'.json')
 if not p.exists():p.write_bytes(get(url))
 d=json.loads(p.read_text());docs=[dict(url=d['legislationTextUrl'],documentTitle='Introduction')]+d['otherDocuments']
 for i,a in enumerate(docs):
  url='https://lims.dccouncil.gov'+a['url'];p=RAW/f'{number}-{i}.pdf'
  if not p.exists():p.write_bytes(get(url))
  document=fitz.open(p);text='\n'.join(f'PDF PAGE {j+1}\n'+pg.get_text() for j,pg in enumerate(document));p.with_suffix('.txt').write_text(text)
  manifest.append(dict(file=p.name,url=url,title=a['documentTitle'],sha256=hashlib.sha256(p.read_bytes()).hexdigest()))
  print(number,i,len(document),sorted(set(re.findall(r'(?:GAGA[-\s–]+\d{4}[-\s–]+[CTI][\s–-]+\d+|CW\d{4,})',text))),flush=True)
(RAW/'council-manifest.json').write_text(json.dumps(dict(retrieved_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),records=manifest),indent=2))
