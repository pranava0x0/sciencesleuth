"""Find repeated 2020 first-draw records, excluding second draws and known
location-based eligibility categories. Names/addresses do not prove common EIN.
The displayed records must match exact LoanNumbers in a second streaming pass.
"""
import csv,json,re,hashlib,collections
from pathlib import Path
from decimal import Decimal
import matplotlib;matplotlib.use('Agg')
import matplotlib.pyplot as plt
ROOT=Path(__file__).resolve().parents[1];RAW=ROOT/'data/raw/new';OUT=ROOT/'docs'
SOURCE='https://data.sba.gov/sites/default/files/distribution/SBA-OCA-2022-07-001/public_150k_plus_240930.csv'
FIELDS=['LoanNumber','BorrowerName','BorrowerAddress','BorrowerCity','BorrowerState','BorrowerZip','DateApproved','ProcessingMethod','CurrentApprovalAmount','InitialApprovalAmount','ForgivenessAmount','ForgivenessDate','JobsReported','LoanStatus','LoanStatusDate','OriginatingLender','NAICSCode','FranchiseName','BusinessType','UndisbursedAmount']
def norm(x):return re.sub('[^A-Z0-9]','',x.upper())
def money(x):return Decimal(x or '0')
def main():
    path=RAW/'ppp-150k.csv';groups=collections.defaultdict(list);n=0;ids=set();cbl=[]
    with path.open(encoding='cp1252') as f:
        for row in csv.DictReader(f):
            n+=1;assert row['LoanNumber'] not in ids;ids.add(row['LoanNumber'])
            if 'CBL WORLD' in row['BorrowerName'].upper():cbl.append({k:row[k] for k in FIELDS})
            if row['ProcessingMethod']!='PPP' or not row['DateApproved'].endswith('/2020'):continue
            if money(row['CurrentApprovalAmount'])<=0 or money(row['ForgivenessAmount'])<money(row['CurrentApprovalAmount']):continue
            key=(norm(row['BorrowerName']),norm(row['BorrowerAddress']),row['BorrowerZip'][:5])
            groups[key].append({k:row[k] for k in FIELDS})
    matched=[rs for rs in groups.values() if len(rs)>1 and not any(r['NAICSCode'].startswith('72') or r['FranchiseName'] for r in rs)]
    matched.sort(key=lambda rs:rs[0]['BorrowerName'])
    cross=[rs for rs in matched if len({r['OriginatingLender'] for r in rs})>1]
    names=['CARECARINC','ENCISOOPERATIONSLLC','MYGEORGIAPLUMBERINC']
    selected=[sorted(next(rs for rs in cross if norm(rs[0]['BorrowerName'])==name),key=lambda r:r['DateApproved']) for name in names]
    selected_ids={r['LoanNumber']:r for rs in selected for r in rs};checked=set()
    with path.open(encoding='cp1252') as f:
        for r in csv.DictReader(f):
            if r['LoanNumber'] in selected_ids:
                assert all(r[k]==selected_ids[r['LoanNumber']][k] for k in FIELDS);checked.add(r['LoanNumber'])
    assert len(checked)==6
    # Do not publish street addresses; the grouping key is retained as a hash.
    def public(rs):
        key=(norm(rs[0]['BorrowerName']),norm(rs[0]['BorrowerAddress']),rs[0]['BorrowerZip'][:5])
        return dict(match_key_sha256=hashlib.sha256(json.dumps(key).encode()).hexdigest(),loans=[{k:v for k,v in r.items() if k!='BorrowerAddress'} for r in rs],principal=str(sum(money(r['CurrentApprovalAmount']) for r in rs)),forgiven=str(sum(money(r['ForgivenessAmount']) for r in rs)))
    data=dict(source=SOURCE,source_release='2024-09-30',captured='2026-12-18',rows=n,unique_loan_numbers=len(ids),matched_groups=len(matched),matched_loans=sum(map(len,matched)),different_lender_groups=len(cross),different_lender_loans=sum(map(len,cross)),different_lender_principal=str(sum(money(r['CurrentApprovalAmount']) for rs in cross for r in rs)),different_lender_forgiveness=str(sum(money(r['ForgivenessAmount']) for rs in cross for r in rs)),selection='2020 approvals; ProcessingMethod PPP; forgiveness at least current principal; exact normalized name, address and ZIP5; distinct loan IDs; exclude groups with reported franchise or NAICS 72. Then require more than one lender.',different_lender_groups_principal_within_3_percent=sum(1 for rs in cross if max(money(r['CurrentApprovalAmount']) for r in rs)<=min(money(r['CurrentApprovalAmount']) for r in rs)*Decimal('1.03')),largest_different_lender_group_loans=len(max(cross,key=lambda rs:sum(money(r['CurrentApprovalAmount']) for r in rs))),largest_different_lender_group_principal=str(max(sum(money(r['CurrentApprovalAmount']) for r in rs) for rs in cross)),limitations='Public data lacks EINs, applications, repayment/recovery ledgers and bank records. These are matching records, not determinations of duplicate eligibility or fraud. Loan forgiveness can include interest. Lender names reflect the 2024 source.',examples=[public(rs) for rs in selected],cbl=[{k:v for k,v in r.items() if k!='BorrowerAddress'} for r in cbl],input_sha256=hashlib.sha256(path.read_bytes()).hexdigest())
    (OUT/'data/ppp-loans.json').write_text(json.dumps(data,indent=2)+'\n')
    with (OUT/'data/ppp-examples.csv').open('w',newline='') as f:
        fields=[k for k in FIELDS if k!='BorrowerAddress'];w=csv.DictWriter(f,fieldnames=fields);w.writeheader();w.writerows({k:r[k] for k in fields} for rs in selected for r in rs)
    plt.rcParams.update({'font.family':'DejaVu Sans','font.size':11,'figure.facecolor':'#fafbf9','axes.facecolor':'#fafbf9'})
    fig,axes=plt.subplots(3,1,figsize=(8,9))
    lenders={'Silicon Valley Bridge Bank NA':'Silicon Valley Bridge Bank','Readycap Lending, LLC':'Readycap Lending','LendingClub Bank, National Association':'LendingClub Bank','JPMorgan Chase Bank, National Association':'JPMorgan Chase','BayFirst National Bank':'BayFirst National Bank','Cross River Bank':'Cross River Bank'}
    for ax,rs in zip(axes,selected):
        ax.axis('off');ax.set_xlim(0,1);ax.set_ylim(0,1)
        ax.text(0,1,rs[0]['BorrowerName'].replace(',','').title(),fontsize=18,weight='bold',va='top')
        for i,r in enumerate(rs):
            x=.02+i*.52
            ax.text(x,.73,r['DateApproved'],fontsize=11,color='#5b625d');ax.text(x,.49,f"${money(r['CurrentApprovalAmount']):,.0f}",fontsize=25,color='#275441')
            ax.text(x,.32,lenders.get(r['OriginatingLender'],r['OriginatingLender']),fontsize=11)
            ax.text(x,.16,f"Loan {r['LoanNumber']}\nForgiven {r['ForgivenessDate']}",fontsize=10,linespacing=1.6)
        ax.axhline(0,color='#d4d7d2',lw=1)
    fig.tight_layout(h_pad=2);fig.savefig(OUT/'assets/ppp-pairs.png',dpi=180);plt.close(fig)
    fig,axes=plt.subplots(3,1,figsize=(4.2,13.5))
    for ax,rs in zip(axes,selected):
        ax.axis('off');ax.set_xlim(0,1);ax.set_ylim(0,1)
        ax.text(0,1,rs[0]['BorrowerName'].replace(',','').title(),fontsize=16,weight='bold',va='top')
        for i,r in enumerate(rs):
            y=.83-i*.45
            ax.text(0,y,r['DateApproved'],fontsize=11,color='#5b625d')
            ax.text(0,y-.10,f"${money(r['CurrentApprovalAmount']):,.0f}",fontsize=25,color='#275441')
            ax.text(0,y-.18,lenders.get(r['OriginatingLender'],r['OriginatingLender']),fontsize=10)
            ax.text(0,y-.28,f"Loan {r['LoanNumber']} / forgiven {r['ForgivenessDate']}",fontsize=9)
        ax.axhline(.01,color='#d4d7d2',lw=1)
    fig.tight_layout(h_pad=2);fig.savefig(OUT/'assets/ppp-pairs-mobile.png',dpi=180);plt.close(fig)
    print({k:data[k] for k in ['rows','matched_groups','matched_loans','different_lender_groups','different_lender_loans','different_lender_principal']})
if __name__=='__main__':main()
