"""Reproducible page-level screening; flags are leads, not findings or manual review.
Full evidence remains private. Public output contains coverage/category counts only.
Re-run as OCR advances. Native/OCR coverage is explicitly partial.
"""
import hashlib,json,re
from pathlib import Path
from collections import Counter
from dc_history_acquire import ROOT,RAW,write,now
from dc_history_text_quality import garbled_native
from dc_history_ocr_cache import read_ocr
PATTERNS={
 'procurement_splitting':[r'split\s*(?:ting)?\s+(?:purchase|order|contract|procure)',r'(?:purchase|order|contract|procure)[^.\n]{0,65}\bsplit',r'circumvent[^.\n]{0,100}(?:threshold|competitive)',r'avoid[^.\n]{0,65}(?:threshold|competitive bidding)'],
 'undisclosed_relationship':[r'(?:respondent|employee|official).{0,200}(?:sole\s*owner|owner\s*of|owned|owns|ownership).{0,180}(?:contract|procure|vendor|award|grant|company|firm|business|LLC)',r'(?:fail(?:ed|ure)?\s*to|did\s*not|not)\s*disclos.{0,140}(?:relationship|interest|business|spouse|friend|relative)',r'undisclosed.{0,100}(?:relationship|interest|business)',r'(?:financial\s*relationship|pecuniary\s*relationship|business\s*relationship).{0,180}(?:contract|business|vendor|supplier|company|entity|organiz|employ|supervis|subordinate|recommend|influenc|award|grant|hire)',r'(?:contract|business|vendor|supplier|company|entity|organiz|employ|supervis|subordinate|recommend|influenc|award|grant|hire).{0,180}(?:financial\s*relationship|pecuniary\s*relationship|business\s*relationship)',r'(?:friendship|business\s*partner|familial\s*relationship|personal\s*relationship|conflict\s*of\s*interest).{0,130}(?:contract|vendor|supplier|award|hire|fail|disclos|private)',r'(?:contract|vendor|supplier|award).{0,130}(?:friendship|business\s*partner|familial\s*relationship|personal\s*relationship)'],
 'questioned_or_improper_costs':[r'questioned\s*costs',r'(?:improper|unsupported|unallowable|unauthorized|unnecessary)\s*(?:payment|cost|expenditure|charge)',r'(?:overpaid|overpayment|double\s*billed|duplicate\s*payment)'],
 'recovery_request':[r'(?:recommend|request|should|must|seek|agreed?)[^.\n]{0,170}\b(?:recoup|recover|reimburse|repay|refund|credit)',r'\b(?:recovered|recouped|repaid|refunded)\b[^.\n]{0,100}(?:\$|payment|fund|amount|District|contractor)',r'restitution'],
 'noncompetitive_selection':[r'sole\s*source[^.\n]{0,100}(?:justif|support|improper|fail|without|non.compl|not)',r'(?:without|lack|no|fail|improper)[^.\n]{0,100}(?:competition|competitive\s*(?:bid|procure)|sole\s*source)',r'non.competitive[^.\n]{0,100}(?:award|contract|procure)',r'preferential\s*treatment'],
 'agency_dispute':[r'(?:disagree|dispute|rebut|refute|reject)[^.\n]{0,120}(?:finding|conclusion|recommendation|auditor|audit|OIG)',r'(?:agency|management|department|respondent|DDOT|DCSEC)[^.\n]{0,100}(?:disagree|dispute|rebut|refute)',r'closed.unresolved']
}
RX={k:[re.compile(x,re.I) for x in xs] for k,xs in PATTERNS.items()}
PREFILTER={k:re.compile(x,re.I) for k,x in {'procurement_splitting':'split|threshold|circumvent|avoid','undisclosed_relationship':'disclos|friend|partner|family|relationship|interest|owner|owned|owns','questioned_or_improper_costs':'question|improper|unsupported|unallow|unauthor|unnecessary|overpaid|overpayment|billed|duplicate','recovery_request':'recoup|recover|reimburse|repay|refund|restitution|credit','noncompetitive_selection':'sole|competitive|competition|preferential','agency_dispute':'disagree|dispute|refute|rebut|reject|unresolved'}.items()}
MIXED=json.loads((RAW/'mixed-image-pages.json').read_text()).get('documents',{}) if (RAW/'mixed-image-pages.json').exists() else {}
KNOWN=re.compile(r'Bobb|Streetcar|Curtis Lewis|Sports.*Entertainment.*Program Management|1449-001|1080-002|1060-001|2017-0537|26-0006|STAY DC|2022-004',re.I)
def page_sources(d):
 p=ROOT/d['raw_file']; native=[];mixed=MIXED.get(d.get('sha256'),{}).get('page_indices',[])
 if d.get('text_file') and (ROOT/d['text_file']).exists():
  z=json.loads((ROOT/d['text_file']).read_text());native=z if isinstance(z,list) else []
 ocr,files=read_ocr(d)
 for i in range(max(len(native),max([int(k)+1 for k in ocr if str(k).isdigit()] or [0]))):
  n=native[i] if i<len(native) else ''; n=n.get('text','') if isinstance(n,dict) else n
  o=ocr.get(str(i),''); o=o.get('text','') if isinstance(o,dict) else o
  if garbled_native(n) and o.strip():yield i+1,o,'OCR of garbled native extraction',files
  elif garbled_native(n) and n.strip():yield i+1,n,'garbled native; OCR pending',d.get('text_file')
  elif i in mixed and o.strip():yield i+1,o,'OCR of mixed image/text page',files
  elif i in mixed and n.strip():yield i+1,n,'native header; image body OCR pending',d.get('text_file')
  elif len(re.sub(r'\s','',n))>=60:yield i+1,n,'native',d.get('text_file')
  elif o.strip():yield i+1,o,'OCR',files
  elif n.strip():yield i+1,n,'short native',d.get('text_file')
