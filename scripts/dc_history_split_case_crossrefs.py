"""Find available-text cross-references for identified splitting cases; leads only."""
import json,re
from dc_history_acquire import ROOT,RAW,write,now
from dc_history_triage import page_sources
from dc_history_ocr_all import jobs
patterns={'dhs2021':r'21\s*[-–]\s*0?0708|18,?938|return[ -]?to[ -]?work\s+(?:swag|promotional)', 'cfsa_jones':r'Jones\s*(?:and|&)\s*Associates|CFSA\s*[-–]?\s*04\s*[-–]?\s*C\s*[-–]?\s*0350', 'dcps2003':r'Mismanagement,?\s*Noncompliance,?\s*and\s*Ineffective\s*Internal\s*Controls\s*Exposed\s*School|2003[^.]{0,100}purchase\s*card|purchase\s*card[^.]{0,100}2003'};rx={k:re.compile(v,re.I) for k,v in patterns.items()};out=[]
queue,_=jobs()
for job in queue:
 d=job['document'];e=[]
 for n,t,k,_ in page_sources(d):
  normal=re.sub(r'\s+',' ',t)
  for case,r in rx.items():
   m=r.search(normal)
   if m:e.append({'case':case,'pdf_page':n,'text_basis':k,'snippet':normal[max(0,m.start()-180):m.end()+700]})
 if e:out.append({'title':job['title'],'official_url':job['report_url'],'raw_file':d['raw_file'],'url':d.get('url',d.get('actual_archive_url')),'evidence':e})
write(RAW/'splitting/available-text-crossrefs.json',{'updated_at':now(),'scope':'Available native/OCR text only; machine cross-references, not adjudicated case links or complete negative search.','reports':out});print('Cross-reference reports',len(out))
for r in out:print(r['title'],r['raw_file'],[(x['case'],x['pdf_page']) for x in r['evidence']])
