"""Frozen timed cross-section comparison; instrument identity remains unresolved."""
import datetime as dt
import argparse
import json
import numpy as np
import pandas as pd
import pyarrow.parquet as pq
from environment_riverdale2024 import ROOT,RAW

PARAMS={'Dissolved oxygen (DO)':('00300','mg/L'),'pH':('00400','standard units'),
        'Temperature, water':('00010','deg C'),'Specific conductance':('00095','uS/cm')}
parser=argparse.ArgumentParser();parser.add_argument('--clock-shift-hours',type=int,choices=[-1,0,1],default=0);args=parser.parse_args()
suffix='' if args.clock_shift_hours==0 else '-timing-shift-'+str(args.clock_shift_hours)
allrows=pd.read_csv(RAW/'wqx3-riverdale-2024.csv',low_memory=False)
d=allrows[(allrows.Activity_TypeCode=='Sample-Integrated Horizontal Profile')&allrows.Result_Characteristic.isin(PARAMS)].copy()
d['number']=pd.to_numeric(d.Result_Measure,errors='coerce')
usable=(d.Result_MeasureStatusIdentifier=='Accepted')&d.Result_MeasureQualifierCode.isna()&d.number.notna()
d=d[usable].copy();assert set(d.Activity_StartTimeZone)=={'EST'}
d['utc']=pd.to_datetime(d.Activity_StartDate+'T'+d.Activity_StartTime).dt.tz_localize(dt.timezone(dt.timedelta(hours=-5))).dt.tz_convert('UTC')
d['utc']=d.utc+pd.Timedelta(hours=args.clock_shift_hours)
raw=pq.read_table(ROOT/'rawdata/raw/new/environment/anacostia/01649500.parquet',filters=[('time','>=',pd.Timestamp('2024-01-01',tz='UTC')),('time','<',pd.Timestamp('2025-01-01',tz='UTC')),('parameter_code','in',[x[0] for x in PARAMS.values()])]).to_pandas()
raw=raw[(raw.approval_status=='Approved')&raw.qualifier.map(lambda x:x is None or len(x)==0)].copy()
raw['number']=pd.to_numeric(raw.value,errors='coerce');raw=raw[raw.number.notna()]
rows=[]
for characteristic,(parameter,unit) in PARAMS.items():
    samples=d[d.Result_Characteristic==characteristic].sort_values('utc')
    observed_units=samples.Result_MeasureUnit.unique().tolist()
    # Preserve exact WQX3 units rather than silently normalize aliases.
    expected={'00300':['mg/L'],'00400':['standard units'],'00010':['deg C'],'00095':['uS/cm']}[parameter]
    assert observed_units==expected,(characteristic,observed_units)
    sensor=raw[raw.parameter_code==parameter].sort_values('time')
    # Parquet timestamps are microseconds; Timestamp.value is nanoseconds.
    # Normalize units explicitly before numerical nearest-time searches.
    times=sensor.time.dt.as_unit('ns').astype('int64').to_numpy();values=sensor.number.to_numpy()
    for _,sample in samples.iterrows():
        pos=int(np.searchsorted(times,sample.utc.value));candidates=[i for i in [pos-1,pos] if 0<=i<len(times)]
        best=min(candidates,key=lambda i:(abs(times[i]-sample.utc.value),times[i]))
        seconds=(times[best]-sample.utc.value)/1e9;within=abs(seconds)<=300
        rows.append(dict(activity_id=sample.Activity_ActivityIdentifier,date=sample.Activity_StartDate,
            reported_time=sample.Activity_StartTime,reported_zone=sample.Activity_StartTimeZone,
            sample_utc=sample.utc.isoformat(),sample_civil=sample.utc.tz_convert('America/New_York').isoformat(),
            characteristic=characteristic,parameter=parameter,unit=unit,sample_value=float(sample.number),
            continuous_time=sensor.iloc[best].time.isoformat(),time_difference_seconds=float(seconds),
            matched=within,continuous_value=float(values[best]) if within else None,
            difference=float(sample.number-values[best]) if within else None,
            collection_method=sample.SampleCollectionMethod_Name,
            analytical_method=sample.ResultAnalyticalMethod_Identifier))
out=pd.DataFrame(rows);out.to_csv(RAW/('horizontal-profile-pairs'+suffix+'.csv'),index=False)
summary=[]
for (date,characteristic),a in out.groupby(['date','characteristic']):
    b=a[a.matched];s=dict(date=date,characteristic=characteristic,observations=len(a),matched=len(b),
        sample_median=float(a.sample_value.median()),sample_range=[float(a.sample_value.min()),float(a.sample_value.max())])
    if len(b):s.update(continuous_median=float(b.continuous_value.median()),
        continuous_range=[float(b.continuous_value.min()),float(b.continuous_value.max())],
        median_difference=float(b.difference.median()),median_absolute_difference=float(abs(b.difference).median()),
        fraction_within_1=float((abs(b.difference)<=1).mean()))
    if characteristic=='Dissolved oxygen (DO)':s['descriptive_close_agreement_gate']=bool(len(b)>=3 and abs(b.difference).median()<=1 and (abs(b.difference)<=1).mean()>=.75)
    summary.append(s)
oxygen=[s for s in summary if s['characteristic']=='Dissolved oxygen (DO)']
summer=[s for s in oxygen if s['date'] in ['2024-06-04','2024-07-31']]
result=dict(method='Nearest approved continuous observation within five minutes; literal fixed EST reported sample times; no interpolation.',
    secondary_clock_shift_hours=args.clock_shift_hours,
    summer_dates=['2024-06-04','2024-07-31'],both_summer_profiles_pass=len(summer)==2 and all(s['descriptive_close_agreement_gate'] for s in summer),
    summary=summary,caveat='Horizontal-profile metadata identifies separate sampling geometry, not a unique instrument serial number. No overnight profile; no physical probe independence or sensor-fault conclusion established.')
(RAW/('horizontal-profile-result'+suffix+'.json')).write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
print(json.dumps(oxygen,indent=2))
