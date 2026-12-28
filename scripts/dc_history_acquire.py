"""Historical DC source acquisition. Isolated cache; never changes existing review.
Run python3 scripts/dc_history_acquire.py [--pass] [--catalogs].
Raw snapshots are immutable on rerun; request URLs and local retrieval times retained.
"""
import argparse,concurrent.futures,hashlib,html,json,re,time,urllib.parse,urllib.request
from datetime import datetime,timezone
from zoneinfo import ZoneInfo
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]; RAW=ROOT/'data/raw/new/history';RAW.mkdir(parents=True,exist_ok=True)
BASE='https://maps2.dcgis.dc.gov/dcgis/rest/services/DCGIS_DATA/Government_Operations/MapServer/16'
UA='Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 Chrome/131.0.0.0 Safari/537.36'
def now():return datetime.now(ZoneInfo('America/New_York')).isoformat()
def write(p,d):
 p=Path(p);tmp=p.with_suffix(p.suffix+'.tmp');tmp.write_text(json.dumps(d,indent=2)+'\n');tmp.replace(p)
def get(name,url):
 url=urllib.parse.quote(url,safe=':/?=&%+#[]')
 p=RAW/name; meta=p.with_suffix(p.suffix+'.source.json')
 if not p.exists():
  for attempt in range(4):
   try:
    with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':UA}),timeout=90) as r:
     body=r.read();headers=dict(r.headers)
    p.write_bytes(body);write(meta,{'url':url,'retrieved_at':now(),'timezone':'America/New_York','headers':headers,'sha256':hashlib.sha256(body).hexdigest(),'bytes':len(body)});break
   except Exception as exc:
    if isinstance(exc,urllib.error.HTTPError) and exc.code in [400,401,403,404,410]:raise
    if attempt==3:raise
    time.sleep(2+attempt*2)
 return p
def query(where,**kw):return BASE+'/query?'+urllib.parse.urlencode(dict(f='json',where=where,**kw))
def jsonget(name,url):
 d=json.loads(get(name,url).read_text());assert 'error' not in d,d;return d
def acquire_pass():
 meta=jsonget('pass-layer.json',BASE+'?f=pjson')
 extrema=jsonget('pass-extrema.json',query('1=1',outStatistics=json.dumps([{'statisticType':t,'onStatisticField':'ORDEREDDATE','outStatisticFieldName':t+'_date'} for t in ['min','max']])))['features'][0]['attributes']
 extrema={k.lower():v for k,v in extrema.items()}
 first=datetime.fromtimestamp(extrema['min_date']/1000,timezone.utc).year;last=datetime.fromtimestamp(extrema['max_date']/1000,timezone.utc).year
 coverage=[]
 for y in range(first,last+1):
  where=f"ORDEREDDATE >= TIMESTAMP '{y}-01-01 00:00:00' AND ORDEREDDATE < TIMESTAMP '{y+1}-01-01 00:00:00'"
  n=jsonget(f'pass-{y}-count.json',query(where,returnCountOnly='true'))['count']
  row={'year':y,'expected_source_rows':n,'count_query':query(where,returnCountOnly='true'),'date_basis':'America/New_York ORDEREDDATE calendar year; SQL TIMESTAMP literals interpreted in layer timeZoneIANA','status':'pending'}
  if 2022<=y<=2025:
   p=ROOT/f'data/raw/new/dc-all-{y}.json'
   if p.exists():
    rows=json.loads(p.read_text());row.update(cached_source_rows=len(rows),unique_po_numbers=len({(r['PONUMBER'] or '').strip() for r in rows if (r['PONUMBER'] or '').strip()}),raw_file=str(p.relative_to(ROOT)),sha256=hashlib.sha256(p.read_bytes()).hexdigest(),status='existing cache; not refreshed')
  else:
   def page(offset):
    u=query(where,outFields='*',returnGeometry='false',orderByFields='OBJECT_ID ASC',resultOffset=offset,resultRecordCount=1000)
    d=jsonget(f'pass-{y}-{offset:06d}.json',u)
    return d['features']
   with concurrent.futures.ThreadPoolExecutor(max_workers=4) as ex:parts=list(ex.map(page,range(0,n,1000)))
   rows=[f['attributes'] for part in parts for f in part]
   # Source join repeats OBJECT_ID, so row count and unique POs are separate measures.
   assert len(rows)==n,(y,len(rows),n)
   p=RAW/f'pass-{y}.json';write(p,rows)
   row.update(cached_source_rows=len(rows),unique_po_numbers=len({(r['PONUMBER'] or '').strip() for r in rows if (r['PONUMBER'] or '').strip()}),raw_file=str(p.relative_to(ROOT)),sha256=hashlib.sha256(p.read_bytes()).hexdigest(),status='row count verified')
  coverage.append(row);write(RAW/'pass-coverage.json',{'updated_at':now(),'earliest_ordered_timestamp':extrema['min_date'],'latest_ordered_timestamp':extrema['max_date'],'source_description':meta.get('description'),'years':coverage})
  print('PASS',y,n,row['status'],flush=True)
