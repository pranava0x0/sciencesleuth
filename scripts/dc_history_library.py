"""Publish machine-indexed historical report catalog and precise acquisition/text coverage.
No report is labeled manually reviewed by this script. No raw procurement/support data
or report text is published. Distinguish catalog entries, document links and PDF hashes.
"""
import hashlib,json,re
from pathlib import Path
from dc_history_acquire import ROOT,RAW,write,now
from dc_history_text_quality import garbled_native
from dc_history_ocr_cache import read_ocr
MIXED_DOCS=json.loads((RAW/'mixed-image-pages.json').read_text()).get('documents',{}) if (RAW/'mixed-image-pages.json').exists() else {}

def document_coverage(d):
 path=ROOT/d['raw_file'];out={k:d[k] for k in ['url','sha256','bytes','pages','native_text_pages','source_note'] if k in d};native=[]
 if d.get('text_file') and (ROOT/d['text_file']).exists():native=json.loads((ROOT/d['text_file']).read_text())
 low=[i for i,s in enumerate(native) if len(re.sub(r'\s+','',s))<60];ocr,_=read_ocr(d);garbled=[i for i,s in enumerate(native) if garbled_native(s)]
 mixed=MIXED_DOCS.get(d['sha256'],{}).get('page_indices',[])
 attempted=[i for i in sorted(set(low+mixed+garbled)) if str(i) in ocr];remaining=[i for i in low if str(i) not in ocr]
 out.update(garbled_native_pages=len(garbled),garbled_native_pages_pending=sum(str(i) not in ocr for i in garbled),ocr_attempted_on_mixed_pages=sum(str(i) in ocr for i in mixed),mixed_native_image_pages=len(mixed),mixed_native_image_pages_pending=sum(str(i) not in ocr for i in mixed),total_ocr_candidate_pages_remaining=sum(str(i) not in ocr for i in set(low+mixed+garbled)),ocr_attempted_pages=len(attempted),ocr_pages_with_nonempty_text=sum(bool(ocr[str(i)].strip()) for i in attempted),low_native_text_pages_remaining=len(remaining),text_coverage_status='native extraction failed' if not native else 'native and OCR processed' if not remaining and not any(str(i) not in ocr for i in set(mixed+garbled)) else 'native processed; OCR pending')
 if d.get('extraction_error'):out['extraction_error']=d['extraction_error']
 return out

