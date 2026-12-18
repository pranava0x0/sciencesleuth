"""Retrieve bounded EPA/NASA FY2025 transaction exports; inspect actual CSV schema."""
import csv,io,json,urllib.request,zipfile,hashlib
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'data/raw/new/federal';OUT.mkdir(parents=True,exist_ok=True)
def get(url):return urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'Mozilla/5.0'}),timeout=90).read()
for reqfile in sorted(OUT.glob('*_transaction_download.json')):
 slug=reqfile.name[:-len('_transaction_download.json')]
 request=json.loads(reqfile.read_text());status=json.loads(get(request['status_url']));(OUT/f'{slug}_transaction_status.json').write_text(json.dumps(status,indent=2));print(slug,status,flush=True)
 if status.get('status')!='finished':continue
 path=OUT/f'{slug}_transactions.zip'
 if not path.exists():path.write_bytes(get(request['file_url']))
 z=zipfile.ZipFile(path);summary=[]
 for name in z.namelist():
  if not name.endswith('.csv'):continue
  with z.open(name) as f:
   reader=csv.DictReader(io.TextIOWrapper(f,encoding='utf-8-sig'));fields=reader.fieldnames;count=0;examples=[]
   for r in reader:
    count+=1
    if len(examples)<2:examples.append(r)
   summary.append({'file':name,'rows':count,'columns':fields,'examples':examples})
 d={'source':request['file_url'],'request':request['download_request'],'sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'files':summary};(OUT/f'{slug}_transaction_schema.json').write_text(json.dumps(d,indent=2));print(slug,[(s['file'],s['rows'],len(s['columns'])) for s in summary],flush=True)
 for s in summary:print('Relevant columns:',[c for c in s['columns'] if any(k in c for k in ['compete','solicit','office','reason','offer','description'])],flush=True)
