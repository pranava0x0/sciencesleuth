import json, urllib.request, time
from pathlib import Path
out=Path('data/raw/met');out.mkdir(exist_ok=True)
ids=json.loads(Path('data/raw/met-search.json').read_text())['objectIDs'][:24]
for oid in ids:
 p=out/f'{oid}.json'
 if p.exists(): continue
 try:
  req=urllib.request.Request(f'https://collectionapi.metmuseum.org/public/collection/v1/objects/{oid}',headers={'User-Agent':'Mozilla/5.0'})
  b=urllib.request.urlopen(req,timeout=20).read();json.loads(b);p.write_bytes(b)
 except Exception as e: print(oid,str(e))
 time.sleep(.15)
print('Saved',len(list(out.glob('*.json'))),'of',len(ids))
