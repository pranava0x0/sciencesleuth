"""Acquire original contracts and later ethics enforcement status for the overlapping-jobs case."""
from pathlib import Path
import concurrent.futures,hashlib,json,sys,urllib.parse
sys.path.insert(0,str(Path(__file__).parent));from fetch_cases import fetch
P=Path('data/raw/new/history/overlapping-jobs');P.mkdir(exist_ok=True)
S=[('bega-2026-oversight','https://dccouncil.gov/wp-content/uploads/2026/02/Binder1.pdf'),('cjcc-2023-oversight','https://dccouncil.gov/wp-content/uploads/2023/02/CJCC-Responses-to-Performance-Oversight-Pre-Hearing-Questions-FY22-FY23-to-date.pdf'),('cjcc-2025-oversight','https://dccouncil.gov/wp-content/uploads/2025/02/CJCC-Responses-to-FY24-25-Oversight-Pre-Hearing-Questions-with-Attachments.pdf')]
def get(s):
 name,url=s;p=P/(name+'.pdf')
 if not p.exists():p.write_bytes(fetch(url))
 (P/(name+'.source.json')).write_text(json.dumps(dict(url=url,sha256=hashlib.sha256(p.read_bytes()).hexdigest()),indent=2)+'\n');return name,p.stat().st_size

def contract(number):
 u='https://contracts.ocp.dc.gov/api/contracts/search';p=P/(number+'-search.json');payload={'FilterBy':[{'name':'ContractNumber','value':number}],'OrderBy':[]}
 if not p.exists():p.write_bytes(fetch(u,payload))
 rs=json.loads(p.read_text())['results'];man=[]
 for i,r in enumerate(rs):
  if r['contractNumber']!=number:continue
  du='https://contracts.ocp.dc.gov/api/contracts/details?id='+urllib.parse.quote(r['id'],safe='');dp=P/(number+f'-detail-{i}.json')
  if not dp.exists():dp.write_bytes(fetch(du))
  d=json.loads(dp.read_text());rec=dict(search=r,details=d,documents=[])
  for j,doc in enumerate(d.get('documents',[])):
   url='https://contracts.ocp.dc.gov/contracts/attachments/'+urllib.parse.quote(doc['id'],safe='');fp=P/(number+f'-{i}-{j}.pdf')
   if not fp.exists():fp.write_bytes(fetch(url))
   rec['documents'].append(dict(file=str(fp),url=url,metadata=doc,sha256=hashlib.sha256(fp.read_bytes()).hexdigest()))
  man.append(rec)
 (P/(number+'-manifest.json')).write_text(json.dumps(man,indent=2)+'\n');return number,len(man),sum(len(r['documents']) for r in man)
with concurrent.futures.ThreadPoolExecutor(max_workers=3) as ex:
 for r in ex.map(get,S):print(r,flush=True)
 for r in ex.map(contract,['CW49922','CW89609']):print(r,flush=True)

# Preserve the exact CJCC PO selection from the full public payment snapshot.
pay_source=P.parent/"streetcar-payments-by-contract.json"
if pay_source.exists():
 selected={"PO621147","PO634251","PO641024","PO641684","PO651632","PO662237","PO674699","PO685782","PO698387"}
 rows=json.loads(pay_source.read_text())["results"]
 (P/"payments.json").write_text(json.dumps([r for r in rows if r.get("poNumber") in selected],indent=2)+"\n")
