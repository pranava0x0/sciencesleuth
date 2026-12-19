"""Readable single-day illustration; the day was chosen after the full analysis."""
from pathlib import Path
import pandas as pd
import pyarrow.parquet as pq
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
P=Path('rawdata/raw/new/environment/anacostia/01649500.parquet')
start=pd.Timestamp('2024-06-03',tz='America/New_York');end=start+pd.Timedelta(days=1)
d=pq.read_table(P,filters=[('parameter_code','=','00300'),('time','>=',start),('time','<',end)]).to_pandas()
d=d[d.approval_status.eq('Approved') & d.qualifier.map(lambda a:a is None or len(a)==0)].copy()
d['x']=(d.time-start).dt.total_seconds()/3600;d['v']=pd.to_numeric(d.value)
assert d.v.min()==2.7
noon=d[d.x.between(12,13,inclusive='left')].v.median();assert abs(noon-10.15)<1e-8
fig,ax=plt.subplots(figsize=(6.4,4),layout='constrained');fig.patch.set_facecolor('#fafbf8');ax.set_facecolor('#fafbf8')
ax.plot(d.x,d.v,color='#28624f',lw=1.8);ax.axhline(5,color='#a44a30',linestyle='--',lw=1.1);ax.axvspan(12,13,color='#c1dacf',alpha=.8,zorder=0)
ax.text(.5,5.3,'5 mg/L threshold',color='#a44a30',fontsize=10);ax.text(12.7,12.8,'Noon hour\n10.15 mg/L',ha='center',fontsize=11,color='#224537');ax.text(3,1.2,'Overnight low\n2.7 mg/L',ha='center',fontsize=11)
ax.set(xlim=(0,24),ylim=(0,15),ylabel='Dissolved oxygen (mg/L)');ax.set_xticks([0,6,12,18,24],['Midnight','6 am','Noon','6 pm','Midnight']);ax.set_yticks([0,5,10,15]);ax.grid(axis='y',alpha=.15);ax.spines[['top','right']].set_visible(False)
ax.set_title('Riverdale · June 3, 2024',loc='left',fontsize=14,pad=14)
fig.savefig('docs/assets/riverdale-oxygen-day.png',dpi=180)
fig.set_size_inches(4.5,3.7)
ax.tick_params(labelsize=10);ax.yaxis.label.set_size(11)
ax.set_xticks([0,6,12,18,24],['12 am','6 am','12 pm','6 pm','12 am'])
fig.savefig('docs/assets/riverdale-oxygen-day-mobile.png',dpi=180);plt.close(fig)
