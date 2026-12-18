"""Local OCR for PDF pages without extractable text. Requires rapidocr_onnxruntime."""
import json,sys,os
os.environ['OMP_NUM_THREADS']='2'
from pathlib import Path
import numpy as np
import pypdfium2 as pdfium
from rapidocr_onnxruntime import RapidOCR
engine=RapidOCR(intra_op_num_threads=2,inter_op_num_threads=1)
jobs=json.loads(Path(sys.argv[1]).read_text())
for j,job in enumerate(jobs):
 out=Path(job['out'])
 result=json.loads(out.read_text()) if out.exists() else {}
 if all(str(i) in result for i in job['pages']):continue
 doc=pdfium.PdfDocument(job['path'])
 for i in job['pages']:
  if str(i) in result:continue
  page=doc[i];im=page.render(scale=1.6).to_pil().convert('RGB');a=np.asarray(im);page.close()
  # Empty separators do not need recognition.
  if np.mean(np.min(a,axis=2)<200)<0.00015:result[str(i)]='';continue
  lines,_=engine(a);result[str(i)]='\n'.join(x[1] for x in (lines or []))
 out.write_text(json.dumps(result));doc.close();print(j+1,'/',len(jobs),'pages',len(job['pages']),flush=True)
