"""Office/PSC competition cohorts from annual prime transaction exports.
Base actions, award types and parent vehicles stay separate. No favoritism score.
"""
import csv,io,json,zipfile,collections,hashlib
from decimal import Decimal
from pathlib import Path
P=Path('data/raw/new/federal');groups=collections.defaultdict(list);coverage=[];allbase=[]
FIELDS=['contract_transaction_unique_key','contract_award_unique_key','award_id_piid','award_type','parent_award_id_piid','recipient_uei','recipient_name','awarding_office_code','awarding_office_name','product_or_service_code','product_or_service_code_description','action_date','federal_action_obligation','solicitation_identifier','transaction_description','extent_competed','extent_competed_code','number_of_offers_received','other_than_full_and_open_competition','fair_opportunity_limited_sources','type_of_set_aside']
for path in sorted(P.glob('*_transactions.zip')):
    slug=path.name.removesuffix('_transactions.zip');agency=slug.split('_')[0];year=int(slug.split('_')[1]) if '_' in slug else 2025
    z=zipfile.ZipFile(path);names=[n for n in z.namelist() if 'Contracts_PrimeTransactions' in n and n.endswith('.csv')]
    rows=[]
    for name in names:rows.extend(csv.DictReader(io.TextIOWrapper(z.open(name),encoding='utf-8-sig')))
    ids=collections.Counter(r['contract_transaction_unique_key'] for r in rows)
    assert all(c==1 for c in ids.values()),'Repeated transaction keys require review'
    assert all(f'{year-1}-10-01'<=r['action_date']<=f'{year}-09-30' for r in rows)
    base=[r for r in rows if r['modification_number']=='0'];counts=collections.Counter(r['contract_award_unique_key'] for r in base)
    assert all(c==1 for c in counts.values()),'Multiple base actions per award require review'
    coverage.append(dict(agency=agency,fiscal_year=year,prime_transactions=len(rows),base_actions=len(base),base_types=dict(collections.Counter(r['award_type'] for r in base)),net_obligations=str(sum((Decimal(r['federal_action_obligation'] or '0') for r in rows),Decimal(0))),negative_obligations=sum(Decimal(r['federal_action_obligation'] or '0')<0 for r in rows),zip_sha256=hashlib.sha256(path.read_bytes()).hexdigest()))
    for r in base:
        d={k:r.get(k,'') for k in FIELDS};d.update(agency=agency,fiscal_year=year);allbase.append(d)
        groups[(agency,r['awarding_office_code'],r['product_or_service_code'],r['award_type'])].append(d)
result=[]
for key,rs in groups.items():
    if len(rs)<20:continue
    vendors=collections.defaultdict(list)
    for r in rs:vendors[r['recipient_uei'] or ('MISSING:'+r['recipient_name'])].append(r)
    for uei,vr in vendors.items():
        if len(vr)<10:continue
        byyear=[]
        for year in sorted({r['fiscal_year'] for r in rs}):
            yr=[r for r in rs if r['fiscal_year']==year];vyr=[r for r in vr if r['fiscal_year']==year]
            byyear.append(dict(year=year,vendor_awards=len(vyr),cohort_awards=len(yr),share=round(len(vyr)/len(yr),4),competition=dict(collections.Counter(r['extent_competed'] or 'MISSING' for r in vyr))))
        noncomp=sum(r['extent_competed'] in ['NOT COMPETED','NOT COMPETED UNDER SAP'] for r in vr)
        result.append(dict(agency=key[0],office_code=key[1],office_names=sorted({r['awarding_office_name'] for r in rs}),psc=key[2],psc_description=rs[0]['product_or_service_code_description'],award_type=key[3],recipient_uei=uei,recipient_names=sorted({r['recipient_name'] for r in vr}),vendor_awards=len(vr),cohort_awards=len(rs),share=round(len(vr)/len(rs),4),noncompeted_awards=noncomp,competition=dict(collections.Counter(r['extent_competed'] or 'MISSING' for r in vr)),offers=dict(collections.Counter(r['number_of_offers_received'] or 'MISSING' for r in vr)),years=byyear,awards=vr))
result.sort(key=lambda r:(r['noncompeted_awards'],r['vendor_awards']),reverse=True)
(P/'cohorts.json').write_text(json.dumps({'method':__doc__,'coverage':coverage,'cohorts':result},indent=2)+'\n')
(P/'base-actions.json').write_text(json.dumps(allbase,indent=2)+'\n')
print(json.dumps({'coverage':coverage,'top':[dict((k,v) for k,v in r.items() if k not in ['awards','years']) for r in result[:15]]},indent=2))
