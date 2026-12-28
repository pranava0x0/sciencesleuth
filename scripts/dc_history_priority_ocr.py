"""OCR selected physical PDF pages without altering native text or background caches."""
import argparse,os,json
os.environ['OMP_NUM_THREADS']='2'
import numpy as np,pypdfium2 as pdfium
from rapidocr_onnxruntime import RapidOCR
from dc_history_acquire import ROOT,write
p=argparse.ArgumentParser();p.add_argument('pdf');p.add_argument('pages',nargs='+',type=int);a=p.parse_args();path=ROOT/a.pdf;out=path.with_suffix('.priority.ocr.json');prior=json.loads(out.read_text()) if out.exists() else {};pdf=pdfium.PdfDocument(path);engine=RapidOCR(intra_op_num_threads=2,inter_op_num_threads=1)
for n in a.pages:
 if str(n-1) in prior:continue
 page=pdf[n-1];im=np.asarray(page.render(scale=1.8).to_pil().convert('RGB'));page.close();lines,_=engine(im);prior[str(n-1)]='\n'.join(x[1] for x in (lines or []));write(out,prior);print(n,prior[str(n-1)][:120],flush=True)
pdf.close()
