"""Frozen event test for the 2023 CSO019 diversion outage. No causal identification.

Run with .venv-kepler/bin/python. Uses approved USGS Parquet observations and NOAA
daily rain. Plan: .private/anacostia-outage-plan.md. No missing-value interpolation.
"""
import collections
import datetime as dt
import hashlib
import json
from pathlib import Path
import numpy as np
import pandas as pd
import pyarrow.parquet as pq
from scipy.optimize import linear_sum_assignment

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / 'rawdata/raw/new/environment/anacostia'
SITES = ['01651812', '01649500', '01651000']
ZONE = 'America/New_York'
PARAMS = {'00300':'do', '00010':'temp', '00060':'flow', '00095':'conductivity', '00065':'stage', '63680':'turbidity'}

def localday(value):
    return pd.Timestamp(value, tz=ZONE)

def outage(day):
    return localday('2023-07-05') <= day <= localday('2023-08-29')

def prepare():
    qc = []
    hours = {}
    for site in SITES:
        p = RAW / (site + '.parquet')
        table = pq.read_table(p, filters=[('time','>=',pd.Timestamp('2023-04-01',tz='UTC')),('time','<',pd.Timestamp('2023-11-01',tz='UTC'))])
        d = table.to_pandas()
        assert not d.duplicated(['parameter_code','time']).any()
        d['numeric'] = pd.to_numeric(d.value, errors='coerce')
        d['flagged'] = d.qualifier.map(lambda x: x is not None and len(x)>0)
        keep = (d.approval_status == 'Approved') & ~d.flagged
        d['localtime'] = d.time.dt.tz_convert(ZONE)
        summaries = []
        for param, name in PARAMS.items():
            g = d[d.parameter_code == param]
            if g.empty:
                continue
            assert g.unit_of_measure.nunique() == 1
            s = g[keep.loc[g.index]].set_index('localtime').numeric.sort_index()
            # Require >=75% of the modal hourly sample count; target/control DO are 5-minute data.
            counts = s.resample('h').count()
            cadence_count = int(counts[counts>0].mode().iloc[0])
            hs = s.resample('h').median().where(counts >= int(np.ceil(cadence_count * .75)))
            hours[site+'_'+name] = hs
            summaries.append(dict(parameter=param, name=name, unit=g.unit_of_measure.iloc[0],
                                  total=len(g), approved_unflagged=len(s), expected_per_hour=cadence_count,
                                  good_hours=int(hs.notna().sum()), series_ids=list(g.time_series_id.unique())))
        qc.append(dict(site=site, file_sha256=hashlib.sha256(p.read_bytes()).hexdigest(), series=summaries))
    h = pd.DataFrame(hours)
    h.to_csv(RAW / 'hourly.csv', index_label='local_time')
    # Direct cross-representation validation against the independent legacy three-day JSON.
    legacy = json.loads((RAW / 'probe.json').read_text())['value']['timeSeries']
    validation = []
    for ts in legacy:
        site = ts['sourceInfo']['siteCode'][0]['value']
        param = ts['variable']['variableCode'][0]['value']
        vals = ts['values'][0]['value']
        if not vals or param not in PARAMS:
            continue
        d = pq.read_table(RAW / (site + '.parquet'), filters=[('parameter_code','=',param),('time','>=',pd.Timestamp('2023-07-01',tz=ZONE)),('time','<',pd.Timestamp('2023-07-04',tz=ZONE))]).to_pandas()
        a = pd.Series(pd.to_numeric(d.value).values, index=d.time)
        b = pd.Series([float(v['value']) for v in vals], index=pd.to_datetime([v['dateTime'] for v in vals],utc=True))
        joined = pd.concat([a.rename('a'),b.rename('b')],axis=1).dropna()
        error = float((joined.a-joined.b).abs().max())
        assert error < 1e-9 and len(joined)==len(b)
        validation.append(dict(site=site, parameter=param, matched=len(joined), maximum_absolute_error=error))
    return h, qc, validation

