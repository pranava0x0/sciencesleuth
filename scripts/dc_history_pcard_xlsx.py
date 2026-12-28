"""Private spreadsheet extraction with cell coordinates; publish only curated case rows."""
import zipfile,xml.etree.ElementTree as E,json
from pathlib import Path
from dc_history_acquire import RAW,write,now
NS={'m':'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}
def extract(path):
 out=[]
 with zipfile.ZipFile(path) as z:
  ss=[''.join(x.itertext()) for x in E.fromstring(z.read('xl/sharedStrings.xml')).findall('m:si',NS)] if 'xl/sharedStrings.xml' in z.namelist() else []
  for name in sorted(x for x in z.namelist() if x.startswith('xl/worksheets/sheet') and x.endswith('.xml')):
   for row in E.fromstring(z.read(name)).findall('.//m:sheetData/m:row',NS):
    cells={}
    for c in row.findall('m:c',NS):
     v=c.find('m:v',NS);value=v.text if v is not None and v.text else '';t=c.get('t')
     if t=='s' and value:value=ss[int(value)]
     elif t=='inlineStr':value=''.join(c.find('m:is',NS).itertext())
     if value:cells[c.get('r')]=value
    if cells:out.append({'sheet_xml':name,'row':row.get('r'),'cells':cells})
 return out
if __name__=='__main__':
 for p in (RAW/'pcard-context').glob('hearing704-*.xlsx'):
  a=extract(p);write(p.with_suffix('.cells.json'),{'updated_at':now(),'rows':a,'scope':'Private source extraction only; no broad personnel/support list is republished.'});print(p.name,'rows',len(a));print(a[:3])
