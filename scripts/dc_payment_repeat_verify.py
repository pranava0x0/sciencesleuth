"""Compare candidate payment rows with the second official public portal.
Private research cache only. Excludes account fragments and unmasked payment identifiers from summaries.
"""
from pathlib import Path
import concurrent.futures,datetime,hashlib,json,re,urllib.parse,urllib.request
ROOT=Path(__file__).resolve().parents[1];P=ROOT/'data/raw/new/history/payment-repeat'
SAFE=['AgencyName','PONumber','InvoiceNumber','InvoiceDate','VoucherAmount','PaymentAmount','PaymentDate','PaymentType','EstimatedPaymentDate','VoucherNumber','ACHChequeNumber','ContractNumber']
def fetch(url,data=None):
 return urllib.request.urlopen(urllib.request.Request(url,data=data,headers={'User-Agent':'Mozilla/5.0','Content-Type':'application/x-www-form-urlencoded'}),timeout=60).read()
def query(po):
 path=P/(po+'-alternate.json');u='https://vendorportal.dc.gov/api/payment/searchPublicPayments'
 try:
  if not path.exists():
   b=fetch(u,urllib.parse.urlencode(dict(PONumber=po,chequeNumber='',voucherNumber='',supplierName='')).encode());d=json.loads(b)
   # This endpoint also returns nonessential account fragments; do not persist them.
   safe=[{k:r.get(k) for k in SAFE} for r in d]
   path.write_text(json.dumps(dict(url=u,query={'PONumber':po},source_sha256=hashlib.sha256(b).hexdigest(),rows=safe),indent=2)+'\n')
  d=json.load(open(path));return po,len(d['rows']),None
 except Exception as e:return po,0,str(e)
def main():
 groups=json.load(open(P/'screen.json'))['same_amount_multiple_voucher_date_groups'];rank=[]
 for g in groups:
  dates=sorted(set(datetime.datetime.strptime(r['paymentDate'],'%m/%d/%Y') for r in g['rows']))
  if (dates[-1]-dates[0]).days<=45 and float(g['amount_usd'])>=10000:rank.append(g)
 rank.sort(key=lambda g:-float(g['amount_usd']));selected=rank[:25]+[g for g in groups if any(int(r['paymentDate'].split('/')[-1])>=2023 for r in g['rows'])]
 pos=list(dict.fromkeys(g['rows'][0]['poNumber'] for g in selected))
 with concurrent.futures.ThreadPoolExecutor(max_workers=3) as ex:
  for result in ex.map(query,pos):print(result,flush=True)
 (P/'selected-groups.json').write_text(json.dumps(selected,indent=2)+'\n')
if __name__=='__main__':main()
