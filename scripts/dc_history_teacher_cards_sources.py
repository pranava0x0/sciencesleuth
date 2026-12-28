"""Exact teacher supply-card contract source inventory, reusing shared solicitation cache."""
import json,hashlib,urllib.parse,re
from pathlib import Path
from pypdf import PdfReader
from dc_history_acquire import ROOT,RAW,get,write,now
DEST=RAW/'teacher-cards';DEST.mkdir(exist_ok=True)
def record(sid,p,url):
 a=[x.extract_text() or '' for x in PdfReader(p).pages];text=DEST/(sid+'.pages.json');write(text,a)
 r={'id':sid,'url':url,'raw_file':str(p.relative_to(ROOT)),'text_file':str(text.relative_to(ROOT)),'sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'physical_pages':len(a)}
 print(sid,len(a),flush=True);return r
records=[];gaps=[]
index=json.loads((RAW/'dcps-solicitations/pages.json').read_text());r=next(r for r in index['pages'] if r['number']=='GAGA-2025-I-0133')
for sid,d in zip(['solicitation','amendment-1','amendment-2'],r['attachments']):
 key=hashlib.sha256(d['url'].encode()).hexdigest()[:16];p=RAW/'dcps-solicitations'/(key+'.pdf')
 try:records.append(record(sid,p if p.exists() else get('teacher-cards/'+sid+'.pdf',d['url']),d['url']))
 except Exception as e:gaps.append({'id':sid,'url':d['url'],'error':str(e)})
number='CA26-0184';u='https://lims.dccouncil.gov/api/Search/GetLegislationDetails/'+number
p=get('teacher-cards/'+number+'.json',u);d=json.loads(p.read_text())
for i,a in enumerate([{'url':d['legislationTextUrl'],'documentTitle':'Introduction'}]+d.get('otherDocuments',[])):
 u=urllib.parse.urljoin('https://lims.dccouncil.gov',a['url'])
 try:records.append(dict(record(number+f'-{i:02d}',get('teacher-cards/'+number+f'-{i:02d}.pdf',u),u),title=a['documentTitle']))
 except Exception as e:gaps.append({'id':number,'url':u,'error':str(e)})
u='https://dcps.dc.gov/sites/default/files/dc/sites/dcps/page_content/attachments/GAGA-2025-C-0133%20-%20Contract%20-%20%20MVS_Teacher%20Supply%20Card-%20%28signed%29.pdf'
try:records.append(record('executed-contract',get('teacher-cards/executed-contract.pdf',u),u))
except Exception as e:gaps.append({'id':'executed-contract','url':u,'error':str(e)})
write(DEST/'source-inventory.json',{'updated_at':now(),'timezone':'America/New_York','scope':'Exact GAGA-2025-C/I-0133 teacher supply cards, not laptop contract0142.','solicitation_page':r,'council_details_file':str(p.relative_to(ROOT)),'records':records,'gaps':gaps})
