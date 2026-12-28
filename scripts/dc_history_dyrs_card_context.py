"""Join a screened DYRS payment pattern to original agency purpose/approval notes.

This is a new document crosscheck, not an official misconduct finding. The
agency's approval statement is not a substitute for the signed approval.
"""
import hashlib
import json
import sqlite3
from decimal import Decimal
from dc_history_acquire import ROOT, RAW, write, now
from dc_history_pcard_controls_curate import card_rows, LAYER

BASE = RAW/'pcard-context'
ATTACH = 'https://lims.dccouncil.gov/Hearings/API/Public/DownloadAttachment/140B26B4-E4B0-485D-8314-4B6C02512CCC'
BUNDLE = 'https://dccouncil.gov/wp-content/uploads/2026/12/pohdyrs26.pdf'
POLICY = 'https://dchr.sp.dc.gov/policy/PCA/EDPM/Issuances/Pcard%20Policy%20092923%20w_%20attachments.pdf'

def main():
    con=sqlite3.connect(ROOT/'data/raw/new/purchase-cards/purchase-cards.sqlite')
    con.row_factory=sqlite3.Row
    pages=json.loads((BASE/'dyrs-2026-attachments.pages.json').read_text())
    assert pages[11].count('Approved by OCP to split transaction') == 4
    assert 'Electrical service to Oasis campus for solar installation' in pages[13]
    assert '-$373.89' in pages[13]
    group=card_rows(con,[580499,580500,580501,580502])
    assert sorted(Decimal(str(r['amount'])) for r in group)==[Decimal('1074.5'),Decimal('2500'),Decimal('2500'),Decimal('2500')]
    assert {r['transaction_date_ny'] for r in group}=={'2024-09-30'}
    total=sum(Decimal(str(r['amount'])) for r in group)
    sources=[]
    for sid,stem,url,anchors in [
        ('agency-attachments','dyrs-2026-attachments',ATTACH,[12,14]),
        ('official-hearing-bundle','dyrs-2026-oversight',BUNDLE,[1,18,20,507]),
        ('ocp-2026-policy-update-statement','ocp-2026-attachments',
         'https://lims.dccouncil.gov/Hearings/API/Public/DownloadAttachment/150FE589-4E5E-4EB6-9B52-6764F4F6742B',[252])]:
        path=BASE/(stem+'.pdf')
        sources.append({'id':sid,'url':url,'raw_file':str(path.relative_to(ROOT)),
                        'text_file':str(path.with_suffix('.pages.json').relative_to(ROOT)),
                        'sha256':hashlib.sha256(path.read_bytes()).hexdigest(),
                        'physical_pages':len(json.loads(path.with_suffix('.pages.json').read_text())),
                        'pdf_page_anchors':[{'pdf_page':p,'url':url+'#page='+str(p)} for p in anchors]})
    output={
        'updated_at':now(),'timezone':'America/New_York',
        'title':'DYRS electrical payments: common purpose and agency approval explanation',
        'case_provenance':{
            'prior_official_finding':'Not established from the reviewed sources; no claim that these charges were previously investigated or adjudicated.',
            'our_new_check':'A public merchant/day screen was crosschecked against the agency’s original FY2025 card-purpose table submitted for its February 2026 oversight hearing.',
            'status':'New source check; no unauthorized-splitting finding or loss established.'},
        'acronyms':{'DYRS':'Department of Youth Rehabilitation Services','OCP':'Office of Contracting and Procurement','CPO':'Chief Procurement Officer','PCard':'Government purchase card'},
        'sources':sources,
        'public_transaction_source':LAYER,
        'electrical_group':{
            'public_rows':group,'amount_scope':float(total),
            'agency_table_pdf_page':12,'agency_table_printed_page':1,
            'agency_post_date':'2024-10-01','public_transaction_date_ny':'2024-09-30',
            'source_join':'Strong set correspondence by agency, adjacent transaction/post dates and the distinctive four-amount multiset; no common transaction/invoice identifier is present across the two sources.',
            'agency_purpose':'All four agency rows describe electrical services for the Oasis campus.',
            'agency_approval_claim':'The agency says OCP approved dividing the payment because a single transaction for the full amount would not process.',
            'agency_source_excerpt':'Approved by OCP to split transaction because it wouldn’t allow the full amount to be paid in one transaction.',
            'same_cardholder_evidence':'The original agency table attributes all four rows to one cardholder. The public layer alone does not establish that fact; the name is omitted from this export.',
            'what_is_new':'Original purpose and approval notes supply material context that an amount-only screen omits.',
            'what_is_unresolved':'The underlying signed OCP approval/delegation, its timing and scope, itemized invoice and actual procurement method have not been recovered. The agency statement is not independent verification that the required approval existed.',
            'conclusion':'The evidence supports a common-purpose payment pattern and an agency approval explanation. It does not establish unauthorized circumvention, fraud, supplier wrongdoing or a public loss.'},
        'separate_later_row':{
            'public_rows':card_rows(con,[582600]),
            'agency_table_pdf_page':14,'agency_post_date':'2024-10-09',
            'agency_purpose':'Electrical work for a solar installation at the Oasis campus.',
            'source_join':'Candidate correspondence by agency, $2,500 amount and adjacent transaction/post dates; no invoice-level identifier.',
            'limit':'Do not add this later $2,500 to the earlier four-row requirement without the invoices or other linking documentation.'},
        'documented_credit_counterexample':{
            'public_rows':card_rows(con,[582166,582167]),
            'agency_table_pdf_page':14,'agency_post_date':'2024-10-08',
            'agency_purpose':'Temporary air conditioning after a server-room failure affected control panels.',
            'agency_credit_explanation':'The agency expressly identifies the negative $373.89 entry as a refund for the temporary air-conditioning unit.',
            'paired_transaction_net':float(Decimal('3031.89')-Decimal('373.89')),
            'limit':'This is a source-supported partial credit for the two selected rows, not a general assumption that any equal amount is a refund or that the net is a loss.'},
        'policy_context':{
            'official_policy_url':POLICY,'directive':'OCP9000.03','nominal_cover_effective_date':'2023-09-29',
            'summary':'The live indexed document lists mandatory-use categories for goods, services and construction, defines splitting by circumvention of the single-purchase limit, and provides written exception/delegation procedures. It is not used here to determine whether these charges violated a limit.',
            'live_version_uncertainty':'The currently indexed file retains a September 29, 2023 cover date and $5,000/$2,500/$2,000 mandatory-use figures, but its indexed body now states a $40,000 monthly cycle limit. An immutable version applicable to the September 2024 charges has not been recovered; the URL and nominal cover date alone do not establish that version.',
            'separate_later_change':{'source_id':'ocp-2026-policy-update-statement','pdf_page':252,
                'agency_statement':'OCP reports that a new policy took effect October 29, 2025, raising a stated single-purchase threshold from $5,000 to $10,000 and the monthly cycle from $20,000 to $40,000.',
                'date_qualification':'The same initiative row has an anticipated-end column of October 29, 2026, while its completion text says October 29, 2025. The actual revised signed policy and separate services/construction treatment remain unverified.',
                'relevance':'This later agency-reported change does not govern, explain or establish the legality of the September 2024 electrical charges.'},
            'access_limitation':'Official text was verified through the search service’s indexed primary PDF. Direct download and PDF screenshot return403; this file is not represented as locally recovered or hashed.',
            'application_limit':'The public merchant category does not establish the legal classification of this electrical work or whether an applicable exception was authorized. The actual approval is needed.'},
        'review_scope':'Agency attachment physical pages 12 and 14 visually checked; corresponding bundle pages 18 and 20 and response question24 on page 507 crosschecked in native text. No full manual review of 606 pages is claimed.',
        'privacy':'Cardholder names, youth identifiers and unrelated medical/travel details are omitted.',
        'methods':[
            'Public dates are converted with America/New_York, the layer timezone. Agency tables explicitly use post dates; September 30 transaction and October 1 posting cross fiscal years without proving a source error.',
            'Distinct public OBJECTIDs remain distinct rows, even when visible fields repeat. No deduplication by repeated dollar value.',
            'The quoted agency statement is attributed; the signed authorization has not been located. Transaction amounts are not losses.',
            'The two PDF manifestations repeat the same underlying agency table and are not independent corroborating witnesses.'
        ]}
    assert total==Decimal('8574.5')
    prev=ROOT/'docs/data/dc-dyrs-card-context.json'
    if prev.exists() and 'independent_checks' in json.loads(prev.read_text()):
        output['independent_checks']=json.loads(prev.read_text())['independent_checks']  # keep hand-recorded checks
    write(ROOT/'docs/data/dc-dyrs-card-context.json',output)
    print(output['updated_at'],float(total))

if __name__=='__main__':
    main()
