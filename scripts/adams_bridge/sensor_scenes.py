"""List the clearest full-coverage scenes per sensor (from ls.json, s2.json) and save every reflective band over a wide window."""
import json,os,re,sys,urllib.request,numpy as np,rasterio
from concurrent.futures import ProcessPoolExecutor as PP
from rasterio.windows import from_bounds
from rasterio.enums import Resampling
import win
WIDE=(325000,994000,361000,1022000)   # UTM 44N: chain plus about 8 km of sea on both sides
BANDS=dict(LM={'green':'4','red':'5','nir':'7'},LT={'blue':'1','green':'2','red':'3','nir':'4','swir':'5'},
 LE={'blue':'1','green':'2','red':'3','nir':'4','swir':'5'},LC={'coastal':'1','blue':'2','green':'3','red':'4','nir':'5','swir':'6'},
 S2={'coastal':'B01','blue':'B02','green':'B03','red':'B04','nir':'B08','swir':'B11'})
def job(a):
    n,k,p=a;f=f'w/{n}.npz'
    if os.path.exists(f):return n,'ok'
    try:
        o={}
        if k!='S2':t=urllib.request.urlopen(f"{win.LS}{p}{n}_MTL.txt").read().decode();g=lambda q:float(re.search(q+r' = ([-\d.Ee+]+)',t)[1])
        for b,c in BANDS[k].items():
            if k=='S2':x=win.read(win.S2+p+c+'.tif',WIDE);r=np.where(x>0,x/1e4,np.nan)
            else:
                x=win.read(f"{win.LS}{p}{n}_B{c}.TIF",WIDE)
                r=np.where(x>0,(x*g(f'REFLECTANCE_MULT_BAND_{c}')+g(f'REFLECTANCE_ADD_BAND_{c}'))/np.sin(np.radians(g('SUN_ELEVATION'))),np.nan)
            o[b]=r.astype('f4')
        np.savez_compressed(f,**o);return n,'ok %.3f'%np.isnan(r).mean()
    except Exception as e:return n,'err '+str(e)[:100]
if __name__=='__main__':
    os.makedirs('w',exist_ok=True);J=[]
    for z in json.load(open('ls.json')):
        n=z['n'];b=z['bb'];k=n[:2]
        if not(b[0]<79.40 and b[2]>79.73 and b[1]<9.0 and b[3]>9.24):continue
        if k=='LE' and n.split('_')[3]>'20030530':continue      # striped after the 2003 instrument fault
        if (k=='LM' and n[3]<='3' and z['cc']<=30) or (k!='LM' and z['cc']<=(8 if k=='LC' else 15)):J.append((n,k,z['p']))
    J+=[(n,'S2',p) for n,cc,dc,t,p in json.load(open('s2.json')) if cc<2]
    print(len(J))
    with PP(16) as ex:
        for r in ex.map(job,J):
            if not r[1].startswith('ok'):print(*r)
