"""Illustrative C1 native pixels, not an additional selected trial."""
from pathlib import Path
import json,numpy as np
from PIL import Image
import matplotlib;matplotlib.use('Agg')
import matplotlib.pyplot as plt
from shred_met_texture import load,turn
B=Path(__file__).resolve().parents[1]/'data/raw/new/shred-met/native/same-pose'
f=json.loads((B/'freeze.json').read_text());a=json.loads((B/'assessment.json').read_text());rows=[r for r in a['records'] if r['target_pair_index']==0];best=max(rows[1:],key=lambda r:r['variants']['physical-scale-matched']['fiber_combined_correlation'] if r['variants']['physical-scale-matched']['fiber_combined_correlation'] is not None else -2);fig,axs=plt.subplots(1,2,figsize=(10,5))
for ax,r in zip(axs,[rows[0],best]):
 p=f['records'][r['pilot_record_index']];ar=turn(load(B/p['transforms'][0]['output']),p['native_pose']['angle_degrees']);br=load(B/p['transforms'][1]['output']);x,y=np.round(p['native_pose']['translation_xy']).astype(int);lo=np.array([min(0,x)-10,min(0,y)-10]);hi=np.array([max(br.shape[1],x+ar.shape[1])+10,max(br.shape[0],y+ar.shape[0])+10]);out=np.ones((*tuple((hi-lo)[::-1]),3),np.uint8)*237;occ=np.zeros(out.shape[:2],bool);ov=occ.copy()
 for im,offset in [(br,-lo),(ar,np.array([x,y])-lo)]:
  xx,yy=offset;m=im[:,:,3]>127;cut=out[yy:yy+im.shape[0],xx:xx+im.shape[1]];old=occ[yy:yy+im.shape[0],xx:xx+im.shape[1]];ov[yy:yy+im.shape[0],xx:xx+im.shape[1]]|=old&m;cut[m]=im[:,:,:3][m];old|=m
 out[ov]=[210,65,70];ax.imshow(out);ax.axis('off');ax.set_title(('C1 unverified candidate' if r['role'].startswith('unconfirmed') else 'Strongest primary-fiber comparison')+'\n'+', '.join(k+f': {v["fiber_combined_correlation"]:+.3f}' for k,v in r['variants'].items()),fontsize=9)
fig.suptitle('C1: modest same-pose fiber support remains unverified',fontsize=12);fig.text(.01,.01,'Met original pixels, CC0; crops/masks/rotation/rescaling only. Display translation rounded≤0.5px. Gray unknown; red overlap. No words restored.',fontsize=8);fig.tight_layout(rect=(0,.05,1,.94));fig.savefig(B/'public-result/candidate-C1.png',dpi=160)
