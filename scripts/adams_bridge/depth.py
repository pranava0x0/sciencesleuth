"""From the open ICESat-2 depth map (30 m copy): crest depth, volume above 8 m, and how far the sea must fall for a dry walk.

Depth map: Dandabathula and others 2024, doi 10.6084/m9.figshare.26003968 (CC0). Stated error 0.2 to 0.8 m."""
import os,csv,json,numpy as np
from scipy import ndimage as nd
ROOT=os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
W0,S0,E0,N0=325000,994000,361000,1022000;R=30
def load():
    a=np.load(os.path.join(ROOT,'data/evidence/adams-bridge/dbem30.npz'))['dm'].astype(float)/10
    a[a==-12.8]=np.nan;return a
H,Wd=933,1200;X=W0+R*(np.arange(Wd)+.5);Y=N0-R*(np.arange(H)+.5)
def rc(x,y):return int((N0-y)/R),int((x-W0)/R)
def linked(z,lev,a,b):
    lab,_=nd.label(z>=lev,np.ones((3,3)));return lab[a]==lab[b]!=0
def main():
    z=load();XX,YY=np.meshgrid(X,Y)
    # the two shores: highest 30 m cell on the Rameswaram spit and on Mannar island inside the window
    w=np.where((XX<329300)&(YY>1011500),z,-99);e=np.where((XX>357500)&(YY>1003500)&(YY<1010500),z,-99)
    a=np.unravel_index(w.argmax(),z.shape);b=np.unravel_index(e.argmax(),z.shape)
    print('ends',z[a],(X[a[1]],Y[a[0]]),z[b],(X[b[1]],Y[b[0]]))
    lo,hi=-12.,3.
    while hi-lo>.05:
        m=(lo+hi)/2
        if linked(z,m,a,b):lo=m
        else:hi=m
    sill=lo
    col=(XX>329600)&(XX<355900)
    crest=np.array([np.nanmax(z[:,j]) for j in range(Wd) if 329600<X[j]<355900])
    v8=np.nansum(np.clip(z+8,0,None)[col])*900/1e9;v0=np.nansum(np.clip(z,0,None)[col])*900/1e9
    out=dict(sea_level_fall_for_dry_walk_m=round(-sill,1),crest_median_depth_m=round(-float(np.median(crest)),2),
      pct_of_length_crest_dry=round(100*float((crest>0).mean())),pct_of_length_crest_within_1m=round(100*float((crest>-1).mean())),
      pct_of_length_crest_within_2m=round(100*float((crest>-2).mean())),deepest_crest_m=round(-float(crest.min()),1),
      volume_above_8m_km3=round(v8,3),volume_above_sea_km3=round(v0,4),pct_volume_above_sea=round(100*v0/v8,2))
    for L in(0,-1,-2,-3,-5,-8):print('sea',L,'linked',linked(z,L,a,b),'land km2',round(((z>=L)&col).sum()*9e-4,1))
    print(json.dumps(out,indent=1))
    json.dump(out,open(os.path.join(ROOT,'docs/data/adams-bridge/depth.json'),'w'),indent=1)
if __name__=='__main__':main()
