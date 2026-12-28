"""Retrieve original contracts for exclusion-date screen candidates; read-only public API."""
import sys,json,urllib.parse,hashlib,concurrent.futures
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent));from fetch_cases import fetch
P=Path('data/raw/new/history/exclusions');P.mkdir(exist_ok=True)
queries=[('ContractNumber',v) for v in ['C19758','CW118248','C12714','GAGA-2021-C-0015','GAGA-2019-C-0050','DCKA-2018-C-2021','C15370']]
def go(q):
 field,value=q;slug=value.replace('/','-');p=P/(slug+'-search.json');payload={'FilterBy':[{'name':field,'value':value}],'OrderBy':[]};u='https://contracts.ocp.dc.gov/api/contracts/search'
 if not p.exists():p.write_bytes(fetch(u,payload))
 rows=json.loads(p.read_text()).get('results',[]);manifest=[]
 for i,r in enumerate(rows):
  if field=='ContractNumber' and r['contractNumber'].upper()!=value.upper():continue
  url='https://contracts.ocp.dc.gov/api/contracts/details?id='+urllib.parse.quote(r['id'],safe='');dp=P/f'{slug}-detail-{i}.json'
  if not dp.exists():dp.write_bytes(fetch(url))
  details=json.loads(dp.read_text());manifest.append({'search':r,'details':str(dp),'url':url,'documents':[]})
  for k,d in enumerate(details.get('documents',[])):
   url='https://contracts.ocp.dc.gov/contracts/attachments/'+urllib.parse.quote(d['id'],safe='');p=P/f'{slug}-{i}-{k}.pdf'
   if not p.exists():p.write_bytes(fetch(url))
   manifest[-1]['documents'].append({'file':str(p),'url':url,'metadata':d,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()})
 (P/f'{slug}-manifest.json').write_text(json.dumps(manifest,indent=2));return value,len(rows),sum(len(r['documents']) for r in manifest)
with concurrent.futures.ThreadPoolExecutor(max_workers=3) as ex:
 for r in ex.map(go,queries):print(r,flush=True)
