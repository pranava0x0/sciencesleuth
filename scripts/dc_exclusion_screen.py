"""Compare public exclusion periods with PASS dates; candidate screen, not a violation finding.
Names are normalized only for candidate selection. Original award documents are necessary
because PASS ORDEREDDATE can describe revisions, and exclusions may have exceptions.
Personal addresses are omitted from extracted data.
"""
import json,re,urllib.request,hashlib
from pathlib import Path
from html.parser import HTMLParser
from datetime import datetime
from zoneinfo import ZoneInfo
import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parent))
from dc_dates import order_day  # noqa: E402  (order timestamps carry the Eastern offset twice)
P=Path('data/raw/new/history');OUT=P/'exclusions';OUT.mkdir(exist_ok=True)
class Tables(HTMLParser):
 def __init__(self):super().__init__();self.tables=[];self.table=None;self.row=None;self.cell=None
 def handle_starttag(self,tag,attrs):
  if tag=='table':self.table=[]
  elif tag=='tr' and self.table is not None:self.row=[]
  elif tag in ['th','td'] and self.row is not None:self.cell=[]
 def handle_data(self,data):
  if self.cell is not None:self.cell.append(data)
 def handle_endtag(self,tag):
  if tag in ['td','th'] and self.cell is not None:self.row.append(' '.join(' '.join(self.cell).split()));self.cell=None
  elif tag=='tr' and self.row is not None:self.table.append(self.row);self.row=None
  elif tag=='table' and self.table is not None:self.tables.append(self.table);self.table=None
url='https://ocp.dc.gov/page/excluded-parties-list';cache=OUT/'ocp-exclusions.html'
if not cache.exists():cache.write_bytes(urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'Mozilla/5.0'}),timeout=45).read())
html=cache.read_bytes()
p=Tables();p.feed(html.decode());entries=[]
for table in p.tables:
 if not table or 'Company' not in ' '.join(table[0]):continue
 past=len(table[0])==5
 for row in table[1:]:
  if len(row)!=len(table[0]) or len(row)<4:continue
  start,end=(row[3],row[4]) if past else (row[2],row[3]);entry=dict(company=row[0],status_group='past' if past else 'current',start_text=start,end_text=end,reason=None if past else row[-1])
  try:
   entry.update(start=datetime.strptime(start,'%B %d, %Y').date().isoformat(),end=datetime.strptime(end,'%B %d, %Y').date().isoformat());entry['dates_valid']=entry['start']<=entry['end']
  except ValueError:entry['dates_valid']=False
  entries.append(entry)
def norm(s):
 s=re.sub(r'[^A-Z0-9 ]',' ',s.upper());s=re.sub(r'\b(LLC|INC|INCORPORATED|THE|CORPORATION|CORP|CO|COMPANY|LIMITED)\b',' ',s);return ' '.join(s.split()).replace('U S OFFICE','US OFFICE')
coverage=json.loads((P/'pass-coverage.json').read_text());pos={}
for yr in coverage['years']:
 for r in json.loads(Path(yr['raw_file']).read_text()):
  k=(r['PONUMBER'] or '').strip()
  if k and (k not in pos or r.get('AGENCY_ACRONYM')):pos[k]=r
suppliers=sorted({r['SUPPLIER'] for r in pos.values() if r.get('SUPPLIER')});out=[]
for e in entries:
 en=norm(e['company']);alias=en.split(' DBA ')[0]
 matches=[v for v in suppliers if norm(v)==en or norm(v)==alias or (len(norm(v))>=12 and (en.startswith(norm(v)) or (len(alias)>=12 and norm(v).startswith(alias))))]
 rs=[r for r in pos.values() if r['SUPPLIER'] in matches];during=[]
 for r in rs:
  d=order_day(r['ORDEREDDATE'])
  if e['dates_valid'] and e['start']<=d<=e['end']:
   during.append({k:r[k] for k in ['PONUMBER','SUPPLIER','ORDEREDDATE','CREATEDATE','POTOTAL','STATUS','CONTRACTNUMBER','POTITLE','AGENCYCODE','AGENCY_NAME','REQUISTIONNUMBER']}|{'order_day':d,'version_suffix':bool(re.search(r'-V\d+$',r['PONUMBER']))})
 out.append(e|{'candidate_vendor_strings':matches,'all_period_po_count':len(rs),'during_period_po_count':len(during),'during_period_pos':during})
result={'retrieved_utc':datetime.now(ZoneInfo('UTC')).isoformat(),'source':url,'source_sha256':hashlib.sha256(html).hexdigest(),'screened_distinct_pos':len(pos),'entries':out,'limits':__doc__}
(OUT/'candidate-screen.json').write_text(json.dumps(result,indent=2)+'\n')
for e in out:print(e['company'],e['start_text'],e['end_text'],'valid',e['dates_valid'],'all',e['all_period_po_count'],'during',e['during_period_po_count'],e['candidate_vendor_strings'])
