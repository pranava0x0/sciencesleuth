#!/usr/bin/env python3
"""Reproduce a bounded cBOD outfall-confounding falsification on EPA bulk DMRs.
Run from repository root: python3 scripts/environment_blueplains.py [--fetch]
No third-party dependencies. FY2022–2025 = October2021–September2025.
Permit p9 and p14 were independently read from rendered original PDF.
"""
import csv, json, hashlib, urllib.request, zipfile, sys
from pathlib import Path
from collections import Counter
from datetime import datetime, timezone
P=Path('rawdata/raw/new/environment'); P.mkdir(parents=True,exist_ok=True)
manifest=[]
for year in range(2022,2026):
    name=f'DC_FY{year}_NPDES_DMRS_LIMITS.zip'
    url='https://echo.epa.gov/files/echodownloads/NPDES_by_state_year/'+name
    f=P/name
    if '--fetch' in sys.argv or not f.exists(): urllib.request.urlretrieve(url,f)
    with zipfile.ZipFile(f) as z: z.extractall(P/f'FY{year}')
    manifest.append(dict(url=url,path=str(f),sha256=hashlib.sha256(f.read_bytes()).hexdigest()))
rows=[dict(r,source_file=str(f)) for f in sorted(f for year in range(2022,2026) for f in (P/f'FY{year}').glob('*DMRS.csv')) for r in csv.DictReader(f.open(encoding='utf-8-sig')) if r['EXTERNAL_PERMIT_NMBR']=='DC0021199']
bod=[r for r in rows if r['PARAMETER_CODE']=='80082']
keys=['EXTERNAL_PERMIT_NMBR','VERSION_NMBR','PERM_FEATURE_NMBR','LIMIT_SET_DESIGNATOR','MONITORING_LOCATION_CODE','PARAMETER_CODE','STATISTICAL_BASE_CODE','LIMIT_VALUE_TYPE_CODE','MONITORING_PERIOD_END_DATE']
counts=Counter(tuple(r[k] for k in keys) for r in bod)
assert max(counts.values())==1, 'Revisions or duplicated series require explicit resolution'
assert {r['MONITORING_LOCATION_CODE'] for r in bod}=={'1'}
# Values explicitly use EPA standardized units, including rows with absent reported-unit text.
# Monthly (MK) and weekly (WA) limits are independently transcribed from permit page9.
permit={('MK','mg/L'):5.,('WA','mg/L'):7.5,('MK','lb/d'):16013.,('WA','lb/d'):24019.}
full=[r for r in bod if r['PERM_FEATURE_NMBR']=='002']
assert len(full)==192
summary=[]
for (basis,unit),lim in permit.items():
    series=[r for r in full if r['STATISTICAL_BASE_CODE']==basis and r['LIMIT_UNIT_DESC']==unit]
    assert len(series)==48
    assert all(float(r['LIMIT_VALUE_NMBR'])==lim for r in series)
    assert all(r['DMR_VALUE_STANDARD_UNITS'] and not r['NODI_CODE'] for r in series)
    assert all(r['DMR_VALUE_QUALIFIER_CODE']=='=' for r in series)
    mx=max(series,key=lambda r:float(r['DMR_VALUE_STANDARD_UNITS']))
    exceeds=[r for r in series if float(r['DMR_VALUE_STANDARD_UNITS'])>float(r['LIMIT_VALUE_STANDARD_UNITS'])]
    summary.append(dict(basis=basis,permit_unit=unit,permit_limit=lim,n=len(series),max_reported=float(mx['DMR_VALUE_NMBR']),max_date=mx['MONITORING_PERIOD_END_DATE'],max_fraction_limit=float(mx['DMR_VALUE_STANDARD_UNITS'])/float(mx['LIMIT_VALUE_STANDARD_UNITS']),exceedances=len(exceeds),missing_reported_unit=sum(not r['DMR_UNIT_DESC'] for r in series)))
reportonly=[r for r in bod if r['PERM_FEATURE_NMBR']=='001' and r['STATISTICAL_BASE_CODE']=='MK']
assert all(not r['LIMIT_VALUE_NMBR'] for r in reportonly)
false=[r for r in reportonly if r['DMR_VALUE_STANDARD_UNITS'] and float(r['DMR_VALUE_STANDARD_UNITS'])>5]
result=dict(created_utc=datetime.now(timezone.utc).isoformat(),scope='FY2022–FY2025, October2021–September2025; latest available bulk snapshot, not revision history',blueplains_rows=len(rows),bod_rows=len(bod),duplicate_semantic_keys=0,full_treatment_outfall002=summary,report_only_outfall001=dict(n=48,numeric=sum(bool(r['DMR_VALUE_STANDARD_UNITS']) for r in reportonly),nodi=dict(Counter(r['NODI_CODE'] for r in reportonly if r['NODI_CODE'])),naive_5mgL_false_spike_months=len(false),max_mgL=max(float(r['DMR_VALUE_STANDARD_UNITS']) for r in reportonly if r['DMR_VALUE_STANDARD_UNITS'])),all_facility_violation_codes=dict(Counter(r['VIOLATION_CODE'] for r in rows if r['VIOLATION_CODE'])),zero_note='Four numeric zero cBOD entries in September2022 retained as reported; omitting this month does not change maxima or zero-exceedance result.',limits_note='Bulk limit end date Aug25,2023 is not a reason to drop later data: EPA permit index marks permit administratively extended. No claim of independently verifying historical report revisions.',sources=manifest)
(P/'reconciliation.json').write_text(json.dumps(result,indent=2)+'\n')
for name,data in [('bod_rows.csv',bod),('false_spikes_if_outfall_ignored.csv',false),('facility_violation_rows.csv',[r for r in rows if r['VIOLATION_CODE']])]:
    with (P/name).open('w') as f:
        w=csv.DictWriter(f,fieldnames=list(data[0]));w.writeheader();w.writerows(data)
print(json.dumps(result,indent=2))
