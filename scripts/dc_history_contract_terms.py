"""Acquire exact Council construction packets and locate SDI/fringe clauses.
Packets are source documents; proposed/executed and base/modification identities must
be read from originals before making a case finding. No billing/loss inference.
"""
import argparse,json,re,urllib.parse
from pypdf import PdfReader
from dc_history_acquire import ROOT,RAW,get,write,now
DEST=RAW/'construction-terms';DEST.mkdir(exist_ok=True)
def main():
 p=argparse.ArgumentParser();p.add_argument('numbers',nargs='+');p.add_argument('--intro-only',action='store_true');a=p.parse_args();manifestpath=DEST/'manifest.json';prior=json.loads(manifestpath.read_text()).get('records',[]) if manifestpath.exists() else [];records={r['number']:r for r in prior}
 for number in a.numbers:
  details=get(f'construction-terms/{number}.json','https://lims.dccouncil.gov/api/Search/GetLegislationDetails/'+number);d=json.loads(details.read_text());docs=[{'url':d['legislationTextUrl'],'documentTitle':'Introduction'}]+([] if a.intro_only else d.get('otherDocuments',[]));row={'number':number,'title':d['title'],'official_url':'https://lims.dccouncil.gov/Legislation/'+number,'details_file':str(details.relative_to(ROOT)),'documents':[],'gaps':[]}
  for i,doc in enumerate(docs):
   u=urllib.parse.urljoin('https://lims.dccouncil.gov',doc['url'])
   try:
    pdf=get(f'construction-terms/{number}-{i:02d}.pdf',u);source=json.loads(pdf.with_suffix('.pdf.source.json').read_text());reader=PdfReader(pdf);pages=[page.extract_text() or '' for page in reader.pages];write(pdf.with_suffix('.pages.json'),pages);hits=[]
    for j,t in enumerate(pages):
     for m in re.finditer(r'Subcontractor\s*Default\s*Insurance|\bSDI\b|\bfringe\b|fully\s*burdened',t,re.I):hits.append({'pdf_page':j+1,'match':m[0],'context':re.sub(r'\s+',' ',t[max(0,m.start()-180):m.end()+900])})
    item={'title':doc['documentTitle'],'url':u,'raw_file':str(pdf.relative_to(ROOT)),'text_file':str(pdf.with_suffix('.pages.json').relative_to(ROOT)),'sha256':source['sha256'],'bytes':source['bytes'],'pages':len(pages),'native_text_pages':sum(len(re.sub(r'\s','',t))>=60 for t in pages),'term_hits':hits};row['documents'].append(item);print(number,i,len(pages),'pages',len(hits),'hits','FIRST PAGE',re.sub(r'\s+',' ',pages[0])[:900],flush=True)
   except Exception as e:row['gaps'].append({'url':u,'error':str(e)});print(number,i,'GAP',str(e),flush=True)
  records[number]=row;write(manifestpath,{'updated_at':now(),'timezone':'America/New_York','scope':'Exact Council construction packets, selected for post2022 audit follow-through; machine clause locations only until individually read.','records':list(records.values())})
if __name__=='__main__':main()
