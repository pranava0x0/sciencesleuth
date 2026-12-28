"""Extract every downloaded report; keep text local and publish coverage only."""
import json,logging,re,concurrent.futures,hashlib
from pathlib import Path
from pypdf import PdfReader
import pypdfium2 as pdfium
logging.disable(logging.CRITICAL)
ROOT=Path(__file__).resolve().parents[1];RAW=ROOT/'data/raw/new';OUT=ROOT/'docs/data'
TERMS={'payments':r'overpay\w*|duplicate payment\w*|unsupported (?:cost\w*|payment\w*|expenditure\w*)|unallowable cost\w*','relationships':r'conflict[s]? of interest|related.part(?:y|ies)|kickback\w*|briber\w*|nepotis\w*','procurement':r'split(?:ting)? purchas\w*|retroactive approval|unauthori[sz]ed (?:commitment\w*|purchase\w*)|bid.rig\w*|sole.source','controls':r'material weakness\w*|significant deficien\w*|missing documentation|lack of oversight|improper payment\w*'}
def extract(r):
 if not r.get('raw_file'):return r
 path=RAW/r['raw_file'];out=path.with_suffix('.pages.json')
 try:
  if out.exists():pages=json.loads(out.read_text())
  else:
   try:pages=[p.extract_text() or '' for p in PdfReader(path).pages]
   except Exception:
    doc=pdfium.PdfDocument(path);pages=[]
    for page in doc:
     textpage=page.get_textpage();pages.append(textpage.get_text_range());textpage.close();page.close()
    doc.close()
   out.write_text(json.dumps(pages))
  native_count=sum(len(re.sub(r'\s+','',s))>=60 for s in pages)
  ocr_path=path.with_suffix('.ocr.json');ocr=json.loads(ocr_path.read_text()) if ocr_path.exists() else {}
  low=[i for i,s in enumerate(pages) if len(re.sub(r'\s+','',s))<60]
  remaining=[i+1 for i in low if str(i) not in ocr]
  empty=[i+1 for i in low if str(i) in ocr and not ocr[str(i)].strip()]
  merged=[ocr.get(str(i),s) if i in low else s for i,s in enumerate(pages)]
  count=sum(len(re.sub(r'\s+','',s))>=60 for s in merged)
  hits={k:[i+1 for i,s in enumerate(merged) if re.search(v,s,re.I)] for k,v in TERMS.items()}
  r.update(pages=len(pages),native_text_pages=native_count,pages_with_text=count,ocr_pages=len(low)-len(remaining),ocr_empty_pages=empty,unprocessed_pages=remaining,review='text screened; image pages remain' if remaining else 'text and OCR screened' if low else 'text screened',screen_hits=hits)
  r.pop('error',None)
 except Exception as e:r.update(review='extraction failed',error=str(e))
 return r
if __name__=='__main__':
 path=OUT/'dc-report-inventory.json';d=json.loads(path.read_text());rows=d['reports'];results=[]
 with concurrent.futures.ProcessPoolExecutor(max_workers=4) as ex:
  for i,r in enumerate(ex.map(extract,rows)):
   results.append(r)
   if i%15==0:print('Extracted',i+1,'/',len(rows),r.get('pages'),flush=True)
 d['reports']=results;d['screen_patterns']=TERMS
 path.write_text(json.dumps(d,indent=2)+'\n')
 print('Total PDF pages',sum(r.get('pages',0) for r in results),'with text',sum(r.get('pages_with_text',0) for r in results),flush=True)
