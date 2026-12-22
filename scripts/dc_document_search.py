"""Inspect public case-search forms and oversight exhibits; save bytes before extraction."""
from pathlib import Path
from html.parser import HTMLParser
import hashlib,json,re,subprocess,urllib.request,urllib.parse,datetime,concurrent.futures
BASE=Path('source-audit/document-first');BASE.mkdir(parents=True,exist_ok=True)
SOURCES=[
('cab-search','https://app.cab.dc.gov/CabAsp/Entire_Board_Database.aspx'),
('cab-form-script','https://app.cab.dc.gov/CabAsp/scripts/YCLib.js'),
('dgs-attachments','https://dccouncil.gov/wp-content/uploads/2026/02/attachments-1.pdf'),
('eom-attachments','https://dccouncil.gov/wp-content/uploads/2026/03/EOM-Combined-Attachments-1.pdf'),
('boe-attachments','https://dccouncil.gov/wp-content/uploads/2026/03/BOE-Attachments-for-POH-responses.pdf')]
class Forms(HTMLParser):
    def __init__(self):super().__init__();self.fields=[];self.links=[]
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if tag in ('form','input','textarea','select','iframe'):self.fields.append(dict(tag=tag,**a))
        if tag in ('a','script'):self.links.append(a)

def unreadable(text):
    return len(text.strip())<80 or sum(ord(c)<32 and c not in '\n\t\r\f' for c in text)>10

def require_pdf(url,raw):
    if url.lower().endswith('.pdf') and not raw.startswith(b'%PDF'):
        raise ValueError('Expected PDF; saved unexpected response for inspection')

def case_count(raw):
    match=re.search(r'(\d+)\s+results?\s+found',re.sub('<[^>]+>',' ',raw.decode(errors='replace')),re.I)
    if not match:raise ValueError('Unrecognized case-search response; not an empty result')
    return int(match[1])

