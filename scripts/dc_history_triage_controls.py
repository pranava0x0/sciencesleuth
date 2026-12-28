"""Positive controls for bounded relationship-language screening; does not update public map."""
import json,re
from dc_history_triage import page_sources,hits
from dc_history_acquire import RAW,write,now
rs=json.loads((RAW/'bega/documents.json').read_text())['reports'];out=[]
for needle in ['Stinson Negotiated','Dobson - Negotiated','Walker Disposition','Tyson Disposition','Deboer Final','In re R.Owens','In re C. Garris','N. Tourinho','C. Troxler']:
 r=next(r for r in rs if needle.lower() in r['title'].lower());pages=[]
 for d in r['documents']:
  for n,t,k,_ in page_sources(d):
   z=[h for h in hits(t) if h['category']=='undisclosed_relationship']
   if z:pages.append({'pdf_page':n,'source_url':d['url']+f'#page={n}','text_basis':k,'matched_text':[h['matched_text'] for h in z]})
 out.append({'title':r['title'],'official_url':r['url'],'has_relationship_flag':bool(pages),'pages':pages});assert pages,r['title']
write(RAW/'triage-relationship-positive-controls.json',{'updated_at':now(),'scope':'Pattern sensitivity controls, not a finding review or public map refresh.','controls':out})
print([(r['title'],[p['pdf_page'] for p in r['pages']]) for r in out])
