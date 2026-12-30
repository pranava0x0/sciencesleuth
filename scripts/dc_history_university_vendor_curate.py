"""Curate a previously settled ethics case and separately reported collection statuses."""
import json,hashlib
from case_titles import neutral
from dc_history_acquire import ROOT,RAW,write,now
reports=json.loads((RAW/'bega/documents.json').read_text())['reports']
def source(sid,path,pages):
 r,d=next((r,d) for r in reports for d in r.get('documents',[]) if d.get('raw_file')==path)
 return {'id':sid,'title':neutral(r['title'],r['family'],r['url']),'catalog_date':r['date'],'official_url':r['url'],'url':d['url'],'raw_file':path,'sha256':hashlib.sha256((ROOT/path).read_bytes()).hexdigest(),'pdf_pages':pages,'anchors':[{'pdf_page':n,'url':d['url']+'#page='+str(n)} for n in pages]}
out={
 'updated_at':now(),'timezone':'America/New_York','case_number':'23-0012-P',
 'title':'UDC employee purchase from undisclosed own company',
 'case_provenance':{'previous_official_investigation':True,'origin':'BEGA settlement approved March 2, 2023.','our_new_check':'Read the five-page settlement and order, checked the approval-date discrepancy against the signed order, and compared subsequent quarterly statuses.','new_independent_finding_of_misconduct':False},
 'agency_and_acronym_guide':{'BEGA':'Board of Ethics and Government Accountability','OGE':'Office of Government Ethics within BEGA','UDC':'University of the District of Columbia','CAUSES':'UDC College of Agriculture, Urban Sustainability and Environmental Sciences','P-Card':'Government purchase card'},
 'prior_official_findings':[
 {'fact':'A UDC/CAUSES marketing assistant recommended her company Carbon Black DC LLC without disclosing ownership, then purchased $380.17 of backpack seals on August 23, 2022.','source_id':'settlement','pdf_pages':[1,2]},
 {'fact':'The signed settlement admits financial-interest and government-property violations.','source_id':'settlement','pdf_page':2}],
 'response_and_limits':[
 {'fact':'The seals were supplied. Other vendors could not meet the small, urgent request; the employee reported no prior ethics training and cooperated.','source_id':'settlement','pdf_pages':[1,2]},
 {'fact':'The $380.17 is a purchase amount, not an established public-loss amount.','source_id':'settlement','pdf_page':1}],
 'sanctions':{'unpaid_suspension_days':3,'fine_usd':500,'payroll_installment_usd':50,'installments_begin':'2023-03-01','fine_maturity':'2023-12-01','source_id':'settlement','pdf_pages':[2,3,5],'actual_fine_received_usd':None},
 'later_reported_statuses':[
 {'as_of':'2024-06-30','status':'Closed - Pending Collection','source_id':'quarter-2024-q3','pdf_page':1},
 {'as_of':'2024-09-30','status':'Closed FINAL','source_id':'quarter-2024-q4','pdf_page':4}],
 'collection_interpretation':'The status changed, but the reviewed case row does not expressly state a receipt amount or payment date. No current unpaid balance is asserted.',
 'methods_and_source_issues':['All five settlement/order pages were read; signature/order pages 4–5 and the two later case rows were visually checked.','Settlement page 4 prints approval date March 2, 2020. The final signed order on page 5 and official publication identify March 2, 2023.','Training deadlines differ within the settlement: three months on page 2 and six months on page 3; no completion claim is made.','This small purchase-card transaction is not assumed to be represented in the PASS purchase-order layer.','Only this named public case is summarized; broad complainant or personnel lists are not published.'],
 'sources':[source('settlement','data/raw/new/history/bega/document-5cca560e6bf01c03.pdf',[1,2,3,4,5]),source('quarter-2024-q3','data/raw/new/dc-report-0b830d454da029c1.pdf',[1]),source('quarter-2024-q4','data/raw/new/dc-report-450122e74c684592.pdf',[4])],
 'reproduce':['python3 scripts/dc_history_university_vendor_curate.py']}
write(ROOT/'docs/data/dc-university-vendor.json',out)
print('Curated prior settlement and later status transition; receipt not inferred')
