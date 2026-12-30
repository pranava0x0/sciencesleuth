"""Explicitly distinguish prior official investigations from this project's new source checks."""
import json
from dc_history_acquire import ROOT,write,now
GUIDE={
'OIG':'District of Columbia Office of the Inspector General, the District’s independent inspector general.',
'ODCA':'Office of the District of Columbia Auditor, the District’s independent auditing office.',
'BEGA':'Board of Ethics and Government Accountability, including its Office of Government Ethics (OGE).',
'OCP':'Office of Contracting and Procurement, the District procurement office.',
'DGS':'Department of General Services, which manages District facilities and construction.',
'DDOT':'District Department of Transportation.',
'DHS':'Department of Human Services.',
'DCPS':'District of Columbia Public Schools.',
'CFSA':'Child and Family Services Agency, responsible for child-welfare services.',
'FEMS':'Fire and Emergency Medical Services Department; called DCFEMS in the historical report.',
'TCP':'The Community Partnership for the Prevention of Homelessness, a nonprofit services contractor.',
'DCHA':'District of Columbia Housing Authority.',
'OAH':'Office of Administrative Hearings.',
'OCFO':'Office of the Chief Financial Officer.',
'PASS':'Procurement Automated Support System, whose public data contains purchase-order headers.',
'PO':'Purchase order; its value is a commitment or order value, not necessarily a payment.',
'NTE':'Not-to-exceed amount, a spending ceiling rather than proof of payment or loss.',
'SDI':'Subcontractor default insurance.',
'GMP':'Guaranteed maximum price.',
'DCSS':'DC Supply Schedule, a standing procurement arrangement.',
'CM':'Construction manager.',
'GC':'General conditions, construction-management and site-support costs.'}
CASES={
'dc-streetcar-followup.json':('Previously investigated: OIG 2020 streetcar consulting audit.','We reconciled the original agency response with 2024–25 recommendation status and procurement/payment records; actual recovered cash remains unverified.',['OIG','DDOT','PASS','PO','NTE']),
'dc-oah-history.json':('Previously investigated: BEGA 2014 ethics matters at the Office of Administrative Hearings and later administrative litigation.','We separated signed admissions, charging allegations, fine schedules and reported closure; checked later court treatment and official project records. Fine cash receipts and the original 2011 prime-contract approval remain unverified.',['BEGA','OAH','DGS','OCP','PASS','PO']),
'dc-snow-procurement-history.json':('Previously investigated: OIG 2011 warning and ODCA 2013 snow procurement audit.','We paired the later procurement finding with the agency response and 2014 recommendation follow-up, separating task-order ceilings from payments.',['OIG','ODCA','DGS','DDOT','OCP','DCSS','NTE']),
'dc-tcp-history-followup.json':('Previously investigated: ODCA 2016 homeless-services contract audit.','We reconciled duplicate-payment categories, explicitly reported recoveries, agency objections, responsibility transfers and later recommendation status; corrected cover/catalog chronology.',['ODCA','DHS','TCP','DCHA']),
'dc-eliot-hine-followup.json':('Previously investigated: ODCA/RSM 2020 interim and 2022 closeout construction audits.','We reconciled the earlier credit request with the later reported project credit and narrowed insurance interpretation; separate recovery requests remain unverified receipts.',['ODCA','DGS','DCPS','SDI','CM','GC','GMP']),
'dc-construction-terms-followup.json':('Prior investigation supplies the question: ODCA/RSM’s Eliot-Hine audits. The two later school contracts are this project’s selected follow-through check.','We read two later executed agreements and selected proposal/recordkeeping attachments to compare promised controls with contract language. This does not establish agencywide implementation or actual billing compliance.',['ODCA','DGS','DCPS','SDI','GC','GMP','NTE']),
'dc-dcps-card-splitting-history.json':('Previously investigated: ODCA 2003 purchase-card audit and 2005 implementation follow-up.','We linked transaction-specific splitting examples to original agency responses and the later reported card shutdown and recovery decision; no new finding of supplier wrongdoing.',['ODCA','DCPS','OCP','OCFO']),
'dc-cfsa-letter-contract-history.json':('Previously investigated: ODCA 2008 CFSA contracting audit.','We separated ceilings from reported payments, read the continuity-of-care response, acquired a later Council proposal and checked the limited 2011 federal court outcome. Execution and historical ratification remain unresolved.',['ODCA','CFSA','OCP','OCFO','NTE']),
'dc-fems-card-splitting-history.json':('Previously investigated: OIG 2004 Fire and EMS procurement audit, newly recovered here from the retired official archive.','We recovered and read specific transaction findings and complete appended responses. This is new archival/source work, not newly discovered misconduct or proof of later noncompliance.',['OIG','FEMS','OCP','DCSS']),
'dc-dhs-po-crosscheck.json':('Previously investigated: OIG case 21-00708, already covered in this project’s published review.','We rechecked the two candidate purchase orders against live PASS, verified local dates and found distinct portal voucher records. Anonymous OIG findings do not independently confirm the case-to-PO identity link.',['OIG','DHS','OCP','PASS','PO'])}

def annotate(filename,data):
 if filename not in CASES:return data
 origin,contribution,terms=CASES[filename]
 data['case_provenance']={'previous_official_investigation':True,'origin':origin,'our_new_check':contribution,'new_independent_finding_of_misconduct':False,'interpretation':'Prior findings remain attributed to their investigators. Our contribution is the specified source/record reconciliation; unresolved questions and data flags are not findings of misconduct.'}
 data['agency_and_acronym_guide']={k:GUIDE[k] for k in terms};return data

def main():
 for name in CASES:
  p=ROOT/'docs/data'/name
  if p.exists():z=json.loads(p.read_text());write(p,annotate(name,z));print(name)
if __name__=='__main__':main()
