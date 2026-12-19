"""Check profile pairing via direct timedeltas, independently of integer time units."""
import json
import numpy as np
import pandas as pd
import pyarrow.parquet as pq
from environment_riverdale2024 import ROOT,RAW

pairs=pd.read_csv(RAW/'horizontal-profile-pairs.csv',dtype={'parameter':str})
raw=pq.read_table(ROOT/'rawdata/raw/new/environment/anacostia/01649500.parquet',filters=[
    ('time','>=',pd.Timestamp('2024-01-01',tz='UTC')),('time','<',pd.Timestamp('2025-01-01',tz='UTC')),
    ('parameter_code','in',['00300','00400','00010','00095'])]).to_pandas()
raw=raw[(raw.approval_status=='Approved')&raw.qualifier.map(lambda x:x is None or len(x)==0)].copy()
raw['numeric']=pd.to_numeric(raw.value,errors='coerce');raw=raw[raw.numeric.notna()]
checked=0
for parameter,a in pairs.groupby('parameter'):
    r=raw[raw.parameter_code==parameter].set_index('time').sort_index()
    for _,x in a.iterrows():
        time=pd.Timestamp(x.sample_utc);delta=abs(r.index-time);best=int(np.argmin(delta))
        match=delta[best]<=pd.Timedelta(minutes=5)
        assert bool(x.matched)==match
        assert pd.Timestamp(x.continuous_time)==r.index[best]
        if match:assert abs(x.difference-(x.sample_value-r.iloc[best].numeric))<1e-10
        checked+=1
x=pd.read_csv(RAW/'wqx3-riverdale-2024.csv',low_memory=False)
a=x[x.Activity_TypeCode=='Sample-Integrated Horizontal Profile']
metadata={c:dict(nonmissing=int(a[c].notna().sum()),distinct=int(a[c].nunique())) for c in [
    'ActivityLocation_Latitude','ActivityLocation_Longitude','ResultDepthHeight_SamplingPointName',
    'ResultDepthHeight_SamplingPointComment','ActivityAttachment_FileDownload','ResultAttachment_FileDownload']}
result=dict(pairs_independently_checked=checked,timedelta_pairing_matches_integer_nanosecond_implementation=True,
    profile_metadata=metadata,conductance_temperature_basis=a[a.Result_Characteristic=='Specific conductance'].Result_MeasureTemperatureBasis.unique().tolist())
(RAW/'horizontal-profile-validation.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps(result,indent=2))
