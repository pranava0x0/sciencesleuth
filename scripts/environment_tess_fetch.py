"""Restore exact MAST/NASA public inputs for the K07833 independent archive checks."""
import datetime as dt
import hashlib
import json
from pathlib import Path
import urllib.parse
import urllib.request

ROOT=Path(__file__).resolve().parents[1]
RAW=ROOT/'rawdata/raw/new/tess-k07833'
RAW.mkdir(parents=True,exist_ok=True)
manifest=[]

def save(name,url,payload=None):
    p=RAW/name
    if not p.exists():
        data=None if payload is None else urllib.parse.urlencode({'request':json.dumps(payload)}).encode()
        p.write_bytes(urllib.request.urlopen(urllib.request.Request(url,data=data,headers={'User-Agent':'Mozilla/5.0','Content-Type':'application/x-www-form-urlencoded'}),timeout=60).read())
    manifest.append(dict(file=name,url=url,payload=payload,sha256=hashlib.sha256(p.read_bytes()).hexdigest()))
    return p

def query(name,service,params):
    return json.loads(save(name,'https://mast.stsci.edu/api/v0/invoke',dict(service=service,params=params,format='json',pagesize=10000,page=1)).read_text())

obs=query('observations.json','Mast.Caom.Filtered',{'columns':'*','filters':[{'paramName':'target_name','values':['272708009']},{'paramName':'obs_collection','values':['TESS']}]})
query('tic.json','Mast.Catalogs.Filtered.Tic',{'columns':'*','filters':[{'paramName':'ID','values':['272708009']}]})
cone=query('cone-timeseries.json','Mast.Caom.Filtered.Position',{'columns':'*','filters':[{'paramName':'dataproduct_type','values':['timeseries']}],'position':'296.785543,42.880287,0.001'})
save('koi-cumulative.json','https://exoplanetarchive.ipac.caltech.edu/TAP/sync?'+urllib.parse.urlencode({'query':"select * from cumulative where kepoi_name='K07833.01'",'format':'json'}))
for r in obs['data']:
    assert r['target_name']=='272708009'
    save(r['dataURL'].split('/')[-1],'https://mast.stsci.edu/api/v0.1/Download/file?'+urllib.parse.urlencode({'uri':r['dataURL']}))
r=next(x for x in cone['data'] if x['provenance_name']=='KBONUS-BKG')
save('kbonus-kic7300182.fits','https://mast.stsci.edu/api/v0.1/Download/file?'+urllib.parse.urlencode({'uri':r['dataURL']}))
save('kbonus-readme.md','https://raw.githubusercontent.com/jorgemarpa/KBonus/main/hlsp_readme.md')
neighbors=query('kbonus-neighbor-observations.json','Mast.Caom.Filtered.Position',{'columns':'*','filters':[{'paramName':'provenance_name','values':['KBONUS-BKG']}],'position':'296.785543,42.880287,0.00833333'})
for r in neighbors['data']:
    ident=r['target_name'].split()[-1]
    if ident in ['2077210458257630848','2077210462561456000']:
        save('kbonus-'+ident+'.fits','https://mast.stsci.edu/api/v0.1/Download/file?'+urllib.parse.urlencode({'uri':r['dataURL']}))
(RAW/'manifest.json').write_text(json.dumps(dict(recorded_utc=dt.datetime.now(dt.timezone.utc).isoformat(),records=manifest,
    note='Existing downloaded files are hashed without replacement; recorded time is not claimed as individual retrieval time.'),indent=2)+'\n')
print('Verified',len(manifest),'files')
