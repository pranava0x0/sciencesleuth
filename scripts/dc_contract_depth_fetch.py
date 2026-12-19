"""Recover exact OCP contract metadata and all attached documents; no vendor-based joins."""
import sys,json,urllib.parse,hashlib,datetime
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent));from fetch_cases import fetch
RAW=Path(__file__).resolve().parents[1]/'data/raw/new/contract-depth'
RAW.mkdir(parents=True,exist_ok=True)
def save(name,url,payload=None):
 p=RAW/name
 if not p.exists():p.write_bytes(fetch(url,payload))
 return p
manifest=[]
for number in ['CW106438','CW56402','GAGA-2022-C-0132','GAGA-2022-C-0217']:
 payload={'FilterBy':[{'name':'ContractNumber','value':number}],'OrderBy':[]}
 p=save(number+'-search.json','https://contracts.ocp.dc.gov/api/contracts/search',payload)
 manifest.append(dict(file=p.name,url='https://contracts.ocp.dc.gov/api/contracts/search',payload=payload,sha256=hashlib.sha256(p.read_bytes()).hexdigest()))
 for i,r in enumerate(json.loads(p.read_text())['results']):
  url='https://contracts.ocp.dc.gov/api/contracts/details?id='+urllib.parse.quote(r['id'])
  d=save(number+f'-detail-{i}.json',url)
  manifest.append(dict(file=d.name,url=url,sha256=hashlib.sha256(d.read_bytes()).hexdigest()))
  for j,doc in enumerate(json.loads(d.read_text()).get('documents',[])):
   url='https://contracts.ocp.dc.gov/contracts/attachments/'+urllib.parse.quote(doc['id'],safe='')
   a=save(number+f'-{i}-doc-{j}.pdf',url)
   manifest.append(dict(file=a.name,url=url,metadata=doc,sha256=hashlib.sha256(a.read_bytes()).hexdigest()))
for label,url,payload in [('bobb-supplier','https://contracts.ocp.dc.gov/api/contracts/search',{'FilterBy':[{'name':'Supplier','value':'The Robert Bobb Group LLC'}],'OrderBy':[]}),('bobb-cwnumbers','https://contracts.ocp.dc.gov/api/contracts/cwnumbers?cwNumber=CW106438',None)]:
 p=save(label+'.json',url,payload)
 manifest.append(dict(file=p.name,url=url,payload=payload,sha256=hashlib.sha256(p.read_bytes()).hexdigest()))
(RAW/'manifest.json').write_text(json.dumps({'retrieved_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'records':manifest},indent=2)+'\n')
print(json.dumps(manifest,indent=2))
