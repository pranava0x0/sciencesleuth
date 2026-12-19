"""Independent PDF coordinate extraction and scalar statistic verification."""
import csv,json,re,statistics,math,datetime
from pathlib import Path
import fitz
ROOT=Path(__file__).resolve().parents[1];RAW=ROOT/'rawdata/raw/new/environment/potomac2026'
doc=fitz.open(RAW/'ecoli-through-sept10.pdf');checks=[]
for page_num,page in enumerate(doc):
 if page_num>=27:continue
 words=page.get_text('words');dates=[w for w in words if re.fullmatch(r'\d{1,2}/\d{1,2}/(?:2026|26)',w[4])];ncols=6 if page_num<2 else 8 if page_num<4 else 10;index=2 if page_num<2 else 4 if page_num<4 else 6
 def row(w):
  cy=(w[1]+w[3])/2
  return sorted([v for v in words if v[0]>w[2] and abs((v[1]+v[3])/2-cy)<2 and re.fullmatch(r'[<>]?\d[\d,]*(?:\.\d+)?',v[4])],key=lambda v:v[0])
 complete=[row(w) for w in dates if len(row(w))==ncols]
 if not complete:continue
 xpos=statistics.median((w[index][0]+w[index][2])/2 for w in complete)
 for w in dates:
  rr=row(w)
  if not rr:continue
  value=min(rr,key=lambda v:abs((v[0]+v[2])/2-xpos))
  if abs((value[0]+value[2])/2-xpos)>25:continue
  date=datetime.datetime.strptime(w[4],'%m/%d/%Y' if len(w[4].split('/')[-1])==4 else '%m/%d/%y').date().isoformat()
  checks.append(dict(date=date,page=page_num+1,value=value[4]))
qc=json.loads((RAW/'fletcher-source-qc.json').read_text());results=[]
for item in qc:
 values=[x['value'] for x in checks if x['date']==item['date'] and x['page'] in item['pdf_pages']]
 results.append(dict(date=item['date'],word_coordinate_values=values,native_text_values=item['pdf_values'],agrees=sorted(set(values))==sorted(item['pdf_values'])))
assert all(x['agrees'] for x in results),[x for x in results if not x['agrees']]
with (RAW/'fletcher-paired-eligible.csv').open() as f:rows=list(csv.DictReader(f))
logs=[math.log10((float(r['dc_water'])+1)/(float(r['doee_hosted'])+1)) for r in rows]
stat=json.loads((RAW/'paired-program-result.json').read_text());independent=10**statistics.median(logs);assert abs(independent-stat['measurements']['all']['median_ratio'])<1e-12
out=dict(pdf_rows_checked=len(results),all_coordinate_extractions_agree=True,independent_median_ratio=independent,eligible_pairs=len(rows),fraction_over_factor_two=sum(abs(x)>math.log10(2) for x in logs)/len(logs),checks=results)
(RAW/'paired-program-independent-validation.json').write_text(json.dumps(out,indent=2)+'\n');print({k:v for k,v in out.items() if k!='checks'})
