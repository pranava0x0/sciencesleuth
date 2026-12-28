"""Acquire annual Best Practices PDFs missing from selected publication catalogs."""
import concurrent.futures,json,re
from dc_history_acquire import RAW,write,now
from dc_history_bega import acquire
links=json.loads((RAW/'bega/best-practices-index.links.json').read_text());rows=[]
for year in [2021,2022,2025]:
 r=next(r for r in links if r['title'].startswith(str(year)))
 rows.append({'title':r['title'],'date':None,'title_year':year,'date_note':'Undated annual-report index; year is explicit title period, not assigned catalog date.','url':r['url'],'family':'bega-annual-best-practices','publisher':'DC Board of Ethics and Government Accountability','catalog_url':'https://www.bega.dc.gov/node/61356','attachment_urls':[r['url']]})
with concurrent.futures.ThreadPoolExecutor(max_workers=3) as ex:results=list(ex.map(acquire,rows))
write(RAW/'bega/annual-supplement.json',{'updated_at':now(),'reports':results,'limitations':['Annual index omits2019 and2020; availability of those periods is unresolved.','Some older reports appear under multiple title dates or mirror URLs; do not infer one report per catalog entry.']})
print([(r['title'],r['status']) for r in results])