def clean(s):return re.sub(r'\s+',' ',html.unescape(re.sub('<[^>]+>',' ',s))).strip()
def parse_oig(s,u,family):
 rs=[]
 for tr in re.findall(r'<tr.*?</tr>',s,re.S):
  a=re.search(r'<a[^>]+href="([^"]+)"[^>]*>(.*?)</a>',tr,re.S);d=re.search(r'<time[^>]+datetime="(\d{4}-\d\d-\d\d)',tr)
  date=d[1] if d else None
  if not date:
   d=re.search(r'>(\d\d)/(\d\d)/(\d{4})\s*<',tr)
   if d:date=f'{d[3]}-{d[1]}-{d[2]}'
  if a and date:rs.append({'date':date,'title':clean(a[2]),'url':urllib.parse.urljoin(u,html.unescape(a[1])),'family':family,'catalog_url':u})
 return rs
def acquire_catalogs():
 reports={};catalogs=[]
 for family in ['audit-reports','inspections-and-evaluations-reports','annual-reports','investigations-reports','medicaid-fraud-control-unit','recommendation-follow-up','annual-comprehensive-financial-report','internal-control-assessment-program']:
  seen=set()
  for n in range(100):
   u=f'https://www.oig.dc.gov/oig-services/reports/{family}?page={n}'
   try:
    p=get(f'oig-{family}-{n:03d}.html',u);rows=parse_oig(p.read_text(),u,family)
    keys=tuple(r['url'] for r in rows);repeated=bool(keys) and keys in seen;seen.add(keys)
    catalogs.append({'family':family,'page':n,'url':u,'rows':len(rows),'repeated_page':repeated,'raw_file':str(p.relative_to(ROOT))})
    for r in rows:reports[r['url']]=r
    if not rows or repeated:break
   except Exception as e:catalogs.append({'family':family,'page':n,'url':u,'error':str(e)});break
  print('OIG',family,n+1,'pages',len(reports),'total reports',flush=True)
  write(RAW/'report-catalogs.json',{'updated_at':now(),'catalogs':catalogs,'reports':list(reports.values())})
 for n in range(1,100):
  u=f'https://dcauditor.org/wp-json/wp/v2/report?per_page=100&page={n}'
  try:
   p=get(f'odca-api-{n:03d}.json',u);rs=json.loads(p.read_text());assert isinstance(rs,list),rs
   headers=json.loads(p.with_suffix('.json.source.json').read_text())['headers'];total=next((int(v) for k,v in headers.items() if k.lower()=='x-wp-totalpages'),None)
   catalogs.append({'family':'auditor','page':n,'url':u,'rows':len(rs),'total_pages':total,'raw_file':str(p.relative_to(ROOT))})
   for r in rs:reports[r['link']]={'title':clean(r['title']['rendered']),'date':r['date'][:10],'date_note':'WordPress publication timestamp; report cover may differ.','url':r['link'],'family':'auditor','wordpress_id':r['id'],'catalog_url':u,'content_html':r.get('content',{}).get('rendered','')}
   print('ODCA',n,len(rs),'total pages',total,flush=True)
   if len(rs)<100 or total and n>=total:break
  except Exception as e:catalogs.append({'family':'auditor','page':n,'url':u,'error':str(e)});break
 write(RAW/'report-catalogs.json',{'updated_at':now(),'catalogs':catalogs,'reports':list(reports.values())})
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--pass',dest='do_pass',action='store_true');p.add_argument('--catalogs',action='store_true');a=p.parse_args()
 if a.do_pass:acquire_pass()
 if a.catalogs:acquire_catalogs()
