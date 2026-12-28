#!/usr/bin/env python3
"""Test whether Blue Plains P series can be interpreted as independent monthly means.
Primary permit2018 p11footnote4 explicitly defines a12-month rolling statistic.
Reproduce using previously fetched DC FY2018–2026 archives; no causal attribution.
"""
import csv,json,calendar,datetime,hashlib,statistics,sys,urllib.request,zipfile
from pathlib import Path
P=Path('rawdata/raw/new/environment');rows=[]
for year in range(2018,2027):
 archive=P/f'DC_FY{year}_NPDES_DMRS_LIMITS.zip'
 if '--fetch' in sys.argv or not archive.exists():urllib.request.urlretrieve('https://echo.epa.gov/files/echodownloads/NPDES_by_state_year/'+archive.name,archive)
 with zipfile.ZipFile(archive) as z:z.extractall(P/f'FY{year}')
 for f in (P/f'FY{year}').glob('*DMRS.csv'):
  rows += [dict(r,source_file=str(f)) for r in csv.DictReader(f.open()) if r['EXTERNAL_PERMIT_NMBR']=='DC0021199' and r['PERM_FEATURE_NMBR']=='002']
s={}
for r in rows:
 if r['STATISTICAL_BASE_CODE']!='MK' or r['MONITORING_LOCATION_CODE']!='1':continue
 key=(r['PARAMETER_CODE'],r['LIMIT_UNIT_DESC'])
 if key not in [('00665','mg/L'),('00665','lb/d'),('50050','MGD')]:continue
 if not r['DMR_VALUE_NMBR'] or r['NODI_CODE']:continue
 d=datetime.datetime.strptime(r['MONITORING_PERIOD_END_DATE'],'%m/%d/%Y').strftime('%Y-%m');v=s.setdefault(d,{})
 assert str(key) not in v,'Resolve duplicated reports before analysis'
 v[str(key)]=float(r['DMR_VALUE_NMBR'])
C=str(('00665','mg/L'));M=str(('00665','lb/d'));Q=str(('50050','MGD'))
months=sorted(s);checks=[]
for i,d in enumerate(months):
 if i<11 or d<'2019-09':continue
 window=months[i-11:i+1];days=[calendar.monthrange(*map(int,t.split('-')))[1] for t in window];flow=sum(s[t][Q]*n for t,n in zip(window,days))/sum(days)
 x=s[d];rolling=x[M]/(8.34*flow);current=x[M]/(8.34*x[Q]);checks.append(dict(month=d,reported_mgL=x[C],reported_mass_lb_day=x[M],current_flow_MGD=x[Q],rolling_flow_MGD=flow,predicted_using_rolling_flow_mgL=rolling,predicted_using_current_flow_mgL=current,rolling_abs_error_mgL=abs(rolling-x[C]),current_abs_error_mgL=abs(current-x[C])))
# Monthly change in rolling twelve-month total is current month minus same month lastyear.
# Rolling mass rounded to integer lb/d: bound each12monthtotal error by0.5*days.
changes=[]
for i,d in enumerate(months):
 if i<12 or d<'2023-01':continue
 previous=months[i-1];window=months[i-11:i+1];prior=months[i-12:i];D=sum(calendar.monthrange(*map(int,t.split('-')))[1] for t in window);Dprev=sum(calendar.monthrange(*map(int,t.split('-')))[1] for t in prior);nd=calendar.monthrange(*map(int,d.split('-')))[1]
 changes.append(dict(month=d,inferred_change_in_same_month_load_lb=s[d][M]*D-s[previous][M]*Dprev,rounding_bound_lb=.5*(D+Dprev),note='Conditional on MK being rollingdailymean; no absolute monthlyload reconstruction; leapyearmonths have differingdays.'))
summary=dict(hypothesis='Persistent2024 phosphorus improvement inferred from generic monthlyMK series',outcome='Not established: permit defines rolling12monthaverage, not independentmonthlymean; low2024 values rebound2025–26. Physical cause and instantaneousmonthlymean remain unvalidated.',scope='Rollingflow equationchecks Sep2019–Sep2026, entirelypost2018permit; originalPdata Oct2017–Sep2026.',comparison_n=len(checks),rolling_formula_MAE=statistics.mean(x['rolling_abs_error_mgL'] for x in checks),current_month_formula_MAE=statistics.mean(x['current_abs_error_mgL'] for x in checks),rolling_within_half_last_digit=sum(x['rolling_abs_error_mgL']<=.0051 for x in checks),current_within_half_last_digit=sum(x['current_abs_error_mgL']<=.0051 for x in checks),limits='Reported concentrations rounded0.01mg/L, flowsintegerMGD and massintegerlb/d. Formula agreement is approximate; not independentlabvalidation. WAfields cannot be relabeled as actualmonthlymeans: their rollingreconstruction fails; originalDMRdailydata needed. No pvalues treating rollingmonthsindependent.',calendar_year_mean_of_rolling_statistic={str(y):statistics.mean(v[C] for k,v in s.items() if k.startswith(str(y))) for y in range(2018,2027)},calendar_year_counts={str(y):sum(k.startswith(str(y)) for k in s) for y in range(2018,2027)},sources=[dict(path=str(f),sha256=hashlib.sha256(f.read_bytes()).hexdigest()) for f in sorted(P.glob('DC_FY*_NPDES_DMRS_LIMITS.zip'))])
(P/'phosphorus-statistic-validation.json').write_text(json.dumps(dict(summary=summary,checks=checks,conditional_rolling_mass_changes=changes),indent=2)+'\n');print(json.dumps(summary,indent=2))
