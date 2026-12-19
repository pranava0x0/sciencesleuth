"""Freeze official Potomac 2026 monitoring and NOAA context with verified TLS."""
import json,hashlib,datetime,subprocess,urllib.parse
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];RAW=ROOT/'rawdata/raw/new/environment/potomac2026';RAW.mkdir(parents=True,exist_ok=True)
BASE='https://services.arcgis.com/neT9SoYxizqTHZPH/arcgis/rest/services/PI_Spill_Sampling_Sites_with_all_samples/FeatureServer'
records=[]
def fetch(name,url):
 p=RAW/name
 if not p.exists():subprocess.run(['curl','-fLsS','--max-time','60',url,'-o',str(p)],check=True)
 records.append(dict(file=name,url=url,bytes=p.stat().st_size,sha256=hashlib.sha256(p.read_bytes()).hexdigest()))
 return p
fetch('ecoli-through-sept10.pdf','https://www.dcwater.com/sites/default/files/Past%20Sample%20results%20through%20Sept10.pdf')
fetch('water-quality.html','https://www.dcwater.com/water-quality-monitoring')
fetch('restoration-march14.html','https://www.dcwater.com/about-dc-water/media/news/emergency-repairs-completed-flow-restored-potomac-interceptor')
fetch('epa-sampling-transition.html','https://www.epa.gov/newsreleases/epa-take-over-potomac-river-water-quality-sampling-near-interceptor-site')
fetch('epa-response-status.html','https://www.epa.gov/water-infrastructure/potomac-interceptor-sewage-discharge')
fetch('regional-monitoring.html','https://potomacinterceptor.dc.gov/')
fetch('regional-service.json',BASE+'?f=pjson');fetch('regional-layer.json',BASE+'/0?f=pjson')
fetch('regional-item.json','https://www.arcgis.com/sharing/rest/content/items/ecb21bcf908e4ec4a15f261f5135ef9d?f=json')
for station in ['USW00013743','USW00093738']:
 fetch(station+'.json','https://www.ncei.noaa.gov/access/services/data/v1?'+urllib.parse.urlencode(dict(dataset='daily-summaries',stations=station,startDate='2026-03-01',endDate='2026-08-07',dataTypes='PRCP,TMAX,TMIN',units='metric',includeAttributes='true',format='json')))
features=[]
for offset in [0,2000]:
 u=BASE+'/0/query?'+urllib.parse.urlencode(dict(where='1=1',outFields='*',returnGeometry='true',outSR=4326,orderByFields='ObjectId',resultOffset=offset,resultRecordCount=2000,f='json'))
 d=json.loads(fetch('regional-samples-'+str(offset)+'.json',u).read_text());features.extend(d['features'])
 if not d.get('exceededTransferLimit'):break
assert len({r['attributes']['ObjectId'] for r in features})==len(features)
(RAW/'regional-samples.json').write_text(json.dumps(features,indent=2)+'\n')
(RAW/'manifest.json').write_text(json.dumps(dict(recorded_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),records=records,note='Cached bytes preserved. Timestamps are manifest time, not claimed individual retrieval times. Regional data CC-BY4, credit provider field and DOEE compiler.'),indent=2)+'\n')
print('Frozen',len(records),'sources;',len(features),'regional records')
