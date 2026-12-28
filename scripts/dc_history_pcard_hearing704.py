"""Acquire agency attachments from the public hearing docket, excluding individual testimony."""
import json,hashlib,re,zipfile,xml.etree.ElementTree as ET
from pathlib import Path
from pypdf import PdfReader
from dc_history_acquire import ROOT,RAW,get,write,now
DEST=RAW/'pcard-context';base='https://lims.dccouncil.gov/Hearings/API/Public/'
p=get('pcard-context/hearing-704.json',base+'GetHearingDetailsForPublic/704');j=json.loads(p.read_text());selected=['A842D0F7-687B-4476-B40D-CA361CE3050F','284AB4FF-8307-4B65-98C1-33219E2C345B','9B23030A-AC57-4C7A-A38B-26776BEF5323','DAE6CDAD-0C28-4978-A5C4-8377E6177DCB','0DC2E452-168D-448B-ADA7-6DD047A27E22','7018FFBA-3971-4F88-9BA5-C316269448AD'];records=[]
for d in j['attachments']:
 if d['attachmentGuid'] not in selected:continue
 sid=d['attachmentGuid'];suffix=Path(d['attachmentName']).suffix.lower();url=base+'DownloadAttachment/'+sid
 try:
  p=get('pcard-context/hearing704-'+sid+suffix,url);r={'id':sid,'title':d['attachmentName'],'url':url,'raw_file':str(p.relative_to(ROOT)),'sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'format':suffix.lstrip('.')}
  if suffix=='.pdf':
   a=[x.extract_text() or '' for x in PdfReader(p).pages];write(p.with_suffix('.pages.json'),a);r.update(physical_pages=len(a),text_file=str(p.with_suffix('.pages.json').relative_to(ROOT)))
  elif suffix=='.docx':
   with zipfile.ZipFile(p) as z:a=[''.join(x.itertext()) for x in ET.fromstring(z.read('word/document.xml')).findall('.//{http://schemas.openxmlformats.org/wordprocessingml/2006/main}p')]
   write(p.with_suffix('.paragraphs.json'),a);r['paragraph_file']=str(p.with_suffix('.paragraphs.json').relative_to(ROOT))
  records.append(r);print(r,flush=True)
 except Exception as e:records.append({'id':sid,'title':d['attachmentName'],'url':url,'error':str(e)});print('GAP',sid,str(e),flush=True)
 write(DEST/'hearing704-source-inventory.json',{'updated_at':now(),'timezone':'America/New_York','hearing_url':'https://lims.dccouncil.gov/Hearings/hearings/704','scope':'Selected agency purchase-card attachments and follow-up; individual witness testimony excluded.','records':records})
