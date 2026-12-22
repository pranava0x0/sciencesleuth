"""Cache all PASS rows dated in calendar 2022–2025, without an amount filter."""
import json,urllib.parse,concurrent.futures,hashlib
from pathlib import Path
from fetch_cases import fetch,save,RAW
from dc_dates import order_between  # calendar years in corrected local time; see scripts/dc_dates.py
BASE='https://maps2.dcgis.dc.gov/dcgis/rest/services/DCGIS_DATA/Government_Operations/MapServer/16'
def query(year,**kwargs):
 where=order_between('ORDEREDDATE','%d-01-01'%year,'%d-01-01'%(year+1))
 return BASE+'/query?'+urllib.parse.urlencode(dict(f='json',where=where,**kwargs))
def chunk(job):
 year,offset=job
 url=query(year,outFields='*',returnGeometry='false',orderByFields='OBJECT_ID ASC',resultOffset=offset,resultRecordCount=1000)
 # The query is part of the name, so pages saved under other date bounds are never reused.
 p=save('dc-all-%d-%06d-%s.json'%(year,offset,hashlib.sha256(url.encode()).hexdigest()[:8]),url)
 d=json.loads(p.read_text());assert 'error' not in d,d
 return year,[r['attributes'] for r in d['features']]
def keep_earlier(path,new):
 """Rename a different earlier snapshot instead of overwriting it."""
 if path.exists() and path.read_text()!=new:
  path.rename(path.with_name(path.stem+'-earlier-'+hashlib.sha256(path.read_bytes()).hexdigest()[:8]+'.json'))
def main():
 meta=save('dc-pass-layer.json',BASE+'?f=pjson');counts={}
 for y in range(2022,2026):counts[y]=json.loads(fetch(query(y,returnCountOnly='true')))['count']
 print('Expected rows',counts,flush=True)
 rows={y:[] for y in counts};jobs=[(y,o) for y,n in counts.items() for o in range(0,n,1000)]
 with concurrent.futures.ThreadPoolExecutor(max_workers=4) as ex:
  for i,(y,part) in enumerate(ex.map(chunk,jobs)):
   rows[y].extend(part)
   if i%10==0:print('Downloaded',i+1,'/',len(jobs),'pages',flush=True)
 for y,rs in rows.items():
  assert len(rs)==counts[y]
  # The agency-name join repeats OBJECT_IDs; PO deduplication happens downstream.
  p=RAW/f'dc-all-{y}.json';keep_earlier(p,json.dumps(rs));p.write_text(json.dumps(rs));print(y,len(rs),hashlib.sha256(p.read_bytes()).hexdigest(),flush=True)
if __name__=='__main__':main()