def daily(h, coverage=.75):
    n = h.resample('D').count()
    good = n >= int(np.ceil(24*coverage))
    out = h.resample('D').mean().where(good).add_suffix('_mean')
    out = out.join(h.resample('D').min().where(good).add_suffix('_min'))
    out = out.join(n.add_suffix('_hours'))
    rain = pd.DataFrame(json.loads((RAW/'dca-daily-2023.json').read_text()))
    rain.index = pd.to_datetime(rain.DATE).dt.tz_localize(ZONE)
    rain['mm'] = pd.to_numeric(rain.PRCP,errors='coerce')
    q = rain.PRCP_ATTRIBUTES.str.split(',').str[1]
    rain.loc[q!='','mm'] = np.nan
    return out.join(rain.mm.rename('rain_mm'))

def events(d, threshold=10, endpoint=1, metric='min'):
    rows=[]
    last=None
    for day in pd.date_range('2023-05-01','2023-09-30',tz=ZONE):
        if last is not None and (day-last).days<=endpoint+1:
            continue
        if not (d.at[day,'rain_mm']>=threshold and all(d.at[day-pd.Timedelta(days=k),'rain_mm']<2.5 for k in [1,2])):
            continue
        before=day-pd.Timedelta(days=1);after=day+pd.Timedelta(days=endpoint)
        if outage(before)!=outage(day) or outage(after)!=outage(day):
            continue
        cols=['01651812_do_'+metric,'01649500_do_'+metric]
        if d.loc[[before,after],cols].isna().any().any():
            continue
        change=d.loc[after,cols]-d.loc[before,cols]
        rows.append(dict(date=day.date().isoformat(),outage=outage(day),rain_mm=float(d.at[day,'rain_mm']),
                         temp_before=float(d.at[before,'01651812_temp_mean']),
                         flow_before=float(d.at[before,'01649500_flow_mean']),
                         flow_after=float(d.at[after,'01649500_flow_mean']),
                         downstream_before=float(d.at[before,cols[0]]),downstream_after=float(d.at[after,cols[0]]),
                         upstream_before=float(d.at[before,cols[1]]),upstream_after=float(d.at[after,cols[1]]),
                         downstream_change=float(change.iloc[0]),upstream_change=float(change.iloc[1]),
                         response=float(change.iloc[0]-change.iloc[1])))
        last=day
    return pd.DataFrame(rows)

def compare(e):
    a=e[e.outage];b=e[~e.outage]
    if a.empty or b.empty:
        return {'status':'No events in one comparison state'}
    cost=np.full((len(a),len(b)),1e6)
    for i,(_,x) in enumerate(a.iterrows()):
        for j,(_,y) in enumerate(b.iterrows()):
            t=abs(x.temp_before-y.temp_before);r=abs(np.log(x.rain_mm/y.rain_mm))
            if t<=2 and r<=np.log(2):
                cost[i,j]=t/2+r/np.log(2)
    i,j=linear_sum_assignment(cost)
    pairs=[dict(outage_date=a.iloc[x].date,online_date=b.iloc[y].date,
                delta_response=float(a.iloc[x].response-b.iloc[y].response),
                temperature_difference=float(a.iloc[x].temp_before-b.iloc[y].temp_before),
                rain_ratio=float(a.iloc[x].rain_mm/b.iloc[y].rain_mm)) for x,y in zip(i,j) if cost[x,y]<1e5]
    result=dict(n_outage=len(a),n_online=len(b),unmatched_mean_difference=float(a.response.mean()-b.response.mean()),
                outage_response_mean=float(a.response.mean()),online_response_mean=float(b.response.mean()),
                matched_pairs=pairs, matched_count=len(pairs), status='Insufficient matched evidence' if len(pairs)<4 else 'At least four matched pairs')
    if pairs:
        x=np.array([p['delta_response'] for p in pairs]);result['matched_mean_difference']=float(x.mean())
        result['matched_median_difference']=float(np.median(x))
        if len(x)>=4:
            rng=np.random.default_rng(20231219)
            boot=rng.choice(x,size=(20000,len(x)),replace=True).mean(axis=1)
            result['matched_event_bootstrap_95_interval']=np.quantile(boot,[.025,.975]).tolist()
    return result

