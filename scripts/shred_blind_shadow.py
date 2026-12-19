"""Exploratory shadow-normalized edge solver with leave-one-puzzle-out selection.

This follows the frozen heldout failure. Aggregate earlier scores were known.
It is exploratory cross-validation, not another untouched validation set.
All candidate predictions are saved without opening answers; a separate mode
selects shape weights on the OTHER two puzzles for each held-out puzzle.
"""
from pathlib import Path
import json,argparse,time,zipfile,hashlib
import numpy as np
from scipy.ndimage import median_filter,gaussian_filter1d
from shred_blind_reconstruct import input_images,assignment_path,mosaic,BASE,digest
OUT=BASE/'shadow-cv';CASES=['real1_27','real2_56','real3_39'];WEIGHTS=[0,.025,.05,.1,.25]
def features(image):
 g=image.astype(np.float32).mean(2)/255;bg=median_filter(g,size=(41,1),mode='nearest')
 floor=float(np.percentile(g[:,[0,-1]],30));paper=float(np.percentile(g,90));mask=bg>floor+.65*(paper-floor)
 l=median_filter(np.argmax(mask,axis=1),size=9);r=median_filter(g.shape[1]-1-np.argmax(mask[:,::-1],axis=1),size=9)
 ys=np.arange(len(g));ink=[];shapes=[]
 for edge,d in [(l,1),(r,-1)]:
  xs=np.stack([np.clip(edge+d*k,0,g.shape[1]-1) for k in [0,1,2]],axis=1)
  ink.append(np.maximum(0,bg[ys[:,None],xs]-g[ys[:,None],xs]).mean(1))
  z=gaussian_filter1d(edge.astype(float),5);shapes.append(z-gaussian_filter1d(z,90))
 return ink,shapes

def norm(a):return a/np.maximum(np.linalg.norm(a,axis=1,keepdims=True),1e-10)
def solve(case):
 ids,ims=input_images(case);f=[features(im) for im in ims];height=len(f[0][0][0]);trim=60
 ir=np.array([x[0][1][trim:-trim] for x in f]);sr=np.array([x[1][1][trim:-trim] for x in f]);irn=norm(ir)
 allcost={w:np.full((len(ids),len(ids)),np.inf) for w in WEIGHTS}
 for shift in range(-8,9):
  il=np.array([x[0][0][trim+shift:height-trim+shift] for x in f]);sl=np.array([x[1][0][trim+shift:height-trim+shift] for x in f]);iln=norm(il)
  inkcost=np.clip(1-irn@iln.T,0,2)
  shape=(np.sum(sr**2,axis=1)[:,None]+np.sum(sl**2,axis=1)[None,:]-2*sr@sl.T)/np.maximum(np.sum(sr**2,axis=1)[:,None]+np.sum(sl**2,axis=1)[None,:],.05*(height-2*trim))
  for w in WEIGHTS:allcost[w]=np.minimum(allcost[w],inkcost+w*shape)
 for w,cost in allcost.items():
  np.fill_diagonal(cost,np.inf);order=assignment_path(cost);out=OUT/f'w{w}'/case;out.mkdir(parents=True,exist_ok=True)
  pred=dict(case=case,weight=w,created_utc=time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime()),solver_sha256=digest(Path(__file__)),predicted_order=[ids[i] for i in order],input_sha256={s:digest(BASE/'inputs'/case/(s+'.png')) for s in ids})
  (out/'prediction.json').write_text(json.dumps(pred,indent=2)+'\n');np.save(out/'cost.npy',cost);mosaic(ims,order,out/'reconstruction.jpg')
 print('PREDICTED',case,flush=True)
def score():
 # Load all saved predictions first, then open answer keys only in this mode.
 predictions={(case,w):json.loads((OUT/f'w{w}'/case/'prediction.json').read_text()) for case in CASES for w in WEIGHTS}
 with zipfile.ZipFile(BASE/'DocDataset.zip') as z:truths={case:z.read(f'DocDataset/stripes/{case}/order.txt').decode().split() for case in CASES}
 scores={}
 for (case,w),p in predictions.items():
  truth=truths[case];order=p['predicted_order'];assert set(order)==set(truth);actual=set(zip(truth[:-1],truth[1:]));n=len(actual&set(zip(order[:-1],order[1:])))
  scores[case,w]=dict(correct=n,total=len(actual),rate=n/len(actual),prediction_sha256=digest(OUT/f'w{w}'/case/'prediction.json'))
 cv=[]
 for test in CASES:
  training=[x for x in CASES if x!=test]
  selected=max(WEIGHTS,key=lambda w:(sum(scores[c,w]['rate'] for c in training)/len(training),-w))
  cv.append(dict(test_case=test,training_cases=training,selected_weight=selected,training_mean_rate=sum(scores[c,selected]['rate'] for c in training)/len(training),**scores[test,selected]))
 result=dict(protocol='Exploratory leave-one-puzzle-out; each weight selected only on other two puzzles. No claim of a new untouched test after previous aggregate exposure.',solver_sha256=digest(Path(__file__)),folds=cv,all_grid_scores=[dict(case=c,weight=w,**scores[c,w]) for c in CASES for w in WEIGHTS])
 (OUT/'crossvalidation.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result,indent=2))
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('mode',choices=['predict','score']);a=p.parse_args()
 if a.mode=='predict':
  for c in CASES:solve(c)
 else:score()
