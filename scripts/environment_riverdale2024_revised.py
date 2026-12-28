"""Separate post hoc sensitivity for Approved, solely REVISED discharge."""
from pathlib import Path
import json
import numpy as np
import pandas as pd
import pyarrow.parquet as pq
from environment_riverdale2024 import ROOT,RAW,SITES,daily,matches,bootstrap

OUT=RAW/'quality-revised-sensitivity';OUT.mkdir(exist_ok=True)
frames=[];quality=[]
for site in SITES[:3]:
    h=pd.read_csv(RAW/(site+'-hourly.csv'),index_col=0)
    h.index=pd.to_datetime(h.index,utc=True).tz_convert('America/New_York')
    source=ROOT/'rawdata/raw/new/environment/anacostia/01649500.parquet' if site=='01649500' else RAW/(site+'.parquet')
    d=pq.read_table(source,filters=[('parameter_code','==','00060'),('time','>=',pd.Timestamp('2013-01-01',tz='UTC')),('time','<',pd.Timestamp('2026-01-01',tz='UTC'))]).to_pandas()
    d['localtime']=d.time.dt.tz_convert('America/New_York');d=d[d.localtime.dt.month.between(6,9)].copy()
    d['numeric']=pd.to_numeric(d.value,errors='coerce')
    acceptable=d.qualifier.map(lambda x:x is None or len(x)==0 or set(x)=={'REVISED'})
    d['usable']=(d.approval_status=='Approved')&acceptable&d.numeric.notna()
    series=[]
    for year,a in d.groupby(d.localtime.dt.year):
        s=a[a.usable].set_index('localtime').numeric.sort_index();count=s.resample('h').count()
        expected=int(count[count>0].mode().iloc[0]);need=int(np.ceil(expected*.75))
        series.append(s.resample('h').median().where(count>=need))
        quality.append(dict(site=site,year=int(year),accepted=int(a.usable.sum()),expected_per_hour=expected,required_per_hour=need,
            revised_only_accepted=int((a.usable&a.qualifier.map(lambda x:x is not None and len(x)>0 and set(x)=={'REVISED'})).sum())))
    h['discharge']=pd.concat(series).reindex(h.index);h.to_csv(OUT/(site+'-hourly.csv'),index_label='local_time')
    frames.append(daily(site,h));print('Prepared',site,flush=True)
d=pd.concat(frames,ignore_index=True);d.to_csv(OUT/'daily.csv',index=False)
m=matches(d);m.to_csv(OUT/'matched-days.csv',index=False)
(OUT/'coverage-qc.json').write_text(json.dumps(quality,indent=2)+'\n')
summary=[];comparisons=[]
for (site,year),a in m.groupby(['site','year']):
    r=bootstrap(a,'oxygen_residual');r.update(site=site,year=int(year));summary.append(r)
for site in SITES[1:3]:
    a=m[m.site=='01649500'].merge(m[m.site==site],on=['date','year','block'],suffixes=('_target','_control'))
    a['difference']=a.oxygen_residual_target-a.oxygen_residual_control
    a.to_csv(OUT/('paired-'+site+'.csv'),index=False)
    for year,b in a.groupby('year'):
        r=bootstrap(b,'difference');r.update(control_site=site,year=int(year),minimum_passed=r['days']>=20 and r['blocks']>=6);comparisons.append(r)
result=dict(post_hoc_quality_sensitivity=True,change='Admit Approved discharge with only REVISED qualifier; no other quality relaxation.',summary=summary,same_date_comparisons=comparisons)
(OUT/'result.json').write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
print(json.dumps([{k:v for k,v in r.items() if k!='block_medians'} for r in summary+comparisons],indent=2))
