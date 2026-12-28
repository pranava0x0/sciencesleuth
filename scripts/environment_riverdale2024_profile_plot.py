"""Show actual horizontal-profile measurements against approved fixed-sensor data."""
from zoneinfo import ZoneInfo
import pandas as pd
import pyarrow.parquet as pq
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
from environment_riverdale2024 import ROOT,RAW

pairs=pd.read_csv(RAW/'horizontal-profile-pairs.csv',dtype={'parameter':str})
dates=['2024-06-04','2024-07-31']
source=ROOT/'rawdata/raw/new/environment/anacostia/01649500.parquet'
fig,axes=plt.subplots(3,2,figsize=(12,9),layout='constrained')
for j,date in enumerate(dates):
    midnight=pd.Timestamp(date,tz='America/New_York');end=midnight+pd.Timedelta(days=1)
    raw=pq.read_table(source,filters=[('time','>=',midnight.tz_convert('UTC')),('time','<',end.tz_convert('UTC')),('parameter_code','in',['00300','00010'])]).to_pandas()
    raw=raw[(raw.approval_status=='Approved')&raw.qualifier.map(lambda x:x is None or len(x)==0)].copy()
    raw['numeric']=pd.to_numeric(raw.value,errors='coerce');raw['localtime']=raw.time.dt.tz_convert('America/New_York')
    samples=pairs[(pairs.date==date)&(pairs.parameter=='00300')].copy()
    samples['localtime']=pd.to_datetime(samples.sample_utc,utc=True).dt.tz_convert('America/New_York')
    center=samples.localtime.min().floor('h')
    for i,parameter in enumerate(['00300','00300','00010']):
        ax=axes[i,j];a=raw[raw.parameter_code==parameter].set_index('localtime').numeric.sort_index()
        a=a.reindex(pd.date_range(midnight,end,freq='5min',inclusive='left'))
        ax.plot(a.index,a,color='#246c87',lw=1.2,label='Fixed-sensor record')
        b=pairs[(pairs.date==date)&(pairs.parameter==parameter)].copy()
        b['localtime']=pd.to_datetime(b.sample_utc,utc=True).dt.tz_convert('America/New_York')
        ax.scatter(b.localtime,b.sample_value,color='#c44e34',s=33,zorder=3,label='Horizontal-profile samples')
        if i==0:
            ax.set_xlim(midnight,end);ax.set_title(date+' · full local day',loc='left');ax.set_ylim(2,14)
            ax.axhline(5,color='gray',ls=':',lw=.8)
        else:ax.set_xlim(center-pd.Timedelta(hours=1),center+pd.Timedelta(hours=2))
        ax.set_ylabel('Oxygen (mg/L)' if parameter=='00300' else 'Temperature (°C)')
        ax.xaxis.set_major_formatter(mdates.DateFormatter('%H:%M',tz=ZoneInfo('America/New_York')))
        ax.grid(alpha=.15)
        if i==1:ax.set_title('Reported EST converted to civil EDT',loc='left',fontsize=10)
        if i==2:ax.set_xlabel('Local civil time (EDT)')
axes[0,0].legend(loc='upper left',fontsize=8)
fig.suptitle('Field profiles do not verify the full fixed-sensor oxygen cycle',x=.02,ha='left',fontsize=15)
fig.text(.02,-.08,'Riverdale USGS 01649500. Original WQX3 profile times explicitly say EST; one hour is added for EDT display. No time shift or interpolation.\nProfiles differ in space and span minutes; probe serial numbers and point coordinates are absent. Neither profile measures the overnight minimum.\nMedian profile minus nearest continuous oxygen: +1.4 mg/L (June 4), −1.0 mg/L (July 31). These differences do not by themselves identify a faulty sensor.',fontsize=10)
fig.savefig(RAW/'riverdale2024-horizontal-profiles.png',dpi=180,bbox_inches='tight');plt.close(fig)
print('Wrote profile comparison figure')
