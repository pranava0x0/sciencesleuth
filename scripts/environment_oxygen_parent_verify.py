"""Recompute the monitoring endpoint directly from raw samples, without derived CSVs."""
from pathlib import Path
import json,hashlib
import pandas as pd
import numpy as np
import pyarrow.parquet as pq
P=Path('rawdata/raw/new/environment/anacostia/01649500.parquet')
columns=['parameter_code','time','value','approval_status','qualifier']
d=pq.read_table(P,columns=columns,filters=[('parameter_code','in',['00300','00010','00060']),('time','>=',pd.Timestamp('2008-01-01',tz='UTC')),('time','<',pd.Timestamp('2026-01-01',tz='UTC'))]).to_pandas()
d=d[d.approval_status.eq('Approved') & d.qualifier.map(lambda x:x is None or len(x)==0)].copy()
d['value']=pd.to_numeric(d.value,errors='coerce');d=d[d.value.notna()]
d['local']=d.time.dt.tz_convert('America/New_York');d=d[d.local.dt.month.between(6,9)].copy()
assert not d.duplicated(['parameter_code','time']).any()
d['hour']=d.local.dt.floor('h');d['year']=d.local.dt.year
# Derive cadence from hourly raw sample counts, separately for each year/parameter.
a=d.groupby(['parameter_code','year','hour']).value.agg(['size','median']).reset_index()
required=a.groupby(['parameter_code','year'])['size'].agg(lambda s:int(np.ceil(s.mode().iloc[0]*.75))).rename('required')
a=a.join(required,on=['parameter_code','year']);a.loc[a['size']<a.required,'median']=np.nan
a['date']=a.hour.dt.strftime('%Y-%m-%d');a['clock']=a.hour.dt.hour
wide=a.pivot(index=['date','clock'],columns='parameter_code',values='median')
rows=[]
for date,g in wide.groupby(level='date'):
 g=g.droplevel('date').reindex(range(24))
 if g['00300'].count()!=24 or g['00010'].count()<18 or g['00060'].count()<18:continue
 low=g['00300'].to_numpy()<5
 event=bool((low[:-1]&low[1:]).any());miss=event and g.at[12,'00300']>=5
 rows.append(dict(date=date,year=int(date[:4]),event=event,missed=bool(miss)))
x=pd.DataFrame(rows);x['interval']=np.where(x.year<=2016,'early','late')
z=x.groupby('interval').agg(eligible=('date','size'),events=('event','sum'),misses=('missed','sum')).to_dict('index')
assert z=={'early':{'eligible':1002,'events':20,'misses':20},'late':{'eligible':976,'events':87,'misses':75}},z
published=json.loads(Path('docs/data/anacostia-oxygen-monitoring.json').read_text());event_dates=set(x[x.event].date)
assert event_dates=={r['date'] for r in published['events']}
out={'source_sha256':hashlib.sha256(P.read_bytes()).hexdigest(),'result':z,'event_date_match':True,'same_raw_data':True}
Path('rawdata/raw/new/environment/anacostia-longterm/parent-verification.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps(out))
