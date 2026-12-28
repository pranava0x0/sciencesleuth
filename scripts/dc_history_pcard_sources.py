"""Acquire primary oversight context for purchase-card positive controls and follow-up."""
from pypdf import PdfReader
from dc_history_acquire import ROOT,RAW,get,write,now
DEST=RAW/'pcard-context';DEST.mkdir(exist_ok=True)
items=[('moapia-2025-oversight','https://dccouncil.gov/wp-content/uploads/2025/02/Final-FY24-25-MOAPIA-POH-Prehearing-Question-Responses-2025-02-10.pdf'),('mola-2025-oversight','https://dccouncil.gov/wp-content/uploads/2025/02/MOLA-FY24-POH-Responses-to-Prehearing-Questions-2025-02-11.pdf'),('eom-2026-oversight-attachments','https://dccouncil.gov/wp-content/uploads/2026/03/EOM-Combined-Attachments-1.pdf')]
records=[]
for sid,url in items:
 try:
  p=get('pcard-context/'+sid+'.pdf',url);a=[x.extract_text() or '' for x in PdfReader(p).pages];write(p.with_suffix('.pages.json'),a);records.append({'id':sid,'url':url,'raw_file':str(p.relative_to(ROOT)),'text_file':str(p.with_suffix('.pages.json').relative_to(ROOT)),'physical_pages':len(a)});print(sid,len(a),flush=True)
 except Exception as e:records.append({'id':sid,'url':url,'error':str(e)})
write(DEST/'source-inventory.json',{'updated_at':now(),'timezone':'America/New_York','scope':'Selected primary sources for prior committee purchase-card cases and later follow-up; not a new misconduct finding.','records':records})
