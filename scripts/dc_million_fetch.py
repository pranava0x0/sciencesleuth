"""Fetch payment, contract and Council records for purchase orders just under $1 million."""
import json,copy,sys,time,urllib.request,hashlib,datetime
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];RAW=ROOT/'data/raw/new';OUT=RAW/'million';OUT.mkdir(parents=True,exist_ok=True)
HEAD={'User-Agent':'Mozilla/5.0','Accept':'application/json','Content-Type':'application/json'}
def fetch(url,payload=None):
 req=urllib.request.Request(url,data=None if payload is None else json.dumps(payload).encode(),headers=HEAD)
 for attempt in range(3):
  try:return urllib.request.urlopen(req,timeout=90).read()
  except Exception:
   if attempt==2:raise
   time.sleep(3*(attempt+1))
manifest=[]
def save(name,url,payload=None):
 p=OUT/name
 if not p.exists():p.write_bytes(fetch(url,payload));time.sleep(.25)
 manifest.append(dict(file=name,url=url,payload=payload,sha256=hashlib.sha256(p.read_bytes()).hexdigest()));return p
def near_orders():
 v={}
 for y in range(2022,2026):
  for r in json.loads((RAW/f'dc-all-{y}.json').read_text()):
   k=(r['PONUMBER'] or '').strip()
   if k and (k not in v or (r['AGENCY_ACRONYM'] and not v[k]['AGENCY_ACRONYM'])):v[k]=r
 return [r for r in v.values() if 990000<=r['POTOTAL']<1000000 and r['STATUS'].lower() not in('cancelled','canceled')]
def main():
 P='https://contracts.ocp.dc.gov/api/payments/search';C='https://contracts.ocp.dc.gov/api/contracts/search'
 for r in near_orders():
  base=r['PONUMBER'].split('-V')[0]
  save(f'payments-{base}.json',P,{'FilterBy':[{'name':'PONumber','value':base}],'OrderBy':[]})
 for s in sorted({r['SUPPLIER'] for r in near_orders() if any(x in r['SUPPLIER'].upper() for x in ['SAMU','HUMANE','SECURITY ASSURANCE','SOIL AND LAND'])}):
  slug=''.join(c if c.isalnum() else '-' for c in s.lower())[:40]
  save(f'supplier-payments-{slug}.json',P,{'FilterBy':[{'name':'Supplier','value':s}],'OrderBy':[]})
  save(f'supplier-contracts-{slug}.json',C,{'FilterBy':[{'name':'Supplier','value':s}],'OrderBy':[]})
 L='https://lims.dccouncil.gov/api/';m=OUT/'lims-search-model.json'
 if not m.exists():m.write_bytes(fetch(L+'search/GetSearch/'))
 model=json.loads(m.read_text())
 for term in ['SAMU','"SAMU First Response"','Humane Rescue Alliance','"letter contract"','CW115239','CW115321','CW116144','CW116146','CW102565','CW104822','"Security Assurance Management"','"Soil and Land Use"']:
  for docs in (False,True):
   pl=copy.deepcopy(model);pl.pop('masterData',None);pl['searchString']=term;pl['documentSearch']=docs;pl['pagination']['pageSize']=200
   slug=''.join(c if c.isalnum() else '-' for c in term.lower()).strip('-')
   try:save(f'lims-{slug}-{int(docs)}.json',L+'Search/SearchResult',pl)
   except Exception as e:print('LIMS failed',term,docs,e,file=sys.stderr)
 (OUT/'manifest.json').write_text(json.dumps(dict(retrieved_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),records=manifest),indent=1))
 print('files',len(manifest))
if __name__=='__main__':main()
