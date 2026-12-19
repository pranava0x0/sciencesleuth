"""Reproduce exact PO/voucher reconciliation, retaining version suffix and duplicate checks."""
import json,collections,re
from dc_history_acquire import ROOT,RAW,get,query,write,now
from dc_history_streetcar_contracts import post,payload
BASE=RAW/'teacher-cards'
get('teacher-cards/pass-po-live.json',query("PONUMBER IN ('PO726359','PO726359-V2')",outFields='*',returnGeometry='false',orderByFields='OBJECT_ID ASC'))
for po in ['PO726359','PO726359-V2']:post('teacher-cards/payments-'+po+'.json','payments/search',payload('PONumber',po))
post('teacher-cards/ocp-contract-search.json','contracts/search',payload('ContractNumber','GAGA-2025-C-0133'))
rows=json.loads((BASE/'payments-PO726359.json').read_text())['results'];ledger=json.loads((RAW/'streetcar-payments-by-contract.json').read_text())['results'];ids=collections.Counter(r.get('id') for r in ledger);vouchers=collections.Counter((r.get('vendorName'),r.get('voucherNumber')) for r in ledger);pos=[r for r in json.loads((ROOT/'data/raw/new/dc-all-2025.json').read_text()) if re.search('2025.?[CI].?0133',str(r),re.I)]
write(BASE/'po-payment-crosscheck.json',{'updated_at':now(),'po_rows':pos,'payment_rows':rows,'full_snapshot_response_id_occurrences':{r['id']:ids[r['id']] for r in rows},'full_snapshot_vendor_voucher_occurrences':{r['voucherNumber']:vouchers[(r['vendorName'],r['voucherNumber'])] for r in rows},'scope':'Exact contract-number PO selection and exact base-PO payment query. Portal omits -V2 suffix from payment PO number; source vendor MVS INC matches. Requester details remain in raw provenance only.'})
print('Exact teacher-card records:',len(pos),'PO rows',len(rows),'voucher rows; full-snapshot duplicates checked')
