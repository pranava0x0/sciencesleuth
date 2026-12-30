"""Acquire targeted 2014 BEGA meeting minutes for the case 1060-001 fine follow-up."""
import concurrent.futures,hashlib,html,json,re,urllib.parse
from pypdf import PdfReader
from dc_history_acquire import ROOT,RAW,get,write,now,clean
from dc_history_bega_scope import publication_attachments
import os
# Extra search terms, such as names in the case, come from the environment and are not kept here.
EXTRA=''.join('|'+x for x in os.environ.get('OAH_SEARCH_TERMS','').split('|') if x)
records=[]
for n in range(10):
 u='https://www.bega.dc.gov/publications?'+urllib.parse.urlencode({'type':1431,'keys':'2014','page':n});p=get(f'bega/oah-minutes-catalog-{n}.html',u);new=[]
 for chunk in re.split(r'<div class="views-row views-row-',p.read_text())[1:]:
  d=re.search(r'content="(\d{4}-\d\d-\d\d)T',chunk);a=re.search(r'<div class="views-field views-field-title-1">.*?<a[^>]+href="([^"]+)"[^>]*>(.*?)</a>',chunk,re.S)
  if d and a:new.append({'title':clean(a[2]),'date':d[1],'url':urllib.parse.urljoin(u,html.unescape(a[1])),'attachments':publication_attachments(chunk,u,'views-field-field-attachment')})
 records.extend(new)
 if not new:break
print('Targeted minutes',len(records),flush=True)
def fetch(r):
 r=dict(r);r['documents']=[]
 for u in r['attachments']:
  if not '.pdf' in u.lower():continue
  h=hashlib.sha256(u.encode()).hexdigest()[:16];p=get('bega/minutes-'+h+'.pdf',u);ps=[page.extract_text() or '' for page in PdfReader(p).pages];write(p.with_suffix('.pages.json'),ps);r['documents'].append({'url':u,'raw_file':str(p.relative_to(ROOT)),'text_file':str(p.with_suffix('.pages.json').relative_to(ROOT)),'pages':len(ps),'sha256':hashlib.sha256(p.read_bytes()).hexdigest()})
  for i,s in enumerate(ps):
   if re.search(r'1060.?001'+EXTRA,s,re.I):print('HIT',r['title'],'PDF page',i+1,s,flush=True)
 return r
with concurrent.futures.ThreadPoolExecutor(max_workers=4) as ex:results=list(ex.map(fetch,records))
write(RAW/'bega/oah-targeted-minutes.json',{'updated_at':now(),'records':results,'limitation':'Targeted2014 keyword query only; not a full meeting-minutes inventory.'})
