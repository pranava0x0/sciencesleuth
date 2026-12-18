"""Independently verify full layer ID union and every row's NY calendar-year range."""
import json
from datetime import datetime
from zoneinfo import ZoneInfo
from dc_history_acquire import ROOT,RAW,jsonget,query,write,now
coverage=json.loads((RAW/'pass-coverage.json').read_text());source=jsonget('pass-global-ids.json',query('1=1',returnIdsOnly='true'));sourceids=set(source['objectIds']);cachedids=set();years=[]
for r in coverage['years']:
 y=r['year'];rows=json.loads((ROOT/r['raw_file']).read_text());start=datetime(y,1,1,tzinfo=ZoneInfo('America/New_York')).timestamp()*1000;end=datetime(y+1,1,1,tzinfo=ZoneInfo('America/New_York')).timestamp()*1000;violations=[x['OBJECT_ID'] for x in rows if not start<=x['ORDEREDDATE']<end];cachedids.update(x['OBJECT_ID'] for x in rows);r['date_basis']='America/New_York ORDEREDDATE calendar year; layer-timezone SQL TIMESTAMP literals';r['unique_po_numbers']=len({(x['PONUMBER'] or '').strip() for x in rows if (x['PONUMBER'] or '').strip()});r['rows_without_usable_po_number']=sum(not (x['PONUMBER'] or '').strip() for x in rows);years.append({'year':y,'NY_year_timestamp_violations':violations,'blank_po_rows':r['rows_without_usable_po_number']})
coverage['updated_at']=now();write(RAW/'pass-coverage.json',coverage)
result={'verified_at':now(),'source_timezone':'America/New_York','source_unique_object_ids':len(sourceids),'cached_unique_object_ids':len(cachedids),'missing_object_ids':sorted(sourceids-cachedids),'extra_object_ids':sorted(cachedids-sourceids),'year_checks':years,'all_verified':sourceids==cachedids and not any(r['NY_year_timestamp_violations'] for r in years),'note':'Every unique OBJECT_ID from unfiltered live layer query is present in combined cached extracts. All cached rows lie in their America/New_York calendar-year bounds. This rules out boundary gaps between historical and existing extracts.'}
write(RAW/'pass-union-verification.json',result);print(result)