def extract_pdf(p):
    native=p.with_name(p.stem+'-native.txt')
    subprocess.run(['pdftotext','-layout',str(p),str(native)],check=True,timeout=120)
    info=subprocess.check_output(['pdfinfo',str(p)],text=True,timeout=30)
    count=int(re.search(r'^Pages:\s+(\d+)',info,re.M)[1])
    pages=native.read_text(errors='replace').split('\f')[:count]
    if len(pages)!=count:raise ValueError('Native page count does not match PDF metadata')
    pending=[i for i,text in enumerate(pages) if unreadable(text)]
    ocrdir=p.with_name(p.stem+'-ocr')
    if pending:ocrdir.mkdir(exist_ok=True)
    def ocr(i):
        stem=ocrdir/('page-%04d'%(i+1))
        subprocess.run(['pdftoppm','-f',str(i+1),'-l',str(i+1),'-singlefile','-r','150','-png',str(p),str(stem)],check=True,timeout=90)
        subprocess.run(['tesseract',str(stem)+'.png',str(stem)],check=True,timeout=90,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        return i,stem.with_suffix('.txt').read_text()
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as executor:
        for i,text in executor.map(ocr,pending):pages[i]=text
    combined=p.with_name(p.stem+'-combined.txt');combined.write_text('\f'.join(pages))
    coverage=dict(pages=count,ocr_pages=[i+1 for i in pending],unresolved_pages=[i+1 for i,t in enumerate(pages) if unreadable(t)])
    return pages,coverage

def main():
    records=[]
    for name,url in SOURCES:
        record=dict(name=name,url=url,captured_utc=datetime.datetime.now(datetime.timezone.utc).isoformat())
        try:
            request=urllib.request.Request(url,headers={'User-Agent':'Mozilla/5.0'})
            with urllib.request.urlopen(request,timeout=90) as response:raw=response.read(100_000_001)
            if len(raw)>100_000_000:raise ValueError('Document exceeds bounded capture limit')
            ext='.pdf' if raw.startswith(b'%PDF') else '.html'
            p=BASE/(name+ext);p.write_bytes(raw)
            record.update(original=p.name,sha256=hashlib.sha256(raw).hexdigest(),bytes=len(raw))
            require_pdf(url,raw)
            if ext=='.html':
                parser=Forms();parser.feed(raw.decode(errors='replace'))
                # Only structure and public linked resources; omit hidden state values.
                if name=='cab-form-script':
                    record['queries']=[]
                    for query in ['invoice AND duplicate','invoice AND equipment','invoice','contract']:
                        query_id=query.replace(' AND ','-')
                        endpoint='https://app.cab.dc.gov/CabAsp/SearchDocs.aspx?minLevel=0&OriginalURL=Entire_Board_Database.aspx'
                        body=urllib.parse.urlencode(dict(searchtype='fulltext',parmCount='1',parm1='83',searchterms=query,from_date='',to_date='')).encode()
                        request=urllib.request.Request(endpoint,data=body,headers={'User-Agent':'Mozilla/5.0','Content-Type':'application/x-www-form-urlencoded'})
                        with urllib.request.urlopen(request,timeout=90) as response:result=response.read()
                        (BASE/('cab-'+query_id+'.html')).write_bytes(result)
                        result_count=case_count(result)
                        record['queries'].append(dict(query=query,url=endpoint,results=result_count,original='cab-'+query_id+'.html',sha256=hashlib.sha256(result).hexdigest()))
                        parsed=Forms();parsed.feed(result.decode(errors='replace'))
                        print('CASE_SEARCH '+json.dumps(dict(query=query,sha256=hashlib.sha256(result).hexdigest(),links=parsed.links[:45],text=re.sub(r'\s+',' ',re.sub('<[^>]+>',' ',result.decode(errors='replace')))[:8000])))
                    record['positive_control_worked']=any(x['results']>0 for x in record['queries'] if x['query'] in ('invoice','contract'))
                print('FORM_STRUCTURE '+json.dumps(dict(name=name,fields=[{k:v for k,v in f.items() if k!='value'} for f in parser.fields],links=parser.links)))
            else:
                pages,coverage=extract_pdf(p)
                record['coverage']=coverage
                record['pages']=coverage['pages']
                embedded=subprocess.run(['pdfdetach','-list',str(p)],text=True,capture_output=True,timeout=30,check=True)
                record['embedded_files']=embedded.stdout
                print('DOCUMENT_CONTENTS '+json.dumps(dict(name=name,embedded_files=embedded.stdout,first_pages=[x[:300] for x in pages[:2]],thin_pages=sum(len(x.strip())<80 for x in pages[:record['pages']]))))
                if name=='dgs-attachments':
                    record['selected_embedded']=[]
                    for number in [26,27]+list(range(53,74)):
                        child=BASE/('dgs-attachment-%02d.pdf'%number)
                        subprocess.run(['pdfdetach','-save',str(number),'-o',str(child),str(p)],check=True,timeout=30)
                        childpages,childcoverage=extract_pdf(child)
                        text='\f'.join(childpages)
                        record['selected_embedded'].append(dict(number=number,original=child.name,sha256=hashlib.sha256(child.read_bytes()).hexdigest(),coverage=childcoverage))
                        print('EMBEDDED_TEXT '+json.dumps(dict(number=number,sha256=hashlib.sha256(child.read_bytes()).hexdigest(),text=text[:12000])))
                candidates=[]
                for i,page in enumerate(pages):
                    lower=page.lower()
                    if any(term in lower for term in ['invoice no','invoice #','invoice number','bill to','subtotal','receiving report','packing slip']):
                        lines=page.splitlines()
                        interesting=[j for j,line in enumerate(lines) if any(t in line.lower() for t in ['invoice no','invoice #','invoice number','bill to','subtotal','receiving report','packing slip'])]
                        snippets=[ '\n'.join(lines[max(0,j-2):j+5]) for j in interesting[:4]]
                        candidates.append(dict(page=i+1,snippets=snippets))
                record['candidate_pages']=candidates
                print('DOCUMENT_INDEX '+json.dumps(record))
        except Exception as exc:record['error']=str(exc);print('DOCUMENT_ERROR '+json.dumps(record))
        records.append(record)
        (BASE/'manifest.json').write_text(json.dumps(records,indent=2)+'\n')
    files=[dict(path=str(p.relative_to(BASE)),bytes=p.stat().st_size,sha256=hashlib.sha256(p.read_bytes()).hexdigest()) for p in BASE.rglob('*') if p.is_file() and p.name!='file-hashes.json']
    (BASE/'file-hashes.json').write_text(json.dumps(files,indent=2)+'\n')
    print('DOCUMENT_SUMMARY '+json.dumps([{k:v for k,v in r.items() if k!='candidate_pages'} for r in records]))
    if any('error' in r for r in records):raise SystemExit('Capture or extraction incomplete; see saved manifest')
if __name__=='__main__':main()
