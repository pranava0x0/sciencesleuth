"""Acquire exact official follow-up sources for historical splitting cases."""
from pypdf import PdfReader
from dc_history_acquire import ROOT,RAW,get,write,now
DEST=RAW/'splitting';DEST.mkdir(exist_ok=True)
items=[('dhs-2025-oversight','https://dccouncil.gov/wp-content/uploads/2025/03/DHS-Combined-POH-Responses-3.3.2025.pdf'),('dhs-2026-oversight','https://dccouncil.gov/wp-content/uploads/2026/03/DHS-Responses-to-Pre-FY25-POH-Questions-FINAL.pdf'),('oig-2026-oversight','https://dccouncil.gov/wp-content/uploads/2026/03/OIG-FY-25-Performance-Oversight-Pre-Hearing-Responses-2-19-2026.pdf'),('jones-district-court-2011','https://www.govinfo.gov/content/pkg/USCOURTS-dcd-1_10-cv-00461/pdf/USCOURTS-dcd-1_10-cv-00461-0.pdf')]
records=[]
for name,u in items:
 try:
  p=get('splitting/'+name+'.pdf',u);a=[x.extract_text() or '' for x in PdfReader(p).pages];write(p.with_suffix('.pages.json'),a);records.append({'id':name,'url':u,'raw_file':str(p.relative_to(ROOT)),'physical_pages':len(a)});print(name,len(a),flush=True)
 except Exception as e:records.append({'id':name,'url':u,'error':str(e)});print(name,str(e),flush=True)
write(DEST/'followup-source-inventory.json',{'updated_at':now(),'scope':'Exact case-followup sources, not complete oversight archive.','records':records})
