"""Recreate public evidence downloads and record exact URLs, bodies and hashes.

CMC POST requests below are read-only public map/plot queries. They do not log
data-use surveys, create accounts, send messages, or alter monitoring records.
"""
from pathlib import Path
from urllib.parse import urlencode
import hashlib
import json
import subprocess
from environment_riverdale2024 import RAW

station_request=dict(dataType='Water Quality',groups='',stations='',states='Maryland',counties='',watersheds='Potomac',subwatersheds='',startDate='2024-01-01',endDate='2024-12-31',parameters='')
(RAW/'cmc-stations-request.json').write_text(json.dumps(station_request)+'\n')
for station in [2586,2584,9430]:
    (RAW/f'cmc-{station}-request.json').write_text(json.dumps(dict(stationId=station,startDate='2024-01-01',endDate='2024-12-31',dataType='Water Quality'))+'\n')
sample_query=dict(siteid='USGS-01649500',startDateLo='01-01-2024',startDateHi='12-31-2024',mimeType='csv',zip='no')
legacy_url='https://www.waterqualitydata.us/data/Result/search?'+urlencode(sample_query)
modern_url='https://www.waterqualitydata.us/wqx3/Result/search?'+urlencode(dict(**sample_query,dataProfile='fullPhysChem'))
ph_url='https://api.waterdata.usgs.gov/ogcapi/v1/collections/continuous/items?'+urlencode(dict(f='json',monitoring_location_id='USGS-01649500',parameter_code='00400',datetime='2024-06-01T00:00:00Z/2024-06-08T00:00:00Z',limit=10000))
requests=[
 ('riverkeeper-monitoring.html','https://www.anacostiariverkeeper.org/programs/water-quality-monitoring/',None),
 ('riverkeeper-publications.html','https://www.anacostiariverkeeper.org/resource-library/publications/',None),
 ('riverkeeper-md2024.pdf','https://www.anacostiariverkeeper.org/wp-content/uploads/2024/11/MD-WQ-2024-Report_11.7.24_reduced.pdf',None),
 ('waterreporter-map.html','https://maps.waterreporter.org/wa02aqHgWSJw',None),
 ('waterreporter-main.js','https://maps.waterreporter.org/assets/js/main.js?v=72b7dfffc4b9d9632dfaecc81e6c8a34',None),
 ('cmc-home.html','https://cmc.vims.edu/',None),
 ('cmc-main.js','https://cmc.vims.edu/assets/index-B_xQnXco.js',None),
 ('cmc-explorer.js','https://cmc.vims.edu/assets/DataExplorerPage-B3qqNmtw.js',None),
 ('cmc-api-client.js','https://cmc.vims.edu/assets/index-DjPi17xW.js',None),
 ('cmc-stations-2024.json','https://cmc.vims.edu/api/dashboard/stations','cmc-stations-request.json'),
 ('wqp-riverdale-2024.csv',legacy_url,None),
 ('wqx3-riverdale-2024.csv',modern_url,None),
 ('usgs-ngwos-timing.pdf','https://dnr.maryland.gov/streams/Documents/MWMC/PotomacRiver_NGWOS-Overview.pdf',None),
 ('usgs-monitor-guidelines.pdf','https://pubs.usgs.gov/tm/2006/tm1D3/pdf/TM1D3.pdf',None),
 ('modern-ph-june2024.json',ph_url,None),
]
for station in [21917,21912]:requests.append((f'waterreporter-{station}.json',f'https://stations.waterreporter.org/{station}/supplement.json',None))
for station in [2586,2584,9430]:requests.append((f'cmc-{station}-2024.json','https://cmc.vims.edu/api/dashboard/station-data',f'cmc-{station}-request.json'))
for site in ['01649500','01649190','01650800']:
    meta=json.loads((RAW/(site+'-metadata.json')).read_text())
    sid=next(x['properties']['id'] for x in meta['features'] if x['properties']['parameter_code']=='00300' and x['properties'].get('computation_identifier')=='Instantaneous')
    for collection,args in [('time-series-methods',dict(time_series_id=sid)),('time-series-revisions',dict(monitoring_location_id='USGS-'+site))]:
        url='https://api.waterdata.usgs.gov/ogcapi/v1/collections/'+collection+'/items?'+urlencode(dict(f='json',limit=1000,**args))
        requests.append((collection+'-'+site+'.json',url,None))
records=[];failures=[]
for name,url,body in requests:
    file=RAW/name
    if not file.exists():
        temporary=file.with_suffix(file.suffix+'.partial')
        command=['curl','--location','--fail','--silent','--show-error','--max-time','45']
        if body:command+=['-H','Content-Type: application/json','--data-binary','@'+str(RAW/body)]
        r=subprocess.run(command+[url,'-o',str(temporary)],capture_output=True,text=True)
        if r.returncode:failures.append(dict(file=name,url=url,error=r.stderr));continue
        temporary.rename(file)
    records.append(dict(file=name,url=url,request_body=json.loads((RAW/body).read_text()) if body else None,
        bytes=file.stat().st_size,sha256=hashlib.sha256(file.read_bytes()).hexdigest()))
result=dict(sources=records,failures=failures,
    other_retrieval_limits=['Water Reporter public single-sample API /v2/data/sample/527606 returned HTTP 403; no attempt to bypass access.',
        'USGS field-measurements query for Riverdale parameter 00300 returned zero records; that endpoint is not proof of no independent historical water-quality samples.',
        'Two initial method/revision requests included unsupported parameter fields and returned 400; corrected queries are preserved here.'],
    public_probe_coverage='CMC and Water Reporter datasets are two representations of Riverkeeper records, not independent programs. CMC 2024 records for NEB.1, SC.2 and PB.1 contain no oxygen or conductance; pH uses strips, and temperature uses a digital thermometer. Locations are not co-located with the USGS gauges.')
(RAW/'evidence-manifest.json').write_text(json.dumps(result,indent=2)+'\n')
print('Recorded',len(records),'sources;',len(failures),'retrieval failures')
