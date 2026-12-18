"""Local lead screen, not findings: identify personal-interest/vendor language in BEGA cases."""
import collections,json,re
from pathlib import Path
from dc_history_acquire import ROOT,RAW,write,now
rows=json.loads((RAW/'bega/documents.json').read_text())['reports'];seen=set();hits=[]
pattern=re.compile(r'contractor|vendor|private business|business interest|outside employment|financial interest|family member|spouse|nepot|kickback|brib',re.I)
for r in rows:
 if r['family'] not in ['bega-dispositions','bega-orders']:continue
 for d in r.get('documents',[]):
  if d.get('format')!='pdf' or d['sha256'] in seen:continue
  seen.add(d['sha256']);pages=json.loads((ROOT/d['text_file']).read_text())
  for i,s in enumerate(pages):
   ms=list(pattern.finditer(s))
   if ms:
    hit={'title':r['title'],'date':r['date'],'family':r['family'],'source_url':d['url'],'catalog_url':r['url'],'pdf_page':i+1,'raw_file':d['raw_file'],'text_file':d['text_file'],'terms':sorted({m[0].lower() for m in ms}),'contexts':[re.sub(r'\s+',' ',s[max(0,m.start()-180):min(len(s),m.end()+250)]) for m in ms[:8]],'caution':'Keyword lead; allegation, admission, advice, denial and finding require full-source reading.'};hits.append(hit)
write(RAW/'bega/native-case-triage.json',{'updated_at':now(),'unique_case_pdf_hashes_screened':len(seen),'hits':hits,'limitation':'Native text only; scanned pages pendingOCR. Keywords are not findings.'})
for h in hits:
 if h['date']<'2022':print(h['date'],h['title'],'PDFpage',h['pdf_page'],h['terms'],'\n',h['source_url'],'\n',h['contexts'][:2],flush=True)
print('Native hits',len(hits),'unique PDFs',len(seen),flush=True)
