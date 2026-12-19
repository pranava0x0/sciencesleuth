"""Incremental OCR for every historical report's low-native-text pages.
Run with .venv-ocr/bin/python; resumes per-page checkpoints every five pages.
Never changes existing contemporary OCR files. Dynamic report inventory permits
acquisition and OCR to proceed concurrently; source PDFs remain immutable.
"""
import os
os.environ['OMP_NUM_THREADS']='2'
import argparse,hashlib,json,re,time
from pathlib import Path
import numpy as np
import pypdfium2 as pdfium
from rapidocr_onnxruntime import RapidOCR
from dc_history_acquire import ROOT,RAW,write,now
from dc_history_text_quality import garbled_native
PRIORITY=re.compile(r'procure|contract|conflict|ethic|fraud|divert|unauthor|irregular',re.I)
def jobs():
 path=RAW/'report-documents.json'
 if not path.exists():return [],False
 d=json.loads(path.read_text());seen={};records=list(d['reports']);acquisition_done=len(d['reports'])>=d['expected_catalog_records']
 for extra in ['bega/documents.json','bega/annual-supplement.json']:
  if (RAW/extra).exists():records.extend(json.loads((RAW/extra).read_text()).get('reports',[]))
 legacy=RAW/'legacy-oig/documents.json'
 if legacy.exists():
  z=json.loads(legacy.read_text());acquisition_done=acquisition_done and z['processed_urls']>=z['expected_canonical_original_urls']
  records.extend({'title':x.get('source_filename','Archived OIG PDF'),'date':'','url':x.get('actual_archive_url',x['archive_url']),'family':'archived-oig','documents':[x]} for x in z['documents'] if x['status'].startswith('downloaded'))
 for r in records:
  for doc in r.get('documents',[]):
   if not doc.get('text_file') or not doc.get('raw_file','').endswith('.pdf'):continue
   h=doc['sha256'];key=(not bool(PRIORITY.search(r['title']) or r.get('family','').startswith('bega-')),r.get('date') or '')
   if h not in seen or key<seen[h]['sort']:seen[h]={'document':doc,'report_url':r['url'],'title':r['title'],'sort':key}
 return sorted(seen.values(),key=lambda x:x['sort']),acquisition_done
def main():
 p=argparse.ArgumentParser();p.add_argument('--max-seconds',type=int,default=28800);p.add_argument('--shard-index',type=int,default=0);p.add_argument('--shard-count',type=int,default=1);a=p.parse_args();assert 0<=a.shard_index<a.shard_count;start=time.monotonic();engine=RapidOCR(intra_op_num_threads=2,inter_op_num_threads=1);finished={};errors={};totalnew=0
 statuspath=RAW/(f'ocr-status-shard{a.shard_index}.json' if a.shard_count>1 else 'ocr-status.json')
 def checkpoint():write(statuspath,{'updated_at':now(),'new_pages_this_run':totalnew,'documents':finished,'errors':errors,'elapsed_seconds':round(time.monotonic()-start,1)})
 while time.monotonic()-start<a.max_seconds:
  queue,acquisition_done=jobs();queue=[job for job in queue if int(job['document']['sha256'][:8],16)%a.shard_count==a.shard_index];pending=0
  for job in queue:
   doc=job['document'];key=doc['sha256']
   if key in finished or key in errors:continue
   path=ROOT/doc['raw_file'];out=RAW/(path.stem+'.ocr.json');native=json.loads((ROOT/doc['text_file']).read_text());low=[i for i,s in enumerate(native) if len(re.sub(r'\s+','',s))<60 or garbled_native(s)]
   mixed=json.loads((RAW/'mixed-image-pages.json').read_text()).get('documents',{}).get(key,{}).get('page_indices',[]) if (RAW/'mixed-image-pages.json').exists() else []
   low=sorted(set(low+mixed))
   prior={}
   # Contemporary OCR is read only; its results may be copied into isolated cache.
   for candidate in [path.with_suffix('.ocr.json'),out,path.with_suffix('.priority.ocr.json'),RAW/(path.stem+'.priority.ocr.json')]:
    if candidate.exists():prior.update(json.loads(candidate.read_text()))
   pending+=1
   try:
    pdf=pdfium.PdfDocument(path)
    for i in low:
     if str(i) in prior:continue
     if time.monotonic()-start>=a.max_seconds:write(out,prior);checkpoint();print('Time limit reached; resumed checkpoints retained',flush=True);return
     page=pdf[i];im=page.render(scale=1.6).to_pil().convert('RGB');array=np.asarray(im);page.close()
     if np.mean(np.min(array,axis=2)<200)<0.00015:text=''
     else:
      lines,_=engine(array);text='\n'.join(x[1] for x in (lines or []))
     prior[str(i)]=text;totalnew+=1
     if totalnew%5==0:write(out,prior);checkpoint()
     if totalnew%10==0:print('OCR pages',totalnew,'current PDF',path.name,'page',i+1,'/',len(native),flush=True)
    pdf.close()
    if low:write(out,prior)
    finished[key]={'raw_file':doc['raw_file'],'ocr_file':str(out.relative_to(ROOT)) if low else None,'total_pages':len(native),'native_text_pages':len(native)-len(low),'ocr_pages':len(low),'unprocessed_low_text_pages':[i+1 for i in low if str(i) not in prior]}
    checkpoint()
   except Exception as e:errors[key]={'raw_file':doc['raw_file'],'error':str(e)};write(out,prior);checkpoint()
  if acquisition_done:break
  if not pending:time.sleep(20)
 checkpoint();print('OCR pass completed',len(finished),'documents;',totalnew,'new pages;',len(errors),'errors',flush=True)
if __name__=='__main__':main()
