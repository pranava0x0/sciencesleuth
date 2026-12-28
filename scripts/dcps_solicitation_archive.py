"""Archive every linked DCPS solicitation page and its attached PDFs.

Dates are captured as published text. They are leads, not a legal-compliance verdict.
"""
from pathlib import Path
from html.parser import HTMLParser
from concurrent.futures import ThreadPoolExecutor,as_completed
import urllib.request,urllib.parse,json,hashlib,re,time,threading,datetime
R=Path('data/raw/new/history/dcps-solicitations');R.mkdir(parents=True,exist_ok=True)
INDEX='https://dcps.dc.gov/page/archived-fiscal-year-solicitations-fy26-and-older'
lock=threading.Lock();last=[0.]
class Parser(HTMLParser):
 def __init__(self):super().__init__();self.links=[];self.text=[];self.a=None;self.rows=[];self.row=None;self.cell=None
 def handle_starttag(self,tag,attrs):
  a=dict(attrs)
  if tag=='a':self.a=[a.get('href',''),[]]
  if tag=='tr':self.row=[]
  if tag in ('td','th'):self.cell=[]
 def handle_data(self,s):
  if self.a is not None:self.a[1].append(s)
  if self.cell is not None:self.cell.append(s)
  self.text.append(s)
 def handle_endtag(self,tag):
  if tag=='a' and self.a is not None:self.links.append((self.a[0],re.sub(r'\s+',' ',' '.join(self.a[1])).strip()));self.a=None
  if tag in ('td','th') and self.cell is not None:
   if self.row is not None:self.row.append(re.sub(r'\s+',' ',' '.join(self.cell)).strip())
   self.cell=None
  if tag=='tr' and self.row is not None:self.rows.append(self.row);self.row=None

def get(url):
 with lock:
  delta=.35-(time.monotonic()-last[0])
  if delta>0:time.sleep(delta)
  last[0]=time.monotonic()
 req=urllib.request.Request(url,headers={'User-Agent':'Mozilla/5.0','Accept':'*/*'})
 return urllib.request.urlopen(req,timeout=45).read()
def archive(url,kind):
 key=hashlib.sha256(url.encode()).hexdigest()[:16];p=R/(key+'.'+kind)
 try:
  if not p.exists():p.write_bytes(get(url))
  b=p.read_bytes()
  if kind=='pdf' and not b.startswith(b'%PDF'):raise ValueError('Not PDF')
  return {'url':url,'file':str(p),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest(),'status':'downloaded'}
 except Exception as e:return {'url':url,'status':'failed','error':str(e)}
a=archive(INDEX,'html');q=Parser();q.feed(Path(a['file']).read_text());links={}
for u,t in q.links:
 m=re.search(r'GAGA[\s_-]*(20\d{2})[\s_-]*([A-Z]+)[\s_-]*(\d+)',t,re.I)
 if m:links[urllib.parse.urljoin(INDEX,u)]={'title':t,'number':'GAGA-'+m[1]+'-'+m[2].upper()+'-'+m[3],'year':int(m[1])}
 elif t=='Point of Sales Technology—Request for Information':links[urllib.parse.urljoin(INDEX,u)]={'title':t,'number':'Unnumbered FY2018 point-of-sales RFI','year':2018}
print('Catalog links',len(links),flush=True)

def page(url,r):
 z=archive(url,'html');z.update(r)
 if z['status']=='downloaded':
  p=Parser();p.feed(Path(z['file']).read_text());z['table_rows']=p.rows
  z['attachments']=[{'url':urllib.parse.urljoin(url,u),'title':t} for u,t in p.links if '.pdf' in u.lower()]
 return z
records=[]
with ThreadPoolExecutor(max_workers=3) as pool:
 futures=[pool.submit(page,u,r) for u,r in links.items()]
 for i,f in enumerate(as_completed(futures),1):
  records.append(f.result())
  if i%20==0:print('Pages',i,flush=True)
records.sort(key=lambda r:(r['year'],r['number'],r['url']))
(R/'pages.json').write_text(json.dumps({'fetched_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'index':a,'pages':records},indent=2))
docs={d['url'] for r in records for d in r.get('attachments',[])};downloads=[]
with ThreadPoolExecutor(max_workers=3) as pool:
 futures=[pool.submit(archive,u,'pdf') for u in sorted(docs)]
 for i,f in enumerate(as_completed(futures),1):
  downloads.append(f.result())
  if i%25==0:print('PDFs',i,'/',len(docs),flush=True)
(R/'documents.json').write_text(json.dumps({'fetched_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'documents':sorted(downloads,key=lambda r:r['url'])},indent=2))
print('Complete',len(records),'pages',len(downloads),'PDF links',sum(r['status']=='downloaded' for r in downloads),'downloaded',flush=True)
