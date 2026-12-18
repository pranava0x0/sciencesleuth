"""Resolve historical report documents and download/source-hash every linked PDF.
All writes isolated from current published inventory. Cached contemporary PDFs reused.
"""
import concurrent.futures,hashlib,json,re,html,urllib.parse,sys
from pathlib import Path
from dc_history_acquire import ROOT,RAW,get,write,now,clean
from pypdf import PdfReader

def process(row):
 r={k:v for k,v in row.items() if k!='content_html'}
 try:
  urls=[]
  if re.search(r'\.pdf(?:$|[?#])',r['url'],re.I):urls=[r['url']]
  else:
   p=get('report-page-'+hashlib.sha256(r['url'].encode()).hexdigest()[:16]+'.html',r['url']);s=p.read_text();r['page_raw_file']=str(p.relative_to(ROOT))
   # The Auditor uses "Published:" followed by a cover/publication date.
   text=clean(s);m=re.search(r'Published:?\s*([A-Za-z]+ \d{1,2}, \d{4})',text)
   if m:
    from datetime import datetime
    r['page_publication_date']=datetime.strptime(m[1],'%B %d, %Y').strftime('%Y-%m-%d')
   r['invalid_catalog_date']=not ('1900'<=r['date'][:4]<='2026')
   urls=list(dict.fromkeys(urllib.parse.urljoin(r['url'],html.unescape(u)) for u in re.findall(r'(?:href|src)=["\']([^"\']+\.pdf(?:[?#][^"\']*)?)["\']',s,re.I)))
  r['documents']=[]
  for u in urls:
   try:
    h=hashlib.sha256(u.encode()).hexdigest()[:16];p=ROOT/'data/raw/new'/('dc-report-'+h+'.pdf')
    if not p.exists():p=get('report-'+h+'.pdf',u)
    data=p.read_bytes();assert data.startswith(b'%PDF'),f'not PDF {u}'
    doc={'url':u,'raw_file':str(p.relative_to(ROOT)),'sha256':hashlib.sha256(data).hexdigest(),'bytes':len(data)}
    try:
     out=RAW/('report-'+h+'.pages.json')
     if out.exists():pages=json.loads(out.read_text())
     else:pages=[page.extract_text() or '' for page in PdfReader(p).pages];write(out,pages)
     doc.update(pages=len(pages),native_text_pages=sum(len(re.sub(r'\s+','',s))>=60 for s in pages),text_file=str(out.relative_to(ROOT)))
    except Exception as e:doc['extraction_error']=str(e)
    r['documents'].append(doc)
   except Exception as e:r.setdefault('document_errors',[]).append({'url':u,'error':str(e)})
  r['status']=('downloaded with gaps' if r.get('document_errors') else 'downloaded') if r['documents'] else 'document downloads failed' if urls else 'no PDF resolved'
 except Exception as e:r.update(status='error',error=str(e))
 return r

def main():
 rows=json.loads((RAW/'report-catalogs.json').read_text())['reports']
 out=RAW/'report-documents.json';done={}
 if out.exists():done={r['url']:r for r in json.loads(out.read_text())['reports'] if r['status']=='downloaded'}
 jobs=[r for r in rows if r['url'] not in done]
 with concurrent.futures.ThreadPoolExecutor(max_workers=4) as ex:
  for i,r in enumerate(ex.map(process,jobs)):
   done[r['url']]=r
   if i%10==0:
    write(out,{'updated_at':now(),'expected_catalog_records':len(rows),'reports':list(done.values())});print(i+1,'/',len(jobs),r['status'],flush=True)
 write(out,{'updated_at':now(),'expected_catalog_records':len(rows),'reports':list(done.values())})
 print('Completed',len(done),'catalog records',flush=True)
if __name__=='__main__':main()
