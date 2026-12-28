"""Cheap inventory of historical field profiles; no outcome analysis here."""
from pathlib import Path
from urllib.parse import urlencode
import subprocess
import json
import hashlib
import pandas as pd

ROOT=Path(__file__).resolve().parents[1]
RAW=ROOT/'rawdata/raw/new/environment/riverdale2024/profile-history';RAW.mkdir(exist_ok=True)
manifest=[];coverage=[]
for site in ['01649500','01649190','01650800']:
    url='https://www.waterqualitydata.us/wqx3/Result/search?'+urlencode(dict(siteid='USGS-'+site,pCode='00300',startDateLo='01-01-2013',startDateHi='12-31-2025',mimeType='csv',zip='no',dataProfile='fullPhysChem'))
    file=RAW/(site+'-oxygen-2013-2025.csv')
    if not file.exists():
        temporary=file.with_suffix('.csv.partial')
        r=subprocess.run(['curl','--location','--fail','--silent','--show-error','--max-time','45',url,'-o',str(temporary)],capture_output=True,text=True)
        if r.returncode:manifest.append(dict(site=site,url=url,error=r.stderr));continue
        temporary.rename(file)
    d=pd.read_csv(file,low_memory=False)
    a=d[d.Activity_TypeCode=='Sample-Integrated Horizontal Profile']
    counts=a.groupby(a.Activity_StartDate.str[:4]).Activity_StartDate.nunique().to_dict()
    coverage.append(dict(site=site,rows=len(d),types=d.Activity_TypeCode.value_counts().to_dict(),profile_dates_by_year=counts))
    manifest.append(dict(site=site,url=url,file=file.name,bytes=file.stat().st_size,sha256=hashlib.sha256(file.read_bytes()).hexdigest()))
(RAW/'acquisition.json').write_text(json.dumps(manifest,indent=2)+'\n')
(RAW/'coverage.json').write_text(json.dumps(coverage,indent=2)+'\n')
print(json.dumps(coverage,indent=2))
