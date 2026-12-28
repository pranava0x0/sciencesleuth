"""Find scanned body images underneath native headers; isolated, reproducible sidecar.
A candidate has an image covering >=35% of page and <1200 nonspace native chars.
This heuristic queues OCR; it does not determine whether a page was reviewed.
"""
import json,re
from pathlib import Path
import fitz
from dc_history_acquire import ROOT,RAW,write,now

def main():
 records=[]
 for name in ['report-documents.json','bega/documents.json','bega/annual-supplement.json']:
  p=RAW/name
  if p.exists():records.extend(json.loads(p.read_text()).get('reports',[]))
 if (RAW/'legacy-oig/documents.json').exists():
  z=json.loads((RAW/'legacy-oig/documents.json').read_text());records.extend({'documents':[d]} for d in z['documents'] if d['status'].startswith('downloaded') and d.get('text_file'))
 unique={}
 for r in records:
  for d in r.get('documents',[]):
   if d.get('raw_file','').endswith('.pdf') and d.get('text_file'):unique.setdefault(d['sha256'],d)
 cache=RAW/'mixed-image-pages.json';prior=json.loads(cache.read_text()).get('documents',{}) if cache.exists() else {};errors={}
 def checkpoint():write(cache,{'updated_at':now(),'timezone':'America/New_York','rule':'max embedded image area >=0.35 of page AND native nonspace characters <1200; excludes pages already below60 native chars','documents':prior,'errors':errors,'counts':{'distinct_documents_inspected':len(prior),'documents_with_mixed_candidates':sum(bool(x['page_indices']) for x in prior.values()),'mixed_page_candidates':sum(len(x['page_indices']) for x in prior.values())}})
 for n,(h,d) in enumerate(unique.items()):
  if h in prior:continue
  try:
   native=json.loads((ROOT/d['text_file']).read_text());doc=fitz.open(ROOT/d['raw_file']);hits=[]
   for i,page in enumerate(doc):
    text=native[i] if i<len(native) else '';text=text.get('text','') if isinstance(text,dict) else text
    chars=len(re.sub(r'\s','',text))
    if not 60<=chars<1200:continue
    fraction=max([max(0,(fitz.Rect(x['bbox']) & page.rect).get_area())/page.rect.get_area() for x in page.get_image_info()] or [0])
    if fraction>=0.35:hits.append({'page_index':i,'pdf_page':i+1,'native_nonspace_characters':chars,'largest_image_area_fraction':round(fraction,4)})
   doc.close();prior[h]={'raw_file':d['raw_file'],'page_indices':[x['page_index'] for x in hits],'candidates':hits}
  except Exception as e:errors[h]={'raw_file':d['raw_file'],'error':str(e)}
  if n%50==0:checkpoint();print('Inspected',n+1,'/',len(unique),flush=True)
 checkpoint();print(json.loads(cache.read_text())['counts'])
if __name__=='__main__':main()
