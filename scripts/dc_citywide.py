"""Screen citywide orders, verify new vendor clusters and reconcile named orders.
Amounts identify candidates. Official findings establish distinct review/conflict
failures; no personal connection is inferred from shared staff or order size.
"""
from pathlib import Path
from collections import defaultdict,Counter
from datetime import datetime
from decimal import Decimal
import json,hashlib
import matplotlib;matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
ROOT=Path(__file__).resolve().parents[1];RAW=ROOT/'data/raw/new';OUT=ROOT/'docs'
def money(s):return Decimal(s.replace('$','').replace(',',''))
def main():
 raw=json.loads((RAW/'dc-orders.json').read_text());rs=list({r['PONUMBER']:r for r in raw}.values())
 band=[r for r in rs if 9900<=r['POTOTAL']<10000]
 counts=Counter(r['SUPPLIER'] for r in band)
 expanded=list({r['PONUMBER']:r for r in json.loads((RAW/'dc-expanded-vendors.json').read_text())}.values())
 stats=[]
 for name in sorted({r['SUPPLIER'] for r in expanded}):
  a=[r for r in expanded if r['SUPPLIER']==name]
  stats.append(dict(vendor=name,orders=len(a),positive_below_10000=sum(0<r['POTOTAL']<10000 for r in a),above_10000=sum(r['POTOTAL']>10000 for r in a)))
 batches=[['PO603595','PO603596'],['PO625571','PO625572','PO625573','PO625574'],['PO629153','PO629154','PO629155','PO629156','PO629157']]
 groups=[]
 for ids in batches:
  orders=[next(r for r in expanded if r['PONUMBER']==po) for po in ids];vouchers=[]
  for po in ids:
   rows=json.loads((RAW/('dc-payments-'+po+'.json')).read_text())['results'];assert len(rows)==1
   r=rows[0];assert money(r['voucherAmount'])==Decimal(str(next(o['POTOTAL'] for o in orders if o['PONUMBER']==po)))
   vouchers.append({k:r[k] for k in ['poNumber','voucherNumber','voucherAmount','paymentDate']})
  groups.append(dict(orders=[{k:r[k] for k in ['PONUMBER','POTOTAL','POTITLE','REQUISTIONNUMBER','CONTRACTNUMBER','ORDEREDDATE']} for r in orders],voucher_total=str(sum(money(r['voucherAmount']) for r in vouchers)),vouchers=vouchers))
 large=[]
 for po,expected in [('PO614749','1306808.00'),('PO656346','1530905.00')]:
  a=json.loads((RAW/('dc-payments-'+po+'.json')).read_text())['results'];assert len(a)==len({r['voucherNumber'] for r in a})==12
  assert all(r['poNumber']==po and r['vendorName']=='VISION SECURITY SOLUTIONS LLC' for r in a)
  order=next(r for r in expanded if r['PONUMBER']==po+'-V4');assert Decimal(str(order['POTOTAL']))==Decimal(expected)
  assert sum(money(r['voucherAmount']) for r in a)==Decimal(expected)
  assert all(datetime.strptime(r['paymentDate'],'%m/%d/%Y')<datetime(2023,6,2) for r in a)
  large.append(dict(po=po,pass_order={k:order[k] for k in ['PONUMBER','POTOTAL','CONTRACTNUMBER']},voucher_total=expected,vouchers=[{k:r[k] for k in ['poNumber','voucherNumber','voucherAmount','paymentDate']} for r in a]))
 data=dict(screen=dict(raw_rows=len(raw),distinct_orders=len(rs),band_orders=len(band),band_vendors=len(counts),band='9900 <= order total < 10000',scope='Existing citywide amount-screen snapshot; this is a selection screen, not a rate of problems.',top_counts=counts.most_common(12)),expanded_vendor_counts=stats,vision_small_order_groups=groups,vision_large_orders=large,large_voucher_total=str(sum(Decimal(r['voucher_total']) for r in large)),documented_findings=dict(vision='June 2 2023 OAG memorandum in B25-0315 package: reviews not obtained; modifications missing; advised retroactive Council approval. Separate from small-order clusters; no finding of bribery.',manager_case='BEGA 23-0007-P: ONSE manager approved payments and monitored ERCPCP while working for it through Bridging the Gap DC; admitted conflict violation; $2,500 fine. Known adjudication, not a new finding.'),sources=dict(vision_packet='https://legiscan.com/DC/text/B25-0315/id/2823617/Washington_D_C_-2023-B25-0315-Introduced.pdf#page=12',manager_case='https://www.bega.dc.gov/node/61751',orders='https://maps2.dcgis.dc.gov/dcgis/rest/services/DCGIS_DATA/Government_Operations/MapServer/16',payments='https://contracts.ocp.dc.gov/payments/search'),limitations=['No personal tie established for Vision, Rozeta Jones or Kaari Hughs.','Current PO revisions may change dates and totals; not all dated clusters are original same-day awards.','No attempt to identify the unnamed FEMS contractor from the guilty-plea case.','ONSE prime-vendor records do not establish the specific subcontract payments described in the settlement.'])
 data['sources']['vision_enrolled']='https://legiscan.com/DC/text/B25-0315/id/2827448/Washington_D_C_-2023-B25-0315-Enrolled.pdf'
 data['limitations'].append('Enrolled section 2 covers option years two and four; it does not repeat the introduced section 2 approval of PO614749-V4 and PO656346-V4. The July 2025 OIG table p43 lists all four Vision option years as retroactively approved; the sources differ, so the 2023 memo does not establish a continuing absence of approval.')
 files=[RAW/'dc-expanded-vendors.json',RAW/'dc-orders.json',RAW/'dc-manager-case.pdf',RAW/'dc-2019-july.pdf']+[RAW/f'dc-payments-{po}.json' for po in sum(batches,[])+['PO614749','PO656346']]
 data['input_hashes']={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in files}
 (OUT/'data/dc-citywide.json').write_text(json.dumps(data,indent=2)+'\n')
 plt.rcParams.update({'figure.facecolor':'#fafbf9','axes.facecolor':'#fafbf9','font.size':12})
 fig,axs=plt.subplots(2,1,figsize=(7,8))
 for ax,g in zip(axs,large):
  a=sorted(g['vouchers'],key=lambda r:datetime.strptime(r['paymentDate'],'%m/%d/%Y'));x=[datetime.strptime(r['paymentDate'],'%m/%d/%Y') for r in a];vals=[];total=0
  for r in a:total+=float(money(r['voucherAmount']));vals.append(total/1e6)
  ax.step(x,vals,where='post',color='#275441');ax.scatter(x,vals,color='#275441',s=25);ax.set_title(g['po']+' · $'+format(Decimal(g['voucher_total']),',.0f'),loc='left');ax.set_ylabel('Cumulative vouchers ($m)');ax.grid(alpha=.15)
  ax.spines[['top','right']].set_visible(False);ax.set_ylim(bottom=0)
  ax.xaxis.set_major_locator(mdates.AutoDateLocator(minticks=3,maxticks=4));ax.xaxis.set_major_formatter(mdates.DateFormatter('%b %Y'));ax.tick_params(axis='x',labelsize=10)
 fig.tight_layout();fig.savefig(OUT/'assets/dc-vision-payments.png',dpi=170);plt.close(fig)
 fig,ax=plt.subplots(figsize=(8,6));ax.axis('off');ax.set_xlim(0,1);ax.set_ylim(0,1)
 boxes=[(.18,.88,'ONSE'),(.71,.88,'Progressive Life\nCenter'),(.71,.28,'ERCPCP'),(.18,.28,'ONSE manager\nBridging the Gap DC')]
 for x,y,t in boxes:ax.text(x,y,t,ha='center',va='center',fontsize=13,bbox=dict(boxstyle='round,pad=.6',fc='#edf1ec',ec='#275441'))
 arrows=[((.28,.88),(.52,.88),'Grant',(.4,.93)),((.71,.75),(.71,.4),'Subcontract',(.83,.58)),((.18,.76),(.18,.41),'Program manager',(.18,.58)),((.38,.33),(.61,.33),'Approved payments',(.49,.42)),((.61,.22),(.38,.22),'Paid contractor',(.49,.13))]
 for a,b,label,pos in arrows:
  ax.annotate('',xy=b,xytext=a,arrowprops=dict(arrowstyle='->',color='#275441'));ax.text(*pos,label,fontsize=11,ha='center')
 fig.savefig(OUT/'assets/dc-manager-connections.png',dpi=170,bbox_inches='tight');plt.close(fig)
 print(data['screen']);print('Reconciled',data['large_voucher_total'],'in 24 vouchers')
if __name__=='__main__':main()
