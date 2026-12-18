"""Expand both vendor histories beyond the amount screen; preserve counterevidence."""
from pathlib import Path
from collections import defaultdict,Counter
import json,hashlib,sys,urllib.parse
import matplotlib;matplotlib.use('Agg')
import matplotlib.pyplot as plt
ROOT=Path(__file__).resolve().parents[1];RAW=ROOT/'data/raw/new';OUT=ROOT/'docs'
def main():
 rows=json.loads((RAW/'dc-vendors-all.json').read_text());unique={}
 for r in rows:
  if r['PONUMBER'] in unique:assert r['POTOTAL']==unique[r['PONUMBER']]['POTOTAL']
  unique[r['PONUMBER']]=r
 stats=[];groups=defaultdict(list)
 for r in unique.values():groups[(r['SUPPLIER'],r['REQUISTIONNUMBER'])].append(r)
 assert max(map(len,groups.values()))==10
 for name in ['LASER ART INC','7 POINTE PLANNING INC.']:
  a=[r for r in unique.values() if r['SUPPLIER']==name]
  bins=[sum(r['POTOTAL']<=0 for r in a),sum(0<r['POTOTAL']<9900 for r in a),sum(9900<=r['POTOTAL']<10000 for r in a),sum(r['POTOTAL']==10000 for r in a),sum(r['POTOTAL']>10000 for r in a)]
  assert sum(bins)==len(a)
  stats.append(dict(vendor=name,orders=len(a),counts=bins,amount_sum=round(sum(r['POTOTAL'] for r in a),2)))
 detail=json.loads((RAW/'dc-laser-contract-detail.json').read_text())
 urls=['https://contracts.ocp.dc.gov/contracts/attachments/'+urllib.parse.quote(d['id'],safe='') for d in detail['documents']]
 data=dict(raw_rows=len(rows),unique_orders=len(unique),scope='All amount values returned for the two vendor-name patterns in PASS; snapshot, not payment totals or citywide prevalence.',vendor_statistics=stats,bin_labels=['Zero or negative','Below $9,900','$9,900–9,999.99','Exactly $10,000','Above $10,000'],requisition_group_sizes=dict(Counter(len(v) for v in groups.values())),contract=dict(number='CW107849',award_date='2023-07-11',maximum=950000,type=detail['contractType'],documents=urls,limit='Later contract; does not establish the terms governing C1652-V5 in August 2022.'),phelps_2018=dict(po='PO587912',amount=9999,planner_hours=20,hourly_rate=91.45,direct_cost=7932.04,handling_fee=237.96,source_page=413),hashes={n:hashlib.sha256((RAW/n).read_bytes()).hexdigest() for n in ['dc-vendors-all.json','dc-laser-2023-0.pdf','dc-laser-2023-1.pdf','dc-2019-detail.pdf']})
 assert round(20*91.45+7932.04+237.96,2)==9999
 from decimal import Decimal
 def money(v):return Decimal(v.replace('$','').replace(',',''))
 payments={po:json.loads((RAW/('dc-payments-'+po+'.json')).read_text())['results'] for po in ['PO'+str(i) for i in range(668159,668169)]+['PO688517','PO688518']}
 laser=[r for po,rs in payments.items() if po.startswith('PO668') for r in rs]
 assert len(laser)==9 and sum(money(r['voucherAmount']) for r in laser)==Decimal('89997.66')
 batch=[r for r in json.loads((RAW/'dc-pointe-all-payments.json').read_text())['results'] if r['paymentNumber']=='XXX3307' and r['paymentDate']=='11/21/2023']
 assert len(batch)==2 and sum(money(r['voucherAmount']) for r in batch)==Decimal('10597.10')
 assert {r['poNumber'] for r in batch}=={'PO684680','PO688518'}
 fields=['poNumber','voucherNumber','paymentDate','paymentAmount','voucherAmount']
 data['payment_checks']=dict(laser_voucher_total='89997.66',laser_matching_orders=9,laser_no_result='PO668160',dunbar_voucher_total=str(sum(money(r['voucherAmount']) for po in ['PO688517','PO688518'] for r in payments[po])),reconciled_payment=[{k:r[k] for k in fields} for r in batch],interpretation='The $10,597.10 payment covers $9,985.20 and $611.90 on different orders. No excess remains. An empty search does not establish nonpayment.')
 data['hashes']['dc-pointe-all-payments.json']=hashlib.sha256((RAW/'dc-pointe-all-payments.json').read_bytes()).hexdigest()
 (OUT/'data/dc-followup.json').write_text(json.dumps(data,indent=2)+'\n')
 plt.rcParams.update({'figure.facecolor':'#fafbf9','axes.facecolor':'#fafbf9','font.size':12})
 fig,axs=plt.subplots(2,1,figsize=(7,8))
 for ax,r in zip(axs,stats):
  ax.barh(range(5),r['counts'],color=['#777','#275441','#ad552f','#777','#275441']);ax.set_yticks(range(5),data['bin_labels']);ax.invert_yaxis();ax.set_title(r['vendor']+' · '+str(r['orders'])+' orders',loc='left',fontsize=14);ax.set_xlabel('Number of distinct orders')
  for i,n in enumerate(r['counts']):ax.text(n+max(r['counts'])*.015,i,str(n),va='center',fontsize=11)
  ax.set_xlim(0,max(r['counts'])*1.15);ax.spines[['top','right']].set_visible(False)
 fig.tight_layout(h_pad=2);fig.savefig(OUT/'assets/dc-vendor-history.png',dpi=170);plt.close(fig)
 print(json.dumps({'vendors':stats,'group_sizes':data['requisition_group_sizes']}))
if __name__=='__main__':main()