def plot(d,e):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    d=d.loc['2023-05-01':'2023-09-30']
    fig,axes=plt.subplots(3,1,figsize=(11,8),sharex=True,gridspec_kw={'height_ratios':[2,1,1]})
    for code,label,color in [('01651812','Anacostia Park (downstream)','#145b70'),('01649500','Northeast Branch (upstream)','#a56724')]:
        axes[0].plot(d.index,d[code+'_do_min'],label=label,color=color,lw=1.3)
    axes[0].set_ylabel('Daily oxygen minimum\nmg/L; hourly medians')
    axes[0].legend(frameon=False,loc='upper right',fontsize=8)
    axes[1].bar(d.index,d.rain_mm,width=.8,color='#89aab0')
    axes[1].set_ylabel('DCA rain\nmm/day')
    axes[2].plot(d.index,d['01651812_temp_mean'],color='#145b70')
    axes[2].set_ylabel('Downstream water\ntemperature (°C)')
    for ax in axes:
        ax.axvspan(localday('2023-07-05'),localday('2023-08-30'),color='#b2543e',alpha=.12)
        ax.spines[['top','right']].set_visible(False)
        ax.grid(axis='y',alpha=.15)
    for date in e.date:
        axes[1].plot(localday(date),d.at[localday(date),'rain_mm']+2,'v',color='#303030',ms=4)
    fig.suptitle('2023 CSO 019 diversion outage: oxygen test lacked matched controls',x=.08,ha='left',fontsize=14)
    fig.text(.08,.91,'Shading: documented outage, July 5–August 29. Triangles: eight preset eligible storms.',fontsize=9)
    fig.text(.08,.025,'Approved USGS sensors + NOAA DCA rain. Only two temperature/rain-matched storm pairs; no causal conclusion.\nSource files, exclusions and all event values preserved in the reproducible analysis.',fontsize=9)
    fig.tight_layout(rect=[.04,.08,.99,.9])
    fig.savefig(RAW/'oxygen-outage-test.png',dpi=180)
    plt.close(fig)

def main():
    h,qc,validation=prepare();d=daily(h);d.to_csv(RAW/'daily.csv',index_label='local_date')
    e=events(d);e.to_csv(RAW/'primary-events.csv',index=False)
    sensitivity=[]
    for threshold,endpoint,coverage,metric in [(5,1,.75,'min'),(20,1,.75,'min'),(10,0,.75,'min'),(10,2,.75,'min'),(10,1,.90,'min'),(10,1,.75,'mean')]:
        ev=events(daily(h,coverage),threshold,endpoint,metric)
        sensitivity.append(dict(threshold_mm=threshold,endpoint_day=endpoint,coverage=coverage,metric=metric,comparison=compare(ev)))
    result=dict(generated_utc=dt.datetime.now(dt.timezone.utc).isoformat(),question='Was storm-associated downstream oxygen decline greater during the CSO019 diversion outage?',
                primary=compare(e),events=e.to_dict(orient='records'),sensitivities=sensitivity,qc=qc,legacy_crosscheck=validation,
                interpretation_limits=['Observed associations do not identify a causal tunnel effect.','Upstream Riverdale is a nontidal tributary and is not an exchangeable control for the tidal mainstem.','Outage is seasonal; matching temperature and rainfall does not remove all confounding.','Regional daily rain is not actual CSO discharge or precise local storm timing.','Only one downstream sensor and one season are available.'])
    (RAW/'result.json').write_text(json.dumps(result,indent=2)+'\n')
    plot(d,e)
    print(e.to_string(index=False));print(json.dumps(result['primary'],indent=2))

if __name__=='__main__':
    main()
