"""One Sentinel-1 radar pass (14 March 2020, public bucket) resampled to the 30 m grid: radar shows dry sand and rough water, not the seabed."""
import os,numpy as np,rasterio
from rasterio.warp import transform
from rasterio.windows import Window
from scipy.ndimage import map_coordinates,uniform_filter
from depth import X,Y
os.environ.update(GDAL_DISABLE_READDIR_ON_OPEN='EMPTY_DIR',CPL_VSIL_CURL_ALLOWED_EXTENSIONS='.tiff')
B='/vsicurl/https://sentinel-s1-l1c.s3.amazonaws.com/GRD/2020/3/14/IW/DV/S1A_IW_GRDH_1SDV_20200314T003242_20200314T003307_031664_03A66E_55BD/measurement/iw-%s.tiff'
XX,YY=np.meshgrid(X,Y)
def grid(pol):
    with rasterio.open(B%pol) as d:
        g,c=d.gcps;lon,lat=map(np.array,transform('EPSG:32644','EPSG:4326',XX.ravel(),YY.ravel()))
        gx,gy=np.array([(p.x-79.55) for p in g]),np.array([(p.y-9.1) for p in g])
        P=lambda x,y:np.stack([x**i*y**j for i in range(4) for j in range(4-i)],1)
        cf=np.linalg.lstsq(P(gx,gy),np.array([(p.row,p.col) for p in g]),rcond=None)[0]
        rc=P(lon-79.55,lat-9.1)@cf
        print(pol,'fit rms px',np.sqrt(((P(gx,gy)@cf-np.array([(p.row,p.col) for p in g]))**2).mean()),'rows',rc[:,0].min(),rc[:,0].max(),'cols',rc[:,1].min(),rc[:,1].max(),d.shape)
        r0,c0=(np.floor(rc.min(0))-5).clip(0).astype(int);r1,c1=np.ceil(rc.max(0)).astype(int)+5
        a=d.read(1,window=Window(c0,r0,min(c1,d.width)-c0,min(r1,d.height)-r0)).astype('f4')
    a=np.sqrt(uniform_filter(a*a,5));return map_coordinates(a,[rc[:,0]-r0,rc[:,1]-c0],order=1,cval=np.nan).reshape(XX.shape)
if __name__=='__main__':
    for p in('vv','vh'):np.save(f's1_{p}.npy',grid(p))