def main():
 catalog=json.loads((RAW/'report-catalogs.json').read_text());records=json.loads((RAW/'report-documents.json').read_text());docmap={r['url']:r for r in records['reports']};rows=[];unique={}
 for original in catalog['reports']:
  r=docmap.get(original['url'],original);date=r['date'];valid=bool(re.fullmatch(r'\d{4}-\d{2}-\d{2}',date)) and '1900'<=date[:4]<='2026';docs=[document_coverage(d) for d in r.get('documents',[])]
  for doc in docs:
   h=doc['sha256']
   if h not in unique:unique[h]=doc
   else:
    for key in ['pages','native_text_pages','ocr_attempted_pages','ocr_pages_with_nonempty_text','mixed_native_image_pages','garbled_native_pages']:unique[h][key]=max(unique[h].get(key,0),doc.get(key,0))
    unique[h]['low_native_text_pages_remaining']=min(unique[h].get('low_native_text_pages_remaining',0),doc['low_native_text_pages_remaining'])
  row={'id':'dc-h-'+hashlib.sha256(r['url'].encode()).hexdigest()[:16],'publisher':'DC Auditor' if r['family']=='auditor' else 'DC Office of the Inspector General','family':r['family'],'title':r['title'],'date':date,'year':int(date[:4]) if valid else None,'date_basis':'WordPress publication timestamp' if r['family']=='auditor' else 'OIG catalog date','invalid_date':not valid,'official_url':r['url'],'acquisition_status':r.get('status','not yet processed'),'documents':docs,'manual_review_status':'Not established; machine indexed'}
  row['title_years']=sorted({int(y) for y in re.findall(r'(?<!\d)(?:19|20)\d{2}(?!\d)',r['title'])})
  period=re.search(r'\b(?:fiscal\s+years?|FYs?\.?)\s*(?:ended\s+)?(?:[A-Za-z]+\s+\d{1,2},?\s*)?((?:19|20)\d{2}(?:\s*(?:and|through|to|[-–,/])\s*(?:19|20)\d{2})*)',r['title'],re.I)
  if period:row['report_period']={'text':period[0],'years':[int(y) for y in re.findall(r'(?:19|20)\d{2}',period[0])],'basis':'Explicit title text only; PDF cover/period not independently verified by indexing script.'}
  if r['family']!='auditor':row['date_note']='Catalog date may reflect migration or posting rather than report issuance; use explicit title period where present and consult PDF.'
  if not valid:
   row['date_warning']='Invalid catalog year retained verbatim; excluded from year filtering.'
   if (RAW/'invalid-date-report.json').exists():
    corrected=json.loads((RAW/'invalid-date-report.json').read_text())
    if corrected['url']==r['url'] and corrected.get('page_publication_date'):row['page_publication_date']=corrected['page_publication_date'];row['date_warning']+=' Report landing page separately displays '+corrected['page_publication_date']+'.'
  if r.get('document_errors'):row['document_gaps']=[{'url':g['url'],'error':g['error']} for g in r['document_errors']]
  if r.get('error'):row['acquisition_error']=r['error']
  rows.append(row)
 totaldocs=sum(len(r['documents']) for r in rows);stats={'catalog_entries':len(rows),'catalog_entries_with_downloaded_documents':sum(bool(r['documents']) for r in rows),'downloaded_document_links':totaldocs,'distinct_downloaded_document_urls':len({d['url'] for r in rows for d in r['documents']}),'distinct_pdf_sha256':len(unique),'pdf_pages_by_unique_hash':sum(d.get('pages',0) for d in unique.values()),'native_text_pages_by_unique_hash':sum(d.get('native_text_pages',0) for d in unique.values()),'ocr_attempted_pages_by_unique_hash':sum(d.get('ocr_attempted_pages',0) for d in unique.values()),'garbled_native_pages_by_unique_hash':sum(d.get('garbled_native_pages',0) for d in unique.values()),'garbled_native_pages_pending_by_unique_hash':sum(d.get('garbled_native_pages_pending',0) for d in unique.values()),'mixed_native_image_pages_by_unique_hash':sum(d.get('mixed_native_image_pages',0) for d in unique.values()),'mixed_native_image_pages_pending_by_unique_hash':sum(d.get('mixed_native_image_pages_pending',0) for d in unique.values()),'total_ocr_candidate_pages_remaining_by_unique_hash':sum(d.get('total_ocr_candidate_pages_remaining',0) for d in unique.values()),'low_native_text_pages_remaining_by_unique_hash':sum(d.get('low_native_text_pages_remaining',0) for d in unique.values()),'catalog_entries_with_document_gaps':sum(bool(r.get('document_gaps')) for r in rows),'catalog_entries_without_downloaded_documents':sum(not bool(r['documents']) for r in rows),'invalid_catalog_dates':sum(r['invalid_date'] for r in rows),'manually_reviewed_entries_asserted':0}
 out={'updated_at':now(),'timezone':'America/New_York','scope':'All report records returned by paginated live OIG catalogs and DC Auditor report API; machine acquisition and text coverage only.','counts':stats,'reports':sorted(rows,key=lambda r:(r['date'] if not r['invalid_date'] else '',r['title']),reverse=True),'limitations':['A catalog entry may link to multiple PDFs, including appendices, responses, press releases or summaries. Different links may contain the same PDF, so unique SHA-256 counts are reported separately.','Availability of text or completion of OCR does not establish manual review or validate the contents.','Catalog dates and WordPress timestamps may differ from PDF cover dates or report periods. OIG financial reports may carry2025–2026 migration dates despite older fiscal years in their titles. Year filtering uses catalog year, not report-period year. title_years records raw title mentions and can include project identifiers; report_period is populated only from explicit fiscal-year wording. One invalid year1010 record is retained and flagged.','Live catalogs do not establish completeness for historical reports no longer listed or available. This library includes OIG and DC Auditor only; BEGA and other offices are separate archive families, not included in this count.','Native and OCR counts overlap on mixed image/text pages and must not be added as disjoint coverage. Native text availability does not guarantee body text: scanned appendices can have native report headers. Mixed image/text pages are separately queued if the largest embedded image covers at least35 percent of a page with fewer than1200 native nonspace characters. This is a heuristic and can miss other image text.','Known garbled native extraction is separately queued when at least5 non-newline/tab control characters exceed1.5 percent of text or3 replacement characters appear. Other extraction defects can remain. OCR results are shared across byte-identical PDF hashes, preserving source URLs.','A native page is classified as having text at60 non-whitespace characters. Short text and intentionally blank pages can enter the OCR queue. OCR may be inaccurate.','Broken attachments and unresolved reports remain visible; successfully downloaded companion documents do not imply every attachment was acquired.'],'sources':[{'publisher':'DC Office of the Inspector General','url':'https://www.oig.dc.gov/oig-services/reports'},{'publisher':'DC Auditor','url':'https://dcauditor.org/wp-json/wp/v2/report?per_page=100&page=1'}],'reproduce':'python3 scripts/dc_history_library.py'}
 write(ROOT/'docs/data/dc-history-library.json',out);print(json.dumps(stats,indent=2))
if __name__=='__main__':main()
