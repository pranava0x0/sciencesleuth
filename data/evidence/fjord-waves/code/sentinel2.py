import urllib.request as u,re,json,mgrs,numpy as np,rasterio,os,time
from rasterio.warp import transform
from rasterio.enums import Resampling
os.environ.update(GDAL_DISABLE_READDIR_ON_OPEN='EMPTY_DIR',GDAL_HTTP_MAX_RETRY='5',GDAL_HTTP_RETRY_DELAY='1')
B='https://sentinel-cogs.s3.us-west-2.amazonaws.com/';M=mgrs.MGRS()
def ls(p):
    for k in range(5):
        try: return re.findall('<Prefix>([^<]+/)</Prefix>',u.urlopen(f'{B}?list-type=2&delimiter=/&prefix={p}',timeout=40).read().decode())[0 if False else slice(None)]
        except Exception: time.sleep(1+k)
    return []
def scenes(lat,lon,months):
    m=M.toMGRS(lat,lon,MGRSPrecision=0);z,b,s=int(m[:-3]),m[-3],m[-2:];O=[]
    for y,mo in months:
        O+=[x for x in ls(f'sentinel-s2-l2a-cogs/{z}/{b}/{s}/{y}/{mo}/') if re.search(r'_\d{8}_',x)]
    return sorted(O,key=lambda x:re.search(r'_(\d{8})_',x)[1])
date=lambda x:re.search(r'_(\d{8})_',x)[1]
def band(sc,b,lat,lon,size,px,rs=Resampling.average):
    with rasterio.open(f'/vsicurl/{B}{sc}{b}.tif') as r:
        x,y=transform('EPSG:4326',r.crs,[lon],[lat]);h=size/2
        return r.read(window=r.window(x[0]-h,y[0]-h,x[0]+h,y[0]+h),out_shape=(r.count,px,px),boundless=True,fill_value=0,resampling=rs)
def clear(sc,lat,lon,size):
    try: s=band(sc,'SCL',lat,lon,size,100,Resampling.nearest)[0]
    except Exception: return 0
    return float(np.isin(s,(4,5,6,7)).mean())
