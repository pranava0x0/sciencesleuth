import csv,sys,os,random,json,re,math;sys.path.insert(0,'.')
import sentinel2 as s2,numpy as np,concurrent.futures as cf
from PIL import Image
P=[(int(r['slope']),float(r['lat']),float(r['lon'])) for r in csv.DictReader(open('../slopes.csv'))]
C=[(901,61.0650,-148.4405),(902,59.9060,-149.8300),(903,57.852,-133.100),(904,50.952,-124.612),(905,72.81,-26.95)]
Y={901:(2023,2025),902:(2023,2025),903:(2023,2026),904:(2019,2021),905:(2022,2024)}
SZ=2600
def lst(t):
  z,b,s,y,m=t;return s2.ls(f'sentinel-s2-l2a-cogs/{z}/{b}/{s}/{y}/{m}/')
import functools
lst=functools.lru_cache(None)(lst)
def ok(sc,la,lo):
  try:
    s=s2.band(sc,'SCL',la,lo,SZ,60,s2.Resampling.nearest)[0]
    return float(np.isin(s,(4,5,6,7,2)).mean())-float((s==11).mean())*.3-float((s==0).mean())
  except Exception: return -9
def best(la,lo,y):
  m=s2.M.toMGRS(la,lo,MGRSPrecision=0);z,b,s=int(m[:-3]),m[-3],m[-2:]
  S=[x for mo in (7,8,9) for x in lst((z,b,s,y,mo)) if re.search(r'_\d{8}_',x)]
  if not S: return None
  Q=sorted(((ok(x,la,lo),x) for x in S),reverse=True);return Q[0]
def one(p):
  k,la,lo=p;f=f'c/{k}.npz'
  if os.path.exists(f): return
  y0,y1=Y.get(k,(2021,2026));o=[];D=[]
  try:
    for y in (y0,y1):
      b=best(la,lo,y)
      if b is None or b[0]<.4:
        b2=best(la,lo,y+(1 if y==y0 and k<900 and False else -1)); b=max([x for x in (b,b2) if x],default=None)
      if b is None: D.append(None);o.append(np.zeros((300,300,3),'u1'));continue
      o.append(s2.band(b[1],'TCI',la,lo,SZ,300).transpose(1,2,0));D.append((s2.date(b[1]),round(b[0],2)))
    np.savez_compressed(f,a=o[0],b=o[1],d=json.dumps(D))
  except Exception as e: print(k,e,flush=True)
if __name__=='__main__':
  os.makedirs('c',exist_ok=True);L=C+P;print(len(P))
  with cf.ThreadPoolExecutor(24) as e: list(e.map(one,L))
  print('done',len(os.listdir('c')))
