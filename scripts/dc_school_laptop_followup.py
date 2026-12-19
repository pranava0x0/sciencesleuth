"""Reconcile the 2025 school-laptop order and retain the unresolved notice question."""
from pathlib import Path
from decimal import Decimal
import sqlite3,json,datetime,hashlib
R=Path('data/raw/new/history/school-laptops');D=Path('data/raw/new/history/dcps-solicitations')
con=sqlite3.connect('data/raw/new/history/research.sqlite');con.row_factory=sqlite3.Row
def money(s):return Decimal(str(s).replace('$','').replace(',',''))
rows=[dict(r) for r in con.execute("select agencyName,contractNumber,vendorName,poNumber,voucherNumber,paymentDate,voucherAmount from payments where poNumber='PO726151'")]
assert len(rows)==len({r['voucherNumber'] for r in rows})==11
for r in rows:
 r['amount_usd']=str(money(r.pop('voucherAmount')));r['payment_date']=datetime.datetime.strptime(r.pop('paymentDate'),'%m/%d/%Y').date().isoformat()
 amount=money(r['amount_usd']);r['laptop_bundle_equivalent_units']=int(amount/Decimal('924.40')) if amount!=4500 and amount%Decimal('924.40')==0 else None
rows.sort(key=lambda r:(r['payment_date'],r['voucherNumber']))
total=sum(money(r['amount_usd']) for r in rows);assert total==Decimal('13478554.40')
assert sum(r['laptop_bundle_equivalent_units'] or 0 for r in rows)==14576
po=[dict(r) for r in con.execute("select PONUMBER,CONTRACTNUMBER,ORDEREDDATE,POTOTAL,POTITLE,SUPPLIER,REQUISTIONNUMBER from purchase_rows where PONUMBER='PO726151'")]
assert len(po)==1 and money(po[0]['POTOTAL'])==total
manifest=json.loads((R/'manifest.json').read_text());sources=[r for r in manifest['records'] if 'sha256' in r]
for stem in ['f8193acc53fc0fed','a2581caf587f5b00','afc648c290b5e384']:
 doc=next(r for r in json.loads((D/'documents.json').read_text())['documents'] if Path(r.get('file','')).stem==stem);sources.append(doc)
