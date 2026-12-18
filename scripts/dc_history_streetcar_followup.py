"""Acquire annual/followup reports to test actual streetcar recovery status."""
import concurrent.futures,json,re
from pathlib import Path
from dc_history_acquire import ROOT,RAW,write,now
from dc_history_reports import process
rows=json.loads((RAW/'report-catalogs.json').read_text())['reports']
rows=[r for r in rows if r['date']>='2020' and r['family']!='auditor' and re.search(r'follow.up|annual report.*activit',r['title'],re.I)]
results=[]
with concurrent.futures.ThreadPoolExecutor(max_workers=4) as ex:
 for r in ex.map(process,rows):
  results.append(r);write(RAW/'streetcar-followup-documents.json',{'updated_at':now(),'reports':results})
  print(r['date'],r['status'],r['title'],flush=True)
  for d in r.get('documents',[]):
   if d.get('text_file'):
    for i,s in enumerate(json.loads((ROOT/d['text_file']).read_text())):
     if re.search(r'19.?2.?22|streetcar|HDR ENGINEERING|5,232,349',s,re.I):print('HIT',d['url'],'PDF page',i+1,s[:8000],flush=True)
