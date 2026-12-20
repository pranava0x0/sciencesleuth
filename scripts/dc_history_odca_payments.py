"""Validate the ODCA FY2025 recipient export and compare selected OCP records.

ODCA cleared totals are an independent annual benchmark, not an invoice/PO
ledger. Repeated OCP payment/check rows are preserved and unresolved annual
totals are withheld where vouchers appear with different check/date fields.
"""
import collections
import csv
import hashlib
import json
from datetime import datetime
from decimal import Decimal
from dc_history_acquire import ROOT, RAW, get, write, now

DEST = RAW/'pcard-context'
LANDING = 'https://dcauditor.org/data-dashboard/23303/'
DATA = 'https://dcauditor.org/wp-content/uploads/2026/11/FY25-ODCA-Payment-Dashboard-Data.csv'
SELECTED = [
    ('mvs','MVS INC','MVS INC'),
    ('bayne','BAYNE LLC','BAYNE LLC'),
    ('bobb','THE ROBERT BOBB GROUP LLC','THE ROBERT BOBB GROUP LLC'),
    ('stockbridge','STOCKBRIDGE CONSULTING LLC','STOCKBRIDGE CONSULTING LLC'),
    ('hdr','HDR ENGINEERING INC.','HDR ENGINEERING INC.'),
    ('turner','Turner Construction Company','TURNER CONSTRUCTION COMPANY'),
    ('whiting-turner','WHITING-TURNER CONTRACTING CO','WHITING-TURNER CONTRACTING CO'),
    ('mcn','MCN BUILD  INC.','MCN BUILD  INC.'),
]

def money(s):
    return Decimal(str(s).replace('$','').replace(',','').strip())

def fiscal25(r):
    try:
        d=datetime.strptime(r['paymentDate'],'%m/%d/%Y')
    except (ValueError,TypeError,KeyError):
        return False
    return datetime(2024,10,1)<=d<datetime(2025,10,1)

