"""Acquire official DCPS procurement-context sources; no personnel republishing."""
from pypdf import PdfReader
from dc_history_acquire import ROOT,RAW,get,write,now
items=[
('dcps-2025-oversight','https://dccouncil.gov/wp-content/uploads/2025/03/25.02.21-DCPS-Responses-to-2024-2025-Performance-Oversight-Pre-Hearing-Questions.pdf'),
('dcps-2025-oversight-attachments','https://dccouncil.gov/wp-content/uploads/2025/03/25.02.21-DCPS-Attachments-to-2024-2025-Performance-Oversight-Pre-Hearing-Questions.pdf'),
('dcps-2025-oversight-followup','https://dccouncil.gov/wp-content/uploads/2025/04/25.03.28-DCPS-Response-to-POH-Follow-Up-Questions-with-Attachments.pdf'),
('dcps-2026-oversight','https://dccouncil.gov/wp-content/uploads/2026/03/26.02.13-DCPS-Reponses-to-Preliminary-POH-Questions-1-1.pdf'),
('dcps-2026-oversight-attachments','https://dccouncil.gov/wp-content/uploads/2026/03/Attachments-1.pdf'),
('dcps-fy27-contracts-grants','https://dccouncil.gov/wp-content/uploads/2026/04/GA0_FY27_Attachment-I-Contracts-Grants.pdf'),
('dcps-2026-formb','https://dccouncil.gov/wp-content/uploads/2026/04/dcps-formb.pdf')]
records=[]
for name,u in items:
 try:
  p=get('small-order-terms/'+name+'.pdf',u);text=p.with_suffix('.pages.json')
  if not text.exists():write(text,[x.extract_text() or '' for x in PdfReader(p).pages])
  import json,hashlib
  a=json.loads(text.read_text());records.append({'id':name,'url':u,'raw_file':str(p.relative_to(ROOT)),'physical_pages':len(a),'sha256':hashlib.sha256(p.read_bytes()).hexdigest()});print(name,len(a),flush=True)
 except Exception as e:records.append({'id':name,'url':u,'error':str(e)});print(name,str(e),flush=True)
write(RAW/'small-order-terms/dcps-oversight-source-inventory.json',{'updated_at':now(),'scope':'Selected official DCPS oversight records for procurement checks; personnel/support details are not republished.','records':records})
