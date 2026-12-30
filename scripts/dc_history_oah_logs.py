"""Read case-specific rows from public BEGA complaint spreadsheets, preserving cells.
Only case 1060-001 matches are written; no broad complainant list is published.
"""
import json,re,zipfile,xml.etree.ElementTree as ET
from pathlib import Path
from dc_history_acquire import ROOT,RAW,write,now
import os
# Extra search terms, such as names in the case, come from the environment and are not kept here.
EXTRA=''.join('|'+x for x in os.environ.get('OAH_SEARCH_TERMS','').split('|') if x)
NS={'m':'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}
def rows(path):
 with zipfile.ZipFile(path) as z:
  ss=[]
  if 'xl/sharedStrings.xml' in z.namelist():
   ss=[''.join(e.itertext()) for e in ET.fromstring(z.read('xl/sharedStrings.xml')).findall('m:si',NS)]
  for name in sorted(n for n in z.namelist() if re.fullmatch(r'xl/worksheets/sheet\d+\.xml',n)):
   root=ET.fromstring(z.read(name))
   for row in root.findall('.//m:sheetData/m:row',NS):
    cells={}
    for c in row.findall('m:c',NS):
     v=c.find('m:v',NS);t=c.get('t');text=v.text if v is not None and v.text else ''
     if t=='s' and text:text=ss[int(text)]
     elif t=='inlineStr':text=''.join(c.find('m:is',NS).itertext())
     if text:cells[c.get('r')]=text
    yield name,row.get('r'),cells
reports=json.loads((RAW/'bega/documents.json').read_text())['reports'];matches=[]
for r in reports:
 for d in r.get('documents',[]):
  if d.get('format')!='xlsx':continue
  for sheet,row,cells in rows(ROOT/d['raw_file']):
   if re.search(r'1060.?001'+EXTRA, ' '.join(cells.values()),re.I):matches.append({'catalog_title':r['title'],'catalog_date':r['date'],'source_url':d['url'],'raw_file':d['raw_file'],'worksheet_xml':sheet,'row':row,'cells':cells})
write(RAW/'bega/oah-quarterly-status.json',{'updated_at':now(),'matches':matches,'limitation':'Case-specific worksheet rows preserve source cell coordinates. A case status or fine entry is not treated as proof of receipt unless the text explicitly reports payment.'})
for m in matches:print(m['catalog_date'],m['catalog_title'],m['worksheet_xml'],'row',m['row'],m['cells'],flush=True)
