"""Measure purchase-order patterns; never draw conclusions from amounts alone.
Input: PASS rows within $7,500–$12,500 plus an independent unbounded ID query.
Deduplicate repeated commodity rows, collapse PO revisions, compare same-day
orders, and verify the two displayed groups against the independent query.
"""
import json,re,collections,hashlib
from pathlib import Path
from datetime import datetime
from zoneinfo import ZoneInfo
import numpy as np
import matplotlib;matplotlib.use('Agg')
import matplotlib.pyplot as plt
ROOT=Path(__file__).resolve().parents[1];RAW=ROOT/'data/raw/new';OUT=ROOT/'docs'
SOURCE='https://maps2.dcgis.dc.gov/dcgis/rest/services/DCGIS_DATA/Government_Operations/MapServer/16'
TZ=ZoneInfo('America/New_York')
def base(po):return re.sub(r'-V\d+$','',po)
def version(po):return int(po.rsplit('-V',1)[1]) if '-V' in po else 0
def compact(r):
    return dict(po=r['PONUMBER'],amount=r['POTOTAL'],agency=r['AGENCY_NAME'],vendor=r['SUPPLIER'],title=r['POTITLE'],requisition=r['REQUISTIONNUMBER'],contract=r['CONTRACTNUMBER'],status=r['STATUS'],ordered=datetime.fromtimestamp(r['ORDEREDDATE']/1000,TZ).isoformat(),object_id=r['OBJECT_ID'])
def main():
    raw=json.loads((RAW/'dc-orders.json').read_text());unique={}
    for r in raw:
        if r['PONUMBER'] in unique:assert r['POTOTAL']==unique[r['PONUMBER']]['POTOTAL']
        unique[r['PONUMBER']]=r
    latest={}
    for r in unique.values():
        b=base(r['PONUMBER'])
        if b not in latest or version(r['PONUMBER'])>version(latest[b]['PONUMBER']):latest[b]=r
    verified=[x['attributes'] for x in json.loads((RAW/'dc-selected-live.json').read_text())['features']]
    vmap={r['PONUMBER']:r for r in verified}
    laser=sorted([r for r in latest.values() if r['REQUISTIONNUMBER']=='RK216601'],key=lambda r:r['PONUMBER'])
    dunbar=[latest['PO688517'],latest['PO688518']]
    known=[latest['PO644926'],latest['PO645984']]
    for r in laser+dunbar+known:
        q=vmap[r['PONUMBER']]
        for k in ['POTOTAL','POTITLE','SUPPLIER','REQUISTIONNUMBER','CONTRACTNUMBER','ORDEREDDATE']:assert r[k]==q[k]
    assert len(laser)==10 and len({r['PONUMBER'] for r in laser})==10
    assert len({r['REQUISTIONNUMBER'] for r in laser})==1
    assert round(sum(r['POTOTAL'] for r in laser),2)==99997.4
    # The public field is an order total, not a paid invoice total.
    vals=np.array([r['POTOTAL'] for r in latest.values() if r['ORDEREDDATE'] and datetime(2020,1,1,tzinfo=TZ).timestamp()*1000<=r['ORDEREDDATE']<=datetime(2026,12,18,23,59,tzinfo=TZ).timestamp()*1000])
    bins=np.arange(7500,12501,100);hist,_=np.histogram(vals,bins)
    data=dict(source=SOURCE,captured='2026-12-18',scope='Orders with published totals $7,500–$12,500. Revisions outside that band are not represented in the overall histogram. Displayed cases were re-queried without the amount filter.',raw_rows=len(raw),unique_po_versions=len(unique),unique_po_roots=len(latest),histogram={'edges':bins.tolist(),'counts':hist.tolist()},laser=[compact(r) for r in laser],dunbar=[compact(r) for r in dunbar],oig_match=[compact(r) for r in known],known_case_match='Same agency, exact two amounts, same return-to-work purpose and 2021 dates. OIG does not name the supplier; this is our cross-match, not a supplier misconduct finding.',classification='Verified order pattern; procurement legality and personal connections unresolved.',input_sha256={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in [RAW/'dc-orders.json',RAW/'dc-selected-live.json']})
    (OUT/'data/dc-purchases.json').write_text(json.dumps(data,indent=2)+'\n')
    plt.rcParams.update({'font.family':'DejaVu Sans','font.size':11,'axes.spines.top':False,'axes.spines.right':False,'figure.facecolor':'#fafbf9','axes.facecolor':'#fafbf9'})
    fig,axes=plt.subplots(2,1,figsize=(10,8),gridspec_kw={'height_ratios':[2,1]})
    ax=axes[0];y=np.arange(10);ax.barh(y,[r['POTOTAL'] for r in laser],color='#275441',height=.57);ax.set_yticks(y,[r['PONUMBER'] for r in laser]);ax.invert_yaxis();ax.set_xlim(0,12200);ax.axvline(10000,color='#9b4d2c',ls='--');ax.set_xticks([0,5000,10000],['$0','$5,000','$10,000']);ax.set_title('DCPS → Laser Art Inc.\n10 orders · $9,999.74 each · $99,997.40 total',loc='left',fontsize=17,pad=20)
    for j in y:ax.text(10150,j,'26¢ below',va='center',fontsize=10,color='#9b4d2c')
    ax.text(0,1.02,'1 August 2022 · requisition RK216601 · contract C1652-V5',transform=ax.transAxes,fontsize=10,color='#5b625d')
    ax=axes[1];ax.barh([0,1],[r['POTOTAL'] for r in dunbar],color='#275441',height=.4);ax.set_yticks([0,1],[r['PONUMBER'] for r in dunbar]);ax.invert_yaxis();ax.set_xlim(0,12200);ax.axvline(10000,color='#9b4d2c',ls='--');ax.set_xticks([0,5000,10000],['$0','$5,000','$10,000']);ax.set_title('Dunbar High School → 7 Pointe Planning Inc.',loc='left',fontsize=15,pad=28)
    for j,r in enumerate(dunbar):ax.text(10150,j,f"${r['POTOTAL']:,.2f}",va='center',fontsize=10)
    ax.text(0,1.08,'31 July 2023 · same title · $19,986.65 total · contract field N/A',transform=ax.transAxes,fontsize=10,color='#5b625d')
    fig.tight_layout(h_pad=3);fig.savefig(OUT/'assets/dc-orders.png',dpi=180);plt.close(fig)
    fig,axes=plt.subplots(2,1,figsize=(5,9),gridspec_kw={'height_ratios':[3,1.3]})
    for ax,rows,title in [(axes[0],laser,'DCPS → Laser Art\n10 orders of $9,999.74'),(axes[1],dunbar,'Dunbar → 7 Pointe Planning')]:
        ax.barh(range(len(rows)),[r['POTOTAL'] for r in rows],color='#275441',height=.55)
        ax.set_yticks(range(len(rows)),[r['PONUMBER'] for r in rows],fontsize=10);ax.invert_yaxis()
        ax.set_xlim(0,10500);ax.axvline(10000,color='#9b4d2c',ls='--');ax.set_xticks([0,5000,10000],['$0','$5,000','$10,000'],fontsize=10)
        ax.set_title(title,loc='left',fontsize=14,pad=18)
    fig.tight_layout(h_pad=3);fig.savefig(OUT/'assets/dc-orders-mobile.png',dpi=180);plt.close(fig)
    print('DC verified:',len(raw),'rows;',len(laser),'same-requisition orders; Dunbar total',sum(r['POTOTAL'] for r in dunbar))
if __name__=='__main__':main()