out={
 'updated_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),
 'case_status':'New check of later purchases; unresolved competition lead, not a new official finding or fraud determination.',
 'selection_reason':'Earlier Inspector General findings named 2022 laptop contracts missing Council approval as of June 2024. We tested later contracts for recurrence and reconciled quantities, prices, competition and payment records.',
 'prior_investigation':'The 2022 contract-approval problem was previously investigated by the DC Office of the Inspector General. It does not establish that this separate 2025 contract had the same problem.',
 'vendor':{'name':'MVS, Inc.','role':'Technology supplier selling laptops, warranties and configuration services to DC Public Schools. MVS is the vendor name in the source contracts; no unsupported expansion of its name is supplied.'},
 'contract':{'number':'GAGA-2025-C-0142','po':'PO726151','amount_usd':str(total),'laptops':14576,'model':'Lenovo 13W Gen 3, Core 3 / 8GB / 256GB, part83MAS00H00','hardware_unit_usd':'720.00','four_year_warranty_unit_usd':'120.00','post_warranty_break_fix_unit_usd':'24.90','factory_deployment_unit_usd':'59.50','bundle_unit_usd':'924.40','asset_tags_total_usd':'4500.00','source_pdf_pages':[1,3,5]},
 'notice':{'newspaper_advertisement_date':'2025-03-16','newspaper_date_source':'Council introduction PDF p2; newspaper issue itself not independently acquired.','website_issue_date':'2025-03-17','deadline':'2025-03-24','elapsed_days_from_reported_newspaper_advertisement':8,'elapsed_days_from_issue':7,'amendment_date':'2025-03-20','amendment_extended_deadline':False,'amendment_verification':'Original page1 checkbox visually checked: is not extended. Pages1–4 change specifications, price table and delivery terms.','bids_received':1,'bid_count_source':'Council introduction PDF pp2–3','rule_url':'https://code.dccouncil.gov/us/dc/council/code/sections/2-354.02','rule_scope':'Section(e)(1) sets14days public notice for invitations for bids, with a written determination allowing reduction to no less than3days. A short window alone is not a violation.','shortened_notice_authorization_located':False,'search_scope':'Executed36-pagecontract,44-pageinvitation,4-pageamendment,80-pageCouncilintroduction,officialsolicitationandawardpages,andtargetedwebsearch. Two additional Councilattachments returnedHTTP406 and were not reviewed.','next_record':'Written shortened-notice determination for GAGA-2025-I-0142 and any evidence of an earlier public notice.'},
 'approval':{'council_deemed_approved':'2025-05-29','government_signed':'2025-06-02','purchase_order_date':'2025-06-03','conclusion':'The acquired record does not reproduce the earlier missing-Council-approval finding. All eleven matched vouchers have later payment dates.','council_record':'https://lims.dccouncil.gov/Legislation/CA26-0186'},
 'payments':rows,'payment_total_usd':str(total),
 'payment_limits':'Amounts reconcile arithmetically to the signed quantities and prices. Payment headers do not prove physical receipt, invoice quantities, deployment completion, warranty activation or asset-tag installation. Equal1848.80vouchers are not alleged duplicates.',
 'comparison':{'contract':'GAGA-2025-T-0233','school':'Dunbar High School','same_model_bundle_unit_usd':'864.90','bulk_hardware_plus_same_warranty_and_breakfix_usd':'864.90','dunbar_installation_unit_usd':'57.50','bulk_factory_deployment_unit_usd':'59.50','conclusion':'The apparent hardware price difference disappears when warranty and repair coverage are included. Deployment wording differs, so no identical-service-price claim is made.','source_pdf_pages':[8,9,11]},
 'historical_notice_comparison':{'solicitation':'GAGA-2023-Q-0250','signed_shortened_notice_date':'2023-06-06','purpose':'Start delivery in time for school opening and allow Council approval beforeJuly15.','source':'https://dcps.dc.gov/sites/default/files/dc/sites/dcps/page_content/attachments/DF%20Shortened%20Notice._signed.pdf','scope':'A distinct earlier task-order solicitation has an explicit written notice exception. It cannot authorize the2025invitation.'},
 'emergency_2024':{'contract':'GAGA-2024-E-0478','amount_usd':'844425.00','quantity':450,'goods':'Dell staff laptops plus installation','signed':'2024-09-09','published':'2024-09-12','end_date':'2024-09-30','purchase_order':'PO713215','reported_reason':'Funding-system task/subtask issue resolved three weeks before fiscal year end; manufacturer needed two weeks. Agency chose the vendor it said won the earlier competition.','earlier_solicitation_located':'GAGA-2024-Q-0203,issuedApril30,dueMay6;requestforquotesunderDCSupplySchedule.','limits':'The original earlier signed task order, bid comparison and receipt dates have not been verified. October29payment is not proof of delivery after the contract end. Emergency duration/publication alone do not show a violation.'},
 'purchase_order_rows':po,'sources':sources,
 'data_sources':['https://contracts.ocp.dc.gov/api/payments/search','https://opendata.dc.gov/datasets/purchase-orders'],
 'payment_snapshot_sha256':hashlib.sha256(Path('data/raw/new/history/streetcar-payments-by-contract.json').read_bytes()).hexdigest(),
 'reproduce':'python3 scripts/dc_school_laptop_followup.py'}
Path('docs/data/dc-school-laptops-followup.json').write_text(json.dumps(out,indent=2)+'\n')
print('Verified',len(rows),'vouchers',total,'14576 bundle-equivalent units; new lead unresolved')
