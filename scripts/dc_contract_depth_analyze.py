"""Verify document identity, internal scope conflict, and known payment join without inferring performance."""
from pathlib import Path
from decimal import Decimal
import json,hashlib,re,fitz
ROOT=Path(__file__).resolve().parents[1];RAW=ROOT/'data/raw/new/contract-depth'
p=RAW/'CW106438-0-doc-0.pdf';d=fitz.open(p)
pages=[x.get_text() for x in d]
assert len(pages)==17
assert 'Branding Materials' in pages[1]
assert 'Temporary Personnel' in pages[11]
assert 'recommendations' in pages[11]
assert '$270.00' in pages[15] and '$160.00' in pages[15]
assert '3/9/2023' in pages[0]
assert 'weekly progress reports' in pages[13]
assert 'priority listed below' in re.sub(r'\s+',' ',pages[10])
for i in [0,1,4,10,11,12,13,14,15]:
 d[i].get_pixmap(matrix=fitz.Matrix(1.5,1.5)).save(RAW/f'CW106438-page-{i+1}.png')
p.with_suffix('.txt').write_text('\n'.join(f'PDF PAGE {i+1}\n'+t for i,t in enumerate(pages)))
e=json.loads((ROOT/'docs/data/dc-review-evidence.json').read_text())
vs=e['bobb_named_vouchers'];amount=lambda s:Decimal(s.replace('$','').replace(',',''))
assert {v['voucherNumber'] for v in vs}=={'VOM44343','VOM44339'}
assert sum(amount(v['voucherAmount']) for v in vs)==Decimal('69940.00')
exclusions=[]
for ca,contract in [('CA25-0197','CW105702'),('CA25-0689','CW105702'),('CA25-0619','GAGA-2024-C-0061'),('CA25-0904','GAGA-2024-C-0184')]:
 text=(RAW/f'{ca}-0.txt').read_text();assert contract in text
 assert 'GAGA-2022-C-0132' not in text and 'GAGA-2022-C-0217' not in text
 meta=json.loads((RAW/f'{ca}.json').read_text())
 status=next(x['content'] for x in meta['introducerSummary']['summaryDataList'] if x['label']=='Current Status')
 exclusions.append(dict(council=ca,exact_contract=contract,status=status,packet=f'{ca}-0.pdf'))
result=dict(bobb=dict(posted_task_order=p.name,sha256=hashlib.sha256(p.read_bytes()).hexdigest(),pdf_metadata=d.metadata,scope_conflict_pages=[2,12],precedence_page=11,rates_page=16,senior_project_manager_rate='270.00',associate_consultant_rate='160.00',estimated_hours_each=1152,base_nte='495360.00',named_vouchers=vs,total='69940.00',limits=['No July 25 modification recovered','No invoices or timesheets recovered','No work products independently matched','PDF metadata is corroboration, not immutable publication/version history','Duty descriptions and formal C.8 deliverable table differ']),mvs_council_exclusions=exclusions)
result['bobb']['portal_invoice_received_dates']={v:json.loads((RAW/(v+'-detail.json')).read_text())['invoiceDate'] for v in ['VOM44343','VOM44339']}
result['bobb']['invoice_date_field_label']='Invoice Received Date'
result['bobb']['invoice_date_frontend_sha256']=hashlib.sha256((ROOT/'data/raw/new/dc-payments-app.js').read_bytes()).hexdigest()
(RAW/'verified-findings.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps(result,indent=2))
