"""Finish available low-native/mixed/garbled pages of 2022–25 BEGA dispositions/orders.
Uses isolated priority OCR sidecars, preserving background outputs and native extraction.
Inventory records machine text coverage; no manual-review claim or inference from OCR absence.
"""
import os
os.environ['OMP_NUM_THREADS']='2'
import argparse,json,re,time
from pathlib import Path
import numpy as np,pypdfium2 as pdfium
from rapidocr_onnxruntime import RapidOCR
from dc_history_acquire import ROOT,RAW,write,now

def targets():
 records=json.loads((RAW/'bega/documents.json').read_text())['reports'];out=[]
 for r in records:
  if not '2022'<=str(r.get('date',''))[:4]<='2025':continue
  labels=' '.join([r['title']]+[d.get('url','') for d in r.get('documents',[])])
  if r.get('family') not in ('bega-dispositions','bega-orders'):continue
  if r.get('family')!='bega-dispositions' and not re.search(r'final|decision|dismissal|ministerial|minsterial|fine.?order',labels,re.I):continue
  if re.search(r'schedul|notice.of.hearing|stay.request|motion',r['title'],re.I):continue
  out.append(r)
 return out

def main():
 p=argparse.ArgumentParser();p.add_argument('--inventory-only',action='store_true');p.add_argument('--max-seconds',type=int,default=7200);a=p.parse_args();start=time.monotonic();mixed=json.loads((RAW/'mixed-image-pages.json').read_text()).get('documents',{});rows=targets();errors={};new=0;cache={};engine=None
 def inspect(d):
  path=ROOT/d['raw_file'];native=json.loads((ROOT/d['text_file']).read_text());ocr={}
  for f in [path.with_suffix('.ocr.json'),RAW/(path.stem+'.ocr.json'),path.with_suffix('.priority.ocr.json'),RAW/(path.stem+'.priority.ocr.json')]:
   if f.exists():ocr.update(json.loads(f.read_text()))
  low=[i for i,t in enumerate(native) if len(re.sub(r'\s','',t))<60];garbled=[]
  for i,t in enumerate(native):
   control=sum(ord(c)<32 and c not in '\n\r\t' for c in t)
   if (control>=5 and control/max(len(t),1)>.015) or t.count('\ufffd')>=3:garbled.append(i)
  needed=sorted(set(low+mixed.get(d['sha256'],{}).get('page_indices',[])+garbled));pending=[i for i in needed if str(i) not in ocr]
  return path,native,ocr,needed,pending,garbled
 def checkpoint():
  entries=[];unique={}
  for r in rows:
   docs=[]
   for d in r.get('documents',[]):
    if d.get('format')!='pdf':continue
    try:
     path,native,ocr,needed,pending,garbled=inspect(d);item={'raw_file':d['raw_file'],'source_url':d['url'],'sha256':d['sha256'],'pdf_pages':len(native),'native_text_pages_by_character_threshold':sum(len(re.sub(r'\s','',t))>=60 for t in native),'pages_needing_ocr_by_heuristics':len(needed),'garbled_native_candidates':[i+1 for i in garbled],'ocr_pages_available':len(ocr),'pending_pdf_pages':[i+1 for i in pending],'status':'Heuristic OCR queue complete; not manual review' if not pending else 'OCR pending'};docs.append(item);unique.setdefault(d['sha256'],item)
    except Exception as e:docs.append({'raw_file':d.get('raw_file'),'status':'coverage inspection failure','error':str(e)})
   entries.append({'title':r['title'],'catalog_date':r['date'],'official_url':r['url'],'family':r['family'],'documents':docs,'attachment_errors':r.get('attachment_errors',[])})
  write(RAW/'bega/priority-2022-25-status.json',{'updated_at':now(),'timezone':'America/New_York','scope':'Catalog-dated 2022–25 negotiated dispositions and final/dismissal/ministerial orders; excludes notices/procedural scheduling. Catalog date is not necessarily execution date.','coverage_rule':'OCR queue = native <60 nonspace characters OR mixed image/body heuristic OR >=5 non-newline/tab control characters constituting >1.5% text or >=3 replacement characters. Other extraction defects may remain.','counts':{'catalog_entries':len(entries),'distinct_pdf_hashes':len(unique),'physical_pages_by_unique_hash':sum(d['pdf_pages'] for d in unique.values()),'distinct_pages_needing_ocr_by_heuristics':sum(d['pages_needing_ocr_by_heuristics'] for d in unique.values()),'pending_pages':sum(len(d['pending_pdf_pages']) for d in unique.values()),'entries_with_pending_pages':sum(any(d.get('pending_pdf_pages') for d in r['documents']) for r in entries),'new_ocr_pages_this_run':new,'errors':len(errors)},'errors':errors,'records':entries,'review_status':'Machine acquisition/text coverage only; no manual review asserted.'})
 checkpoint()
 if a.inventory_only:print(json.loads((RAW/'bega/priority-2022-25-status.json').read_text())['counts']);return
 for r in sorted(rows,key=lambda r:r['date'],reverse=True):
  for d in r.get('documents',[]):
   if d.get('format')!='pdf' or d['sha256'] in cache:continue
   cache[d['sha256']]=1
   try:
    path,native,ocr,needed,pending,garbled=inspect(d)
    if not pending:continue
    if engine is None:engine=RapidOCR(intra_op_num_threads=2,inter_op_num_threads=1)
    pdf=pdfium.PdfDocument(path);out=path.with_suffix('.priority.ocr.json');prior=json.loads(out.read_text()) if out.exists() else {}
    for i in pending:
     if time.monotonic()-start>=a.max_seconds:checkpoint();print('Time cap reached; page checkpoints retained',flush=True);return
     page=pdf[i];im=np.asarray(page.render(scale=1.7).to_pil().convert('RGB'));page.close();lines,_=engine(im);prior[str(i)]='\n'.join(x[1] for x in (lines or []));write(out,prior);new+=1;checkpoint();print('Priority BEGA',r['date'],r['title'],'page',i+1,'/',len(native),flush=True)
    pdf.close()
   except Exception as e:errors[d['sha256']]={'raw_file':d['raw_file'],'error':str(e)};checkpoint()
 checkpoint();print('Focused BEGA pass complete',json.loads((RAW/'bega/priority-2022-25-status.json').read_text())['counts'],flush=True)
if __name__=='__main__':main()
