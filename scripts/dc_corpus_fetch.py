"""Extend the report inventory; download every PDF, not only keyword hits."""
import re,json,html,hashlib,concurrent.futures,urllib.parse,urllib.request
from datetime import datetime
from pathlib import Path
from fetch_cases import fetch,save,RAW
OUT=Path(__file__).resolve().parents[1]/'docs/data'
def clean(s):return re.sub(r'\s+',' ',html.unescape(re.sub('<[^>]+>',' ',s))).strip()
def bega(n):
 u='https://www.bega.dc.gov/publications?type=1416&page='+str(n)
 p=save('dc-bega-quarterly-%d.html'%n,u);rows=[]
 for chunk in re.split(r'<div class="views-row views-row-',p.read_text())[1:]:
  d=re.search(r'content="(\d{4}-\d\d-\d\d)T',chunk);t=re.search(r'<a[^>]+title="([^"]+)"',chunk)
  pdf=re.search(r'href="([^"]+\.pdf)"',chunk,re.I)
  if d and t and pdf and '2022'<=d[1][:4]<='2025':rows.append(dict(title=html.unescape(t[1]),url=html.unescape(pdf[1]),date=d[1],family='ethics-quarterly',catalog_url=u,review='indexed'))
 return rows

def download(r):
 url=r.get('document_url',r['url'])
 if not '.pdf' in url.lower():return r
 name='dc-report-'+hashlib.sha256(url.encode()).hexdigest()[:16]+'.pdf'
 try:
  p=RAW/name
  if not p.exists():p.write_bytes(urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'Mozilla/5.0'}),timeout=45).read())
  assert p.read_bytes()[:4]==b'%PDF'
  r.update(raw_file=name,bytes=p.stat().st_size,sha256=hashlib.sha256(p.read_bytes()).hexdigest(),review='downloaded')
 except Exception as e:r.update(review='download failed',error=str(e))
 return r

def main():
 data=json.loads((OUT/'dc-report-inventory.json').read_text());rows=data['reports']
 with concurrent.futures.ThreadPoolExecutor(max_workers=4) as ex:
  for result in ex.map(bega,range(7)):rows.extend(result)
 p=RAW/'dc-odca-api.json'
 if not p.exists():
  req=urllib.request.Request('https://dcauditor.org/wp-json/wp/v2/report?per_page=100',headers={'User-Agent':'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 Chrome/131.0.0.0 Safari/537.36'})
  p.write_bytes(urllib.request.urlopen(req,timeout=60).read())
 odca=json.loads(p.read_text());assert odca[-1]['date']<'2022-01-01'
 for r in odca:
  if '2022'<=r['date'][:4]<='2025':rows.append(dict(title=clean(r['title']['rendered']),url=r['link'],date=r['date'][:10],family='auditor',catalog_url='https://dcauditor.org/reports/',review='indexed',wordpress_id=r['id'],date_note='WordPress publication timestamp; report cover may differ.'))
 rows=list({r['url']:r for r in rows}.values())
 links={x['url']:x for x in json.loads((OUT/'dc-odca-documents.json').read_text())}
 for r in rows:
  if r['url'] in links:
   x=links[r['url']];r['document_url']=x['pdf']
   if x.get('published'):r['date']=datetime.strptime(x['published'],'%B %d, %Y').strftime('%Y-%m-%d');r.pop('date_note',None)
 data['reports']=rows
 (OUT/'dc-report-inventory.json').write_text(json.dumps(data,indent=2)+'\n')
 with concurrent.futures.ThreadPoolExecutor(max_workers=4) as ex:
  completed=[]
  for i,r in enumerate(ex.map(download,rows)):
   completed.append(r)
   if i%10==0:print('Reports',i+1,'/',len(rows),r['review'],flush=True)
 data['reports']=completed;(OUT/'dc-report-inventory.json').write_text(json.dumps(data,indent=2)+'\n')
 print('Report count',len(rows),'downloaded',sum(r['review']=='downloaded' for r in rows),flush=True)
if __name__=='__main__':main()
