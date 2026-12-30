import urllib.request,urllib.parse,re,json,sys
B="https://sentinel-cogs.s3.us-west-2.amazonaws.com/"
def ls(p):
    out=[];tok=''
    while 1:
        t=urllib.request.urlopen(B+f"?list-type=2&prefix={p}&delimiter=/"+tok).read().decode()
        out+=re.findall(r'<Prefix>([^<]+/)</Prefix>',t)[0:]
        m=re.search(r'<NextContinuationToken>([^<]+)',t)
        if not m:break
        tok='&continuation-token='+urllib.parse.quote(m[1])
    return [x for x in out if x!=p]
from concurrent.futures import ThreadPoolExecutor as TP
r=[]
jobs=[f"sentinel-s2-l2a-cogs/44/P/LR/{y}/{m}/" for y in range(2017,2027) for m in range(1,13)]
def meta(s):
    n=s.split('/')[-2]
    try:
        j=json.load(urllib.request.urlopen(B+s+n+'.json'));p=j['properties']
        return (n,p.get('eo:cloud_cover'),p.get('sentinel:data_coverage',p.get('s2:nodata_pixel_percentage')),p['datetime'],s)
    except Exception as e: return None
with TP(24) as ex:
    sc=[x for l in ex.map(ls,jobs) for x in l]
    r=[x for x in ex.map(meta,sc) if x]
json.dump(r,open('s2.json','w'));print(len(sc),len(r))
import collections
print(collections.Counter(x[0][:3]+x[0].split('_')[2][:4] for x in r if x[1]<25))
