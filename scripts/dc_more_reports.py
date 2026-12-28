import json,re,html,urllib.parse,concurrent.futures
from pathlib import Path
from fetch_cases import save,RAW
from dc_reports_fetch import clean
OUT=Path(__file__).resolve().parents[1]/'docs/data'
slugs=['investigations-reports','medicaid-fraud-control-unit','recommendation-follow-up','annual-comprehensive-financial-report','internal-control-assessment-program']
def get(job):
 slug,n=job;u='https://www.oig.dc.gov/oig-services/reports/'+slug+'?page='+str(n)
 try:
  p=save('dc-catalog-'+slug+'-'+str(n)+'.html',u);s=p.read_text();rs=[]
  for tr in re.findall(r'<tr.*?</tr>',s,re.S):
   a=re.search(r'<a[^>]+href="([^"]+)"[^>]*>(.*?)</a>',tr,re.S);d=re.search(r'<time[^>]+datetime="(\d{4}-\d\d-\d\d)',tr)
   date=d[1] if d else None
   if not date:
    dt=re.search(r'>(\d\d)/(\d\d)/(\d{4})\s*<',tr)
    if dt:date=dt[3]+'-'+dt[1]+'-'+dt[2]
   if a and date:rs.append(dict(title=clean(a[2]),url=urllib.parse.urljoin(u,html.unescape(a[1])),date=date,family=slug,catalog_url=u,review='indexed'))
  return dict(url=u,reports=rs)
 except Exception as e:return dict(url=u,error=str(e),reports=[])
if __name__=='__main__':
 with concurrent.futures.ThreadPoolExecutor(max_workers=4) as ex:pages=list(ex.map(get,[(s,n) for s in slugs for n in range(8)]))
 (RAW/'dc-more-report-pages.json').write_text(json.dumps(pages,indent=2))
 path=OUT/'dc-report-inventory.json';d=json.loads(path.read_text());seen={r['url'] for r in d['reports']};add=[]
 for p in pages:
  for r in p['reports']:
   if r['url'] not in seen and '2022'<=r['date'][:4]<='2025':add.append(r);seen.add(r['url'])
 d['reports'].extend(add);d['catalogs'].extend({k:v for k,v in p.items() if k!='reports'} for p in pages);path.write_text(json.dumps(d,indent=2)+'\n')
 print('Added',len(add))
 for p in pages:print(p['url'],len(p['reports']),p['reports'][-1]['date'] if p['reports'] else p.get('error','empty'))
 for r in add:print(r['date'],r['family'],r['title'])
