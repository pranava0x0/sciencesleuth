"""Verify unique source OBJECT_ID coverage, avoiding ambiguity of join-row pagination."""
import concurrent.futures,json
from dc_history_acquire import ROOT,RAW,query,jsonget,write,now
coverage=json.loads((RAW/'pass-coverage.json').read_text())
def verify(r):
 y=r['year'];where=f"ORDEREDDATE >= TIMESTAMP '{y}-01-01 00:00:00' AND ORDEREDDATE < TIMESTAMP '{y+1}-01-01 00:00:00'";d=jsonget(f'pass-{y}-ids.json',query(where,returnIdsOnly='true'));source=set(d['objectIds']);rows=json.loads((ROOT/r['raw_file']).read_text());cached={x['OBJECT_ID'] for x in rows};missing=sorted(source-cached);extra=sorted(cached-source)
 result={'year':y,'source_joined_ids_count':len(d['objectIds']),'source_distinct_object_ids':len(source),'cached_distinct_object_ids':len(cached),'missing_ids':missing,'extra_ids':extra,'exact_duplicate_cached_rows':len(rows)-len({json.dumps(x,sort_keys=True) for x in rows}),'verified':not missing and not extra}
 print(y,result['verified'],'distinct',len(source),'exact duplicate joined rows',result['exact_duplicate_cached_rows'],flush=True);return result
with concurrent.futures.ThreadPoolExecutor(max_workers=4) as ex:results=list(ex.map(verify,coverage['years']))
write(RAW/'pass-id-verification.json',{'updated_at':now(),'years':results,'all_years_verified':all(r['verified'] for r in results),'note':'returnIdsOnly exposes every unique OBJECT_ID; exact duplicate joined rows can arise at pagination ties without losing unique purchase order records.'})
