"""Exact and vendor Council LIMS searches, including indexed-document mode."""
from pathlib import Path
import json,copy,urllib.request,hashlib,datetime
RAW=Path(__file__).resolve().parents[1]/'data/raw/new/contract-depth';RAW.mkdir(parents=True,exist_ok=True)
base='https://lims.dccouncil.gov/api/'
def fetch(path,payload=None):
 req=urllib.request.Request(base+path,data=None if payload is None else json.dumps(payload).encode(),headers={'User-Agent':'Mozilla/5.0','Content-Type':'application/json'})
 return urllib.request.urlopen(req,timeout=90).read()
p=RAW/'lims-search-model.json'
if not p.exists():p.write_bytes(fetch('search/GetSearch/'))
model=json.loads(p.read_text());manifest=[]
for term in ['\"GAGA-2022-C-0132\"','\"GAGA-2022-C-0217\"','MVS']:
 for docs in ([False] if term=='MVS' else [False,True]):
  payload=copy.deepcopy(model);payload.pop('masterData',None);payload['searchString']=term;payload['documentSearch']=docs;payload['pagination']['pageSize']=1000
  p=RAW/f'lims-{term.strip(chr(34))}-documents-{docs}-exact-1000.json'
  if not p.exists():p.write_bytes(fetch('Search/SearchResult',payload))
  data=json.loads(p.read_text());print(term,docs,data.get('pagination'),flush=True)
  manifest.append(dict(file=p.name,url=base+'Search/SearchResult',payload=payload,sha256=hashlib.sha256(p.read_bytes()).hexdigest()))
(RAW/'lims-manifest.json').write_text(json.dumps({'retrieved_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'records':manifest},indent=2))
