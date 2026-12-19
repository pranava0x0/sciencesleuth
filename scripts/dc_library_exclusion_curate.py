"""Reconcile a suspension, Council renewal approval, agency termination and exact vouchers."""
from pathlib import Path
import json,hashlib,datetime
from decimal import Decimal
P=Path('data/raw/new/history/exclusions');D=Path('docs/data')
rows=[r for r in json.loads((P/'library-cloud-base-payments.json').read_text()) if r['poNumber']=='PO632067']
assert len(rows)==len({(r['voucherNumber'],r['paymentNumber'],r['paymentDate'],r['voucherAmount']) for r in rows})==3
assert sum(Decimal(r['voucherAmount'].replace('$','').replace(',','')) for r in rows)==Decimal('88351.20')
def source(key,stem,pages):
 m=json.loads((P/(stem+'.source.json')).read_text());return {'id':key,'url':m['url'],'sha256':m['sha256'],'pdf_pages':pages}
sources=[source('ocp-suspension','ocp-2021-oversight',[30]),source('renewal','motir-library-ca23-0673',[1,2,6]),source('termination','dcpl-2022-oversight',[263,276]),source('prior-status','dcpl-2021-oversight',[280,285,292]),source('replacement','community-bridge-ca24-0125',[1,3,4,5,6])]
for key,stem,u in [('approval-letter','motir-library-other-1','https://lims.dccouncil.gov/downloads/LIMS/45577/Other/CA23-0673-CA23-673001.pdf?Id=112558'),('council-memo','motir-library-other-0','https://lims.dccouncil.gov/downloads/LIMS/45577/Memo/CA23-0673_Memorandum.pdf?Id=111051')]:sources.append({'id':key,'url':u,'sha256':hashlib.sha256((P/(stem+'.pdf')).read_bytes()).hexdigest(),'pdf_pages':[1]})
sources.append({'id':'exclusion-rule',**json.loads((P/'27-2212-source.json').read_text()),'sections':['2212.6','2212.7'],'effective_date':'2019-11-01'})
d={'updated_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'title':'DCPL renewal approval after a vendor suspension, followed by termination','contract':'DCPL-2020-C-0013','vendor':'Motir Services, Inc.','po':'PO632067','council_contract':'CA23-0673','category':'DC spending / Excluded vendors',
'chronology':[
{'date':'2020-09-03','event':'OCP reports suspending Motir as an affiliate of its principal pending a final CPO decision.','source_id':'ocp-suspension'},
{'date':'2020-09-11','event':'DCPL submits a proposed option-year renewal for October 1, 2020–September 30, 2021.','source_id':'renewal','amount_usd':'1437342.60'},
{'date':'2020-09-24','event':'Council deems the renewal approved after its review period; an October 19 letter confirms the approval date.','source_id':'approval-letter'},
{'date':'2020-11-27','event':'First of three matched FY2021-PO vouchers paid; the other two are dated January 7 and 8, 2021.','source_id':'payment-details'},
{'date':'2022-02-09','event':'DCPL oversight response says the contract was terminated because the vendor appeared on the excluded list dated September 8, 2020. This is the report date, not the unreported termination date.','source_id':'termination'}],
'amounts':{'council_renewal_usd':'1437342.60','agency_initial_budget_usd':'1437342.70','agency_negative_modifications_usd':'1343205.54','agency_revised_commitment_usd':'94137.16','agency_actual_spent_usd':'88351.20','matched_vouchers_usd':'88351.20','agency_remaining_commitment_usd':'5785.96','amount_discrepancy':'Council packet and agency budget differ by $0.10; each source figure is retained. A reduced commitment is not a refund.'},
'vouchers':[{k:r[k] for k in ['voucherNumber','poNumber','paymentDate','voucherAmount']} for r in rows],
'payment_details':json.loads((P/'motir-library-voucher-details.json').read_text()),
'replacement':{'contract':'DCPL-2021-C-0019','vendor':'Community Bridge, Inc.','term':'June 1, 2021–May 31, 2022','price_usd':'1347186.54','selection':'Council packet describes six proposals, a two-firm competitive range and best-and-final offers. It is a different contract, despite a later budget table reusing the old number.','source_id':'replacement'},
'what_is_new_here':'Cross-source chronology and exact reconciliation of three portal vouchers to the agency’s reported expenditure. The underlying records and suspension were already public.',
'open_questions':['Actual signature/effective date of the option exercise, termination date and scope of any authorized transition work.','Whether the CPO issued a written exception for this renewal; none was established from the reviewed packet and oversight records.','Service periods and deliverable acceptance behind the three invoices. Invoice and payment dates alone do not answer these.'],
'limits':['Council approval does not establish the procurement met every other requirement. The submitted modification was unsigned.','Existing contracts may continue under 27 DCMR2212.6; options/extensions require written approval based on compelling reasons under2212.7. No violation is declared without the governing decision and exception records.','The agency explicitly reports termination, so this is not evidence the full renewal continued or the $1.44million was paid.','Neither the matched payments nor the remaining commitment is characterized as a loss, improper payment or a vendor debt.','Later PASS revision dates do not establish original award dates; the current record is PO632067-V5.','No personal connection to a contracting official is inferred.'],
'sources':sources,'reproduce':['python3 scripts/dc_library_exclusion_curate.py']}
(D/'dc-library-exclusion.json').write_text(json.dumps(d,indent=2)+'\n')
