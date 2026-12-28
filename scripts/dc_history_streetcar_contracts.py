"""Inspect exact streetcar contract and its PASS-linked PO payments; credits require independent interpretation."""
import concurrent.futures,hashlib,json,urllib.parse,urllib.request
from dc_history_acquire import ROOT,RAW,get,write,now,UA
BASE='https://contracts.ocp.dc.gov/api/'
def post(name,resource,payload):
 p=RAW/name;url=BASE+resource
 if not p.exists():
  req=urllib.request.Request(url,data=json.dumps(payload).encode(),headers={'User-Agent':UA,'Content-Type':'application/json'})
  with urllib.request.urlopen(req,timeout=90) as r:body=r.read();headers=dict(r.headers)
  p.write_bytes(body);write(p.with_suffix('.json.source.json'),{'url':url,'payload':payload,'retrieved_at':now(),'sha256':hashlib.sha256(body).hexdigest(),'headers':headers})
 return json.loads(p.read_text())
def payload(field,value):return {'FilterBy':[{'name':field,'value':value}],'OrderBy':[]}
def main():
 c=post('streetcar-contract-search.json','contracts/search',payload('ContractNumber','DCKA-2010-C-0145'));print('Contract search',len(c.get('results',[])),flush=True)
 details=[]
 for r in c.get('results',[]):
  h=hashlib.sha256(r['id'].encode()).hexdigest()[:12];u=BASE+'contracts/details?id='+urllib.parse.quote(r['id'],safe='');p=get('streetcar-contract-detail-'+h+'.json',u);d=json.loads(p.read_text());details.append(d)
  for i,doc in enumerate(d.get('documents',[])):get('streetcar-contract-'+h+f'-doc{i}.pdf','https://contracts.ocp.dc.gov/contracts/attachments/'+urllib.parse.quote(doc['id'],safe=''))
 rs=json.loads((RAW/'streetcar-pass-matched.json').read_text());pos=sorted({r['PONUMBER'] for r in rs})
 def payments(po):
  d=post('streetcar-payments-'+po+'.json','payments/search',payload('PONumber',po));print(po,len(d.get('results',[])),flush=True);return {'po':po,'response':d}
 with concurrent.futures.ThreadPoolExecutor(max_workers=4) as ex:results=list(ex.map(payments,pos))
 write(RAW/'streetcar-contract-payment-inventory.json',{'updated_at':now(),'contract_search':c,'contract_details':details,'po_payment_searches':results,'limitation':'Negative payments or credits are not attributed to OIG recommendations without documentary evidence.'})
if __name__=='__main__':main()
