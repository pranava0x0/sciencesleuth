"""Which satellite band best shows the ridge under water? Tests every clear scene against the ICESat-2 depth map.

For cells that are wet in that scene, 0-8 m deep and at least 90 m from dry sand or surf, on a 300 m grid:
rank correlation between brightness and seabed height (1 = brighter wherever shallower, 0 = no relation), and
the share of kilometre-wide strips along the bridge in which the crest is brighter than the sea on both sides."""
import glob,csv,json,collections,os,numpy as np
from scipy import ndimage as nd
from scipy.stats import spearmanr
from concurrent.futures import ProcessPoolExecutor as PP
from depth import load,X,Y,ROOT
Z=load();XX,YY=np.meshgrid(X,Y);col=(XX>330000)&(XX<355500)
NAME={'LM01':'Landsat 1','LM02':'Landsat 2','LM03':'Landsat 3','LT05':'Landsat 5','LE07':'Landsat 7','LC08':'Landsat 8','S2':'Sentinel-2'}
def block(a,ok,n=10):
    h,w=a.shape[0]//n*n,a.shape[1]//n*n
    k=ok[:h,:w].reshape(h//n,n,w//n,n);v=np.where(k,a[:h,:w].reshape(h//n,n,w//n,n),0)
    c=k.sum((1,3));return np.where(c>=n*n*.6,v.sum((1,3))/np.maximum(c,1),np.nan)
MID={x:YY[(col&(XX>=x)&(XX<x+1000))&(Z>-1)].mean() for x in range(330000,355000,1000)}
def one(f):
    rows=[];n=os.path.basename(f)[:-4];q=n.split('_');s=n[:2] if n[0]=='S' else n[:4];date=q[2] if s=='S2' else q[3]
    if s!='S2' and q[1] in('L1GS','L1GT'):return rows
    d=np.load(f);ir='swir' if 'swir' in d else 'nir';b=d[ir]-np.nanmedian(d[ir])
    if np.isnan(b).mean()>.01:return rows
    cloud=(b[(Z<-4)&col]>.02).mean()
    if cloud>.01:return rows
    wet=nd.maximum_filter((b>(.03 if ir=='nir' else .015)).astype('u1'),7)==0
    ok=wet&(Z<-0.3)&(Z>-8)&col;dz=block(Z,ok)
    for c in d.files:
        p=d[c];v=block(p,ok);g=np.isfinite(v)&np.isfinite(dz);r=spearmanr(v[g],dz[g])[0];hit=[]
        for x,mid in MID.items():
            j=slice(int((x-325000)/30),int((x-324000)/30));w,z,y,a=wet[:,j],Z[:,j],YY[:,j],p[:,j]
            top=w&(z>-2)&(z<-.3);sea=w&(z<-6);N,S=sea&(y>mid),sea&(y<=mid)
            if min(top.sum(),N.sum(),S.sum())<50:continue
            hit.append(np.median(a[top])>max(np.median(a[N]),np.median(a[S])))
        if hit:rows.append([date,NAME[s],c,round(float(r),2),round(100*np.mean(hit)),len(hit),int(g.sum()),round(100*float(cloud),2)])
    return rows
def main():
    with PP(8) as ex:rows=[r for x in ex.map(one,sorted(glob.glob('w/*.npz')),chunksize=4) for r in x]
    seen={};rows=[r for r in rows if seen.setdefault((r[0],r[1],r[2]),r) is r]      # one copy of each reprocessed scene
    out=os.path.join(ROOT,'docs/data/adams-bridge/sensor_depth.csv')
    with open(out,'w') as h:
        w=csv.writer(h);w.writerow('date,satellite,band,rank_correlation_with_depth,pct_strips_crest_brighter_than_both_seas,strips,cells,cloud_pct'.split(','));w.writerows(rows)
    C=collections.defaultdict(list)
    for r in rows:C[r[1],r[2]].append(r)
    q=lambda v:dict(scenes=len(v),rank_correlation=[round(float(f([x[3] for x in v])),2) for f in(np.median,min,max)],strips_seen_pct=[round(float(f([x[4] for x in v]))) for f in(np.median,min,max)])
    out=dict(first=min(r[0] for r in rows),last=max(r[0] for r in rows),scenes=len({(r[0],r[1]) for r in rows}),
      by_satellite_and_band={f'{a} {b}':q(v) for (a,b),v in sorted(C.items())},
      by_band={b:q([r for r in rows if r[2]==b]) for b in('blue','green','red','nir','swir')})
    json.dump(out,open(os.path.join(ROOT,'docs/data/adams-bridge/sensor_summary.json'),'w'),indent=1);print(json.dumps(out['by_band']),out['scenes'],out['first'],out['last'])
if __name__=='__main__':main()
