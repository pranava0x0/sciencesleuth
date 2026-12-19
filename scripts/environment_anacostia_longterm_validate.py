"""Independent grouping/median validation plus descriptive post-primary checks."""
from pathlib import Path
from collections import defaultdict
from statistics import median
import json
import numpy as np
import pandas as pd
import pyarrow.parquet as pq

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT/'rawdata/raw/new/environment/anacostia-longterm'
SOURCE = ROOT/'rawdata/raw/new/environment/anacostia/01649500.parquet'
ZONE = 'America/New_York'

d = pq.read_table(SOURCE, filters=[('parameter_code','=','00300'),
    ('time','>=',pd.Timestamp('2008-01-01',tz='UTC')),
    ('time','<',pd.Timestamp('2026-01-01',tz='UTC'))]).to_pandas()
d = d[(d.approval_status=='Approved') & d.qualifier.map(lambda a:a is None or len(a)==0)].copy()
d['numeric'] = pd.to_numeric(d.value)
d['localtime'] = d.time.dt.tz_convert(ZONE)
all_approved = d.copy()
d = d[(d.localtime.dt.month>=6)&(d.localtime.dt.month<=9)]
q = json.loads((RAW/'coverage-qc.json').read_text())
required = {a['year']:a['required_per_hour'] for a in q if a['parameter']=='00300'}
groups = defaultdict(list); daily_raw = defaultdict(list); native = defaultdict(list)
for t,v in zip(d.localtime,d.numeric):
    key = (str(t.date()),t.hour)
    groups[key].append(float(v)); daily_raw[key[0]].append(float(v))
    native[key[0]].append((t,float(v)))
hours = {key:median(vals) for key,vals in groups.items() if len(vals)>=required[int(key[0][:4])]}
daily = pd.read_csv(RAW/'daily.csv')
eligible = daily[(daily.oxygen_hours==24)&(daily.temperature_hours>=18)&(daily.discharge_hours>=18)]
independent = []; event_detail = []
for interval in ['early','late']:
    e = eligible[eligible.interval==interval]
    counts={}; details=[]
    for threshold in [4,5,6]:
        event=missed=0
        for date in e.date:
            vals=[hours[(date,h)] for h in range(24)]
            run=longest=0
            for value in vals:
                run=run+1 if value<threshold else 0
                longest=max(longest,run)
            if longest>=2:
                event+=1;missed+=int(vals[12]>=threshold)
                if threshold==5:
                    samples=native[date]
                    diffs=np.diff([x[0].timestamp() for x in samples])/60
                    cadence=float(pd.Series(diffs).mode().iloc[0])
                    start=None;previous=None;maximum=0
                    for t,v in samples:
                        if v>=5 or (previous is not None and (t-previous).total_seconds()/60>cadence*1.01):
                            start=None
                        if v<5:
                            if start is None:start=t
                            maximum=max(maximum,(t-start).total_seconds()/60)
                        previous=t
                    event_detail.append(dict(date=date,interval=interval,noon=vals[12],
                        raw_min=min(daily_raw[date]),max_consecutive_low_hourly_bins=longest,
                        native_cadence_minutes=cadence,native_longest_low_first_to_last_minutes=maximum))
        counts[str(threshold)]=dict(events=event,missed=missed,missed_fraction=missed/event if event else None)
    independent.append(dict(interval=interval,eligible_days=len(e),thresholds=counts))
primary=json.loads((RAW/'result.json').read_text())['primary']
for a,b in zip(independent,primary):
    assert a['eligible_days']==b['eligible_days']
    assert a['thresholds']['5']['events']==b['event_days']
    assert a['thresholds']['5']['missed']==b['missed_days']

# Official daily minima are independently published summaries of the same sensor.
off=pq.read_table(RAW/'daily-official.parquet',filters=[('parameter_code','=','00300'),('statistic_id','=','00002')]).to_pandas()
off=off[(off.approval_status=='Approved') & off.qualifier.map(lambda a:a is None or len(a)==0)]
om={str(t):float(v) for t,v in zip(off.time,off.value)}
comparison=[]
for date in eligible.date:
    if date in om:
        comparison.append(dict(date=date,raw_min=min(daily_raw[date]),official_min=om[date],
                               difference=min(daily_raw[date])-om[date]))
