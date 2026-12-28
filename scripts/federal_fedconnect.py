"""Archive publicly linked FedConnect attachments for selected EPA solicitations.
Only follows attachment postbacks (SUPPORTDOC); does not sign in or submit responses.
"""
import re,json,hashlib,urllib.parse,sys
from html.parser import HTMLParser
from pathlib import Path
import requests
P=Path('data/raw/new/federal/fedconnect');P.mkdir(parents=True,exist_ok=True)
IDS=['68HE0B24Q0220','68HE0B25Q0003','68HE0B25Q0043','68HERH25Q0120','68HE0B25Q0121']
if '--cohort' in sys.argv:
    cohort=next(r for r in json.loads(Path('data/raw/new/federal/cohorts.json').read_text())['cohorts'] if r['office_code']=='68HE0B' and r['psc']=='J066' and r['award_type']=='PURCHASE ORDER' and r['recipient_names']==['THERMO ELECTRON NORTH AMERICA LLC'])
    IDS=sorted(set(IDS+[a['solicitation_identifier'] for a in cohort['awards'] if a['solicitation_identifier']]))
class Page(HTMLParser):
    def __init__(self):super().__init__();self.hidden={};self.links=[];self.action='';self.link=None
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if tag=='form':self.action=a.get('action','')
        if tag=='input' and a.get('type','').lower()=='hidden' and a.get('name'):self.hidden[a['name']]=a.get('value','')
        if tag=='a':self.link={'href':a.get('href',''),'text':''}
    def handle_data(self,text):
        if self.link is not None:self.link['text']+=text
    def handle_endtag(self,tag):
        if tag=='a' and self.link is not None:self.links.append(self.link);self.link=None
for sid in IDS:
    if (P/(sid+'-manifest.json')).exists():continue
    session=requests.Session();session.headers['User-Agent']='Mozilla/5.0 (public procurement research)'
    url='https://www.fedconnect.net/FedConnect/?'+urllib.parse.urlencode({'doc':sid,'agency':'EPA'})
    response=session.get(url,timeout=90);response.raise_for_status();(P/(sid+'.html')).write_bytes(response.content)
    page=Page();page.feed(response.text);manifest={'solicitation':sid,'url':url,'resolved_url':response.url,'page_sha256':hashlib.sha256(response.content).hexdigest(),'attachments':[]}
    seen=set()
    for link in page.links:
        if 'SUPPORTDOC,' not in link['href']:continue
        match=re.search(r"__doPostBack\('([^']+)','([^']+)'\)",link['href'])
        if not match:continue
        target,arg=match.groups();arg=arg.replace('\\\\','\\')
        if arg in seen:continue
        seen.add(arg)
        form=dict(page.hidden);form.update(__EVENTTARGET=target,__EVENTARGUMENT=arg)
        result=session.post(urllib.parse.urljoin(response.url,page.action),data=form,timeout=90);result.raise_for_status()
        content_type=result.headers.get('Content-Type','');ext='.pdf' if result.content.startswith(b'%PDF') else '.bin'
        path=P/(sid+'-'+arg.rsplit(',',1)[-1]+ext);path.write_bytes(result.content)
        manifest['attachments'].append({'label':link['text'],'attachment_argument':arg,'path':str(path),'bytes':len(result.content),'content_type':content_type,'disposition':result.headers.get('Content-Disposition'),'sha256':hashlib.sha256(result.content).hexdigest()})
    (P/(sid+'-manifest.json')).write_text(json.dumps(manifest,indent=2)+'\n')
    print(sid,manifest['attachments'],flush=True)
