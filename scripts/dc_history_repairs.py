"""Preserve a broken OIG link while linking an alternative official Lottery copy."""
import hashlib,json,re
from pypdf import PdfReader
from dc_history_acquire import ROOT,RAW,get,write,now
u='https://dclottery.com/sites/default/files/2020-10/DC-Lottery-2014-FS-FINAL-1-30-15wcf-TC.pdf';p=get('lottery-2014-2013-alternative-official.pdf',u);assert p.read_bytes().startswith(b'%PDF');ps=[page.extract_text() or '' for page in PdfReader(p).pages];write(p.with_suffix('.pages.json'),ps)
assert any('2014' in s and '2013' in s for s in ps[:6]),'Fiscal years not confirmed in initial PDF pages'
doc={'url':u,'raw_file':str(p.relative_to(ROOT)),'sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'bytes':p.stat().st_size,'pages':len(ps),'native_text_pages':sum(len(re.sub(r'\s+','',s))>=60 for s in ps),'text_file':str(p.with_suffix('.pages.json').relative_to(ROOT)),'source_note':'Alternative official DC Lottery copy with matching agency and fiscal years; original OIG attachment remains unavailable and exact byte identity cannot be established.'}
path=RAW/'report-documents.json';d=json.loads(path.read_text());r=next(r for r in d['reports'] if r['family']=='audit-reports' and r['date']=='2015-03-23' and 'Lottery' in r['title']);r.setdefault('document_errors',[])
if not any(e['url']==r['url'] for e in r['document_errors']):r['document_errors'].append({'url':r['url'],'error':'Original catalog attachment returns404; alternative official copy acquired.'})
r['documents']=[doc];r['status']='downloaded with gaps';r.pop('error',None);r['recovery_note']=doc['source_note'];d['updated_at']=now();write(path,d);write(RAW/'alternative-copy-repairs.json',{'updated_at':now(),'repairs':[{'catalog_url':r['url'],'document':doc}]});print('Alternative official copy',len(ps),'pages')
