import urllib.request,json,re
from concurrent.futures import ThreadPoolExecutor as TP
G="https://storage.googleapis.com/storage/v1/b/gcp-public-data-landsat/o?delimiter=/&maxResults=1000&fields=prefixes&prefix="
def ls(p):
    try:return json.load(urllib.request.urlopen(G+p)).get('prefixes',[])
    except Exception as e:return []
P=[f"{s}/01/{pr}/" for s in ("LM01","LM02","LM03") for pr in ("152/053","152/054","153/053","153/054")]
P+=[f"{s}/01/{pr}/" for s in ("LM04","LM05","LT04","LT05","LE07","LC08") for pr in ("142/053","142/054","141/054","141/053")]
def meta(p):
    n=p.split('/')[-2]
    try:t=urllib.request.urlopen(f"https://storage.googleapis.com/gcp-public-data-landsat/{p}{n}_MTL.txt").read().decode()
    except Exception:return None
    g=lambda k:float(re.search(k+r' = "?([-\d.]+)',t)[1])
    S=max(g('CORNER_L%s_LAT_PRODUCT'%c) for c in 'LR');N=min(g('CORNER_U%s_LAT_PRODUCT'%c) for c in 'LR')
    W=max(g('CORNER_%sL_LON_PRODUCT'%c) for c in 'UL');E=min(g('CORNER_%sR_LON_PRODUCT'%c) for c in 'UL')
    return dict(n=n,p=p,cc=g('CLOUD_COVER'),bb=[W,S,E,N],t=re.search(r'SCENE_CENTER_TIME = "?([\d:]+)',t)[1])
with TP(32) as ex:
    a=[x for l in ex.map(ls,P) for x in l]; r=[x for x in ex.map(meta,a) if x]
json.dump(r,open('ls.json','w'))
import collections
full=[x for x in r if x['bb'][0]<79.40 and x['bb'][2]>79.72 and x['bb'][1]<9.02 and x['bb'][3]>9.2]
print(len(a),len(r),len(full))
c=collections.Counter((x['n'][:4],x['n'].split('_')[2],x['n'].split('_')[3][:4]) for x in full if x['cc']<40)
for k in sorted(c):print(k,c[k],end='; ')
