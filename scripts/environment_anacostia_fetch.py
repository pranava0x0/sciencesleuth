"""Fetch the public primary data for the frozen 2023 Anacostia test, verified TLS."""
import datetime as dt
import hashlib
import json
from pathlib import Path
import urllib.parse
import urllib.request

ROOT=Path(__file__).resolve().parents[1]
RAW=ROOT/'rawdata/raw/new/environment/anacostia'
RAW.mkdir(parents=True,exist_ok=True)
sources=[]
for site in ['01651812','01649500','01651000']:
    sources.append((site+'.parquet',f'https://api.waterdata.usgs.gov/stac-files/continuous/USGS-{site}/USGS-{site}.parquet'))
sources += [
 ('dca-daily-2023.json','https://www.ncei.noaa.gov/access/services/data/v1?dataset=daily-summaries&stations=USW00013743&startDate=2023-04-01&endDate=2023-10-31&dataTypes=PRCP,TMAX,TMIN&units=metric&includeAttributes=true&format=json'),
 ('probe.json','https://waterservices.usgs.gov/nwis/iv/?'+urllib.parse.urlencode({'format':'json','sites':'01651812,01649500,01651000','startDT':'2023-07-01','endDT':'2023-07-03','parameterCd':'00300,00010,00060,00095,00065','siteStatus':'all'})),
 ('sites.rdb','https://waterservices.usgs.gov/nwis/site/?'+urllib.parse.urlencode({'format':'rdb','sites':'01651812,01649500,01651000,01651750','seriesCatalogOutput':'true'})),
 ('dcwater-operations-2024-07-18.pdf','https://www.dcwater.com/sites/default/files/event/2024-03/documents/Environmental%20Quality%20and%20Operations%20Committee%20Meeting%20Package%2007-18-24_0.pdf'),
 ('cso-quarter3-2023.pdf','https://www.dcwater.com/sites/default/files/document/2024-03/documents/SIGNED%20CSO%20Third%20Quarter%202023%20Report_0.pdf'),
 ('doee-five-year-report.pdf','https://doee.dc.gov/sites/default/files/dc/sites/doee/service_content/attachments/DC%20WQ%20Five%20Year%20Report_PB%2012-21-23_0.pdf'),
]
records=[]
for name,url in sources:
    p=RAW/name
    if not p.exists():
        p.write_bytes(urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'Mozilla/5.0'}),timeout=60).read())
    records.append(dict(file=name,url=url,bytes=p.stat().st_size,sha256=hashlib.sha256(p.read_bytes()).hexdigest()))
manifest=dict(recorded_utc=dt.datetime.now(dt.timezone.utc).isoformat(),sources=records,
              documentation=['https://waterdata.usgs.gov/blog/api-faster-access/',
                             'https://www.ncei.noaa.gov/pub/data/cdo/documentation/GHCND_documentation.pdf',
                             'https://www.dcwater.com/projects/cso-019-overflow-structure-project'],
              caveat='Some files were retrieved before this manifest was recorded; timestamps are manifest time, not asserted individual download times.')
(RAW/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
print('Verified',len(records),'frozen files')
