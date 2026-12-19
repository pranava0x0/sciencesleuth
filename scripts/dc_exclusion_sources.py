"""Cache primary documents for exclusion-period review; retain page text and provenance."""
from pathlib import Path
import json,urllib.request,hashlib,concurrent.futures
from pypdf import PdfReader
P=Path('data/raw/new/history/exclusions')
sources={
'dcpl-2021-oversight':'https://www.dclibrary.org/sites/default/files/files/2023-11/DCPL%20FY2020%20and%20FY2021%20YTD%20Performance%20Oversight%20Hearing%20Book%20-%20March%2017%2C%202021.pdf',
'dcpl-2022-oversight':'https://www.dclibrary.org/sites/default/files/files/2023-11/DCPL%20FY21%20and%20FY22%20YTD%20Performance%20Oversight%20Hearing%20Book%20-%20February%209,%202022.pdf',
'community-bridge-ca24-0125':'https://lims.dccouncil.gov/downloads/LIMS/47211/Introduction/CA24-0125-Introduction.pdf?Id=122101',
'motir-cab-2025-july':'https://cab.dc.gov/sites/default/files/dc/sites/cab/event_content/attachments/D-1577%2007-03-2025%20Am.%20Scheduling%20Order.pdf',
'motir-cab-2025-january':'https://cab.dc.gov/sites/default/files/dc/sites/cab/event_content/attachments/D-1577%2001-16-2025%20Telephone%20Conference%20Order.pdf',
'motir-library-ca23-0673':'https://lims.dccouncil.gov/downloads/LIMS/45577/Introduction/CA23-0673-Introduction.pdf?Id=111050',
'ocp-2021-oversight':'https://dccouncil.gov/wp-content/uploads/2021/02/2.19.2021-Pre-Hearing-Responses-OCP.pdf',
'rome-fy22-contracts':'https://dccouncil.gov/wp-content/uploads/2021/06/GA0_FY22_Attachment-I-Contracts.pdf'
}
def go(item):
 key,url=item;p=P/(key+'.pdf')
 if not p.exists():p.write_bytes(urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'Mozilla/5.0'}),timeout=120).read())
 if p.with_suffix('.pages.json').exists():return key,len(json.loads(p.with_suffix('.pages.json').read_text()))
 pages=[{'pdf_page':i+1,'text':p.extract_text() or ''} for i,p in enumerate(PdfReader(p).pages)]
 p.with_suffix('.pages.json').write_text(json.dumps(pages,indent=2));p.with_suffix('.source.json').write_text(json.dumps({'url':url,'sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'pages':len(pages)},indent=2));return key,len(pages)
with concurrent.futures.ThreadPoolExecutor(max_workers=2) as ex:
 for result in ex.map(go,sources.items()):print(result,flush=True)
