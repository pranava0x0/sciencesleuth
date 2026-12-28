"""Cross-check a final ethics decision against CJCC expenditure reports and later enforcement."""
from pathlib import Path
import collections,decimal,hashlib,json
R=Path(__file__).resolve().parents[1];P=R/'data/raw/new/history/overlapping-jobs';D=R/'docs'
def money(s):return decimal.Decimal(s.replace('$','').replace(',',''))
rows=json.loads((P/'payments.json').read_text());checks=[]
for po,reported,pages,period in [('PO651632','169600.00',[73],'CJCC 2023 response'),('PO662237','159360.00',[74],'CJCC 2023 response'),('PO698387','152320.00',[68],'CJCC 2025 response')]:
 rs=[r for r in rows if r['poNumber']==po]
 keys=[(r['poNumber'],r['voucherNumber'],r['paymentDate'],r['voucherAmount']) for r in rs]
 assert len(keys)==len(set(keys))
 total=sum((money(r['voucherAmount']) for r in rs),decimal.Decimal(0));assert total==decimal.Decimal(reported),(po,total)
 checks.append(dict(po=po,reported_spent_usd=reported,matched_voucher_total_usd=str(total),source=period,pdf_pages=pages,vouchers=[{k:r[k] for k in ['poNumber','voucherNumber','voucherAmount','paymentDate','contractNumber','vendorName']} for r in rs]))
sources=[]
for n in ['bega-2026-oversight','cjcc-2023-oversight','cjcc-2025-oversight']:
 s=json.loads((P/(n+'.source.json')).read_text());s.update(id=n,local_file=str((P/(n+'.pdf')).relative_to(R)));sources.append(s)
p=R/'data/raw/new/history/bega/document-191346ba86354b17.pdf';sources.append(dict(id='final-decision',url='https://bega.dc.gov/sites/bega/files/publication/attachments/%2323-0006-F%20David%20Deboer%20Final%20Decision.pdf',sha256=hashlib.sha256(p.read_bytes()).hexdigest(),local_file=str(p.relative_to(R))))
out=dict(reviewed_at='2026-12-19',category='DC spending · Ethics enforcement',title='A $165,000 ethics fine went to court',finding='BEGA’s January 21, 2026 oversight response lists an open OAG collection action for the fine imposed on a city employee in February 2024.',court_case='2025-CAB-007876',court_status_as_reported='Open',status_source_date='2026-01-21',current_court_status='Not established: public court search required CAPTCHA.',decision=dict(date='2024-02-01',substantiated_counts=33,unsubstantiated_counts=6,fine_usd='165000.00',overlap_period='April 2020–December 2022',violation='Outside employment incompatible with District duties; overlapping DOES employment and CJCC vendor work.',counterevidence='The decision states that supervisors at both agencies did not allege failure to perform duties, a mitigating factor. Six charged counts were not substantiated; two additional uncharged counts were not considered.',criminal_status='Referral for prosecutorial review is not a conviction.'),payment_checks=checks,payment_interpretation='Exact PO and amount matches corroborate vendor expenditures, not personal earnings, loss, duplicate billing or continued dual employment after the established period.',other_limits=['The January 2026 open collection action does not establish the current balance or later outcome.','The 2025 CJCC response labels PO698387 a continuation of an unspent FY2023 balance; it does not establish who performed each later service.','The decision reports $844,840 for 5,279 hours at $160 per hour, an unresolved $200 arithmetic discrepancy. These figures are not used as a loss total.','The 35 invoices cover 33 months because April 2021 and April 2022 each have two invoices spanning contract years. This is not evidence of duplicated billing.'],sources=sources,reproduce=['scripts/dc_overlapping_jobs_sources.py','scripts/dc_overlapping_jobs_curate.py'])
(D/'data/dc-overlapping-jobs.json').write_text(json.dumps(out,indent=2)+'\n')
print('Verified three reported expenditure totals against',sum(len(x['vouchers']) for x in checks),'voucher rows')
