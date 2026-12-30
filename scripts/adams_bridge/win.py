import os,json,numpy as np,rasterio
from rasterio.windows import from_bounds
from rasterio.warp import transform_bounds
from rasterio.enums import Resampling
os.environ.update(GDAL_DISABLE_READDIR_ON_OPEN='EMPTY_DIR',CPL_VSIL_CURL_ALLOWED_EXTENSIONS='.tif,.TIF',GDAL_HTTP_MAX_RETRY='3')
# UTM44N window: x0,y0,x1,y1
WIN=(325000,1000000,361000,1016000)
def read(url,win=WIN,res=30):
    h=int((win[3]-win[1])/res);w=int((win[2]-win[0])/res)
    with rasterio.open('/vsicurl/'+url) as d:
        assert d.crs.to_epsg()==32644,d.crs
        return d.read(1,window=from_bounds(*win,d.transform),out_shape=(h,w),boundless=True,fill_value=0,resampling=Resampling.bilinear if d.res[0]>res else Resampling.average).astype('f4')
LS="https://storage.googleapis.com/gcp-public-data-landsat/"
S2="https://sentinel-cogs.s3.us-west-2.amazonaws.com/"
