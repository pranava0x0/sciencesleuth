"""Extract native PDF text with a per-document cache; preserve failures and page counts."""
from pathlib import Path
import json,time,hashlib,datetime
from pypdf import PdfReader
R=Path('data/raw/new/history/dcps-solicitations'); seen=set();records=[]
while True:
 final=R/'documents.json'
 files=sorted(R.glob('*.pdf'))
 for p in files:
  if p.name in seen or time.time()-p.stat().st_mtime<5:continue
  out=p.with_suffix('.pages.json')
  try:
   if out.exists():pages=json.loads(out.read_text())
   else:
    pages=[x.extract_text() or '' for x in PdfReader(p).pages];out.write_text(json.dumps(pages,ensure_ascii=False))
   records.append({'file':str(p),'pages':len(pages),'low_text_pages':sum(len(t.strip())<120 for t in pages),'status':'extracted','sha256':hashlib.sha256(p.read_bytes()).hexdigest()})
  except Exception as e:records.append({'file':str(p),'status':'failed','error':str(e)})
  seen.add(p.name)
  if len(seen)%50==0:print('Extracted',len(seen),flush=True)
 if final.exists() and {p.name for p in R.glob('*.pdf')} <= seen:break
 time.sleep(10)
(R/'extraction.json').write_text(json.dumps({'finished_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'documents':records},indent=2))
print('Complete',len(records),sum(x.get('pages',0) for x in records),'pages',flush=True)
