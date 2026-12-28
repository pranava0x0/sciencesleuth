#!/usr/bin/env python3
"""Paper-boundary-aware blind reconstruction. Solver never opens archive/answers.

Development: real1_27. Held-out evaluation: real2_56 and real3_39; previous
aggregate baseline scores were known, but their answer orders are not solver input.
Run `develop` then `score-dev`, choose frozen config, `holdout`, `score-heldout`.
"""
from pathlib import Path
import argparse,json,hashlib,time,zipfile
import numpy as np
from PIL import Image
from scipy.ndimage import median_filter,gaussian_filter1d
from shred_blind_reconstruct import input_images,assignment_path,mosaic,BASE,digest
OUT=BASE/'edge-repair';OUT.mkdir(parents=True,exist_ok=True)
CONFIGS=[dict(name=f'{kind}-s{shift}',kind=kind,shift=shift) for kind in ['ink','shape','mixed','multiscale'] for shift in [8,30]]
def features(image):
 g=image.astype(np.float32).mean(2)/255
 # Median across 31 rows suppresses individual glyphs while preserving the
 # slowly varying physical paper outline. Threshold follows each scan's tones.
 smooth=median_filter(g,size=(31,1),mode='nearest')
 background=float(np.percentile(g[:,[0,-1]],30));paper=float(np.percentile(g,90))
 threshold=background+.6*(paper-background)
 mask=smooth>threshold
 left=np.argmax(mask,axis=1);right=g.shape[1]-1-np.argmax(mask[:,::-1],axis=1)
 left=median_filter(left,size=9);right=median_filter(right,size=9)
 ys=np.arange(len(g));traces=[];details=[]
 for edge,direction in [(left,1),(right,-1)]:
  # Skip the boundary's shadow transition; use multiple depths, retaining
  # actual image values so cut glyphs are not mistaken for exterior mask.
  samples=np.stack([g[ys,np.clip(edge+direction*k,0,g.shape[1]-1)] for k in [2,3,4,5]],axis=1)
  ink=np.clip((paper-samples)/max(paper-background,.1),0,1)
  trace=ink.mean(1)
  signal=trace-gaussian_filter1d(trace,30)
  shape=gaussian_filter1d(edge.astype(float),5)
  shape=shape-gaussian_filter1d(shape,90)
  traces.append((signal,shape,ink))
  details.append(dict(background=background,paper=paper,threshold=threshold,median_border=float(np.median(edge))))
 return traces,details

def costs(images,config):
 fs=[features(im)[0] for im in images];n=len(images);cost=np.full((n,n),np.inf);offset=np.zeros((n,n),dtype=int)
 for i in range(n):
  ar,ash,am=fs[i][1]
  for j in range(n):
   if i==j:continue
   bl,bsh,bm=fs[j][0];best=(np.inf,0)
   for s in range(-config['shift'],config['shift']+1):
    # Fixed central common rows across all shifts avoids favoring small overlap.
    trim=60;aa=ar[trim:-trim];bb=bl[trim+s:len(bl)-trim+s]
    if config['kind']=='multiscale':
     # Compare near-cut and slightly deeper ink at two scales.
     v=float(np.mean((am[trim:-trim,:]-bm[trim+s:len(bl)-trim+s,:])**2))
     v+=.5*float(np.mean((gaussian_filter1d(aa,2)-gaussian_filter1d(bb,2))**2))
    else:
     v=float(np.mean((aa-bb)**2))
     if config['kind'] in ['shape','mixed']:
      a=ash[trim:-trim];b=bsh[trim+s:len(bl)-trim+s]
      sh=float(np.mean((a-b)**2))/(max(float(np.var(a)+np.var(b)),.05))
      v=sh if config['kind']=='shape' else v+.03*sh
    if v<best[0]:best=(v,s)
   cost[i,j],offset[i,j]=best
 return cost,offset

