"""Publish the EPA laboratory-maintenance cohort and primary-document checks."""
import json,csv,hashlib
from pathlib import Path
import matplotlib;matplotlib.use('Agg')
import matplotlib.pyplot as plt
P=Path('data/raw/new/federal');D=Path('docs');F=P/'fedconnect'
allrows=json.loads((P/'base-actions.json').read_text())
rows=[r for r in allrows if r['agency']=='epa' and r['awarding_office_code']=='68HE0B' and r['product_or_service_code']=='J066' and r['award_type']=='PURCHASE ORDER']
target=[r for r in rows if r['recipient_uei']=='CMBPHDRMCS51'];nc=lambda r:r['extent_competed'] in ['NOT COMPETED','NOT COMPETED UNDER SAP']
assert len(rows)==218 and len(target)==60 and sum(map(nc,target))==55
assert len({r['contract_award_unique_key'] for r in rows})==len(rows)
yearrows=[]
for y in range(2022,2026):
    yr=[r for r in rows if r['fiscal_year']==y];ty=[r for r in target if r['fiscal_year']==y]
    yearrows.append(dict(year=y,cohort=len(yr),thermo_noncompetitive=sum(map(nc,ty)),thermo_competitive=sum(not nc(r) for r in ty),other=len(yr)-len(ty)))
for mobile in [False, True]:
    fig,ax=plt.subplots(figsize=(4.2,3.7) if mobile else (9,3.6),facecolor='#f8faf7');ax.set_facecolor('#f8faf7')
    for i,r in enumerate(yearrows):
        left=0
        for k,color in [('thermo_noncompetitive','#b36939'),('thermo_competitive','#285c45'),('other','#dce3df')]:
            ax.barh(i,r[k],left=left,color=color,height=.57,label=k if i==0 else None);left+=r[k]
        ax.text(left+1,i,f"{r['thermo_noncompetitive']+r['thermo_competitive']} / {r['cohort']}",va='center',fontsize=11)
    ax.set_yticks(range(4),[str(r['year']) for r in yearrows]);ax.invert_yaxis();ax.set_xlim(0,87);ax.set_xticks([0,20,40,60]);ax.set_xlabel('New purchase orders',fontsize=11);ax.tick_params(length=0,labelsize=11);ax.spines[['top','right','left','bottom']].set_visible(False)
    handles,_=ax.get_legend_handles_labels();ax.legend(handles,['Thermo: not competed','Thermo: competed','Other suppliers'],loc='upper left',bbox_to_anchor=(0,1.45 if mobile else 1.20),ncol=1 if mobile else 3,frameon=False,fontsize=10);fig.tight_layout()
    fig.savefig(D/('assets/epa-lab-orders-mobile.svg' if mobile else 'assets/epa-lab-orders.svg'));plt.close(fig)

copies=[('68HE0B25Q0003-2414686.pdf','epa-tsq-rfq.pdf'),('68HE0B25Q0003-2414688.pdf','epa-tsq-work.pdf'),('68HE0B25Q0121-2533099.pdf','epa-orbitrap-notice.pdf'),('68HERH25Q0120-2505334.pdf','epa-hq-rfq.pdf'),('68HERH25Q0120-2478653.bin','epa-hq-initial-notice.docx')]
# Never overwrite the reviewed copies with publisher bytes.
def reviewed_sources(copies, raw, docs, reviewed, registered):
    sources = []
    for original,name in copies:
        sid = original.split('-')[0]
        local = 'sources/'+name
        path = 'docs/'+local
        entry, = [item for item in registered if item.get('copy') == path]
        publisher = hashlib.sha256((raw/original).read_bytes()).hexdigest()
        copy = hashlib.sha256((docs/local).read_bytes()).hexdigest()
        if (publisher != entry['original_sha256'] or copy != entry['copy_sha256']
                or copy != reviewed[path] or publisher == copy):
            raise ValueError('Unreviewed EPA source: '+name)
        sources.append(dict(solicitation=sid,url=f'https://www.fedconnect.net/FedConnect/?doc={sid}&agency=EPA',
                            local=local,sha256=publisher,copy_sha256=copy))
    return sources


sources = reviewed_sources(copies,F,D,
    json.loads(Path('data/evidence/reviewed-documents.json').read_text())['files'],
    json.loads(Path('data/evidence/source-documents/register.json').read_text())['documents'])
