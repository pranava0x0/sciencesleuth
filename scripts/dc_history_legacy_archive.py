"""Acquire archived PDFs originally served by OIG's retired /news/PDF/ tree.
CDX entries are archived URLs, not report counts. Never include shared agency assets
or unreviewed webform uploads. Preserve original URL, capture time and actual hash.
Run --max-seconds N; resumable immutable PDFs and per-result checkpoints.
"""
import argparse,concurrent.futures,hashlib,json,re,time,urllib.parse,urllib.request
from pathlib import Path
from pypdf import PdfReader
from dc_history_acquire import ROOT,RAW,UA,write,now
BASE=RAW/'legacy-oig';BASE.mkdir(exist_ok=True);(BASE/'pdfs').mkdir(exist_ok=True)
def inventory():
 rows={}
 for fn in ['legacy-oig-cdx-pre2013.json','legacy-oig-subdomains-cdx-pre2013.json','legacy-oig-cdx-alltime.json']:
  if not (RAW/fn).exists():continue
  d=json.loads((RAW/fn).read_text())
  for stamp,url,digest in d[1:]:
   if not re.search(r'^https?://(?:www\.)?oig\.dc\.gov(?::80)?/news/PDF/',url,re.I):continue
   # Port80 and scheme aliases retain separate original URLs but one acquisition job.
   canonical=re.sub(r'^https?://(?:www\.)?oig\.dc\.gov(?::80)?/','http://oig.dc.gov/',url,flags=re.I)
   row=rows.setdefault(canonical,{'original_url':url,'canonical_original_url':canonical,'capture_timestamp':stamp,'cdx_digest':digest,'cdx_sources':[]})
   row['cdx_sources'].append({'inventory':fn,'original_url':url,'capture_timestamp':stamp,'cdx_digest':digest})
 def key(r):
  u=r['original_url'];return (0 if re.search('OPEFM|28GM|procure|contract|OCTO|Acar|conflict|annual',u,re.I) else 1,u)
 return sorted(rows.values(),key=key)
def acquire(row):
 row=dict(row);u='https://web.archive.org/web/'+row['capture_timestamp']+'id_/'+row['original_url'];id=hashlib.sha256(row['canonical_original_url'].encode()).hexdigest()[:16];p=BASE/'pdfs'/f'archive-{id}.pdf';meta=p.with_suffix('.pdf.source.json');row.update(archive_url=u,raw_file=str(p.relative_to(ROOT)),status='pending')
 try:
  if p.exists() and (not meta.exists() or hashlib.sha256(p.read_bytes()).hexdigest()!=json.loads(meta.read_text()).get('sha256')):
   preserved=p.with_suffix('.partial-'+str(int(time.time()))+'.pdf');p.replace(preserved)
  if not p.exists():
   errors=[]
   for attempt in range(2):
    try:
     request_url='https://web.archive.org/web/2id_/'+row['original_url'] if attempt==0 else u
     with urllib.request.urlopen(urllib.request.Request(request_url,headers={'User-Agent':UA}),timeout=60) as r:body=r.read();headers=dict(r.headers);finalurl=r.url
     if not body.startswith(b'%PDF-'):raise ValueError('Archived response is not a PDF; first20bytes='+repr(body[:20]))
     p.write_bytes(body);write(meta,{'url':request_url,'original_url':row['original_url'],'capture_timestamp':row['capture_timestamp'],'retrieved_at':now(),'timezone':'America/New_York','sha256':hashlib.sha256(body).hexdigest(),'bytes':len(body),'headers':headers,'final_response_url':finalurl,'connection':'Verified TLS to archive host; archived original URL was HTTP.','prior_attempt_errors':errors});break
    except Exception as e:
     errors.append(str(e))
     if attempt==1:raise
     time.sleep(45 if '429' in str(e) else 2)
  m=json.loads(meta.read_text());row.update(sha256=m['sha256'],bytes=m['bytes'],retrieved_at=m['retrieved_at'],actual_archive_url=m.get('final_response_url',m['url']),actual_capture_timestamp=(re.search(r'/web/(\d{14})',m.get('final_response_url',''))[1] if re.search(r'/web/(\d{14})',m.get('final_response_url','')) else None),status='downloaded archived official-origin PDF')
  text=p.with_suffix('.pages.json')
  if not text.exists():
   pdf=PdfReader(p);pages=[page.extract_text() or '' for page in pdf.pages];write(text,pages)
  else:pages=json.loads(text.read_text())
  row.update(pages=len(pages),native_text_pages=sum(len(re.sub(r'\s','',t))>=60 for t in pages),text_file=str(text.relative_to(ROOT)),title_status='Not individually verified; filename retained',source_filename=urllib.parse.unquote(urllib.parse.urlsplit(row['original_url']).path.split('/')[-1]))
 except Exception as e:row.update(status='acquisition or extraction gap',error=str(e))
 return row

def main():
 p=argparse.ArgumentParser();p.add_argument('--max-seconds',type=int,default=21600);p.add_argument('--limit',type=int);p.add_argument('--workers',type=int,default=1);p.add_argument('--delay',type=float,default=2);a=p.parse_args();start=time.monotonic();inv=inventory();manifest=BASE/'documents.json';old=json.loads(manifest.read_text()).get('documents',[]) if manifest.exists() else [];results={r['canonical_original_url']:r for r in old};todo=[r for r in inv if r['canonical_original_url'] not in results or not results[r['canonical_original_url']]['status'].startswith('downloaded')]
 if a.limit:todo=todo[:a.limit]
 def checkpoint():
  ds=list(results.values());ok=[r for r in ds if r['status'].startswith('downloaded')];unique={r['sha256']:r for r in ok};write(manifest,{'updated_at':now(),'timezone':'America/New_York','scope':'Archived official-origin OIG /news/PDF/ documents; may include report parts, testimony, annuals and press releases. Not equivalent to live catalog report entries.','expected_canonical_original_urls':len(inv),'processed_urls':len(ds),'counts':{'downloaded_pdf_urls':len(ok),'distinct_downloaded_sha256':len(unique),'pdf_pages_by_unique_hash':sum(r['pages'] for r in unique.values()),'acquisition_gaps':sum(not r['status'].startswith('downloaded') for r in ds)},'limitations':['Archive capture times are not report publication dates.','CDX MIME/status filters and surviving captures do not establish complete historical coverage. A latest available capture is preferred, with the first CDX capture as fallback; the actual timestamp/URL is recorded separately; equality with the initial CDX digest is not assumed.','Retired HTTP original URLs are preserved; downloaded bytes come from verified-TLS Internet Archive captures. They are not independently signed or certified copies.','Shared Drupal agency files and webform-upload paths are excluded; only the retired OIG news/PDF tree is in scope.','Acquisition and native extraction do not establish individual review, report identity or misconduct.'],'documents':sorted(ds,key=lambda r:r['canonical_original_url'])})
 checkpoint();done=0
 # Bounded batches avoid scheduling the entire corpus beyond the authorized time limit.
 with concurrent.futures.ThreadPoolExecutor(max_workers=a.workers) as ex:
  for offset in range(0,len(todo),a.workers):
   if time.monotonic()-start>=a.max_seconds:break
   for row in ex.map(acquire,todo[offset:offset+a.workers]):
    results[row['canonical_original_url']]=row;done+=1;checkpoint()
    time.sleep(a.delay)
    if done%10==0:print('Legacy OIG',done,'/',len(todo),row['status'],row.get('source_filename',row['original_url']),flush=True)
 checkpoint();print('Legacy archive checkpoint complete',done,'this run',flush=True)
if __name__=='__main__':main()
