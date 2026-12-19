"""Reproducible, source-balanced purchase-card controls and counterexamples.

No cardholder names or individual beneficiary data are exported. Agency
worksheet descriptions are paraphrased, while private source cells are retained
for reproducibility. Same-day merchant groups do not prove one requirement.
"""
import hashlib
import json
import sqlite3
from datetime import datetime, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo
from dc_history_acquire import ROOT, RAW, write, now

BASE = RAW / 'pcard-context'
NY = ZoneInfo('America/New_York')
LAYER = 'https://maps2.dcgis.dc.gov/dcgis/rest/services/DCGIS_DATA/Public_Service_WebMercator/MapServer/50'
HEARING = 'https://lims.dccouncil.gov/Hearings/hearings/704'
API = 'https://lims.dccouncil.gov/Hearings/API/Public/DownloadAttachment/'
XLSX_ID = '7018FFBA-3971-4F88-9BA5-C316269448AD'
PDF_ID = '0DC2E452-168D-448B-ADA7-6DD047A27E22'
DRAFT = 'https://dccouncil.gov/wp-content/uploads/2025/06/FY2026-CHS-Budget-Recommendations-and-Report-Circulation-Draft.pdf'

def card_rows(con, ids):
    rows = []
    for ident in ids:
        r = dict(con.execute('SELECT * FROM cards WHERE OBJECTID=?', (ident,)).fetchone())
        rows.append({'object_id': int(r['OBJECTID']), 'agency': r['AGENCY'],
                     'merchant': r['VENDOR_NAME'],
                     'transaction_date_ny': datetime.fromtimestamp(r['TRANSACTION_DATE']/1000, NY).date().isoformat(),
                     'amount': r['TRANSACTION_AMOUNT'], 'merchant_category': r['MCC_DESCRIPTION']})
    return rows

def xlsx_rows():
    data = json.loads((BASE / ('hearing704-' + XLSX_ID + '.cells.json')).read_text())
    return {int(r['row']): r for r in data['rows'] if r['sheet_xml'] == 'xl/worksheets/sheet1.xml'}

def cell_context(rows, number, purpose, delivery=None):
    r = rows[number]['cells']
    out = {'worksheet_xml': 'xl/worksheets/sheet1.xml', 'row': number,
           'cells': f'A{number}:E{number}', 'amount': float(Decimal(r['C'+str(number)])),
           'agency_transaction_date': (datetime(1899,12,30) + timedelta(days=float(r['D'+str(number)]))).date().isoformat(),
           'agency_purpose_summary': purpose, 'source_url': API + XLSX_ID}
    if delivery:
        out['agency_delivery_date_or_text'] = delivery
    return out

