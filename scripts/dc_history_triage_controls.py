"""Positive controls for bounded relationship-language screening; does not update public map."""
import json,re
from case_titles import key
from dc_history_triage import page_sources,hits
from dc_history_acquire import RAW,write,now
rs=json.loads((RAW/'bega/documents.json').read_text())['reports'];out=[]
for needle in ['0bfa2877e7603ce1', '96a2051e901a88cc', 'c4be8d26e6c692d9', '2f7d9f7316fe32c5', '9cf879060bafee63', 'ce4bc8723f8627ee', 'e279631d12c89572', '7b4a5a5f2596109d', '3db216cb391fe32f']:
 r=next(r for r in rs if key(r['url'])==needle);pages=[]
 for d in r['documents']:
  for n,t,k,_ in page_sources(d):
   z=[h for h in hits(t) if h['category']=='undisclosed_relationship']
   if z:pages.append({'pdf_page':n,'source_url':d['url']+f'#page={n}','text_basis':k,'matched_text':[h['matched_text'] for h in z]})
 out.append({'title':r['title'],'official_url':r['url'],'has_relationship_flag':bool(pages),'pages':pages});assert pages,r['title']
write(RAW/'triage-relationship-positive-controls.json',{'updated_at':now(),'scope':'Pattern sensitivity controls, not a finding review or public map refresh.','controls':out})
print([(r['title'],[p['pdf_page'] for p in r['pages']]) for r in out])
