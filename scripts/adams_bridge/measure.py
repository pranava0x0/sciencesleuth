"""Island count, area, gaps, persistence for Adam's Bridge from grids made by extract.py."""
from win import *
import glob,csv,sys
from scipy import ndimage as nd
from PIL import Image,ImageDraw
W0,S0,E0,N0=WIN;R=30
H,Wd=int((N0-S0)/R),int((E0-W0)/R)
X=W0+R*(np.arange(Wd)+.5);Y=N0-R*(np.arange(H)+.5);XX,YY=np.meshgrid(X,Y)
# rough centre line of the chain (read off a 2026 image), buffer 2.2 km; zone between fixed eastings
L=np.array([(329600,1011900),(334300,1009600),(337700,1006300),(341500,1005000),(344600,1003600),(348000,1002900),(351300,1003000),(355900,1003900)],float)
yl=np.interp(X,L[:,0],L[:,1]);near=abs(YY-yl[None])<2200
Z=near&(XX>328300)&(XX<355800)
def date(f):
    n=os.path.basename(f)[:-4];p=n.split('_');return p[2] if n[:2]=='S2' else p[3]
other=~near&~((XX>355000)&(YY<1008500))&~((XX<330000)&(YY>1010500))   # open sea: used to detect cloud
T=float(sys.argv[1]) if len(sys.argv)>1 else .06
ST8=np.ones((3,3))
def islands(m):
    lab,n=nd.label(m,ST8)
    edge=set(lab[0])|set(lab[:,0])|set(lab[:,-1])  # tied to Rameswaram spit or Mannar = not an island
    sz=nd.sum(m,lab,range(1,n+1));keep=[i+1 for i in range(n) if (i+1) not in edge and sz[i]>=3]  # >=0.27 ha
    out=[];im=np.zeros_like(m)
    for i in keep:
        q=lab==i
        if Z[q].mean()>.5: out.append((q.sum()*R*R/1e4,XX[q].mean(),YY[q].mean()));im|=q
    ed=np.isin(lab,[e for e in edge if e])
    w=XX[ed&(XX<340000)];e=XX[ed&(XX>340000)&(YY<1005500)]
    return out,im,(w.max() if len(w) else np.nan),(e.min() if len(e) else np.nan)
good={};rows=[];seen=set()
for f in sorted(glob.glob('g/*.npz'),key=date):
    n=os.path.basename(f)[:-4]
    z=np.load(f);mss='swir' not in z;b=z['nir'] if mss else z['swir']
    noise=1.48*np.median(abs(b));cl=(b[other]>.03 if not mss else b[other]>.08).mean()
    if n[5:9]=='L1GS' or n[5:9]=='L1GT' or noise>(.012 if mss else .006) or cl>(.004 if mss else .002):continue
    k=(date(f),n[:2]=='S2')
    if k in seen:continue      # reprocessed copy of the same overpass
    seen.add(k)
    m=b>(.10 if mss else T)
    o,im,tw,te=islands(m)
    rows.append([date(f),n[:4],'MSS-NIR' if mss else 'SWIR',len(o),round(sum(a for a,_,_ in o),1),round(max([a for a,_,_ in o] or [0]),1),round(tw),round(te) if te==te else '',round(100*cl,3)])
    good.setdefault(date(f)[:4],[]).append((n,b,m,mss))
with open(f'scenes_T{T}.csv','w') as h:
    w=csv.writer(h);w.writerow('date,sensor,band,islands,area_ha,largest_ha,rameswaram_spit_tip_E,mannar_spit_tip_E,cloud_pct'.split(','));w.writerows(rows)
yr=[];C={}
for y,g in sorted(good.items()):
    g2=[q for q in g if not q[3]] or g
    F=np.mean([q[2] for q in g2],0);m=F>=.5
    o,im,tw,te=islands(m);C[y]=(F,m,im)
    ar=[r[4] for r in rows if r[0][:4]==y];c=[r[3] for r in rows if r[0][:4]==y]
    # widest stretches of the chain with no land: project on easting
    col=(m&near).any(0);xs=X[(X>328300)&(X<355800)];cc=col[(X>328300)&(X<355800)]
    lab,k=nd.label(~cc);gp=sorted([((lab==i).sum()*R,int(xs[lab==i].mean())) for i in range(1,k+1)],reverse=True)
    yr.append([y,'+'.join(sorted({q[0][:4] for q in g2})),len(g2),len(o),round(sum(a for a,_,_ in o),1),min(c),max(c),min(ar),max(ar),round(tw),round(te) if te==te else '',sum(1 for a in gp if a[0]>=200),gp[0][0],gp[0][1],round(100*cc.mean())])
hd='year,sensors,scenes,islands,area_ha,min_n,max_n,min_area,max_area,rameswaram_tip_E,mannar_tip_E,gaps_ge200m,widest_gap_m,widest_gap_E,pct_of_length_with_land'.split(',')
with open(f'years_T{T}.csv','w') as h:
    w=csv.writer(h);w.writerow(hd);w.writerows(yr)
print(','.join(hd));[print(*r) for r in yr]
# persistence: share of island land in year A that is land (any) in year B
ys=[y for y in C if int(y)>=1988 and yr[[r[0] for r in yr].index(y)][2]>=2]
pe=[]
for i,a in enumerate(ys):
    for b in ys[i+1:]:
        A=C[a][2];Bm=C[b][1]
        pe.append((int(b)-int(a),a,b,(A&Bm).sum()/A.sum(),Bm[Z].mean()))
print('chance overlap',np.mean([p[4] for p in pe]))
for lo,hi in((1,1),(2,2),(3,4),(5,7),(8,12),(13,20),(21,30),(31,40)):
    v=[p[3] for p in pe if lo<=p[0]<=hi]
    if v:print(f'lag {lo}-{hi}y n={len(v)} median still land {np.median(v):.2f} range {min(v):.2f}-{max(v):.2f}')
np.savez_compressed('comp.npz',**{y:C[y][0].astype('f4') for y in C})
sel=[y for y in ('1976','1988','1996','2001','2006','2010','2014','2018','2022','2026') if y in C]
P=[]
for y in sel:
    im=Image.fromarray((np.clip(C[y][0],0,1)*255).astype('u1'));ImageDraw.Draw(im).text((560,120),y,fill=255);P.append(np.array(im)[100:460])
Image.fromarray(np.vstack(P)).save('m2.png')
