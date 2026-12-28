"""Find candidate later references to selected cases in available page text."""
import json,re
from dc_history_acquire import ROOT,RAW,write,now
CASES={'h-street':r'51[,\s]*735|H\s*Street\s*Cooperative','cooke':r'498[,\s]*938|GAFM[-\s]*2007[-\s]*C[-\s]*0*9A','tcp':r'177[,\s]*419|2016[^.\n]{0,100}Community\s*Partnership|Community\s*Partnership[^.\n]{0,200}2016'}
def main():
 reports=json.loads((RAW/'report-documents.json').read_text())['reports'];out={k:[] for k in CASES};seen=set()
 for r in reports:
  for d in r.get('documents',[]):
   if not d.get('text_file') or d['sha256'] in seen:continue
   seen.add(d['sha256']);p=ROOT/d['raw_file'];n=json.loads((ROOT/d['text_file']).read_text());o={}
   for candidate in [p.with_suffix('.ocr.json'),RAW/(p.stem+'.ocr.json'),p.with_suffix('.priority.ocr.json'),RAW/(p.stem+'.priority.ocr.json')]:
    if candidate.exists():o.update(json.loads(candidate.read_text()))
   for i,text in enumerate(n):
    text=text+'\n'+o.get(str(i),'');text=re.sub(r'\s+',' ',text)
    for case,pattern in CASES.items():
     m=re.search(pattern,text,re.I)
     if m:out[case].append({'title':r['title'],'catalog_date':r['date'],'official_url':r['url'],'pdf_page':i+1,'source_url':d['url']+f'#page={i+1}','raw_file':d['raw_file'],'context':text[max(0,m.start()-350):m.end()+1000]})
 write(RAW/'five-case-later-crossrefs.json',{'updated_at':now(),'scope':'Candidate references only; original and unrelated number matches can occur.','cases':out})
 for case,rows in out.items():
  print('\nCASE',case,len(rows),'page matches')
  grouped={r['official_url']:r for r in rows}
  for r in grouped.values():print(r['catalog_date'],r['title'],r['raw_file'])
if __name__=='__main__':main()
