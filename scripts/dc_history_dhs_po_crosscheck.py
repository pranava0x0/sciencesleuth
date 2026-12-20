"""Cross-check published anonymous-OIG-to-PASS candidate match without inferring identities."""
import json,hashlib,collections
from datetime import datetime
from zoneinfo import ZoneInfo
from dc_history_case_context import annotate
from dc_history_acquire import ROOT,RAW,get,write,now,query

def main():
 nums=['PO644926','PO645984'];p=get('splitting/dhs-two-po-live.json',query("PONUMBER IN ('PO644926','PO645984')",outFields='*',returnGeometry='false',orderByFields='OBJECT_ID ASC'));j=json.loads(p.read_text());assert 'error' not in j,j;rows=[f['attributes'] for f in j['features']];hist=json.loads((RAW/'pass-2021.json').read_text());candidates=[r for r in hist if r['AGENCYCODE']=='JA0' and r['POTOTAL'] in [9110,9828]];public=[]
 for r in rows:
  x={k:r[k] for k in ['PONUMBER','POTOTAL','REQUISTIONNUMBER','CONTRACTNUMBER','SUPPLIER','POTITLE','OBJECT_ID','STATUS','AGENCY_ACRONYM']};x['ordered_at_america_new_york']=datetime.fromtimestamp(r['ORDEREDDATE']/1000,ZoneInfo('America/New_York')).isoformat();x['historical_snapshot_same_full_record']=r in hist;public.append(x)
 ledger=json.loads((RAW/'streetcar-payments-by-contract.json').read_text())['results'];ids=collections.Counter(r['id'] for r in ledger);payments=[]
 for r in ledger:
  if r.get('poNumber') in nums:payments.append(dict(r,snapshot_id_occurrences=ids[r['id']]))
 out={'checked_at':now(),'timezone':'America/New_York','scope':'Verification of existing published two-PO candidate match, not a new procurement finding or deanonymization.','oig_case':'21-00708','oig_source_url':'https://oig.dc.gov/sites/default/files/DCOIG_Report_2026-ES-02.pdf#page=34','oig_reported_initial_request_usd':18938,'oig_reported_smaller_requests_usd':[9110,9828],'live_pass_query_url':query("PONUMBER IN ('PO644926','PO645984')",outFields='*',returnGeometry='false',orderByFields='OBJECT_ID ASC'),'live_pass_raw_file':str(p.relative_to(ROOT)),'live_pass_sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'pass_records':public,'all_2021_dhs_records_at_either_exact_amount':len(candidates),'distinct_full_po_numbers_at_either_exact_amount':sorted({r['PONUMBER'] for r in candidates}),'portal_payment_matches':payments,'interpretation':['Amount, agency, FY2021 return-to-work purpose and sequence after the June2021 requisition are consistent with the OIG narrative.','OIG does not publish employee/vendor names, requisition IDs or PO IDs. These ledger rows are a strong candidate correspondence, not an independently confirmed case-to-PO identity join.','The orders have different requisitions and entered contract numbers; original approval, itemized invoices and the investigation’s underlying records are not present here.','PO ordered dates are July7 and August2,2021, after the June request/email. This timing does not conflict with the report’s description of goods ordered before PO approval, but does not itself prove the two IDs were investigated.','No wrongdoing by the supplier or identification of implicated employees is inferred. Requester names are intentionally omitted from this public cross-check.','Portal voucher matches, if any, are payment records with ID-duplication cautions, not bank-clearing or performance verification.']}
 _prev=ROOT/'docs/data/dc-dhs-po-crosscheck.json'
 if _prev.exists() and 'independent_checks' in json.loads(_prev.read_text()): out['independent_checks']=json.loads(_prev.read_text())['independent_checks']  # keep hand-recorded checks
 write(ROOT/'docs/data/dc-dhs-po-crosscheck.json',annotate('dc-dhs-po-crosscheck.json',out));print('PASS',len(rows),'candidate POs',out['distinct_full_po_numbers_at_either_exact_amount'],'payment rows',len(payments))
if __name__=='__main__':main()
