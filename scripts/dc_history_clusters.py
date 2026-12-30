"""Join historical related-purpose PO clusters to exact PO/vendor portal payment rows.
$10,000 is a screening band, not a claim about law applicable in every historical year.
Do not treat portal rows, reissued checks, repeated invoice IDs, or PO revisions as problems.
"""
import collections,hashlib,json,re
from datetime import datetime
from decimal import Decimal
from zoneinfo import ZoneInfo
from dc_history_acquire import ROOT,RAW,write,now
import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parent))
from dc_dates import order_day  # noqa: E402  (order timestamps carry the Eastern offset twice)

def money(s):return Decimal(str(s or '0').replace('$','').replace(',','').replace('(','-').replace(')','').strip())
def norm(s):return re.sub(r'\s+',' ',(s or '').strip()).upper()
def main():
 coverage=json.loads((RAW/'pass-coverage.json').read_text());pos={};inconsistent=set()
 for yr in coverage['years']:
  for r in json.loads((ROOT/yr['raw_file']).read_text()):
   k=(r['PONUMBER'] or '').strip()
   if not k:continue
   if k in pos and any(r[f]!=pos[k][f] for f in ['POTOTAL','SUPPLIER','ORDEREDDATE','REQUISTIONNUMBER']):inconsistent.add(k)
   if k not in pos or r.get('AGENCY_ACRONYM') and not pos[k].get('AGENCY_ACRONYM'):pos[k]=r
 rows=json.loads((RAW/'streetcar-payments-by-contract.json').read_text())['results'];global_ids=collections.Counter(r['id'] for r in rows);payment_by_po=collections.defaultdict(list)
 for r in rows:payment_by_po[(r.get('poNumber') or '').strip()].append(r)
 days=collections.defaultdict(list)
 for po,r in pos.items():
  if po in inconsistent or r['AGENCYCODE']=='FK0' or not 0<Decimal(str(r['POTOTAL']))<=10000 or (r.get('STATUS') or '').lower() in ['cancelled','canceled']:continue
  day=order_day(r['ORDEREDDATE']);days[(norm(r['SUPPLIER']),r['AGENCYCODE'],day)].append(r)
 groups={}
 for (vendor,agency,day),a in days.items():
  for field in ['REQUISTIONNUMBER','POTITLE']:
   subs=collections.defaultdict(list)
   for r in a:
    value=norm(r.get(field))
    if value and value not in ['N/A','NONE']:subs[value].append(r)
   for value,rs in subs.items():
    if len(rs)<2 or sum(Decimal(str(r['POTOTAL'])) for r in rs)<=10000:continue
    near=sum(9500<=r['POTOTAL']<=10000 for r in rs)
    key=tuple(sorted((r['PONUMBER'] or '').strip() for r in rs))
    if key in groups:groups[key]['shared_fields'].append(field);continue
    orders=[];matched=[];mismatch=[]
    for r in rs:
     po=(r['PONUMBER'] or '').strip();candidates=payment_by_po.get(po,[]);exact=[p for p in candidates if norm(p['vendorName'])==vendor];other=[p for p in candidates if norm(p['vendorName'])!=vendor];matched.extend(exact);mismatch.extend(other)
     orders.append({'po':po,'po_total_usd':r['POTOTAL'],'title':r['POTITLE'],'requisition':r['REQUISTIONNUMBER'],'contract':r['CONTRACTNUMBER'],'status':r['STATUS'],'requester':r['REQUESTER'],'version_suffix':bool(re.search(r'-V\d+$',po)),'exact_vendor_payment_rows':exact,'same_po_other_vendor_rows':len(other)})
    tuples={json.dumps(p,sort_keys=True) for p in matched};clean=[json.loads(s) for s in tuples];ambiguous_ids=sorted({p['id'] for p in clean if global_ids[p['id']]>1});voucher_ids=[p.get('voucherNumber') for p in clean];repeated_vouchers=[v for v,c in collections.Counter(voucher_ids).items() if v and c>1];future=[p for p in clean if datetime.strptime(p['paymentDate'],'%m/%d/%Y').date()>datetime.now(ZoneInfo('America/New_York')).date()];total=None
    if clean and not ambiguous_ids and not repeated_vouchers and not future and all(voucher_ids):total=str(sum(money(p['voucherAmount']) for p in clean))
    groups[key]={'id':'hist-'+hashlib.sha256('|'.join(key).encode()).hexdigest()[:12],'date':day,'vendor_exact_normalized':vendor,'agency_code':agency,'agency_name':next((r['AGENCY_NAME'] for r in rs if r.get('AGENCY_ACRONYM')),rs[0]['AGENCY_NAME']),'shared_fields':[field],'shared_value':value,'near_band_orders':near,'orders':orders,'po_commitments_sum_usd':str(sum(Decimal(str(r['POTOTAL'])) for r in rs)),'payment_join':{'match_basis':'exact full PO number and vendor string after case/whitespace normalization only','raw_exact_vendor_rows':len(matched),'distinct_full_row_tuples':len(clean),'same_po_other_vendor_rows':len(mismatch),'ambiguous_response_ids':ambiguous_ids,'repeated_voucher_numbers':repeated_vouchers,'future_dated_rows':len(future),'unambiguous_reported_voucher_amount_sum_usd':total,'note':'Voucher sum withheld if response IDs or voucher numbers repeat, voucher numbers are absent, or dates are in the future. paymentAmount may be a whole-check/batch amount and is not summed by PO. Voucher values do not prove bank clearing; no recovery or misconduct inferred.'},'same_requester':len({r['REQUESTER'] for r in rs})==1,'has_po_revision':any(re.search(r'-V\d+$',r['PONUMBER']) for r in rs)}
 ranked=sorted(groups.values(),key=lambda g:('REQUISTIONNUMBER' not in g['shared_fields'],not bool(g['payment_join']['raw_exact_vendor_rows']),g['has_po_revision'],-g['near_band_orders'],g['date']))
 write(RAW/'related-purpose-payment-clusters.json',{'updated_at':now(),'distinct_nonblank_pos':len(pos),'inconsistent_po_ids_excluded':sorted(inconsistent),'groups':ranked,'screen':'At least two positive orders no more than $10,000 sharing requisition or exact title, vendor, agency and America/New_York order day; combined commitments greater than $10,000. Number in $9,500–$10,000 band retained as a screen feature, not an exclusion.','limitations':['$10,000 screen is not a determination of historically applicable procurement thresholds.','PO ORDEREDDATE can be revision date, not original commitment date.','Requester name does not establish a personal relationship or procurement authority.','Exact vendor matches are conservative; unverified name variants are not joined.','A shared title/requisition and multiple small orders can have lawful administrative or program reasons.','FK0 individual support records excluded from leads.','Portal payment records can contain duplicate IDs, reissued checks and future dates; raw amounts retained and ambiguous sums withheld.']})
 print('Groups',len(ranked),'exact payment rows',sum(g['payment_join']['raw_exact_vendor_rows'] for g in ranked),flush=True)
 for g in ranked[:25]:print(g['date'],g['vendor_exact_normalized'],g['agency_code'],'orders',len(g['orders']),'shared',g['shared_fields'],'PO sum',g['po_commitments_sum_usd'],'payments',g['payment_join']['raw_exact_vendor_rows'],'paid sum',g['payment_join']['unambiguous_reported_voucher_amount_sum_usd'],'revision',g['has_po_revision'],g['shared_value'][:80],flush=True)
if __name__=='__main__':main()
