"""Actual approved chemistry and fixed matched comparisons; post hoc label retained."""
import json
from zoneinfo import ZoneInfo
import numpy as np
import pandas as pd
import pyarrow.parquet as pq
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
from environment_riverdale2024 import ROOT,RAW

d=pd.read_csv(RAW/'daily.csv',dtype={'site':str});m=pd.read_csv(RAW/'matched-days.csv',dtype={'site':str})
colors={'01649500':'#bd4b32','01650800':'#287b94'}
names={'01649500':'Northeast Branch at Riverdale','01650800':'Sligo Creek near Takoma Park'}
fig,axes=plt.subplots(1,3,figsize=(15,4.7),layout='constrained')
for site in colors:
    a=d[(d.site==site)&d.eligible]
    g=a.groupby('year').oxygen_amplitude
    years=sorted(a.year.unique());q=g.quantile([.25,.5,.75]).unstack()
    axes[0].plot(years,q.loc[years,.5],color=colors[site],marker='.',label=names[site])
    axes[0].fill_between(years,q.loc[years,.25],q.loc[years,.75],color=colors[site],alpha=.12)
    a=m[(m.site==site)&(m.year==2024)].dropna(subset=['oxygen_residual'])
    g=a.groupby('block').oxygen_residual
    axes[1].plot(g.median().index*7+3,g.median(),marker='.',color=colors[site],label=names[site])
axes[0].set(xlabel='Summer year',ylabel='Daily oxygen amplitude (mg/L)',title='Hourly maximum minus minimum')
axes[0].text(.02,.97,'Median and middle 50% of eligible days',transform=axes[0].transAxes,va='top',fontsize=9)
axes[0].legend(fontsize=8,loc='lower left');axes[0].set_xticks([2013,2016,2019,2022,2025])
axes[1].set_ylim(-1.5,8);axes[1].axhline(0,color='gray',lw=.8);axes[1].set(xlabel='Days since June 1, 2024',ylabel='Matched amplitude residual (mg/L)',title='2024 weekly median residuals')
axes[1].text(.02,.97,'Same-site historical days matched by\nseason, water temperature and discharge',transform=axes[1].transAxes,va='top',fontsize=9)
for i,(year,color) in enumerate([(2024,'#bd4b32'),(2025,'#9a867d')]):
    a=m[(m.site=='01649500')&(m.year==year)].dropna(subset=['oxygen_residual'])
    blocks=a.groupby('block').oxygen_residual.median()
    axes[2].scatter(np.full(len(blocks),i)+np.linspace(-.13,.13,len(blocks)),blocks,color=color,alpha=.8,s=25)
    axes[2].hlines(a.oxygen_residual.median(),i-.22,i+.22,color='black',lw=2)
axes[2].set_xticks([0,1],['2024\n115 matched days','2025\n97 matched days'])
axes[2].set_ylim(-1.5,8);axes[2].axhline(0,color='gray',lw=.8);axes[2].set(ylabel='Matched amplitude residual (mg/L)',title='Riverdale: excess did not persist')
axes[2].text(.02,.97,'Dots: seven-day block medians\nBlack line: median across matched days',transform=axes[2].transAxes,va='top',fontsize=9)
for ax in axes:ax.grid(alpha=.15)
fig.suptitle('Post hoc 2024 episode: larger oxygen swings at Riverdale',x=.02,ha='left',fontsize=16)
fig.text(.02,-.05,'Approved, unqualified USGS observations; June–September. No interpolation. Historical controls: 2013–2023, ≥10 days across ≥5 years.\n2024 was selected after oxygen-only inspection. This is a descriptive episode comparison, not a causal trend, pollution-source finding, or tunnel-effect estimate.',fontsize=10)
fig.savefig(RAW/'riverdale2024-matched.png',dpi=180,bbox_inches='tight');plt.close(fig)

fig,axes=plt.subplots(4,2,figsize=(13,10),layout='constrained',sharex=True)
params=[('00300','Dissolved oxygen (mg/L)'),('00400','pH (standard units)'),('00010','Water temperature (°C)'),('00060','Discharge (ft³/s)')]
start=pd.Timestamp('2024-06-01',tz='America/New_York');end=pd.Timestamp('2024-06-08',tz='America/New_York')
for column,site in enumerate(colors):
    source=ROOT/'rawdata/raw/new/environment/anacostia/01649500.parquet' if site=='01649500' else RAW/(site+'.parquet')
    raw=pq.read_table(source,filters=[('time','>=',start.tz_convert('UTC')),('time','<',end.tz_convert('UTC')),('parameter_code','in',[p[0] for p in params])]).to_pandas()
    raw=raw[(raw.approval_status=='Approved')&raw.qualifier.map(lambda x:x is None or len(x)==0)].copy()
    raw['numeric']=pd.to_numeric(raw.value,errors='coerce');raw['localtime']=raw.time.dt.tz_convert('America/New_York')
    for row,(parameter,label) in enumerate(params):
        ax=axes[row,column];a=raw[raw.parameter_code==parameter].set_index('localtime').numeric.sort_index()
        # Exact native 5-minute grid, inserting NaN only to break lines at gaps.
        a=a.reindex(pd.date_range(start,end,freq='5min',inclusive='left'))
        ax.plot(a.index,a,color=colors[site],lw=.8)
        ax.set_ylabel(label);ax.grid(alpha=.15)
        if row==0:ax.axhline(5,color='gray',ls=':',lw=1);ax.set_title(names[site]+' · USGS '+site,fontsize=11)
        if row==3:ax.set_yscale('log');ax.set_xlabel('2024 local civil time (EDT)')
        for day in pd.date_range(start,end,freq='D',inclusive='left'):
            ax.axvspan(day+pd.Timedelta(hours=4),day+pd.Timedelta(hours=8),color='gray',alpha=.08)
            ax.axvspan(day+pd.Timedelta(hours=14),day+pd.Timedelta(hours=18),color='#ddac51',alpha=.08)
        ax.xaxis.set_major_formatter(mdates.DateFormatter('%b %d',tz=ZoneInfo('America/New_York')))
        ax.set_xlim(start,end)
for row in range(3):
    bounds=[ax.get_ylim() for ax in axes[row,:]]
    for ax in axes[row,:]:ax.set_ylim(min(b[0] for b in bounds),max(b[1] for b in bounds))
fig.suptitle('Actual five-minute observations: first week of June 2024',x=.02,ha='left',fontsize=16)
fig.text(.02,-.035,'Gray: 04:00–07:59; gold: 14:00–17:59. Missing/flagged observations break lines; no interpolation. Top three rows share scales; flow scales differ.\nOxygen and pH at a station share a sonde. Their coupled cycle is consistent with biology but does not identify a source or rule out probe behavior.',fontsize=10)
fig.savefig(RAW/'riverdale2024-native-week.png',dpi=180,bbox_inches='tight');plt.close(fig)
print('Wrote two figures')
