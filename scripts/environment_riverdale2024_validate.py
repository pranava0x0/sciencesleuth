"""Cross-representation QA and direct checks of saved matching and raw chemistry."""
import json
import numpy as np
import pandas as pd
import pyarrow.parquet as pq
from environment_riverdale2024 import ROOT,RAW

source=ROOT/'rawdata/raw/new/environment/anacostia/01649500.parquet'
api=json.loads((RAW/'modern-ph-june2024.json').read_text())
a=pd.DataFrame([v['properties'] for v in api['features']]);a['time']=pd.to_datetime(a.time,utc=True);a['number']=pd.to_numeric(a.value)
d=pq.read_table(source,filters=[('parameter_code','==','00400'),('time','>=',a.time.min()),('time','<=',a.time.max())]).to_pandas()
d['number']=pd.to_numeric(d.value);join=a.merge(d,on='time',suffixes=('_api','_frozen'),validate='one_to_one')
assert len(join)==len(a)==len(d)
assert np.all(join.number_api==join.number_frozen)
assert np.all(join.approval_status_api==join.approval_status_frozen)
daily=pd.read_csv(RAW/'daily.csv',dtype={'site':str});matched=pd.read_csv(RAW/'matched-days.csv',dtype={'site':str})
old=pd.read_csv(ROOT/'rawdata/raw/new/environment/anacostia-longterm/daily.csv')
t=daily[daily.site=='01649500'].merge(old,on='date',suffixes=('_new','_old'),validate='one_to_one')
for p in ['oxygen_mean','oxygen_min','oxygen_max','temperature_mean','discharge_mean']:
    assert np.allclose(t[p+'_new'],t[p+'_old'],equal_nan=True),p
# Verify every stored match against source rows, independent of the matching helper.
checks=[]
for _,row in matched[matched.match_eligible].iterrows():
    dates=row.matched_dates.split(';')
    hist=daily[(daily.site==row.site)&daily.date.isin(dates)]
    target=daily[(daily.site==row.site)&(daily.date==row.date)].iloc[0]
    assert len(hist)==row.matched_days and hist.year.nunique()==row.matched_years
    assert hist.eligible.all() and hist.year.between(2013,2023).all()
    assert (abs(hist.doy-target.doy)<=30).all()
    assert (abs(hist.temperature_mean-target.temperature_mean)<=2).all()
    assert hist.discharge_mean.between(target.discharge_mean/2,target.discharge_mean*2).all()
    assert abs(row.oxygen_baseline-hist.oxygen_amplitude.median())<1e-10
    checks.append(row.date)
result=dict(modern_api_ph_rows=len(a),exact_ph_values_and_approval_match=True,
    prior_oxygen_pipeline_daily_rows=len(t),prior_daily_oxygen_temperature_flow_exact=True,
    saved_matched_day_sets_checked=len(checks),all_frozen_match_bounds_and_baselines_verified=True,
    independence_limit='Modern API and STAC are representations of the same USGS observations, not independent probes.')
(RAW/'validation.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result,indent=2))
