"""Freeze every available official DC purchase-card row, ordered by immutable row ID."""
from pathlib import Path
import urllib.request,urllib.parse,json,time,datetime,hashlib,sqlite3
R=Path('data/raw/new/purchase-cards');R.mkdir(parents=True,exist_ok=True)
BASE='https://maps2.dcgis.dc.gov/dcgis/rest/services/DCGIS_DATA/Public_Service_WebMercator/MapServer/50'
def get(q,suffix='/query'):
 u=BASE+suffix+'?'+urllib.parse.urlencode(q)
 for attempt in range(5):
  try:
   b=urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'ScienceSleuth public-records research'}),timeout=90).read();d=json.loads(b)
   if 'error' in d:raise ValueError(d['error'])
   return d
  except Exception:
   if attempt==4:raise
   time.sleep(2**attempt)
meta=get({'f':'json'},'');(R/'layer.json').write_text(json.dumps(meta,indent=2))
s=[dict(statisticType=t,onStatisticField=f,outStatisticFieldName=n) for t,f,n in [('min','TRANSACTION_DATE','first_date'),('max','TRANSACTION_DATE','last_date'),('max','OBJECTID','last_id'),('max','DCS_LAST_MOD_DTTM','last_update')]]
sp=R/'snapshot.json'
if sp.exists():snap=json.loads(sp.read_text())
else:
 snap={'started_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'statistics':get({'f':'json','where':'1=1','outStatistics':json.dumps(s)}),'count':get({'f':'json','where':'1=1','returnCountOnly':'true'})};sp.write_text(json.dumps(snap,indent=2))
maxid=int(snap['statistics']['features'][0]['attributes']['LAST_ID']);last=0;rows=[];pages=[]
while last<maxid:
 p=R/f'after-{last:07d}.json'
 if p.exists():b=p.read_bytes();d=json.loads(b)
 else:
  d=get({'f':'json','where':f'OBJECTID > {last} AND OBJECTID <= {maxid}','outFields':'*','returnGeometry':'false','orderByFields':'OBJECTID ASC','resultRecordCount':1000});b=json.dumps(d).encode();p.write_bytes(b);time.sleep(.25)
 batch=[r['attributes'] for r in d.get('features',[])]
 if not batch:raise RuntimeError('Unexpected empty page')
 ids=[x['OBJECTID'] for x in batch]
 assert ids==sorted(ids) and min(ids)>last and max(ids)<=maxid
 rows.extend(batch);pages.append(dict(file=str(p),rows=len(batch),first_id=min(ids),last_id=max(ids),sha256=hashlib.sha256(b).hexdigest()));last=max(ids)
 if len(pages)%25==0:print('Cards',len(rows),'/',snap['count']['count'],flush=True)
assert len(rows)==len({x['OBJECTID'] for x in rows})
con=sqlite3.connect(R/'purchase-cards.sqlite');keys=list(rows[0]);con.execute('drop table if exists cards');con.execute('create table cards ('+','.join('"'+k+'" '+('TEXT' if isinstance(rows[0][k],str) else 'REAL') for k in keys)+')');con.executemany('insert into cards values ('+','.join('?' for k in keys)+')',[[x[k] for k in keys] for x in rows]);con.execute('create unique index card_id on cards(OBJECTID)');con.execute('create index card_vendor_date on cards(VENDOR_NAME,TRANSACTION_DATE)');con.commit();con.close()
manifest=dict(source=BASE,finished_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),rows=len(rows),snapshot_count=snap['count']['count'],snapshot_max_id=maxid,count_matches_snapshot=len(rows)==snap['count']['count'],pages=pages)
(R/'manifest.json').write_text(json.dumps(manifest,indent=2));print('Complete',len(rows),flush=True)
