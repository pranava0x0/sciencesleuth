#!/usr/bin/env python3
"""Independent plate inventory screen; no claimed image-level confirmation.
.venv-kepler/bin/python scripts/environment_independent_archives.py [--fetch]
WFPDB metadata via GAVO. Instrument ang_size interpreted conservatively as square
side: distance<half diagonal only identifies possible coverage, NOT exactfootprint.
"""
import urllib.request,urllib.parse,json,csv,math,sys,hashlib
from pathlib import Path
from astropy.coordinates import SkyCoord
from astropy.time import Time
import astropy.units as u
P=Path('rawdata/raw/new/stellar-depth')
queries=[('wfpdb-1982-all.csv','SELECT * FROM wfpdb.main WHERE epoch BETWEEN 1982.83 AND 1983.09'),('wfpdb-instruments-all.csv','SELECT * FROM wfpdb.archives'),('applause-gavo-1982.csv',"SELECT * FROM applause.main WHERE t_min BETWEEN 45270 AND 45360 AND 1=CONTAINS(POINT('ICRS',357.2163264,51.4608792),s_region)")]
provenance=[]
for name,q in queries:
 url='https://dc.g-vo.org/tap/sync?'+urllib.parse.urlencode(dict(REQUEST='doQuery',LANG='ADQL',FORMAT='csv',QUERY=q));f=P/name
 if '--fetch' in sys.argv or not f.exists():urllib.request.urlretrieve(url,f)
 provenance.append(dict(url=url,query=q,path=str(f),sha256=hashlib.sha256(f.read_bytes()).hexdigest()))
a=list(csv.DictReader((P/'wfpdb-instruments-all.csv').open()));rows=list(csv.DictReader((P/'wfpdb-1982-all.csv').open()));t=SkyCoord(357.2163264*u.deg,51.4608792*u.deg);by={}
for x in a:
 if x['ang_size']:by.setdefault(x['instr_id'],[]).append(x)
ans=[]
for x in rows:
 if not x['raj2000'] or not x['dej2000']:continue
 distance=float(t.separation(SkyCoord(float(x['raj2000'])*u.deg,float(x['dej2000'])*u.deg)).deg)
 for inst in by.get(x['instr_id'],[]):
  field=float(inst['ang_size'])
  if distance<field/math.sqrt(2):ans.append(dict(x,distance_deg=distance,instrument_field_deg=field,within_half_field=bool(distance<field/2),date=Time(float(x['epoch']),format='jyear').isot,instrument=inst['instr_name']))
ans.sort(key=lambda x:x['date']);out=dict(inventory_rows=len(rows),candidate_count=len(ans),december_candidates=sum(x['date'].startswith('1982-12') for x in ans),candidates=ans,provenance=provenance,limits='Catalog completeness, platefieldrotation, footprintshape, coordinatequality and actual scanavailability unverified. No Decembercandidate in this catalogsnapshot is not evidence no observation exists elsewhere. No original Sonneberg image retrieved. PrimarySOPHIAposter reports substantial digitization but does not provide direct imageaccess. Do not emailarchive without userauthorization.')
(P/'independent-coverage-candidates.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps({k:v for k,v in out.items() if k not in ['candidates','provenance']},indent=2))
