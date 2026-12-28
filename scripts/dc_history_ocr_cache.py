"""Read page OCR across byte-identical PDF aliases; immutable sources retain identity.
One process gets a consistent first-read snapshot per hash. No OCR/source files mutated.
"""
import json
from functools import lru_cache
from pathlib import Path
from dc_history_acquire import ROOT,RAW

@lru_cache(maxsize=1)
def aliases():
 out={};records=[]
 for name in ['report-documents.json','bega/documents.json','bega/annual-supplement.json']:
  if (RAW/name).exists():records.extend(json.loads((RAW/name).read_text()).get('reports',[]))
 if (RAW/'legacy-oig/documents.json').exists():records.extend({'documents':[d]} for d in json.loads((RAW/'legacy-oig/documents.json').read_text())['documents'] if d['status'].startswith('downloaded'))
 for r in records:
  for d in r.get('documents',[]):
   if d.get('sha256') and d.get('raw_file','').endswith('.pdf'):out.setdefault(d['sha256'],set()).add(d['raw_file'])
 return out

@lru_cache(maxsize=None)
def _read(key,fallback):
 paths=set(aliases().get(key,set()));paths.add(fallback);ocr={};files=[]
 candidates=set()
 for raw in sorted(paths):
  p=ROOT/raw
  for f in [p.with_suffix('.ocr.json'),RAW/(p.stem+'.ocr.json'),p.with_suffix('.priority.ocr.json'),RAW/(p.stem+'.priority.ocr.json')]:
   if f.exists():candidates.add(f)
 for f in sorted(candidates,key=lambda p:('.priority.' in p.name,str(p))):
  z=json.loads(f.read_text())
  for page,value in z.items():
   text=value.get('text','') if isinstance(value,dict) else value
   if page not in ocr or text.strip():ocr[page]=text
  files.append(str(f.relative_to(ROOT)))
 return ocr,files

def read_ocr(d):return _read(d.get('sha256',''),d['raw_file'])