metadata=json.loads((P/'cohorts.json').read_text());coverage=[c for c in metadata['coverage'] if c['agency']=='epa']
result=dict(agency='EPA',office_code='68HE0B',office='ORD Simplified Acquisition Branch',psc='J066',period='FY2022–FY2025',award_type='PURCHASE ORDER',recipient_uei='CMBPHDRMCS51',recipient='Thermo Electron North America LLC',cohort_orders=len(rows),recipient_orders=len(target),recipient_noncompetitive=sum(map(nc,target)),other_noncompetitive=sum(nc(r) for r in rows if r['recipient_uei']!='CMBPHDRMCS51'),other_orders=len(rows)-len(target),years=yearrows,coverage=coverage,orders=rows,document_sources=sources,document_inventory=json.loads((F/'text-index.json').read_text()),limitations=['Descriptive office/PSC cohort, not proof of favoritism or a comparison of identical instruments.','Base action modification number0, one distinct award key; modifications, delivery orders and BPA calls excluded.','Competition and offer counts are agency-reported fields; one offer does not mean no opportunity to compete.','The dated public documents do not include bid evaluations, unsuccessful quotes or proof of personal relationships.','34 selected solicitation pages yielded 48 original documents; one malformed/short solicitation identifier yielded no attachments. Posted attachment for 68HE0B25Q0043 carries the older 68HE0B24Q0058 identifier and 2024 service dates; not used as current scope evidence.'])
(D/'data/federal-epa-lab.json').write_text(json.dumps(result,indent=2)+'\n')
with (D/'data/federal-epa-lab.csv').open('w') as f:
    writer=csv.DictWriter(f,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
(D/'federal.html').write_text('''<!doctype html><html lang="en"><head><meta name="robots" content="noindex, nofollow, noarchive, nosnippet, noimageindex"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>EPA laboratory service contracts — Science Sleuth</title><link rel="stylesheet" href="style.css?v=7"><link rel="stylesheet" href="case.css"></head><body><header><h1><a href="./">Science Sleuth</a></h1><nav><a href="./">Investigations</a><a href="dc-review.html">DC</a></nav></header><main class="case"><p class="category">Federal contracting</p><h2>EPA’s laboratory service contracts</h2><p>60 of 218 new lab-maintenance orders went to Thermo Electron. The records classify 55 as noncompetitive.</p><figure><picture><source media="(max-width:600px)" srcset="assets/epa-lab-orders-mobile.svg"><img src="assets/epa-lab-orders.svg" alt="Thermo received 12 of 46 orders in 2022, 15 of 47 in 2023, 14 of 70 in 2024 and 19 of 55 in 2025. Fifty-five of its sixty orders were reported noncompetitive."></picture><figcaption>FY2022–2025 · ORD Simplified Acquisition Branch · J066. Modifications excluded.</figcaption></figure><p>Two notices listed the same EPA procurement contact. One received four offers; the other used a sole-source notice. Their equipment and service requirements differed.</p>
<div class="connection"><table><thead><tr><th>Equipment</th><th>Order</th><th>Reported offers</th><th>Redacted copy</th></tr></thead><tbody><tr><td>TSQ Quantis + Vanquish</td><td>$34,943.06</td><td>4</td><td><a href="sources/epa-tsq-rfq.pdf#page=3">RFQ, p3</a></td></tr><tr><td>Orbitrap Exploris 480 + Dionex</td><td>$60,674</td><td>1</td><td><a href="sources/epa-orbitrap-notice.pdf">Sole-source notice</a></td></tr></tbody></table></div>
<details><summary>What the purchasing terms say</summary><p>The Orbitrap notice requires access to proprietary manufacturer information and rejects intermediary service arrangements. It also invites authorized maintenance providers to show manufacturer certification. The TSQ request for quotes expressly allows authorized distributors/resellers that document capability; its work statement still requires factory-certified parts. The instruments and service requirements differ, so the prices are not a like-for-like comparison.</p><p>In the same category, other suppliers received130noncompetitiveorders outof158. The pattern is common across laboratory service purchases. These documents establish restrictions and repeated awards; they do not establish favoritism.</p><p><a href="sources/epa-tsq-work.pdf">TSQ work statement</a> · <a href="https://www.fedconnect.net/FedConnect/?doc=68HE0B25Q0003&amp;agency=EPA">Original TSQ procurement page</a> · <a href="https://www.fedconnect.net/FedConnect/?doc=68HE0B25Q0121&amp;agency=EPA">Original Orbitrap procurement page</a></p></details>
<details><summary>A sole-source proposal that became a public RFQ</summary><p>For a separate headquarters purchase, EPA proposed a sole-source Orbitrap Exploris 120 service agreement in April2025. On16May it issued an RFQ with a29May deadline. The27June award toThermo was$42,380 and reported one offer. The early notice alone would misclassify the eventual procurement.</p><p><a href="sources/epa-hq-initial-notice.docx">April notice (original Word file)</a> · <a href="sources/epa-hq-rfq.pdf#page=1">May RFQ, pp1–2</a> · <a href="https://www.fedconnect.net/FedConnect/?doc=68HERH25Q0120&amp;agency=EPA">Original procurement page</a></p></details>
<details><summary>Selection, data and missing records</summary><p>The screen covered48,938EPA prime transactions acrossFY2022–2025. It grouped new awards by office, service code and award type. Among EPA groups with at least20orders, this supplier had the largest number of noncompetitive purchase orders. The218-order denominator includes all suppliers in that office/category, not all EPA laboratory spending.</p><p>Local copies have privacy redactions. The data file gives the publisher hash in <code>sha256</code> and the local hash in <code>copy_sha256</code>. We retrieved48original documents from34selected solicitation pages, including comparison purchases. Bid evaluations and unsuccessful quotes were not available in those documents. The contact is the one printed on both notices and is not named here; the export’s corporate-officer fields are not government contracting officials.</p><p><a href="data/federal-epa-lab.csv" download>All218orders (CSV)</a> · <a href="data/federal-epa-lab.json">Data, sources and hashes</a> · <a href="https://github.com/pranava0x0/sciencesleuth/blob/main/scripts/federal_cohorts.py">Analysis code</a> · <a href="https://www.usaspending.gov/">USAspending</a></p></details></main><footer><a href="./">Science Sleuth</a><span>Retrieved18December2026</span></footer></body></html>'''.replace('received130noncompetitiveorders outof158','received 130 noncompetitive orders out of 158').replace('April2025','April 2025').replace('On16May','On 16 May').replace('a29May','a 29 May').replace('The27June award toThermo was$42,380','The 27 June award to Thermo was $42,380').replace('covered48,938EPA','covered 48,938 EPA').replace('acrossFY2022','across FY2022').replace('least20orders','least 20 orders').replace('The218-order','The 218-order').replace('retrieved48original documents from34selected','retrieved 48 original documents from 34 selected').replace('All218orders','All 218 orders').replace('Retrieved18December2026','Retrieved 18 December 2026'))
