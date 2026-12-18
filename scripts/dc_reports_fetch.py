"""Inventory OIG reports and OCP publications, retaining dates and source URLs."""
import re,json,html,urllib.parse,concurrent.futures
from pathlib import Path
from fetch_cases import save,RAW
OUT=Path(__file__).resolve().parents[1]/'docs/data'
def clean(s):return re.sub(r'\s+',' ',html.unescape(re.sub('<[^>]+>',' ',s))).strip()
def page(job):
 family,n=job
 if family=='ocp':url='https://ocp.dc.gov/publications?page='+str(n)
 else:
  slug={'audit':'audit-reports','inspection':'inspections-and-evaluations-reports','annual':'annual-reports'}[family]
  url='https://www.oig.dc.gov/oig-services/reports/'+slug+'?page='+str(n)
 try:
  p=save('dc-catalog-%s-%02d.html'%(family,n),url);s=p.read_text();rows=[]
  if family=='ocp':
   for href,title in re.findall(r'<a[^>]+href="([^"]+)"[^>]*>(.*?)</a>',s,re.S):
    title=clean(title)
    if 'Report of Contracting Activity' in title:rows.append(dict(title=title,url=urllib.parse.urljoin(url,html.unescape(href)),date=None))
  else:
   for tr in re.findall(r'<tr.*?</tr>',s,re.S):
    a=re.search(r'<a[^>]+href="([^"]+)"[^>]*>(.*?)</a>',tr,re.S);d=re.search(r'<time[^>]+datetime="(\d{4}-\d\d-\d\d)',tr)
    date=d[1] if d else None
    if not date:
     dt=re.search(r'>(\d\d)/(\d\d)/(\d{4})\s*<',tr)
     if dt:date=dt[3]+'-'+dt[1]+'-'+dt[2]
    if a and date:rows.append(dict(title=clean(a[2]),url=urllib.parse.urljoin(url,html.unescape(a[1])),date=date))
  return dict(family=family,page=n,url=url,reports=rows)
 except Exception as e:return dict(family=family,page=n,url=url,error=str(e),reports=[])
def main():
 jobs=[('audit',i) for i in range(31)]+[('inspection',i) for i in range(10)]+[('annual',i) for i in range(2)]+[('ocp',i) for i in range(11)]
 with concurrent.futures.ThreadPoolExecutor(max_workers=4) as ex:
  pages=[]
  for i,p in enumerate(ex.map(page,jobs)):
   pages.append(p)
   if i%10==0:print('Catalog pages',i+1,'/',len(jobs),flush=True)
 (RAW/'dc-report-pages.json').write_text(json.dumps(pages,indent=2))
 reports={}
 for p in pages:
  for r in p['reports']:
   if r['date'] and '2022'<=r['date'][:4]<='2025':reports[r['url']]=dict(**r,family=p['family'],catalog_url=p['url'],review='indexed')
 for r in reports.values():
  r['priority_terms']=re.findall(r'procurement|contract|purchase|grant|payment|invoic|subsid|housing production|medicaid|unemployment|sports wagering|lottery|vendor',r['title'],re.I)
 (OUT/'dc-report-inventory.json').write_text(json.dumps(dict(reports=list(reports.values()),catalogs=[{k:v for k,v in p.items() if k!='reports'} for p in pages],ocp_contracting_reports=[r for p in pages if p['family']=='ocp' for r in p['reports']]),indent=2)+'\n')
 print('2022–25 reports',len(reports),'procurement/spending title matches',sum(bool(r['priority_terms']) for r in reports.values()),flush=True)
 for r in reports.values():
  if r['priority_terms'] or r['family']=='annual':print(r['date'],r['family'],r['title'],r['url'],flush=True)
if __name__=='__main__':main()
