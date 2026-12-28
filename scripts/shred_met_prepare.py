"""Extract source-pixel papyrus patches before any join search.

Masks are segmentation estimates, not a forensic chain-of-custody claim.
No source mounting coordinates enter the solver. Random labels fixed in advance.
"""
from pathlib import Path
import json,hashlib,datetime
import numpy as np
from PIL import Image
from scipy.ndimage import binary_closing,binary_fill_holes,label,binary_opening
import matplotlib;matplotlib.use('Agg')
import matplotlib.pyplot as plt
ROOT=Path(__file__).resolve().parents[1];BASE=ROOT/'data/raw/new/shred-met';OUT=BASE/'prepared';OUT.mkdir(exist_ok=True)
SOURCES={'meketre':'565440-1217094.jpg','lisht9':'546511-1213723.jpg','lisht7':'546512-1213726.jpg'}
def brown(im):
 r,g,b=np.asarray(im).astype(float).transpose(2,0,1);return ((r-b>25)&(g-b>8)&(b<200)&(r-g>3)) | (((r+g+b)/3<125)&(r>=g-5))
def main():
 records=[];fig,axs=plt.subplots(3,1,figsize=(15,24))
 for ax,(name,file) in zip(axs,SOURCES.items()):
  p=BASE/file;im=np.asarray(Image.open(p).convert('RGB'));m=binary_closing(brown(im),iterations=1);lab,n=label(m);stats=[]
  for k in range(1,n+1):
   yy,xx=np.where(lab==k)
   if len(xx)>=500:stats.append(dict(component=k,area=len(xx),box=[int(xx.min()),int(yy.min()),int(xx.max()+1),int(yy.max()+1)]))
  stats.sort(key=lambda r:(r['box'][1]//180,r['box'][0]));ax.imshow(im);ax.axis('off');ax.set_title(f'{name}: {len(stats)} connected source patches (not yet declared physical pieces)')
  for i,r in enumerate(stats):
   x0,y0,x1,y1=r['box'];ax.text(x0,y0,str(i),color='blue',fontsize=15,bbox=dict(facecolor='white',alpha=.8,pad=1));ax.plot([x0,x1,x1,x0,x0],[y0,y0,y1,y1,y0],color='red',lw=.7)
  records.append(dict(source=name,file=file,sha256=hashlib.sha256(p.read_bytes()).hexdigest(),mask_rule='brown r-b>25,g-b>8,b<200,r-g>3 OR dark mean<125,r>=g-5; close1; components area>=500px',components=stats))
 fig.tight_layout();fig.savefig(OUT/'component-audit.png',dpi=100);plt.close(fig);(OUT/'component-audit.json').write_text(json.dumps(dict(created_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),records=records),indent=2)+'\n');print([(r['source'],len(r['components'])) for r in records])
if __name__=='__main__':main()
