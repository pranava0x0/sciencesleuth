from pathlib import Path
import json
import matplotlib;matplotlib.use('Agg')
import matplotlib.pyplot as plt
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'docs';d=json.loads((OUT/'data/dc-review-evidence.json').read_text())
plt.rcParams.update({'figure.facecolor':'#fafbf9','axes.facecolor':'#fafbf9','font.size':12})
fig,ax=plt.subplots(figsize=(9,3.8))
values=[float(r['total'])/1e6 for r in d['mvs_payments']]
labels=['Student devices\nPO666063','Teacher devices\nPO666822']
ax.barh([1,0],values,color='#275441',height=.42)
for y,v in zip([1,0],values):ax.text(v+.15,y,'$'+format(v,',.2f')+'m',va='center',fontsize=15)
ax.set_yticks([1,0],labels);ax.set_xlim(0,10.1);ax.set_xlabel('Paid vouchers ($ million)');ax.spines[['top','right','left']].set_visible(False);ax.grid(axis='x',alpha=.12);ax.set_axisbelow(True)
fig.tight_layout();fig.savefig(OUT/'assets/dc-mvs-payments.png',dpi=170);plt.close(fig)
fig,ax=plt.subplots(figsize=(9,4))
cases=d['order_priorities'][:3];pos=0;ticks=[];labs=[]
for g in cases:
 ys=[]
 for r in g['orders']:
  ax.barh(pos,r['POTOTAL'],height=.65,color='#275441');ax.text(150,pos,'$'+format(r['POTOTAL'],',.2f'),va='center',ha='left',color='white',fontsize=10);ys.append(pos);pos-=1
 ticks.append(sum(ys)/len(ys));labs.append(g['vendor'].replace(' OFFICE SYSTEMS INC','').replace(' TECHNICAL SOLUTIONS INC',' Technical')+'\n'+g['date']);pos-=.5
ax.axvline(10000,color='#b07b40',ls='--',lw=1);ax.set_xlim(0,11000);ax.set_xticks([0,5000,10000],['$0','$5,000','$10,000']);ax.set_yticks(ticks,labs);ax.spines[['top','right','left']].set_visible(False)
fig.tight_layout();fig.savefig(OUT/'assets/dc-new-order-groups.png',dpi=170);plt.close(fig)
fig,ax=plt.subplots(figsize=(5.2,3.4))
values=[float(r['total'])/1e6 for r in d['mvs_payments']]
labels=['Student devices\nPO666063','Teacher devices\nPO666822']
ax.barh([1,0],values,color='#275441',height=.42)
for y,v in zip([1,0],values):ax.text(v+.15,y,'$'+format(v,',.2f')+'m',va='center',fontsize=15)
ax.set_yticks([1,0],labels);ax.set_xlim(0,10.1);ax.set_xlabel('Paid vouchers ($ million)');ax.spines[['top','right','left']].set_visible(False);ax.grid(axis='x',alpha=.12);ax.set_axisbelow(True)
fig.tight_layout();fig.savefig(OUT/'assets/dc-mvs-payments-mobile.png',dpi=170);plt.close(fig)
fig,ax=plt.subplots(figsize=(5.2,5.1))
cases=d['order_priorities'][:3];pos=0;ticks=[];labs=[]
for g in cases:
 ys=[]
 for r in g['orders']:
  ax.barh(pos,r['POTOTAL'],height=.65,color='#275441');ax.text(150,pos,'$'+format(r['POTOTAL'],',.2f'),va='center',ha='left',color='white',fontsize=11);ys.append(pos);pos-=1
 ticks.append(sum(ys)/len(ys));labs.append(g['vendor'].replace(' OFFICE SYSTEMS INC','').replace(' TECHNICAL SOLUTIONS INC',' Technical')+'\n'+g['date']);pos-=.5
ax.axvline(10000,color='#b07b40',ls='--',lw=1);ax.set_xlim(0,11000);ax.set_xticks([0,5000,10000],['$0','$5,000','$10,000']);ax.set_yticks(ticks,labs);ax.spines[['top','right','left']].set_visible(False)
fig.tight_layout();fig.savefig(OUT/'assets/dc-new-order-groups-mobile.png',dpi=170);plt.close(fig)
# Relationships documented in BEGA's signed settlement in case 25-0008-F, PDF pages 1–3.
fig,ax=plt.subplots(figsize=(6.4,4.8));ax.set_xlim(0,1);ax.set_ylim(0,1);ax.axis('off')
box=dict(boxstyle='round,pad=.65',fc='#eef2ed',ec='#78917e',lw=1)
ax.text(.19,.76,'DCPS\nprincipal',ha='center',va='center',fontsize=14,bbox=box)
ax.text(.80,.76,'Superintendent',ha='center',va='center',fontsize=14,bbox=box)
ax.text(.49,.20,'Relay\nOutside employer',ha='center',va='center',fontsize=14,bbox=box)
arrow=dict(arrowstyle='-|>',color='#275441',lw=1.6,mutation_scale=15)
ax.annotate('',xy=(.31,.77),xytext=(.64,.77),arrowprops=arrow)
ax.text(.48,.88,'Supervised;\ninfluenced funding',ha='center',va='center',fontsize=12)
ax.annotate('',xy=(.36,.28),xytext=(.21,.65),arrowprops=arrow)
ax.text(.13,.43,'$30,000\nschool\ncommitment\nMay 2023',ha='center',va='center',fontsize=12)
ax.annotate('',xy=(.78,.65),xytext=(.63,.28),arrowprops=arrow)
ax.text(.81,.43,'$169,464.82\nconsulting fees\n2018–2023',ha='center',va='center',fontsize=12)
fig.tight_layout();fig.savefig(OUT/'assets/dc-superintendent-relay.png',dpi=170);plt.close(fig)
