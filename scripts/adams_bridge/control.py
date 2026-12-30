"""Controls: (1) one 60 m near-infrared yardstick for all sensors 1972-2026; (2) scene-to-scene overlap against time gap,
using overlap/min(area) so that a higher tide (a smaller subset of the same island) does not count as movement."""
import sys;sys.argv=['x','.06']
import io,contextlib
with contextlib.redirect_stdout(io.StringIO()): exec(open('measure.py').read())
import datetime as dt
K=[]
print('60 m NIR yardstick: date area_ha islands')
nir=[]
for y,g in sorted(good.items()):
    for n,b,m,mss in g:
        d=date('g/'+n+'.npz');z=np.load('g/'+n+'.npz')['nir']
        q=z[:H//2*2,:Wd//2*2].reshape(H//2,2,Wd//2,2).mean((1,3));m2=np.repeat(np.repeat(q>.10,2,0),2,1)
        m2=np.pad(m2,((0,H-m2.shape[0]),(0,Wd-m2.shape[1])))
        land=(m2&Z).sum()*.09
        o,im,_,_=islands(m2);nir.append((d,n[:4],round(sum(a for a,_,_ in o)),len(o),round(land)))
        if not mss:K.append((dt.date(int(d[:4]),int(d[4:6]),int(d[6:])),islands(m)[1],n))
with open('nir60.csv','w') as h:
    w=csv.writer(h);w.writerow('date,sensor,islands_area_ha,islands,all_land_in_zone_ha'.split(','));w.writerows(nir)
dec={}
for a in nir:
    k='1972-80' if a[0]<'1981' else '1988' if a[0]<'1990' else '1994-97' if a[0]<'1999' else '2000-04' if a[0]<'2005' else '2006-11' if a[0]<'2012' else '2013-16' if a[0]<'2017' else '2017-20' if a[0]<'2021' else '2021-23' if a[0]<'2024' else '2024-26'
    dec.setdefault(k,[]).append(a)
for k,v in dec.items():
    A=[x[4] for x in v];I=[x[2] for x in v];N=[x[3] for x in v];print(k,'n',len(v),'all land median',np.median(A),(min(A),max(A)),'islands area',np.median(I),(min(I),max(I)),'count',np.median(N),(min(N),max(N)))
print('1988:',[x for x in nir if x[0][:4] in('1988','1975','1976','1977','1978')])
P=[]
for i,(d,A,n) in enumerate(K):
    for e,Bm,k in K[i+1:]:
        P.append((abs((e-d).days),(A&Bm).sum()/min(A.sum(),Bm.sum())))
P=np.array(P)
with open('overlap_by_gap.csv','w') as h:
    w=csv.writer(h);w.writerow(['gap_from_days','gap_to_days','pairs','median_overlap','p10','p90'])
    for lo,hi in((1,16),(17,45),(46,120),(121,250),(300,430),(431,800),(801,1500),(1501,2600),(2601,4500),(4501,7500),(7501,11000),(11001,15000)):
        v=P[(P[:,0]>=lo)&(P[:,0]<=hi),1]
        if len(v):r=[lo,hi,len(v),*np.round([np.median(v),*np.percentile(v,[10,90])],2)];w.writerow(r);print(r)
# spit tip, median per year
t={}
for r in rows:
    if r[2]=='SWIR' and 327000<r[6]<331000:t.setdefault(r[0][:4],[]).append(r[6])
print('tip',{k:(int(np.median(v)),len(v)) for k,v in t.items()})
