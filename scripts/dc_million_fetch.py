"""Fetch SAMU payment vouchers and Council search results for purchase orders just under $1 million."""
import json,copy,os,re,sys,time,urllib.request,hashlib,datetime
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];RAW=Path(os.environ.get('SLEUTH_RAW',ROOT/'data/raw/new'));OUT=RAW/'million';OUT.mkdir(parents=True,exist_ok=True)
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
def contract_key(s):
 s=(s or '').strip().upper();return re.split(r'\s+(?:TO|M0|MOD)\s*\d*',s)[0].strip()
def all_orders():
 v={}
 for y in range(2022,2026):
  for r in json.loads((RAW/f'dc-all-{y}.json').read_text()):
   k=(r['PONUMBER'] or '').strip()
   if k and (k not in v or (r['AGENCY_ACRONYM'] and not v[k]['AGENCY_ACRONYM'])):v[k]=r
 return [r for r in v.values() if r['POTOTAL']>0 and r['STATUS'].lower() not in('cancelled','canceled')]
def near_orders():return [r for r in all_orders() if 990000<=r['POTOTAL']<1000000]
def main():
 P='https://contracts.ocp.dc.gov/api/payments/search'
 s='SAMU Foundation (dba SAMU First Response'
 save('supplier-payments-samu-foundation--dba-samu-first-response.json',P,{'FilterBy':[{'name':'Supplier','value':s}],'OrderBy':[]})
 L='https://lims.dccouncil.gov/api/';m=OUT/'lims-search-model.json'
 if not m.exists():m.write_bytes(fetch(L+'search/GetSearch/'))
 model=json.loads(m.read_text())
 def search(name,term,docs,size):
  pl=copy.deepcopy(model);pl.pop('masterData',None);pl['searchString']=term;pl['documentSearch']=docs;pl['pagination']['pageSize']=size
  save(name,L+'Search/SearchResult',pl)
 # Title searches by name; the first also returns the enrolled 2023 act text.
 for slug,term in [('samu-foundation','"SAMU Foundation"'),('migrant-services','"migrant services"'),('humane-rescue-alliance','Humane Rescue Alliance')]:search(f'lims-{slug}-0.json',term,False,200)
 search('lims-samu-first-response-1.json','"SAMU First Response"',True,200)
 # Document search for every contract number on the near-$1m orders and on all SAMU orders.
 rows=near_orders()+[r for r in all_orders() if 'SAMU FOUNDATION' in r['SUPPLIER'].upper()]
 for c in sorted({contract_key(r['CONTRACTNUMBER']) for r in rows}):
  if re.search(r'\d{3}',c):search('limsc-'+''.join(ch if ch.isalnum() else '-' for ch in c.lower())+'.json','"%s"'%c,True,50)
 (OUT/'manifest.json').write_text(json.dumps(dict(retrieved_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),records=manifest),indent=1))
 print('files',len(manifest))
if __name__=='__main__':main()
