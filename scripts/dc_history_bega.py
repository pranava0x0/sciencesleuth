"""Enumerate historical BEGA report, adjudication and advice catalogs separately.
Keeps publication dates, attached source files, hashes, extraction coverage and gaps.
Does not index individual financial disclosures, lobbyist forms or private support data.
"""
import concurrent.futures,hashlib,html,json,re,urllib.parse
from pathlib import Path
from pypdf import PdfReader
from dc_history_bega_scope import publication_attachments
from dc_history_acquire import ROOT,RAW,get,write,now,clean
B=RAW/'bega';B.mkdir(exist_ok=True)
TYPES={'reports':1416,'audit-reports':1396,'agency-open-government-reports':1391,'decisions':206,'orders':1421,'dispositions':1461,'advisory-opinions':1481}
def attached(s,base):
 return list(dict.fromkeys(urllib.parse.urljoin(base,html.unescape(u)) for u in re.findall(r'href=["\']([^"\']+\.(?:pdf|xlsx?|docx?)(?:[?#][^"\']*)?)["\']',s,re.I)))
def catalog(family):
 rows={};pages=[];seen=set()
 for n in range(200):
  u=f'https://www.bega.dc.gov/publications?type={TYPES[family]}&page={n}';p=get(f'bega/catalog-{family}-{n:03d}.html',u);s=p.read_text();new=[]
  for chunk in re.split(r'<div class="views-row views-row-',s)[1:]:
   d=re.search(r'content="(\d{4}-\d\d-\d\d)T',chunk);t=re.search(r'<div class="views-field views-field-title-1">.*?<a[^>]+href="([^"]+)"[^>]*>(.*?)</a>',chunk,re.S)
   if d and t:new.append({'title':clean(t[2]),'date':d[1],'url':urllib.parse.urljoin(u,html.unescape(t[1])),'family':'bega-'+family,'publisher':'DC Board of Ethics and Government Accountability','catalog_url':u,'attachment_urls':publication_attachments(chunk,u,'views-field-field-attachment')})
  keys=tuple(r['url'] for r in new);repeated=keys in seen if keys else False;seen.add(keys);pages.append({'url':u,'page':n,'rows':len(new),'repeated_page':repeated,'raw_file':str(p.relative_to(ROOT))})
  for r in new:rows[r['url']]=r
  if not new or repeated:break
 print(family,len(rows),'records',len(pages),'pages',flush=True)
 return {'family':family,'pages':pages,'records':list(rows.values()),'pagination_terminal_observed':not new or repeated}
def acquire(r):
 out=dict(r);out['documents']=[];out['attachment_errors']=[]
 try:
  h=hashlib.sha256(r['url'].encode()).hexdigest()[:16]
  if re.search(r'\.pdf(?:$|[?#])',r['url'],re.I):urls=list(dict.fromkeys([r['url']]+r['attachment_urls']))
  else:
   p=get('bega/page-'+h+'.html',r['url']);urls=publication_attachments(p.read_text(),r['url']);out['excluded_nonpublication_document_urls']=[u for u in attached(p.read_text(),r['url']) if u not in urls]
  for u in urls:
   try:
    h=hashlib.sha256(u.encode()).hexdigest()[:16];suffix=Path(urllib.parse.urlparse(u).path).suffix.lower();old=ROOT/'data/raw/new'/('dc-report-'+h+suffix);p=old if old.exists() else get('bega/document-'+h+suffix,u);body=p.read_bytes();d={'url':u,'raw_file':str(p.relative_to(ROOT)),'sha256':hashlib.sha256(body).hexdigest(),'bytes':len(body),'format':suffix.lstrip('.')}
    if suffix=='.pdf':
     assert body.startswith(b'%PDF'),f'not PDF {u}';textpath=B/('document-'+h+'.pages.json')
     if textpath.exists():pages=json.loads(textpath.read_text())
     else:pages=[page.extract_text() or '' for page in PdfReader(p).pages];write(textpath,pages)
     d.update(pages=len(pages),native_text_pages=sum(len(re.sub(r'\s+','',s))>=60 for s in pages),text_file=str(textpath.relative_to(ROOT)))
    out['documents'].append(d)
   except Exception as e:out['attachment_errors'].append({'url':u,'error':str(e)})
  out['status']='downloaded with gaps' if out['documents'] and out['attachment_errors'] else 'downloaded' if out['documents'] else 'no attachment acquired'
 except Exception as e:out.update(status='landing page failed',error=str(e))
 return out

def main():
 with concurrent.futures.ThreadPoolExecutor(max_workers=4) as ex:cats=list(ex.map(catalog,TYPES))
 rows={}
 for c in cats:
  for r in c['records']:
   if r['url'] in rows:rows[r['url']].setdefault('additional_families',[]).append(r['family'])
   else:rows[r['url']]=r
 write(B/'catalogs.json',{'updated_at':now(),'catalogs':cats,'reports':list(rows.values()),'limitations':['These seven selected publication types cover reports, decisions, orders, dispositions and advisory opinions. Other BEGA publication types and historical Office of Campaign Finance records are not included.','Some ethics matters may appear only in meeting minutes or older web archives.']})
 results=[]
 with concurrent.futures.ThreadPoolExecutor(max_workers=4) as ex:
  for i,r in enumerate(ex.map(acquire,rows.values())):
   results.append(r)
   if i%10==0:write(B/'documents.json',{'updated_at':now(),'expected_catalog_records':len(rows),'reports':results});print(i+1,'/',len(rows),r['status'],flush=True)
 write(B/'documents.json',{'updated_at':now(),'expected_catalog_records':len(rows),'reports':results});print('BEGA complete',len(rows),flush=True)
if __name__=='__main__':main()
