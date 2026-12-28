"""Request EPA and NASA FY2022–24 transaction exports, preserving exact filters."""
import json,urllib.request,concurrent.futures
from pathlib import Path
OUT=Path(__file__).resolve().parents[1]/'data/raw/new/federal'
def request(job):
 slug,agency,year=job;out=OUT/f'{slug}_{year}_transaction_download.json'
 if out.exists():return str(out)
 body={'filters':{'award_type_codes':['A','B','C','D'],'agencies':[{'type':'awarding','tier':'toptier','name':agency}],'time_period':[{'start_date':f'{year-1}-10-01','end_date':f'{year}-09-30','date_type':'action_date'}]},'file_format':'csv'}
 req=urllib.request.Request('https://api.usaspending.gov/api/v2/download/transactions/',data=json.dumps(body).encode(),headers={'Content-Type':'application/json','User-Agent':'Mozilla/5.0'})
 data=json.load(urllib.request.urlopen(req,timeout=90));out.write_text(json.dumps(data,indent=2));(OUT/f'{slug}_{year}_transaction_request.json').write_text(json.dumps(body,indent=2));return slug,year,data['file_name']
if __name__=='__main__':
 jobs=[(s,a,y) for s,a in [('epa','Environmental Protection Agency'),('nasa','National Aeronautics and Space Administration')] for y in [2022,2023,2024]]
 with concurrent.futures.ThreadPoolExecutor(max_workers=3) as ex:
  for r in ex.map(request,jobs):print(r,flush=True)
