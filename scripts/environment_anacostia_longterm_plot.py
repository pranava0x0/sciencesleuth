"""Visualize frozen results without implying a trend or tunnel effect."""
from pathlib import Path
import numpy as np
import pandas as pd
import pyarrow.parquet as pq
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

ROOT=Path(__file__).resolve().parents[1]
RAW=ROOT/'rawdata/raw/new/environment/anacostia-longterm'
d=pd.read_csv(RAW/'daily.csv')
d=d[(d.oxygen_hours==24)&(d.temperature_hours>=18)&(d.discharge_hours>=18)]
h=pd.read_csv(RAW/'hourly.csv')
h['t']=pd.to_datetime(h.local_time,utc=True).dt.tz_convert('America/New_York')
h['date']=h.t.dt.strftime('%Y-%m-%d');h['year']=h.t.dt.year;h['hour']=h.t.dt.hour
h=h[h.date.isin(d.date)]
h['below']=h.oxygen<5
grid=h.groupby(['year','hour']).below.mean().unstack().reindex(range(2008,2026))*100

fig=plt.figure(figsize=(15,9),layout='constrained')
gs=fig.add_gridspec(3,2,width_ratios=[1.1,1])
ax=fig.add_subplot(gs[:,0])
im=ax.imshow(grid.to_numpy(),origin='upper',aspect='auto',cmap='magma',vmin=0,vmax=50,extent=[-.5,23.5,2025.5,2007.5])
ax.set_xticks([0,4,8,12,16,20,23]);ax.set_yticks(range(2008,2026));ax.set_xlabel('Local clock hour (EDT, UTC−4)')
ax.set_title('Low hourly oxygen is often absent at noon',loc='left',fontsize=13,pad=12)
ax.axvline(12,color='#3ac6c0',lw=1.5);ax.axhline(2016.5,color='white',lw=1,ls='--')
ax.text(12.4,2008,'Noon',color='#3ac6c0',fontsize=10,va='top')
cbar=fig.colorbar(im,ax=ax,shrink=.7,pad=.03)
cbar.set_label('Percent of eligible days with hourly median <5 mg/L')

source=ROOT/'rawdata/raw/new/environment/anacostia/01649500.parquet'
for i,(date,label) in enumerate([('2008-08-05','First early-period event'),('2019-07-09','Start of the extended 2019 episode'),('2024-06-03','Illustrative 2024 daily cycle')]):
 ax=fig.add_subplot(gs[i,1])
 start=pd.Timestamp(date,tz='America/New_York');end=start+pd.Timedelta(days=1)
 raw=pq.read_table(source,filters=[('parameter_code','=','00300'),('time','>=',start),('time','<',end)]).to_pandas()
 raw=raw[(raw.approval_status=='Approved')&raw.qualifier.map(lambda a:a is None or len(a)==0)].copy()
 raw['t']=raw.time.dt.tz_convert('America/New_York')
 raw['x']=(raw.t-start).dt.total_seconds()/3600
 raw['v']=pd.to_numeric(raw.value)
 cadence=raw.t.diff().dt.total_seconds().mode().iloc[0]
 raw.loc[raw.t.diff().dt.total_seconds()>cadence*1.01,'v']=np.nan
 ax.plot(raw.x,raw.v,color='#006b8f',lw=1.2,label='Native approved readings')
 a=h[h.date==date];ax.scatter(a.hour+.5,a.oxygen,s=13,color='#172e41',zorder=3,label='Hourly median')
 ax.axhline(5,color='#c44e34',ls='--',lw=1);ax.axvspan(12,13,color='#3ac6c0',alpha=.2,label='Noon hourly bin')
 ax.set(xlim=(0,24),ylim=(0,15),ylabel='Oxygen (mg/L)')
 ax.set_title(f'{date} · {label}',loc='left',fontsize=11)
 ax.set_xticks([0,4,8,12,16,20,24]);ax.grid(alpha=.15)
 if i==0:ax.legend(loc='upper right',fontsize=8,frameon=False)
 if i==2:ax.set_xlabel('Local clock hour (EDT, UTC−4)')
fig.suptitle('Northeast Branch Anacostia River at Riverdale, Maryland\nA simulated noon observation missed 20/20 early and 75/87 later low-oxygen days',fontsize=16,x=.02,ha='left')
fig.text(.02,-.035,'June–September 2008–2025 · USGS 01649500 · complete 24-hour days only · event = two consecutive hourly medians <5 mg/L\nSingle upstream station; no tunnel-effect or adjusted-trend claim. Historical censoring limits year comparisons. Examples selected after analysis.',fontsize=10)
fig.savefig(RAW/'oxygen-monitoring-blind-spot.png',dpi=180,bbox_inches='tight')
plt.close(fig)
print(RAW/'oxygen-monitoring-blind-spot.png')