def main():
    con = sqlite3.connect(ROOT / 'data/raw/new/purchase-cards/purchase-cards.sqlite')
    con.row_factory = sqlite3.Row
    rows = xlsx_rows()
    sources = []
    for sid, path, url, anchors in [
        ('mola-original-workbook', BASE/('hearing704-'+XLSX_ID+'.xlsx'), API+XLSX_ID, []),
        ('moapia-explained-transactions', BASE/('hearing704-'+PDF_ID+'.pdf'), API+PDF_ID, [1,3]),
        ('committee-budget-circulation-draft', ROOT/'data/raw/new/purchase-cards/human-services-budget-2026-draft.pdf', DRAFT, [1,2,21,22,23,24]),
    ]:
        sources.append({'id': sid, 'url': url, 'raw_file': str(path.relative_to(ROOT)),
                        'sha256': hashlib.sha256(path.read_bytes()).hexdigest(),
                        'pdf_page_anchors': [{'pdf_page': p, 'url': url+'#page='+str(p)} for p in anchors]})
    checks = [
        {'id': 'moapia-paypal-2024-07-26',
         'title': 'PAYPAL alias combines the prior training case with another vendor',
         'provenance': 'Previously examined by the Council committee; our new check joins original transaction notes to the public merchant alias.',
         'status': 'Prior committee finding; source identity check',
         'public_rows': card_rows(con, [578829,578830,578831]),
         'new_check': 'The two $5,000 rows correspond to course design and training from 11 Plus Philanthropy. The $2,500 row is decorations from a different recipient. The public layer calls all three PAYPAL.',
         'prior_official_position': 'The circulation draft treats the two $5,000 payments as splitting a $10,000 requirement. It expressly reports no evidence of fraud or intentional withholding and recognizes agency cooperation.',
         'original_agency_context': [{'pdf_page': 1, 'transaction_ids': ['4570384422001','4570384423001'], 'scope': 'Course design and training; $10,000 combined'},
                                     {'pdf_page': 1, 'transaction_ids': ['4570384424001'], 'scope': 'Separate decoration recipient; $2,500'}],
         'limit': 'The $12,500 same-day processor group is not one verified vendor or requirement. The signed waiver and complete approval chain were not recovered.',
         'source_ids': ['moapia-explained-transactions','committee-budget-circulation-draft']},
        {'id': 'moapia-stockbridge-2024-09-25',
         'title': 'Stockbridge: prior committee grouping exceeds original note detail',
         'provenance': 'Previously examined by the Council committee; our new check verifies the original table and limits its purpose evidence.',
         'status': 'Prior committee finding; original-note qualification',
         'public_rows': card_rows(con, [593613,593614]),
         'prior_official_position': 'The circulation draft groups $2,050 and $4,140 as a $6,190 printer-maintenance requirement split into two purchases.',
         'original_agency_context': [{'pdf_page': 3, 'transaction_id': '4655684245001', 'amount': 2050, 'purpose_note': 'Blank in the original table'},
                                     {'pdf_page': 3, 'transaction_id': '4655684246001', 'amount': 4140, 'purpose_note': 'Canon printer maintenance for the office'}],
         'limit': 'Only the $4,140 original row independently supplies a maintenance description. The committee supplies the two-row requirement characterization. No vendor wrongdoing or recovered/unrecovered loss is inferred.',
         'source_ids': ['moapia-explained-transactions','committee-budget-circulation-draft']},
        {'id': 'mola-washington-digital-2024-09',
         'title': 'Washington Digital: source describes several events behind repeated amounts',
         'provenance': 'Our new source check of a machine-screened group. No prior finding about this group was established in the reviewed committee portions.',
         'status': 'New check; different-purpose counterevidence and date conflicts',
         'public_rows': card_rows(con, [597242,597243,591183,591184,591185,591186]),
         'original_agency_context': [
             cell_context(rows,148,'Afro Latino Festival event arrangements','2024-08-31'),
             cell_context(rows,165,'Community event arrangements','2025-09-14 as written in FY24 worksheet'),
             cell_context(rows,168,'Pupusa Hopping event arrangements','2025-09-01 as written in FY24 worksheet'),
             cell_context(rows,174,'Pequeño El Salvador event arrangements','2024-09-15'),
             cell_context(rows,182,'Fiesta DC Festival event arrangements','2024-09-28'),
             cell_context(rows,183,'Fiesta DC Parade event arrangements','2024-09-29')],
         'new_check': 'The six named agency worksheet rows and six public September rows share the amount multiset ($14,750 total), but their dates do not consistently agree. The four identical $2,500 public rows cannot be individually assigned to events from these fields.',
         'agency_approval_position': 'Four worksheet comments say the agency conducted a market survey and sought quotes before selecting a vendor able to meet its timing and spending limits. Actual quotes or signed approvals are not attached to those cells.',
         'limit': 'Different named events and delivery dates are counterevidence to treating one payment day as one requirement. Date conflicts are preserved rather than corrected by assumption. No compliance or splitting conclusion follows.',
         'source_ids': ['mola-original-workbook']},
        {'id': 'mola-calpro-2024-08-28',
         'title': 'Calpro: the agency describes interpretation, logistics and different programs',
         'provenance': 'Our new source check of a machine-screened group. No prior finding about this group was established in the reviewed committee portions.',
         'status': 'New check; different-purpose counterevidence',
         'public_rows': card_rows(con,[585096,585098,585099,585100]),
         'original_agency_context': [
             cell_context(rows,133,'Spanish-English interpretation for summer youth employment trainings'),
             cell_context(rows,134,'Spanish-English interpretation for a homeless-shelter effort'),
             cell_context(rows,136,'Transportation of equipment and materials for a community event'),
             cell_context(rows,178,'Spanish-English interpretation for a community event')],
         'new_check': 'Four worksheet rows share the public group amount multiset ($7,100), while describing different programs or services on different agency transaction dates. The two identical $2,500 public amounts cannot be individually assigned to the worksheet rows.',
         'agency_approval_position': 'The two $2,500 worksheet rows claim a market survey and quote requests. The underlying signed approvals and quotes remain unverified.',
         'limit': 'The matching amount multiset supports a candidate set correspondence, not a unique invoice-level join or proof of one requirement. No loss or violation is established.',
         'source_ids': ['mola-original-workbook']}
    ]
    for check in checks:
        check['public_group_total'] = float(sum(Decimal(str(r['amount'])) for r in check['public_rows']))
    assert checks[0]['public_group_total'] == 12500
    assert checks[1]['public_group_total'] == 6190
    assert checks[2]['public_group_total'] == 14750
    assert checks[3]['public_group_total'] == 7100
    out = {'updated_at': now(), 'timezone': 'America/New_York',
           'title': 'Purchase-card source checks: earlier findings and new counterexamples',
           'scope': 'Selected original agency tables, workbook cells and committee draft portions individually checked; not an audit of all purchase-card transactions.',
           'acronyms': {'MOAPIA': "Mayor's Office on Asian and Pacific Islander Affairs", 'MOLA': "Mayor's Office on Latino Affairs", 'OCP': 'Office of Contracting and Procurement', 'CPO': 'Chief Procurement Officer'},
           'public_transaction_source': LAYER, 'hearing_url': HEARING,
           'committee_document_status': 'Circulation draft, June2025; final/adopted version not yet verified.',
           'sources': sources, 'checks': checks,
           'methods': [
               'Calendar dates for public transactions use America/New_York, the layer timezone. Excel dates use the workbook1900date system.',
               'All distinct OBJECTIDs are retained, including rows with identical visible fields. No same-cardholder assumption is made.',
               'Public fields omit cardholder, invoice, actual item, requirement and waiver. Merchant categories do not establish the legal goods/service classification.',
               'Amounts are transaction scope, not loss. No new group is labeled misconduct solely from repeated amounts.',
               'No cardholder names or individual beneficiary/support details are exported.'
           ]}
    prev=ROOT/'docs/data/dc-purchase-card-context-checks.json'
    if prev.exists() and 'independent_checks' in json.loads(prev.read_text()):
        out['independent_checks']=json.loads(prev.read_text())['independent_checks']  # keep hand-recorded checks
    write(ROOT/'docs/data/dc-purchase-card-context-checks.json', out)
    print(out['updated_at'], len(checks), 'checks')

if __name__ == '__main__':
    main()
