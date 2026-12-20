"""Verified public USGS inputs for the explicitly post-hoc 2024 episode study."""
from pathlib import Path
import datetime as dt
import hashlib
import json
import subprocess
import urllib.parse

ROOT=Path(__file__).resolve().parents[1]
RAW=ROOT/'rawdata/raw/new/environment/riverdale2024'
RAW.mkdir(parents=True,exist_ok=True)
sources=[]
for site in ['01649500','01650800','01648010','01649190','01651760']:
    sources.append((site+'-metadata.json','https://api.waterdata.usgs.gov/ogcapi/v1/collections/time-series-metadata/items?'+
        urllib.parse.urlencode(dict(f='json',monitoring_location_id='USGS-'+site,limit=100))))
    sources.append((site+'-location.json','https://api.waterdata.usgs.gov/ogcapi/v1/collections/monitoring-locations/items/USGS-'+site+'?f=json'))
    if site!='01649500':
        sources.append((site+'.parquet','https://api.waterdata.usgs.gov/stac-files/continuous/USGS-'+site+'/USGS-'+site+'.parquet'))
sources.append(('nearby-oxygen-metadata.json','https://api.waterdata.usgs.gov/ogcapi/v1/collections/time-series-metadata/items?'+
    urllib.parse.urlencode(dict(f='json',bbox='-77.1,38.8,-76.8,39.05',parameter_code='00300',limit=1000))))
records=[];failures=[]
for name,url in sources:
    p=RAW/name
    if not p.exists():
        temporary=p.with_suffix(p.suffix+'.partial')
        r=subprocess.run(['curl','--fail','--silent','--show-error','--max-time','45',url,'-o',str(temporary)],capture_output=True,text=True)
        if r.returncode:
            failures.append(dict(file=name,url=url,error=r.stderr.strip()));continue
        temporary.rename(p)
    records.append(dict(file=name,url=url,bytes=p.stat().st_size,sha256=hashlib.sha256(p.read_bytes()).hexdigest()))
    print('Fetched',name,p.stat().st_size,flush=True)
original=ROOT/'rawdata/raw/new/environment/anacostia/01649500.parquet'
records.append(dict(file=str(original.relative_to(ROOT)),url='https://api.waterdata.usgs.gov/stac-files/continuous/USGS-01649500/USGS-01649500.parquet',
                    bytes=original.stat().st_size,sha256=hashlib.sha256(original.read_bytes()).hexdigest(),note='Previously frozen acquisition reused; not refreshed.'))
(RAW/'manifest.json').write_text(json.dumps(dict(recorded_utc=dt.datetime.now(dt.timezone.utc).isoformat(),sources=records,retrieval_failures=failures),indent=2)+'\n')
print('Sources',len(records),'failures',len(failures))
