import numpy as np
from scipy.ndimage import gaussian_filter as gf
z=np.load('trk.npz');D=list(z['d']);I=z['i']
def hp(a): a=np.log(np.clip(a,50,6000));b=a-gf(a,6);s=np.sqrt(gf(b*b,12))+1e-3;return b/s
H=[hp(a) for a in I]
def off(A,B,r,c,h=20,m=4):
  t=A[r-h:r+h,c-h:c+h];t=(t-t.mean())/t.std();R=np.zeros((2*m+1,2*m+1))
  for i in range(-m,m+1):
    for j in range(-m,m+1):
      u=B[r-h+i:r+h+i,c-h+j:c+h+j];R[i+m,j+m]=(t*(u-u.mean())/u.std()).mean()
  k=np.unravel_index(R.argmax(),R.shape)
  if not(0<k[0]<2*m and 0<k[1]<2*m): return None
  f=lambda a,b,c:(a-c)/(2*(a-2*b+c))
  return (k[1]-m+f(R[k[0],k[1]-1],R[k],R[k[0],k[1]+1]))*10,-(k[0]-m+f(R[k[0]-1,k[1]],R[k],R[k[0]+1,k[1]]))*10,R.max()
# frame 300x300 centre (150,150)=60.1634,-148.986; scar x 100..190,y130..330 of 360 in frame centred 60.165,-148.979 SZ1800
SL=[(150,150),(135,155),(165,155),(150,170),(170,175)];ST=[(60,150),(75,165),(60,170),(45,160),(90,150),(240,100),(250,130),(230,80)]
import itertools
def pair(a,b):
  s=[off(H[a],H[b],*p) for p in ST];s=[x for x in s if x and x[2]>.45]
  q=[off(H[a],H[b],*p) for p in SL];q=[x for x in q if x and x[2]>.35]
  if len(s)<3 or len(q)<2: return None
  m=np.median([x[:2] for x in s],0);sd=np.std([x[:2] for x in s],0);v=np.median([x[:2] for x in q],0)-m
  return v,sd,len(q),np.median([x[2] for x in q])
Y=lambda d:int(d[:4])+(int(d[4:6])-1)/12+int(d[6:])/365
from collections import defaultdict
G=defaultdict(list)
for a,b in itertools.combinations(range(len(D)),2):
  ya,yb=D[a][:4],D[b][:4]
  if ya==yb and ya!='2022': continue
  r=pair(a,b)
  if r: G[ya,yb].append((r[0][0],r[0][1],Y(D[b])-Y(D[a]),r[3],r[1].mean()))
for k in sorted(G):
  x=np.array(G[k]);print(k,len(x),'east %.1f north %.1f m (sd %.1f %.1f) dt %.2f corr %.2f stable-sd %.1f'%(np.median(x[:,0]),np.median(x[:,1]),x[:,0].std(),x[:,1].std(),np.median(x[:,2]),np.median(x[:,3]),np.median(x[:,4])))
a=I[D.index('20210829')];b=I[D.index('20220901')]
from PIL import Image,ImageDraw
W=[]
for im in (a,b):
  J=Image.fromarray(np.clip(im/16,0,255).astype('u1')).resize((900,900)).convert('RGB');d=ImageDraw.Draw(J)
  for P,c in((SL,(255,0,0)),(ST,(0,255,0))):
    for r,q in P: d.rectangle([(q-20)*3,(r-20)*3,(q+20)*3,(r+20)*3],outline=c)
  W.append(np.array(J))
Image.fromarray(np.hstack(W)).save('trk.png')
