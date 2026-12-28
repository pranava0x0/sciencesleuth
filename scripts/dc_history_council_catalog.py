"""Enumerate all LIMS Contract-category docket metadata with pagination/ID checks.
Docket submissions are not all procurement awards or payments. Attachments are not
bulk-downloaded here; case-specific original packets are acquired separately.
"""
import concurrent.futures,copy,hashlib,json,urllib.request
from collections import Counter
from dc_history_acquire import ROOT,RAW,UA,write,now
BASE='https://lims.dccouncil.gov/api/Search/SearchResult';CACHE=RAW/'council-contracts';CACHE.mkdir(exist_ok=True)
def page(index):
 payload=json.loads((RAW/'lims-search-model.json').read_text());payload.pop('masterData',None);payload['legislationCategoryId']['ids']=[12];payload['legislationCategoryId']['names']=['Contract'];payload['pagination'].update(pageSize=1000,pageIndex=index,totalCount=0);p=CACHE/f'page-{index:03d}.json'
 if not p.exists():
  with urllib.request.urlopen(urllib.request.Request(BASE,data=json.dumps(payload).encode(),headers={'Content-Type':'application/json','User-Agent':UA}),timeout=90) as r:body=r.read();headers=dict(r.headers)
  p.write_bytes(body);write(p.with_suffix('.json.source.json'),{'url':BASE,'method':'POST','payload':payload,'retrieved_at':now(),'timezone':'America/New_York','sha256':hashlib.sha256(body).hexdigest(),'bytes':len(body),'headers':headers})
 d=json.loads(p.read_text());assert d['pagination']['pageIndex']==index,d['pagination'];return d,p

def main():
 first,p=page(0);expected=first['pagination']['totalCount'];parts=[(first,p)]
 with concurrent.futures.ThreadPoolExecutor(max_workers=3) as ex:parts.extend(ex.map(page,range(1,(expected+999)//1000)))
 records=[r for d,p in parts for r in d['searchResults']['results']];ids={r['legislationId'] for r in records};numbers={r['legislationNumber'] for r in records};assert len(records)==len(ids)==len(numbers)==expected,(len(records),len(ids),len(numbers),expected);assert all(r['legislationCategoryId']==12 for r in records);assert all(d['pagination']['totalCount']==expected for d,p in parts)
 periods=next(a for a in first['searchResults']['aggregations'] if a['name']=='Council Period')['aggregates'];actual=Counter(r['councilPeriodId'] for r in records);assert all(actual[r['id']]==r['count'] for r in periods)
 raw={'updated_at':now(),'expected_api_total':expected,'source_rows':len(records),'unique_legislation_ids':len(ids),'unique_legislation_numbers':len(numbers),'period_count_verification':'Exact match to API aggregation counts','periods':periods,'pages':[{'page_index':d['pagination']['pageIndex'],'rows':len(d['searchResults']['results']),'raw_file':str(p.relative_to(ROOT)),'sha256':hashlib.sha256(p.read_bytes()).hexdigest()} for d,p in parts],'records':records};write(CACHE/'catalog.json',raw)
 rows=[]
 for r in records:
  date=(r.get('introductionDate') or '')[:10];rows.append({'id':r['legislationId'],'number':r['legislationNumber'],'title':r['title'],'introduction_date':date or None,'year':int(date[:4]) if len(date)>=4 and date[:4].isdigit() else None,'council_period':r['councilPeriodId'],'requestor':r.get('requestor'),'status':r.get('status'),'tag':r.get('tag'),'official_url':'https://lims.dccouncil.gov/Legislation/'+r['legislationNumber'],'details_api_url':'https://lims.dccouncil.gov/api/Search/GetLegislationDetails/'+r['legislationNumber'],'attachment_acquisition_status':'Not bulk acquired; case-specific packets handled separately.'})
 dates=[r['introduction_date'] for r in rows if r['introduction_date']];out={'updated_at':now(),'timezone':'America/New_York','scope':'All records returned by the Council LIMS API Contract category12; metadata only.','counts':{'docket_submissions':len(rows),'unique_legislation_ids':len(ids),'unique_numbers':len(numbers)},'earliest_introduction_date':min(dates),'latest_introduction_date':max(dates),'year_counts':dict(sorted(Counter(r['year'] for r in rows if r['year']).items())),'periods':periods,'verification':{'row_count_and_unique_ids_match_declared_api_total':True,'per_period_counts_match_api_aggregations':True,'raw_manifest':'data/raw/new/history/council-contracts/catalog.json'},'limitations':['Council docket submissions are not equivalent to approved awards, signed contracts, unique vendors, purchase orders or payments.','Historical API availability is uneven: missing Council periods or very low period counts are explicit coverage gaps, not evidence that no contracts existed.','Status/tag values are preserved as returned; an Expired or Not Applicable old record does not independently prove contract disapproval or nonperformance.','Contract attachments and full legislative histories are not bulk acquired or individually reviewed in this inventory.','The Council introducer is a procedural role and is not evidence of a personal vendor relationship.','Category filtering does not include every contract-related bill, resolution, testimony or other legislative category.'],'source_url':BASE,'category_id':12,'records':rows,'reproduce':'python3 scripts/dc_history_council_catalog.py'};write(ROOT/'docs/data/dc-council-contract-history.json',out);print(json.dumps({k:v for k,v in out.items() if k not in ['records','periods','limitations']},indent=2))
if __name__=='__main__':main()