def main():
    landing=get('pcard-context/odca-payment-dashboard.html',LANDING)
    data=get('pcard-context/odca-fy25-payment-dashboard.csv',DATA)
    # Three columns have empty headers. DictReader silently overwrites recipient
    # with the highlight field, so parsing must remain positional.
    source=list(csv.reader(data.read_text(encoding='utf-8-sig').splitlines()))
    header=source.pop(0)
    assert header[:3]==['','','']
    assert all(len(r)==5 for r in source)
    recipients=[{'recipient':r[0],'aggregate_note':r[1],
                 'display_group':r[2],'rank':int(r[3].replace(',','')),
                 'cleared_total_whole_dollars':int(money(r[4]))} for r in source]
    named=[r for r in recipients if r['display_group']=='Other']
    grouped=[r for r in recipients if r['display_group']!='Other']
    assert len(set(r['recipient'] for r in recipients))==len(recipients)
    assert sorted(r['rank'] for r in named)==list(range(1,len(named)+1))
    assert all(r['cleared_total_whole_dollars']>=100000 for r in named)
    assert len(grouped)==1
    reported_total=15286569180
    coverage={
        'download_rows':len(recipients),'named_recipient_rows':len(named),
        'aggregate_rows':len(grouped),'source_stated_recipient_entities':10629,
        'source_stated_under100k_entities':7316,
        'unreconciled_entity_count_difference':10629-7316-len(named),
        'download_sum_whole_dollars':sum(r['cleared_total_whole_dollars'] for r in recipients),
        'published_total_dollars':reported_total,
        'sum_difference_dollars':sum(r['cleared_total_whole_dollars'] for r in recipients)-reported_total,
        'count_qualification':'The source states 10,629 entities and 7,316 aggregated below $100,000. The download separately names 3,159 recipients, leaving 154 entities unreconciled at the presentation-count level. This does not establish missing dollars or misconduct.',
        'amount_qualification':'The downloaded whole-dollar amounts sum $40 above the published total. Whole-dollar rounding is a possible explanation; unrounded underlying data have not been recovered.',
        'original_header':header,
        'parser_note':'Use positional csv.reader. Three blank headers cause DictReader to overwrite names.'}
    ledger_path=RAW/'streetcar-payments-by-contract.json'
    ledger=json.loads(ledger_path.read_text())['results']
    fiscal_rows=[r for r in ledger if fiscal25(r)]
    comparisons=[]
    private=[]
    for sid,odca_name,ocp_name in SELECTED:
        target=[r for r in named if r['recipient']==odca_name]
        assert len(target)==1,(sid,target)
        rows=[r for r in fiscal_rows if r.get('vendorName')==ocp_name]
        vouchers=collections.defaultdict(list)
        response_ids=collections.Counter(r.get('id') for r in rows)
        for row in rows:
            vouchers[(row.get('vendorName'),row.get('voucherNumber'))].append(row)
        repeated={k:v for k,v in vouchers.items() if len(v)>1}
        differences=[]
        for key,values in repeated.items():
            fields={field:sorted({str(row.get(field)) for row in values})
                    for field in values[0]
                    if len({str(row.get(field)) for row in values})>1}
            differences.append({'vendor':key[0],'voucher':key[1],
                                'source_rows':len(values),'differing_fields':fields})
        raw_total=sum(money(r['voucherAmount']) for r in rows)
        row={'id':sid,'odca_recipient_as_published':odca_name,
             'ocp_vendor_exact_match':ocp_name,
             'odca_fy25_cleared_total_whole_dollars':target[0]['cleared_total_whole_dollars'],
             'ocp_payment_date_fy25_source_rows':len(rows),
             'ocp_distinct_vendor_voucher_keys':len(vouchers),
             'ocp_repeated_vendor_voucher_groups':len(repeated),
             'ocp_repeated_response_id_groups':sum(n>1 for n in response_ids.values()),
             'name_join':'Explicit exact source-name correspondence. Turner Construction and Whiting-Turner remain separate companies; no substring aggregation.'}
        if not repeated:
            row.update(ocp_selected_voucher_record_sum=float(raw_total),
                       odca_whole_dollar_total_minus_ocp_record_sum=float(Decimal(target[0]['cleared_total_whole_dollars'])-raw_total),
                       ocp_sum_status='Each selected vendor/voucher key appears once in the FY25 payment-date subset. This is a partial portal-record sum, not a verified cleared total.')
        else:
            row['ocp_sum_status']='Annual portal total withheld: repeated vendor/voucher keys have different check/payment-date fields. No automatic deduplication or received-money conclusion.'
            row['duplicate_field_types']=sorted({f for d in differences for f in d['differing_fields']})
        comparisons.append(row)
        private.append({'id':sid,'rows':rows,'raw_voucher_row_sum_not_cleared_total':str(raw_total),
                        'repeated_voucher_differences':differences})
    write(DEST/'odca-selected-ocp-fy25-comparison-private.json',
          {'updated_at':now(),'timezone':'America/New_York','comparisons':private})
    out={'updated_at':now(),'timezone':'America/New_York',
         'title':'FY2025 payments: Auditor recipient totals and selected portal crosschecks',
         'case_provenance':{'status':'Our new source and scope check; no misconduct finding.',
             'what_changed':'The Auditor’s FY2025 cleared-payment recipient totals add an annual benchmark beyond the partial OCP portal records.'},
         'fiscal_period':{'start':'2024-10-01','end_inclusive':'2025-09-30'},
         'acronyms':{'ODCA':'Office of the District of Columbia Auditor','OCP':'Office of Contracting and Procurement','OCFO':'Office of the Chief Financial Officer','DIFS':'District Integrated Financial System'},
         'sources':[{'id':'odca-dashboard','url':LANDING,'raw_file':str(landing.relative_to(ROOT)),
                     'sha256':hashlib.sha256(landing.read_bytes()).hexdigest(),'published_date':'2026-11-24'},
                    {'id':'odca-download','url':DATA,'raw_file':str(data.relative_to(ROOT)),
                     'sha256':hashlib.sha256(data.read_bytes()).hexdigest()},
                    {'id':'ocp-partial-snapshot','url':'https://contracts.ocp.dc.gov/',
                     'raw_file':str(ledger_path.relative_to(ROOT)),
                     'sha256':hashlib.sha256(ledger_path.read_bytes()).hexdigest(),
                     'rows':len(ledger)}],
         'coverage':coverage,'recipient_comparisons':comparisons,
         'not_separately_identified':[
             {'search':'TPM','result':'No literal TPM recipient name in the named export of recipients receiving at least $100,000; aliases and aggregated smaller recipients prevent a zero-payment inference.'},
             {'search':'MOTIR','result':'No literal MOTIR recipient name in the named export of recipients receiving at least $100,000; aliases and aggregated smaller recipients prevent a zero-payment inference.'}],
         'methods':[
             'ODCA uses cleared amounts from DIFS report R079, validated against invoice totals. The underlying 307,409 lines and 141,865 payment numbers are described by ODCA but are not part of this downloaded recipient-total CSV.',
             'The OCP subset uses the portal’s displayed paymentDate, inclusive October 1, 2024 through September 30, 2025. A payment issue/display date and a bank-cleared date can differ.',
             'The portal exposes invoice/voucher amounts and whole-check payment amounts. Selected sums use voucherAmount. Repeated check amounts must not be summed once per invoice.',
             'Bayne has 2 repeated vendor/voucher groups; Stockbridge has 19. Their fields differ, so annual received-payment totals are not derived by deleting duplicate IDs or counting each voucher once.',
             'No annual vendor total is assigned to a particular school, contract, project, historical audit, alleged violation, repayment or recovered balance.',
             'These are gross government payment totals, not vendor profit, public loss, or proof of an undisclosed relationship.',
             'The dashboard excludes payroll and taxpayer refunds and excludes approximately $1.9 million of employee reimbursements/advances. It includes certain payroll-related withholdings, taxes and contributions.',
             'Recipient names are preserved as published; spelling, legal-entity and aggregation ambiguities remain. Smaller recipients are not individually visible in this export.'
         ]}
    prev=ROOT/'docs/data/dc-fy25-payment-crosscheck.json'
    if prev.exists() and 'independent_checks' in json.loads(prev.read_text()):
        out['independent_checks']=json.loads(prev.read_text())['independent_checks']  # keep hand-recorded checks across rebuilds
    write(ROOT/'docs/data/dc-fy25-payment-crosscheck.json',out)
    print(now(),coverage)
    for row in comparisons:
        print(row['id'],row['odca_fy25_cleared_total_whole_dollars'],row.get('ocp_selected_voucher_record_sum','withheld'))

if __name__=='__main__':
    main()
