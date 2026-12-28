"""Index already acquired contract attachments for the unresolved small-order leads."""
from pathlib import Path
from pypdf import PdfReader
import json,re
P=Path('data/raw/new/history/small-order-terms');m=json.loads((P/'Bayne-LLC-manifest.json').read_text());out=[]
pattern=re.compile(r'Kramer|GAGA-2023-P-0115|classroom|curriculum|instructional|competitive|competition|quotation|proposals? received|bids? received|not competed|sole source',re.I)
for r in m:
 for d in r['documents']:
  p=Path(d['file']);fp=p.with_suffix('.pages.json')
  if not fp.exists():
   try:fp.write_text(json.dumps([x.extract_text() or '' for x in PdfReader(p).pages]))
   except Exception as e:out.append(dict(file=str(p),error=str(e)));continue
  pages=json.loads(fp.read_text());hits=[]
  for i,t in enumerate(pages):
   for mt in pattern.finditer(t):hits.append(dict(page=i+1,term=mt[0],text=re.sub(r'\s+',' ',t[max(0,mt.start()-170):mt.end()+550])))
  out.append(dict(contract=r['search']['contractNumber'],title=r['search'].get('contractTitle'),file=str(p),pages=len(pages),lowtext_pages=[i+1 for i,t in enumerate(pages) if len(t.strip())<80],hits=hits))
(P/'attachment-index.json').write_text(json.dumps(out,indent=2));print(len(out),'documents',sum(r.get('pages',0) for r in out),'pages',sum(len(r.get('lowtext_pages',[])) for r in out),'low-text pages')
for r in out:
 for h in r.get('hits',[]):
  if h['term'].lower() in ['kramer','gaga-2023-p-0115','classroom','curriculum','instructional']:print(r['contract'],r['file'],h['page'],h['text'][:450])
