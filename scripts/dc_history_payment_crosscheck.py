"""Independently cross-check published named voucher totals against broad portal snapshot."""
import collections,hashlib,json
from decimal import Decimal
from dc_history_acquire import ROOT,RAW,write,now

def amount(s):return Decimal(s.replace('$','').replace(',',''))
def main():
 e=json.loads((ROOT/'docs/data/dc-review-evidence.json').read_text());path=RAW/'streetcar-payments-by-contract.json';rows=json.loads(path.read_text())['results'];byvoucher=collections.defaultdict(list);byid=collections.Counter(r['id'] for r in rows)
 for r in rows:
  if r['voucherNumber']:byvoucher[r['voucherNumber']].append(r)
 cases={}
 for name,expected in [('mvs',[v for group in e['mvs_payments'] for v in group['vouchers']]),('bobb',e['bobb_named_vouchers'])]:
  results=[]
  for v in expected:
   found=byvoucher[v['voucherNumber']];exact=[r for r in found if all(r.get(k)==v.get(k) for k in ['poNumber','voucherNumber','voucherAmount','paymentDate','vendorName'])]
   results.append({'published_record':v,'snapshot_rows_same_voucher':len(found),'snapshot_rows_matching_all_published_fields':len(exact),'snapshot_rows':found,'snapshot_id_occurrences':{r['id']:byid[r['id']] for r in found},'unambiguous_distinct_voucher':len(found)==1 and len(exact)==1 and byid[found[0]['id']]==1})
  total=sum(amount(v['voucherAmount']) for v in expected);cases[name]={'published_voucher_count':len(expected),'published_voucher_amount_total_usd':str(total),'all_named_vouchers_uniquely_supported':all(r['unambiguous_distinct_voucher'] for r in results),'results':results,'interpretation':'Cross-check of distinct portal voucher records and their reported voucher amounts; not bank-clearing verification, invoice validation, proof of performance or a finding of loss.'}
 out={'checked_at':now(),'timezone':'America/New_York','source_url':'https://contracts.ocp.dc.gov/api/payments/search','source_raw_file':str(path.relative_to(ROOT)),'source_sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'cases':cases,'global_source_cautions':['Response IDs are not globally unique; named vouchers checked independently.','paymentAmount can be a batch/check amount. Totals use voucherAmount only.','Public portal dates/records do not independently prove cleared cash.']};write(ROOT/'docs/data/dc-payment-headline-crosscheck.json',out)
 for name,c in cases.items():print(name,c['published_voucher_count'],c['published_voucher_amount_total_usd'],'all uniquely supported',c['all_named_vouchers_uniquely_supported']);print([(r['published_record']['voucherNumber'],r['snapshot_rows_same_voucher'],r['snapshot_rows_matching_all_published_fields']) for r in c['results']])
if __name__=='__main__':main()
