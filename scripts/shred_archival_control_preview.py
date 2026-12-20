"""Manual positive-control calibration preview; not an automated recovery result.

Uses only original source pixels and ruler-derived approximate common scale.
The placement grid is exploratory; it is not target data or a historical claim.
"""
from pathlib import Path
import numpy as np
from PIL import Image
from scipy.ndimage import zoom
import matplotlib;matplotlib.use('Agg')
import matplotlib.pyplot as plt
from shred_archival_geometry import BASE,OUT,mask
ai='MS-TS-AS-00146-00092';bi='MS-TS-NS-00324-00111'
ap=BASE/'fragments'/ai/'1r.jpg';bp=BASE/'fragments'/bi/'1v.jpg'
a=np.asarray(Image.open(ap));am=mask(ap);ys,xs=np.where(am);a=a[ys.min():ys.max()+1,xs.min():xs.max()+1];am=am[ys.min():ys.max()+1,xs.min():xs.max()+1]
scale=1.418/(7284/2000);a=np.asarray(Image.fromarray(a).resize((round(a.shape[1]*scale),round(a.shape[0]*scale)),Image.Resampling.LANCZOS))[::-1,::-1];am=zoom(am.astype(float),scale,order=0)[::-1,::-1]>.5
b=np.asarray(Image.open(bp));bm=mask(bp)
fig,axs=plt.subplots(2,3,figsize=(15,10))
for ax,(x,y) in zip(axs.ravel(),[(430,1660),(450,1660),(470,1660),(430,1700),(450,1700),(470,1700)]):
 canvas=np.ones((2150,1200,3),np.uint8)*245;bc=canvas[:b.shape[0],:b.shape[1]];bc[bm]=b[bm]
 cut=canvas[y:y+a.shape[0],x:x+a.shape[1]];cut[am]=a[am]
 ax.imshow(canvas);ax.set_xlim(250,1150);ax.set_ylim(2100,1450);ax.set_title(f'Manual control grid x={x}, y={y}');ax.axis('off')
fig.suptitle('Exploratory calibration only: AS146.92r rotated180° beside NS324.111v — source pixels');fig.tight_layout();fig.savefig(OUT/'manual-control-grid.png',dpi=150)
