"""Post hoc multistation chemistry test; frozen before new chemistry outcomes.

Method: .private/riverdale2024-plan.md. No causal or regulatory inference.
"""
from pathlib import Path
import hashlib
import json
import numpy as np
import pandas as pd
import pyarrow.parquet as pq

ROOT=Path(__file__).resolve().parents[1]
RAW=ROOT/'rawdata/raw/new/environment/riverdale2024'
PARAMS={'00300':'oxygen','00010':'temperature','00060':'discharge','00400':'ph','00095':'conductance'}
SITES=['01649500','01649190','01650800','01648010','01651760']

def runlength(a):
    best=current=0
    for v in a:
        current=current+1 if v else 0
        best=max(best,current)
    return best

def hourly(site):
    source=ROOT/'rawdata/raw/new/environment/anacostia/01649500.parquet' if site=='01649500' else RAW/(site+'.parquet')
    meta=json.loads((RAW/(site+'-metadata.json')).read_text())
    ids={x['properties']['parameter_code']:x['properties']['id'] for x in meta['features']
         if x['properties'].get('computation_identifier')=='Instantaneous'
         and x['properties']['parameter_code'] in PARAMS and x['properties'].get('sublocation_identifier') is None}
    d=pq.read_table(source,filters=[('time_series_id','in',list(ids.values())),
        ('time','>=',pd.Timestamp('2013-01-01',tz='UTC')),
        ('time','<',pd.Timestamp('2026-01-01',tz='UTC'))]).to_pandas()
    d['localtime']=d.time.dt.tz_convert('America/New_York')
    d=d[d.localtime.dt.month.between(6,9)].copy()
    d['numeric']=pd.to_numeric(d.value,errors='coerce')
    d['usable']=(d.approval_status=='Approved')&d.qualifier.map(lambda x:x is None or len(x)==0)&d.numeric.notna()
    assert not d.duplicated(['parameter_code','time']).any(),site
    out={};qc=[]
    for parameter,name in PARAMS.items():
        allseries=[]
        for year in range(2013,2026):
            a=d[(d.parameter_code==parameter)&(d.localtime.dt.year==year)]
            s=a[a.usable].set_index('localtime').numeric.sort_index()
            if s.empty:continue
            count=s.resample('h').count();positive=count[count>0]
            expected=int(positive.mode().iloc[0]);need=int(np.ceil(.75*expected))
            series=s.resample('h').median().where(count>=need)
            allseries.append(series)
            qc.append(dict(site=site,parameter=parameter,name=name,year=year,rows=len(a),
                approved_unqualified=int(a.usable.sum()),expected_per_hour=expected,required_per_hour=need,
                time_series_id=ids[parameter],unit=str(a.unit_of_measure.iloc[0])))
        out[name]=pd.concat(allseries) if allseries else pd.Series(dtype=float)
    h=pd.DataFrame(out).sort_index()
    h.to_csv(RAW/(site+'-hourly.csv'),index_label='local_time')
    return h,qc

