"""Read the Adam's Bridge window from every low-cloud public scene; save reflectance-minus-water grids (30 m, UTM 44N)."""
from win import *
import re,sys,urllib.request
from concurrent.futures import ProcessPoolExecutor as PP
def mtl(p,n,b):
    t=urllib.request.urlopen(f"{LS}{p}{n}_MTL.txt").read().decode()
    g=lambda k:float(re.search(k+r' = ([-\d.Ee+]+)',t)[1])
    return g(f'REFLECTANCE_MULT_BAND_{b}'),g(f'REFLECTANCE_ADD_BAND_{b}'),np.sin(np.radians(g('SUN_ELEVATION')))
def job(a):
    n,kind,p,t=a;f=f'g/{n}.npz'
    if os.path.exists(f):return n,'ok'
    try:
        o={}
        for name,b in dict(LM={'nir':'7'},LT={'nir':'4','swir':'5'},LE={'nir':'4','swir':'5'},LC={'nir':'5','swir':'6'},S2={'nir':'B08','swir':'B11'})[kind].items():
            if kind=='S2':
                x=read(S2+p+b+'.tif');ok=x>0;r=x/1e4
            else:
                x=read(f"{LS}{p}{n}_B{b}.TIF");m,c,s=mtl(p,n,b);ok=x>0;r=(x*m+c)/s
            if ok.mean()<.995:return n,'nodata %.2f'%ok.mean()
            o[name]=(r-np.median(r[ok])).astype('f4')   # window is >90% sea, so the median is open water
        np.savez_compressed(f,**o);return n,'ok'
    except Exception as e:return n,'err '+str(e)[:90]
if __name__=='__main__':
    os.makedirs('g',exist_ok=True);J=[]
    for z in json.load(open('ls.json')):
        n=z['n'];b=z['bb'];y=int(n.split('_')[3][:4])
        if not(b[0]<79.40 and b[2]>79.73 and b[1]<9.04 and b[3]>9.19):continue
        k=n[:2]
        if k=='LM' and (n[3]>'3' or z['cc']>35):continue
        if k!='LM' and z['cc']>25:continue
        if k=='LE' and n.split('_')[3]>'20030530':continue
        J.append((n,k,z['p'],z['t']))
    for n,cc,dc,t,p in json.load(open('s2.json')):
        if cc<12:J.append((n,'S2',p,t))
    print(len(J))
    with PP(16) as ex:R=list(ex.map(job,J))
    import collections;print(collections.Counter((a[:4],s[:40]) for a,s in R))
