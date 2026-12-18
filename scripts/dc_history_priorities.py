"""Fetch earliest potentially relevant ODCA procurement/official connection reports."""
import concurrent.futures,json,re
from dc_history_acquire import RAW,write,now
from dc_history_reports import process
rows=json.loads((RAW/'report-catalogs.json').read_text())['reports']
rows=[r for r in rows if r['family']=='auditor' and r['date']<'2012' and re.search(r'contract|procure|conflict|irregular|divert|unaut|improp|related',r['title'],re.I)]
with concurrent.futures.ThreadPoolExecutor(max_workers=4) as ex:
 results=[]
 for r in ex.map(process,rows):
  results.append(r);write(RAW/'priority-documents.json',{'updated_at':now(),'reports':results});print(r['date'],r['status'],r['title'],flush=True)
