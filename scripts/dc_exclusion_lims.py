"""Bounded exact/vendor searches of Council LIMS for exclusion-date candidates."""
import json,copy,urllib.request,hashlib,concurrent.futures
from pathlib import Path
P=Path('data/raw/new/history/exclusions');model=json.loads(Path('data/raw/new/contract-depth/lims-search-model.json').read_text())
queries=[('C19758',True),('C12714',True),('DCKA-2018-C-2021',True),('GAGA-2019-C-0050',True),('GAGA-2021-C-0015',True),('New Beginnings',False),('Motir',False),('CloudAI',False),('Rome Charters',False)]
def go(q):
 term,doc=q;slug=term.replace(' ','-');p=P/f'lims-{slug}-{doc}.json';payload=copy.deepcopy(model);payload.pop('masterData',None);payload['searchString']='"'+term+'"';payload['documentSearch']=doc;payload['pagination']['pageSize']=1000
 if not p.exists():
  req=urllib.request.Request('https://lims.dccouncil.gov/api/Search/SearchResult',data=json.dumps(payload).encode(),headers={'User-Agent':'Mozilla/5.0','Content-Type':'application/json'});p.write_bytes(urllib.request.urlopen(req,timeout=90).read())
 data=json.loads(p.read_text());return term,doc,data.get('pagination'),data.get('searchResults')
with concurrent.futures.ThreadPoolExecutor(max_workers=2) as ex:
 for term,doc,pag,res in ex.map(go,queries):
  print(term,doc,pag,flush=True)
  if res:print(str(res)[:1400],flush=True)