def hits(text):
 # Ignore TOC/section-list lines; a match needs surrounding narrative, not just heading.
 text='\n'.join(l for l in text.splitlines() if not re.search(r'\.{3,}\s*\d+\s*$',l))
 if 'tableofcontents' in re.sub(r'[^a-z]','',text[:700].lower()):return []
 normal=re.sub(r'\s+',' ',text).strip();found=[]
 for category,rs in RX.items():
  if not PREFILTER[category].search(normal):continue
  matches=[m for rx in rs for m in rx.finditer(normal)]
  if not matches:continue
  seen=set()
  for m in sorted(matches,key=lambda m:m.start()):
   start=max(0,m.start()-200);end=min(len(normal),m.end()+350)
   if end-start<160:continue
   snippet=normal[start:end].strip()
   if snippet in seen:continue
   seen.add(snippet);hit={'category':category,'matched_text':m[0],'snippet':snippet}
   if re.search(r'\bshall\b|risk (?:of|assessment)|potential risk|hypothetical',snippet+' '+normal[:350],re.I):hit['context_warning']='May describe a legal requirement, risk or hypothetical; individual reading required.'
   found.append(hit)
   if len(seen)>=2:break
 return found

def main():
 import argparse
 parser=argparse.ArgumentParser();parser.add_argument('--public-output-dir',default='docs/data');args=parser.parse_args();publicdir=ROOT/args.public_output_dir;publicdir.mkdir(parents=True,exist_ok=True)
 inv=[]
 for name,publisher in [('report-documents.json',None),('bega/documents.json','DC BEGA')]:
  data=json.loads((RAW/name).read_text())
  for r in data['reports']:inv.append((r,publisher or ('DC Auditor' if r.get('family')=='auditor' else 'DC OIG')))
 if (RAW/'bega/annual-supplement.json').exists():
  z=json.loads((RAW/'bega/annual-supplement.json').read_text());supp=z.get('reports',[]) if isinstance(z,dict) else z
  inv.extend((r,'DC BEGA') for r in supp)
 rows=[];unique={};categoryreports=Counter();categorypages=Counter();pagehashes=set();readpages=0
 for idx,(r,publisher) in enumerate(inv):
  if idx%200==0:print('Screening catalog record',idx,'of',len(inv),flush=True)
  row={'id':'triage-'+hashlib.sha256(r['url'].encode()).hexdigest()[:16],'title':r['title'],'catalog_date':r.get('date'),'publisher':publisher,'official_url':r['url'],'review_status':'Machine screened; individual review not established','documents':[],'evidence':[]}
  for d in r.get('documents',[]):
   if not d.get('raw_file') or not d.get('text_file') or not str(d['raw_file']).endswith('.pdf'):continue
   h=d.get('sha256') or hashlib.sha256((ROOT/d['raw_file']).read_bytes()).hexdigest()
   if h not in unique:
    evidence=[];pages=0;types=Counter()
    for page,t,kind,textpath in page_sources(d):
     pages+=1;types[kind]+=1
     for hit in hits(t):evidence.append(dict(hit,pdf_page=page,text_basis=kind,text_files=textpath))
    unique[h]={'pages_screened':pages,'text_basis_counts':dict(types),'evidence':evidence}
   doc=dict(unique[h]);ev=doc.pop('evidence');row['documents'].append(dict(doc,sha256=h,url=d['url'],raw_file=d['raw_file'],pdf_pages=d.get('pages')))
   for e in ev:row['evidence'].append(dict(e,source_url=d['url']+f'#page={e["pdf_page"]}',document_sha256=h,raw_file=d['raw_file']))
  row['categories']=sorted({e['category'] for e in row['evidence']});row['candidate_not_previously_prioritized_by_title']=not bool(KNOWN.search(r['title']))
  for c in row['categories']:categoryreports[c]+=1
  rows.append(row)
 for h,d in unique.items():
  for c,page in {(e['category'],e['pdf_page']) for e in d['evidence']}:categorypages[c]+=1
 counts={'catalog_records_screened':len(rows),'catalog_records_with_flags':sum(bool(r['categories']) for r in rows),'distinct_pdf_hashes_with_text':len(unique),'distinct_pdf_pages_with_text_screened':sum(d['pages_screened'] for d in unique.values()),'category_catalog_records':dict(categoryreports),'category_distinct_pdf_pages':dict(categorypages),'individual_manual_reviews_asserted':0}
 out={'updated_at':now(),'timezone':'America/New_York','scope':'Available native/OCR PDF text from OIG, DC Auditor and BEGA scoped publication attachments; OCR remains in progress.','status':'Machine screening only. A flag is a candidate passage, not a validated finding of misconduct.','counts':counts,'patterns':PATTERNS,'limitations':['TOC dot-leader lines and identifiable contents pages are excluded; some headings, quoted legal rules or response allegations may remain.','OCR can omit spaces or misrecognize words; negative screening does not establish absence. Some scanned bodies retain native headers; mixed-page OCR candidates are being processed separately.','Available OCR takes precedence for mixed image/text or detected garbled native pages; otherwise native text above60 nonspace characters is preferred. The defect heuristics can miss unreadable extraction.','Duplicate PDF hashes are screened once; evidence remains linked to every catalog entry that contains the document.','Catalog dates can be migration dates and are not verified report issuance years.','Individual review requires reading original findings, responses and later developments; none is asserted by this automated index.'],'reports':rows}
 write(ROOT/'.private/dc-history-triage.json',out)
 public={k:v for k,v in out.items() if k not in ['reports','patterns']};public['reproduce']='python3 scripts/dc_history_triage.py';write(publicdir/'dc-history-triage-coverage.json',public)
 labels={'procurement_splitting':'Purchase splitting / threshold language','undisclosed_relationship':'Relationship / disclosure language','questioned_or_improper_costs':'Questioned / improper cost language','recovery_request':'Recovery / credit language','noncompetitive_selection':'Noncompetitive selection language','agency_dispute':'Agency disagreement language'}
 screen=[]
 for r in rows:
  flags=[]
  for category in r['categories']:
   anchors=[];seen=set()
   evidence=sorted([e for e in r['evidence'] if e['category']==category],key=lambda e:(bool(e.get('context_warning')),e['text_basis']!='native',e['pdf_page']<3,-len(e['matched_text'])))
   for e in evidence:
    key=(e['document_sha256'],e['pdf_page'])
    if key in seen:continue
    seen.add(key);anchor={'pdf_page':e['pdf_page'],'url':e['source_url'],'text_basis':e['text_basis']}
    if e.get('context_warning'):anchor['context_warning']=e['context_warning']
    anchors.append(anchor)
    if len(anchors)>=3:break
   flags.append({'category':category,'label':labels[category],'page_anchors':anchors})
  screen.append({'id':r['id'],'official_url':r['official_url'],'title':r['title'],'catalog_date':r['catalog_date'],'publisher':r['publisher'],'review_status':'Text screen; not yet individually reviewed by this index','text_pages_screened':sum(d['pages_screened'] for d in r['documents']),'distinct_pdf_hashes_screened':len({d['sha256'] for d in r['documents']}),'flags':flags})
 write(publicdir/'dc-history-screen-map.json',{'updated_at':out['updated_at'],'timezone':'America/New_York','status':'Automated text screen; flags are candidate language, not validated findings. No source excerpts published.','counts':counts,'category_labels':labels,'limitations':out['limitations'],'reports':screen,'reproduce':'python3 scripts/dc_history_triage.py'})
 ranked=sorted([r for r in rows if r['evidence'] and r['candidate_not_previously_prioritized_by_title']],key=lambda r:(len(r['categories']),len({(e['document_sha256'],e['pdf_page']) for e in r['evidence']})),reverse=True)
 write(RAW/'triage-ranked-candidates.json',[{k:r[k] for k in ['title','catalog_date','publisher','official_url','categories','documents','evidence']} for r in ranked]);print(json.dumps(counts,indent=2));print('TOP CANDIDATES');print('\n'.join(f'{len(r["categories"])} categories {r["catalog_date"]} {r["title"]}' for r in ranked[:35]))
if __name__=='__main__':main()
