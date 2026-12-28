"""Identify BEGA publication attachment fields, excluding sitewide/navigation documents."""
from html.parser import HTMLParser
import html,re,urllib.parse
class AttachmentFields(HTMLParser):
 def __init__(self,target):super().__init__(convert_charrefs=True);self.target=target;self.depth=0;self.active=[];self.urls=[]
 def handle_starttag(self,tag,attrs):
  attrs=dict(attrs)
  if tag=='div':
   self.depth+=1
   if self.target in attrs.get('class','').split():self.active.append(self.depth)
  if tag=='a' and self.active and 'href' in attrs:self.urls.append(attrs['href'])
 def handle_endtag(self,tag):
  if tag=='div':
   self.active=[d for d in self.active if d!=self.depth];self.depth-=1

def publication_attachments(s,base,target='field-name-field-attachment'):
 p=AttachmentFields(target);p.feed(s);return list(dict.fromkeys(urllib.parse.urljoin(base,html.unescape(u)) for u in p.urls if re.search(r'\.(?:pdf|xlsx?|docx?)(?:$|[?#])',u,re.I)))

def repair_existing():
 import collections,hashlib,json
 from dc_history_acquire import ROOT,RAW,write,now
 path=RAW/'bega/documents.json';original=RAW/'bega/documents-unscoped.json'
 if not original.exists():original.write_bytes(path.read_bytes())
 data=json.loads(original.read_text());excluded=collections.Counter();missing=[];before=0;after=0
 for r in data['reports']:
  page=RAW/('bega/page-'+hashlib.sha256(r['url'].encode()).hexdigest()[:16]+'.html');urls=publication_attachments(page.read_text(),r['url']);before+=len(r['documents']);r['original_catalog_attachment_urls']=r['attachment_urls'];r['attachment_urls']=urls;r['excluded_nonpublication_document_urls']=[d['url'] for d in r['documents'] if d['url'] not in urls];excluded.update(r['excluded_nonpublication_document_urls']);r['documents']=[d for d in r['documents'] if d['url'] in urls];after+=len(r['documents']);r['status']='downloaded' if r['documents'] else 'no publication attachment acquired'
  for u in urls:
   if not any(d['url']==u for d in r['documents']):missing.append({'report_url':r['url'],'attachment_url':u})
 data['updated_at']=now();data['attachment_scope']='Only links inside the publication attachment field; navigation, sitewide manuals and body citations are excluded.';write(path,data);write(RAW/'bega/attachment-scope-verification.json',{'updated_at':now(),'original_unscoped_downloaded_links':before,'publication_attachment_links':after,'excluded_document_urls_with_occurrences':dict(excluded),'unmatched_publication_attachment_urls':missing,'rule':'HTML publication field-name-field-attachment only; full unscoped inventory retained separately.'});print('BEGA document scope',before,'→',after,'links;',len(excluded),'excluded URLs;',len(missing),'unmatched primary attachments')
if __name__=='__main__':repair_existing()