def daily(site,h):
    rows=[]
    for date,a in h.groupby(h.index.normalize()):
        if not 6<=date.month<=9:continue
        a=a.reindex(pd.date_range(date,periods=24,freq='h'))
        row=dict(site=site,date=str(date.date()),year=date.year,
                 doy=date.dayofyear,block=(date-pd.Timestamp(year=date.year,month=6,day=1,tz=date.tz)).days//7)
        for name in PARAMS.values():
            s=a[name];row[name+'_hours']=int(s.notna().sum());row[name+'_mean']=s.mean()
            row[name+'_min']=s.min();row[name+'_max']=s.max()
            row[name+'_amplitude']=s.max()-s.min() if s.notna().sum()==24 else np.nan
            v=s[(s.index.hour>=14)&(s.index.hour<=17)];u=s[(s.index.hour>=4)&(s.index.hour<=7)]
            row[name+'_afternoon_minus_dawn']=v.mean()-u.mean() if v.notna().sum()==4 and u.notna().sum()==4 else np.nan
        row['eligible']=bool(row['oxygen_hours']==24 and row['temperature_hours']>=18 and row['discharge_hours']>=18 and row['discharge_mean']>0)
        o=a.oxygen
        row['oxygen_trough_hour']=int(o.idxmin().hour) if o.notna().any() else None
        row['oxygen_peak_hour']=int(o.idxmax().hour) if o.notna().any() else None
        row['oxygen_low_run']=runlength(o<5)
        for name in ['ph','conductance','temperature']:
            b=a[['oxygen',name]].dropna()
            row['oxygen_'+name+'_correlation']=b.oxygen.corr(b[name]) if len(b)==24 and b[name].std()>0 and b.oxygen.std()>0 else np.nan
        rows.append(row)
    return pd.DataFrame(rows)

def matches(d):
    rows=[]
    for site in SITES[:3]:
        a=d[(d.site==site)&d.eligible]
        hist=a[a.year<=2023]
        for _,day in a[a.year.isin([2024,2025])].iterrows():
            candidates=hist[(abs(hist.doy-day.doy)<=30)&
                (abs(hist.temperature_mean-day.temperature_mean)<=2)&
                (hist.discharge_mean.between(day.discharge_mean/2,day.discharge_mean*2))]
            ok=len(candidates)>=10 and candidates.year.nunique()>=5
            row=dict(site=site,date=day.date,year=day.year,block=day.block,
                matched_days=len(candidates),matched_years=candidates.year.nunique(),match_eligible=bool(ok),
                temperature_mean=day.temperature_mean,discharge_mean=day.discharge_mean,
                oxygen_ph_correlation=day.oxygen_ph_correlation,
                oxygen_conductance_correlation=day.oxygen_conductance_correlation,
                oxygen_afternoon_minus_dawn=day.oxygen_afternoon_minus_dawn,
                ph_afternoon_minus_dawn=day.ph_afternoon_minus_dawn)
            for name in ['oxygen','ph','conductance']:
                value=day[name+'_amplitude'];control=candidates[candidates[name+'_hours']==24]
                usable=ok and np.isfinite(value) and len(control)>=10 and control.year.nunique()>=5
                baseline=control[name+'_amplitude'].median() if usable else np.nan
                row[name+'_amplitude']=value;row[name+'_baseline']=baseline
                row[name+'_residual']=value-baseline
            row['matched_dates']=';'.join(candidates.date) if ok else ''
            rows.append(row)
    return pd.DataFrame(rows)

def bootstrap(a,column):
    a=a.dropna(subset=[column]);blocks=sorted(a.block.unique())
    if not len(a):return dict(days=0,blocks=0)
    values=[a.loc[a.block==b,column].to_numpy() for b in blocks]
    rng=np.random.default_rng(20261224)
    estimates=[np.median(np.concatenate([values[i] for i in row])) for row in rng.integers(0,len(values),(10000,len(values)))]
    blockmed=np.array([np.median(x) for x in values])
    return dict(days=len(a),blocks=len(blocks),median=float(a[column].median()),
        descriptive_block_bootstrap_95=list(map(float,np.quantile(estimates,[.025,.975]))),
        positive_block_fraction=float(np.mean(blockmed>0)),
        block_medians=[dict(block=int(b),days=len(v),median=float(np.median(v))) for b,v in zip(blocks,values)])

def main():
    dailyframes=[];quality=[]
    for site in SITES:
        h,q=hourly(site);dailyframes.append(daily(site,h));quality+=q
        print('Aggregated',site,flush=True)
    d=pd.concat(dailyframes,ignore_index=True);d.to_csv(RAW/'daily.csv',index=False)
    (RAW/'coverage-qc.json').write_text(json.dumps(quality,indent=2)+'\n')
    yearly=d.groupby(['site','year']).agg(days=('date','size'),eligible=('eligible','sum'),
        oxygen_complete=('oxygen_hours',lambda s:int((s==24).sum())),
        ph_complete=('ph_hours',lambda s:int((s==24).sum()))).reset_index()
    yearly.to_csv(RAW/'yearly-coverage.csv',index=False)
    m=matches(d);m.to_csv(RAW/'matched-days.csv',index=False)
    summary=[]
    for (site,year),a in m.groupby(['site','year']):
        s=bootstrap(a,'oxygen_residual');s.update(site=site,year=int(year))
        s['material_excess_gate']=bool(s['days']>=30 and s['blocks']>=8 and s['median']>1 and s['positive_block_fraction']>=.75) if s['days'] else False
        for p in ['ph','conductance']:
            s[p+'_amplitude_residual']=bootstrap(a,p+'_residual')
        for p in ['oxygen_ph_correlation','oxygen_conductance_correlation','oxygen_afternoon_minus_dawn','ph_afternoon_minus_dawn']:
            v=a.loc[a.match_eligible,p].dropna();s[p]=dict(days=len(v),median=float(v.median()) if len(v) else None)
        summary.append(s)
    comparisons=[];paired=[]
    for site in SITES[1:3]:
        a=m[m.site=='01649500'].merge(m[m.site==site],on=['date','year','block'],suffixes=('_target','_control'))
        a['difference']=a.oxygen_residual_target-a.oxygen_residual_control;a['control_site']=site
        paired.append(a)
        for year,b in a.groupby('year'):
            s=bootstrap(b,'difference');s.update(control_site=site,year=int(year),minimum_passed=s['days']>=20 and s['blocks']>=6)
            comparisons.append(s)
    pd.concat(paired,ignore_index=True).to_csv(RAW/'same-date-paired.csv',index=False)
    result=dict(post_hoc=True,plan_sha256=hashlib.sha256((ROOT/'.private/riverdale2024-plan.md').read_bytes()).hexdigest(),
        summary=summary,same_date_comparisons=comparisons,
        cautions=['2024 selected after prior oxygen-only inspection.',
            'Descriptive block intervals omit historical-match and instrument uncertainty.',
            'No causal source, metabolism rate, regulatory violation or tunnel-effect inference.',
            'Suppression and complete-case selection can hide extremes; pH shares the station sonde.'])
    (RAW/'result.json').write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
    print(json.dumps({k:result[k] for k in ['summary','same_date_comparisons']},indent=2))

if __name__=='__main__':main()
