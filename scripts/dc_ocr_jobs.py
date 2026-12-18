"""Prepare local OCR jobs after dc_reports_extract.py; output path is argv[1]."""
import json,re,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];RAW=ROOT/'data/raw/new'
jobs=[];seen=set()
for r in json.loads((ROOT/'docs/data/dc-report-inventory.json').read_text())['reports']:
 path=RAW/r['raw_file'];out=path.with_suffix('.ocr.json');native=path.with_suffix('.pages.json')
 if path in seen:continue
 seen.add(path)
 pages=json.loads(native.read_text());done=json.loads(out.read_text()) if out.exists() else {}
 indices=[i for i,s in enumerate(pages) if len(re.sub(r'\s+','',s))<60 and str(i) not in done]
 if indices:jobs.append(dict(path=str(path),out=str(out),pages=indices))
Path(sys.argv[1]).write_text(json.dumps(jobs));print(len(jobs),'documents;',sum(len(j['pages']) for j in jobs),'pages')
