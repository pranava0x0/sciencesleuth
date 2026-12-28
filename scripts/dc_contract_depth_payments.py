"""Recover payment headers for exact named vouchers; no invoice-content inference."""
from pathlib import Path
import json,urllib.parse,urllib.request,hashlib,datetime
ROOT=Path(__file__).resolve().parents[1];RAW=ROOT/'data/raw/new/contract-depth'
rows=json.loads((ROOT/'data/raw/new/dc-payments-PO684553.json').read_text())['results'];out=[]
for r in rows:
 url='https://contracts.ocp.dc.gov/api/payments/details?id='+urllib.parse.quote(r['id'],safe='');p=RAW/(r['voucherNumber']+'-detail.json')
 if not p.exists():p.write_bytes(urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'Mozilla/5.0'}),timeout=90).read())
 d=json.loads(p.read_text());print(r['voucherNumber'],json.dumps(d))
 out.append(dict(file=p.name,url=url,sha256=hashlib.sha256(p.read_bytes()).hexdigest()))
(RAW/'payment-detail-manifest.json').write_text(json.dumps(dict(retrieved_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),records=out),indent=2))