def solve(case,config):
 ids,ims=input_images(case);c,sh=costs(ims,config);order=assignment_path(c);out=OUT/config['name']/case;out.mkdir(parents=True,exist_ok=True)
 result=dict(case=case,config=config,created_utc=time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime()),solver_sha256=digest(Path(__file__)),input_sha256={s:digest(BASE/'inputs'/case/(s+'.png')) for s in ids},fragment_ids=ids,predicted_order=[ids[i] for i in order],predicted_successor={ids[a]:ids[b] for a,b in zip(order[:-1],order[1:])},independent_successor={ids[i]:ids[int(np.argmin(c[i]))] for i in range(len(ids))},edge_shift={ids[a]:int(sh[a,b]) for a,b in zip(order[:-1],order[1:])},boundary_diagnostics=[features(im)[1] for im in ims])
 (out/'prediction.json').write_text(json.dumps(result,indent=2)+'\n');np.savez_compressed(out/'costs.npz',cost=c,shift=sh)
 mosaic(ims,order,out/'reconstruction.jpg');print('PREDICTED',case,config['name'],flush=True)

def score(case,config):
 out=OUT/config['name']/case;p=out/'prediction.json';pred=json.loads(p.read_text())
 # This is the only function that reads the ground truth, always after loading
 # immutable saved predictions. The solve/features/cost functions cannot see it.
 with zipfile.ZipFile(BASE/'DocDataset.zip') as z:truth=z.read(f'DocDataset/stripes/{case}/order.txt').decode().split()
 assert set(truth)==set(pred['fragment_ids']);edges=list(zip(truth[:-1],truth[1:]));c=np.load(out/'costs.npz')['cost'];ids=pred['fragment_ids'];idx={s:i for i,s in enumerate(ids)}
 ranks=[int(np.where(np.argsort(c[idx[a]])==idx[b])[0][0])+1 for a,b in edges]
 r=dict(case=case,config=config['name'],correct=sum(pred['predicted_successor'].get(a)==b for a,b in edges),independent_correct=sum(pred['independent_successor'].get(a)==b for a,b in edges),total=len(edges),true_neighbor_top3=sum(r<=3 for r in ranks),true_neighbor_median_rank=float(np.median(ranks)),prediction_sha256=digest(p),truth_sha256=hashlib.sha256(' '.join(truth).encode()).hexdigest())
 (out/'score.json').write_text(json.dumps(r,indent=2)+'\n');return r

def main():
 p=argparse.ArgumentParser();p.add_argument('mode',choices=['develop','score-dev','freeze','holdout','score-heldout']);p.add_argument('--config',choices=[c['name'] for c in CONFIGS]);a=p.parse_args()
 if a.mode in ['develop','score-dev']:
  reports=[]
  for config in CONFIGS:
   if a.mode=='develop':solve('real1_27',config)
   else:reports.append(score('real1_27',config))
  if reports:print(json.dumps(reports,indent=2));(OUT/'development-scores.json').write_text(json.dumps(reports,indent=2)+'\n')
 else:
  f=OUT/'frozen.json'
  if a.mode=='freeze':
   if f.exists():raise SystemExit('Already frozen; refusing to overwrite')
   config=next(c for c in CONFIGS if c['name']==a.config)
   f.write_text(json.dumps(dict(config=config,solver_sha256=digest(Path(__file__)),frozen_utc=time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime()),development_case='real1_27',heldout_cases=['real2_56','real3_39'],prior_exposure='Only previous aggregate baseline scores known; no held-out answer order inspected.'),indent=2)+'\n')
  else:
   frozen=json.loads(f.read_text());assert digest(Path(__file__))==frozen['solver_sha256'],'Frozen solver changed';config=frozen['config']
   for case in frozen['heldout_cases']:
    if a.mode=='holdout':solve(case,config)
    else:print(json.dumps(score(case,config)),flush=True)
if __name__=='__main__':main()