comp=pd.DataFrame(comparison)
comp.to_csv(RAW/'daily-minimum-comparison.csv',index=False)
pd.DataFrame(event_detail).to_csv(RAW/'native-event-validation.csv',index=False)

# Equal 15-minute sampling grid sensitivity, restricted to the original eligible days.
g15=defaultdict(list)
for t,v in zip(d.localtime,d.numeric):
    if t.minute%15==0:g15[(str(t.date()),t.hour)].append(float(v))
h15={k:median(v) for k,v in g15.items() if len(v)>=3}
sens=[]
for interval in ['early','late']:
    event=missed=n=0
    for date in eligible.loc[eligible.interval==interval,'date']:
        if not all((date,h) in h15 for h in range(24)):continue
        n+=1;run=longest=0
        for h in range(24):
            run=run+1 if h15[(date,h)]<5 else 0;longest=max(longest,run)
        if longest>=2:event+=1;missed+=int(h15[(date,12)]>=5)
    sens.append(dict(interval=interval,eligible_days=n,event_days=event,missed_days=missed))

result=dict(independent_primary_and_threshold_sensitivity=independent,
            official_daily_minimum_comparison=dict(days=len(comp),exact_matches=int((comp.difference.abs()<1e-8).sum()),
                maximum_absolute_difference=float(comp.difference.abs().max()),
                differences=comp[comp.difference.abs()>1e-8].to_dict('records')),
            equal_15_minute_grid_sensitivity=sens,
            native_event_minimum_run_minutes=float(min(x['native_longest_low_first_to_last_minutes'] for x in event_detail)),
            caveats=['Official daily summaries are another representation of the same observations, not independent instruments.',
                     'Two low hourly medians do not imply every instant was low for two full hours.',
                     'Thresholds 4 and 6 and equal-cadence sensitivity were specified after the primary analysis.'])

# Diagnose daily-summary window conventions separately from the frozen civil-day
# calculation. Both endpoints of the 00:00-to-24:00 fixed EST window are included.
mins=[]
for epsilon in [0,1]:
    dates=(all_approved.time-pd.Timedelta(hours=5)-pd.Timedelta(microseconds=epsilon)).dt.floor('D').dt.tz_localize(None)
    mins.append(all_approved.groupby(dates).numeric.min())
inclusive=pd.concat(mins,axis=1).min(axis=1)
off['date']=pd.to_datetime(off.time)
off['numeric']=pd.to_numeric(off.value)
check=off.set_index('date').numeric.to_frame('official_min').join(inclusive.rename('raw_min')).loc[pd.to_datetime(eligible.date)]
check['difference']=check.raw_min-check.official_min
check.to_csv(RAW/'daily-standard-time-inclusive-comparison.csv')
result['official_daily_fixed_EST_inclusive_comparison']=dict(days=len(check),
    exact_matches=int((check.difference.abs()<1e-8).sum()),
    maximum_absolute_difference=float(check.difference.abs().max()),
    interpretation='Empirical window reconciliation; does not change the primary civil EDT day/noon definition.')
event_dates=pd.DataFrame(event_detail).date
selected=comp[comp.date.isin(event_dates)]
result['primary_events_official_daily_confirmation']=dict(days=len(selected),
    approved_daily_min_below5=int((selected.official_min<5).sum()))
api=json.loads((RAW/'continuous-probe-2024.json').read_text())
ap=pd.DataFrame([x['properties'] for x in api['features']])
ap['time']=pd.to_datetime(ap.time,utc=True);ap['numeric']=pd.to_numeric(ap.value)
joint=all_approved.set_index('time').numeric.to_frame('parquet').join(ap.set_index('time').numeric.rename('api')).dropna()
assert len(joint)==len(ap)
result['continuous_API_cross_representation']=dict(points=len(joint),
    maximum_absolute_difference=float((joint.parquet-joint.api).abs().max()))
metadata=json.loads((RAW/'oxygen-metadata.json').read_text())
result['continuous_series_suppression_metadata']=[x['properties']['thresholds'] for x in metadata['features'] if x['properties']['computation_identifier']=='Instantaneous'][0]
result['caveats'].append('Metadata declares suppression below 3.5 mg/L for Oct 2016–Nov 2018, then below 0. Complete cases cannot estimate unbiased prevalence or change over time.')
(RAW/'validation-result.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps({k:v for k,v in result.items() if k not in ['official_daily_minimum_comparison','continuous_series_suppression_metadata']},indent=2))
