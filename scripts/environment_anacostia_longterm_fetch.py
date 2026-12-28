"""Source provenance for the long-record oxygen test; verified TLS only."""
from pathlib import Path
import datetime as dt
import hashlib
import json
import subprocess

ROOT=Path(__file__).resolve().parents[1]
RAW=ROOT/'rawdata/raw/new/environment/anacostia-longterm'
SOURCES=[
 ('daily-official.parquet','https://api.waterdata.usgs.gov/stac-files/daily/USGS-01649500/USGS-01649500.parquet'),
 ('mei-diurnal-study.pdf','https://www.geol.umd.edu/undergraduate/paper/mei.pdf'),
 ('usgs-station.html','https://waterdata.usgs.gov/nwis/uv?legacy=1&site_no=01649500'),
 ('usgs-relocation.html','https://www.usgs.gov/centers/md-de-dc-water/news/flow-usgs-md-de-dc-water-science-center-newsletter-summer-2023'),
 ('tunnel-opening.html','https://www.dcwater.com/whats-going-on/news/dc-water-delivers-cleaner-anacostia-river-opening-first-leg-massive-tunnel'),
 ('usgs-stac-documentation.html','https://api.waterdata.usgs.gov/docs/stac/'),
 ('continuous-probe-2024.json','https://api.waterdata.usgs.gov/ogcapi/v1/collections/continuous/items?f=json&monitoring_location_id=USGS-01649500&parameter_code=00300&time=2024-06-01T00%3A00%3A00Z%2F2024-06-08T00%3A00%3A00Z&limit=10000'),
 ('oxygen-metadata.json','https://api.waterdata.usgs.gov/ogcapi/v1/collections/time-series-metadata/items?f=json&monitoring_location_id=USGS-01649500&parameter_code=00300&limit=100'),
]
records=[]; failures=[]
for name,url in SOURCES:
 p=RAW/name
 if not p.exists():
  temp=p.with_suffix(p.suffix+'.partial')
  attempt=subprocess.run(['curl','--fail','--silent','--show-error','--max-time','45',url,'-o',str(temp)],capture_output=True,text=True)
  if attempt.returncode:
   failures.append(dict(file=name,url=url,error=attempt.stderr.strip()))
   continue
  temp.rename(p)
 records.append(dict(file=name,url=url,bytes=p.stat().st_size,sha256=hashlib.sha256(p.read_bytes()).hexdigest()))
p=ROOT/'rawdata/raw/new/environment/anacostia/01649500.parquet'
records.append(dict(file=str(p.relative_to(ROOT)),url='https://api.waterdata.usgs.gov/stac-files/continuous/USGS-01649500/USGS-01649500.parquet',bytes=p.stat().st_size,sha256=hashlib.sha256(p.read_bytes()).hexdigest(),note='Previously acquired frozen file; do not silently replace.'))
manifest=dict(recorded_utc=dt.datetime.now(dt.timezone.utc).isoformat(),sources=records,retrieval_failures=failures,
 caveats=['Manifest timestamp is not the asserted individual download timestamp.',
 'Nearby oxygen site inventory oxygen-sites.partial.rdb is incomplete after a 45-second timeout; not used to claim exhaustive absence.',
 'Legacy daily-values request timed out; official daily Parquet was retrieved instead.'])
(RAW/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
print('Recorded',len(records),'sources')
