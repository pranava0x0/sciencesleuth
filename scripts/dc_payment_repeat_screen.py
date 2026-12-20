"""Screen public payment rows for repeated identifiers, without calling them duplicate payments."""
from pathlib import Path
import collections,datetime,decimal,hashlib,json
ROOT=Path(__file__).resolve().parents[1];RAW=ROOT/'data/raw/new/history';OUT=RAW/'payment-repeat';OUT.mkdir(exist_ok=True)
def cents(s):return int(decimal.Decimal(s.replace('$','').replace(',','').replace('(','-').replace(')',''))*100)
def main():
 p=RAW/'streetcar-payments-by-contract.json';rows=json.loads(p.read_text())['results'];groups=collections.defaultdict(list);years=collections.Counter();bad_dates=0
 for r in rows:
  try:years[datetime.datetime.strptime(r['paymentDate'],'%m/%d/%Y').year]+=1
  except ValueError:bad_dates+=1
  if r['id']:groups[r['id']].append(r)
 stats=collections.Counter();candidates=[]
 for key,rs in groups.items():
  if len(rs)<2:continue
  stats['repeated_id_groups']+=1
  vouchers={r['voucherNumber'] for r in rs if r.get('voucherNumber')};missing_vouchers=sum(not r.get('voucherNumber') for r in rs);dates={r['paymentDate'] for r in rs};paynos={r['paymentNumber'] for r in rs};amounts=[cents(r['voucherAmount']) for r in rs];vendors={r['vendorName'] for r in rs};pos={r['poNumber'] for r in rs}
  stats['multiple_known_vouchers' if len(vouchers)>1 else 'single_known_voucher' if len(vouchers)==1 else 'no_known_voucher']+=1
  if missing_vouchers:stats['with_missing_vouchers']+=1
  if min(amounts)<0:stats['with_negative_amount']+=1
  if len(vouchers)>1 and len(dates)>1 and len(set(amounts))==1 and min(amounts)>0 and len(vendors)==len(pos)==1:
   candidates.append(dict(id=key,distinct_vouchers=len(vouchers),missing_voucher_rows=missing_vouchers,different_payment_numbers=len(paynos),amount_usd=str(decimal.Decimal(amounts[0])/100),rows=rs))
 candidates.sort(key=lambda x:(-len({r['paymentDate'] for r in x['rows']}),-cents('$'+x['amount_usd'])))
 out=dict(source='https://contracts.ocp.dc.gov/api/payments/search',raw_file=str(p.relative_to(ROOT)),sha256=hashlib.sha256(p.read_bytes()).hexdigest(),row_count=len(rows),by_calendar_year=dict(sorted(years.items())),invalid_dates=bad_dates,statistics=dict(stats),same_amount_multiple_voucher_date_groups=candidates,caution='Repeated public identifiers and equal amounts are screening criteria only. Partial, recurring, reversed, reissued or split payments and data problems must be checked before any conclusion. No invoice identifier semantics have been assumed.')
 (OUT/'screen.json').write_text(json.dumps(out,indent=2)+'\n');print({k:v for k,v in out.items() if k!='same_amount_multiple_voucher_date_groups'});print('Candidates',len(candidates));print(json.dumps(candidates[:8],indent=2))
if __name__=='__main__':main()
