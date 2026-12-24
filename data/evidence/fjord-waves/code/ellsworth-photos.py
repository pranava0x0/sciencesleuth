import sys,re;sys.path.insert(0,'.')
import sentinel2 as s2,numpy as np,concurrent.futures as cf,json
la,lo,SZ=60.1634,-148.986,3000
MO=[(y,m) for y in range(2017,2023) for m in (7,8,9)]
S=[s for s in s2.scenes(la,lo,MO) if s2.date(s)<='20220913' and ('S2A' in s or 'S2B' in s)]
def q(sc):
  try:
    s=s2.band(sc,'SCL',la,lo,1800,40,s2.Resampling.nearest)[0];return float(np.isin(s,(4,5,6,7)).mean())
  except Exception: return 0
with cf.ThreadPoolExecutor(20) as e: Q=list(e.map(q,S))
P=[s for s,c in zip(S,Q) if c>.62];print(len(S),len(P),[s2.date(s) for s in P])
def g(sc):
  try: return s2.band(sc,'B08',la,lo,SZ,300,s2.Resampling.nearest)[0].astype('f4')
  except Exception: return None
with cf.ThreadPoolExecutor(12) as e: I=list(e.map(g,P))
K=[(s2.date(s),i) for s,i in zip(P,I) if i is not None and (i>0).mean()>.95]
np.savez_compressed('trk.npz',d=[k for k,_ in K],i=np.array([i for _,i in K]))
