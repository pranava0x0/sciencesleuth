"""Inventory a conservative garbled-native extraction heuristic across acquired PDFs."""
import json
from dc_history_acquire import ROOT,RAW,write,now
from dc_history_text_quality import garbled_native

def main():
 unique={};records=[]
 for name in ['report-documents.json','bega/documents.json','bega/annual-supplement.json']:
  if (RAW/name).exists():records.extend(json.loads((RAW/name).read_text()).get('reports',[]))
 if (RAW/'legacy-oig/documents.json').exists():records.extend({'documents':[d]} for d in json.loads((RAW/'legacy-oig/documents.json').read_text())['documents'] if d['status'].startswith('downloaded'))
 for r in records:
  for d in r.get('documents',[]):
   if d.get('text_file') and d.get('raw_file','').endswith('.pdf'):unique.setdefault(d['sha256'],d)
 docs={};errors=[]
 for h,d in unique.items():
  try:
   a=json.loads((ROOT/d['text_file']).read_text());pages=[i for i,t in enumerate(a) if garbled_native(t)]
   if pages:docs[h]={'raw_file':d['raw_file'],'page_indices':pages,'pdf_pages':[i+1 for i in pages]}
  except Exception as e:errors.append({'raw_file':d['raw_file'],'error':str(e)})
 write(RAW/'garbled-native-pages.json',{'updated_at':now(),'timezone':'America/New_York','rule':'At least5 non-newline/tab control characters constituting >1.5% text, or at least3 replacement characters. Other unreadable extraction may be missed.','documents':docs,'counts':{'distinct_documents_inspected':len(unique),'documents_with_candidates':len(docs),'candidate_pages':sum(len(d['page_indices']) for d in docs.values()),'errors':len(errors)},'errors':errors});print(json.loads((RAW/'garbled-native-pages.json').read_text())['counts'])
if __name__=='__main__':main()
