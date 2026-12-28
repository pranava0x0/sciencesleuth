"""Connectivity of low-ice patches near Maud Rise. Python 3.9+, no external packages."""
from collections import Counter, deque
from itertools import groupby
from hashlib import sha256
from math import cos, sin, radians, tan, sqrt, pi
from pathlib import Path
from struct import unpack_from
from urllib.request import urlopen
import argparse
import json
import re

ROOT = Path(__file__).resolve().parents[1]
RESEARCH = ROOT/'data/research'
PLAN = '8c4fe88c80a797487521291ca72db62dfd98c0a8bb72cd4f1e0b3b8b26459347'
BASE = 'https://noaadata.apps.nsidc.org/NOAA/G02135/south/daily/geotiff/'
YEARS = ('2016','2017','2018')
DATES = ('0915','1001','1015','1101')
SITES = {'west':-12.5,'summit':2.5,'east':17.5}
MODES = ('sides','diagonal','wide','single')
W,H = 316,332
BLOCK = 9999
FLOOR = 150


def require(condition,reason):
    if not condition:
        raise ValueError(reason)


def url(stamp):
    y,m = stamp[:4],stamp[4:6]
    folder = {'09':'09_Sep','10':'10_Oct','11':'11_Nov'}[m]
    return f'{BASE}{y}/{folder}/S_{stamp}_concentration_v4.0.tif'


def decode(raw):
    """Strict reader for this release's little-endian uncompressed GeoTIFFs."""
    require(raw[:4]==b'II*\0','unexpected TIFF')
    offset, = unpack_from('<I',raw,4)
    n, = unpack_from('<H',raw,offset)
    require(n==16 and unpack_from('<I',raw,offset+2+12*n)[0]==0,'unexpected directory')
    tags = {}
    for i in range(n):
        key,kind,size,value = unpack_from('<HHII',raw,offset+2+12*i)
        require(key not in tags,'duplicate tag')
        if key in (320,34737):  # palette and citation
            continue
        if size==1:
            require(kind==3,'scalar')
            tags[key] = value
        else:
            require(1<size<=64,'vector')
            tags[key] = unpack_from('<'+str(size)+{3:'H',4:'I',12:'d'}[kind],raw,value)
    for k,v in {256:W,257:H,258:16,259:1,262:3,277:1,278:12,284:1,339:1,
                33550:(25000,25000,0),33922:(0,0,0,-3950000,4350000,0)}.items():
        require(tags[k]==v,'TIFF tag '+str(k))
    keys = tags[34735]
    require(keys[:4]==(1,1,0,7) and len(keys)==32,'GeoKeys')
    geo = {keys[i]:keys[i+1:i+4] for i in range(4,len(keys),4)}
    require(geo[3072]==(0,1,3412) and geo[1025]==(0,1,1) and geo[3076]==(0,1,9001),'grid')
    starts,sizes = tags[273],tags[279]
    require(len(starts)==len(sizes)==28,'strips')
    out = []
    end = 0
    for a,size in sorted(zip(starts,sizes)):
        require(a>=end and a+size<=len(raw),'overlapping or truncated strips')
        end = a+size
    for i,(a,size) in enumerate(zip(starts,sizes)):
        count = W*min(12,H-i*12)
        require(size in (2*count,2*W*12),'strip size')
        out.extend(unpack_from('<'+str(count)+'H',raw,a))
    require(all(v<=1000 or v in (2530,2540) for v in out),'missing or unknown class')
    return out


def center(lon):
    """EPSG:3412 Hughes ellipsoid, south polar stereographic, plane km at 65 S."""
    e = sqrt(1-(1-1/298.279411123064)**2)
    def t(phi):
        q = e*sin(phi)
        return tan(pi/4-phi/2)*((1+q)/(1-q))**(e/2)
    lat = radians(70)
    rho = 6378.273*cos(lat)/sqrt(1-(e*sin(lat))**2)*t(radians(65))/t(lat)
    return rho*sin(radians(lon)), rho*cos(radians(lon))


def candidates(lon):
    x,y = center(lon)
    cells = []
    for r in range(H):
        for c in range(W):
            d = ((c+.5)*25-3950-x)**2+(4350-(r+.5)*25-y)**2
            if d<=200**2:
                cells.append((d,r*W+c))
    return cells


def expand(values,w,h):
    """Cutoff needed to admit a square 3 by 3 footprint, blocked at the edge."""
    result = [BLOCK]*(w*h)
    for r in range(1,h-1):
        for i in range(r*w+1,(r+1)*w-1):
            result[i] = max(values[i-w-1:i-w+2]+values[i-1:i+2]+values[i+w-1:i+w+2])
    return result


def border(w,h,inset):
    for r in range(inset,h-inset):
        for c in range(inset,w-inset):
            if min(r,c,w-c-1,h-r-1)==inset:
                yield r*w+c


def flood(cost,w,h,diagonal=False,inset=0):
    """Least cutoff to reach the exterior. Buckets run in increasing concentration."""
    require(len(cost)==w*h,'shape')
    # Pad to keep row boundaries closed, even for diagonal steps.
    stride = w+2
    unseen = [BLOCK]*((h+2)*stride)
    for r in range(h):
        a = (r+1)*stride+1
        unseen[a:a+w] = cost[r*w:(r+1)*w]
    reach = [BLOCK]*len(unseen)
    buckets = [[] for _ in range(1001)]
    for i in border(w,h,inset):
        if cost[i]==FLOOR:
            r,c = divmod(i,w)
            j = (r+1)*stride+c+1
            buckets[FLOOR].append(j)
            reach[j],unseen[j] = FLOOR,BLOCK
    require(buckets[FLOOR],'no exterior')
    steps = [-1,1,-stride,stride]
    if diagonal:
        steps.extend([-stride-1,-stride+1,stride-1,stride+1])
    # First arrival is optimal. Any later parent has equal or higher cost.
    for level,bucket in enumerate(buckets):
        while bucket:
            p = bucket.pop()
            for delta in steps:
                q = p+delta
                v = unseen[q]
                if v==BLOCK:
                    continue
                dest = max(level,v)
                unseen[q] = BLOCK
                reach[q] = dest
                buckets[dest].append(q)
    return [reach[(r+1)*stride+c+1] for r in range(h) for c in range(w)]


def component(grid,seed,level,w=W,h=H):
    if grid[seed]>level:
        return set()
    group = {seed}
    todo = deque([seed])
    while todo:
        i = todo.popleft()
        r,c = divmod(i,w)
        for a,b in ((r-1,c),(r+1,c),(r,c-1),(r,c+1)):
            j = a*w+b
            if 0<=a<h and 0<=b<w and j not in group and grid[j]<=level:
                group.add(j)
                todo.append(j)
    return group


def pick(cost,cells):
    p,d,i = min((cost[j],d,j) for d,j in cells)
    require(p<=1000,'no patch')
    return i,p,round(sqrt(d),4)


def measure(grid,wide,reach,cells):
    result = {}
    for mode in MODES:
        i,p,d = pick(grid if mode=='single' else wide,cells)
        e = reach[mode][i]
        require(e<=1000,'unreachable')
        result[mode] = dict(rc=list(divmod(i,W)),km=d,patch=p,escape=e)
    i = pick(wide,cells)[0]
    g = component(grid,i,500)
    result['cells50'] = len(g)
    result['exterior50'] = result['sides']['escape']<=500
    return result


def margin(r):
    return max(0,r['escape']-r['patch'])


def strong(r):
    return r['patch']<=500 and margin(r)>=300


def evaluate(maps,mode):
    counts = {}
    wins = []
    for site in SITES:
        for year in YEARS:
            counts[site+year] = sum(strong(maps[year+d]['sites'][site][mode]) for d in DATES)
    for d in DATES:
        other = [margin(maps[y+d]['sites'][s][mode]) for y in YEARS for s in SITES
                 if (y,s)!=('2017','summit')]
        if margin(maps['2017'+d]['sites']['summit'][mode])>max(other):
            wins.append(d)
    target = counts['summit2017']
    gates = [target>=3,target>max(v for k,v in counts.items() if k!='summit2017'),len(wins)>=3]
    return dict(counts=counts,strict_wins=wins,gates=gates,passed=all(gates))


def analyze(raw,stamp):
    values = decode(raw)
    hist = Counter(values)
    grid = [BLOCK if v>1000 else max(FLOOR,v) for v in values]
    wide = expand(grid,W,H)
    reach = dict(sides=flood(grid,W,H),diagonal=flood(grid,W,H,True),wide=flood(wide,W,H,inset=1))
    reach['single'] = reach['sides']
    sites = {k:measure(grid,wide,reach,candidates(lon)) for k,lon in SITES.items()}
    audit = dict(url=url(stamp),sha256=sha256(raw).hexdigest(),bytes=len(raw),land=hist[2540],
                 coast=hist[2530],floor=sum(n for v,n in hist.items() if v<=150),sites=sites)
    return audit,grid,reach


def fetch(stamp):
    with urlopen(url(stamp),timeout=25) as resp:
        require(resp.status==200 and resp.url==url(stamp),'source')
        raw = resp.read(700001)
    require(len(raw)<=700000,'size')
    return raw


def charts(grid,reach,site):
    """Derived connectivity only. Crop AFTER classifying the full field."""
    seed = site['sides']
    row,col = seed['rc']
    start = row*W+col
    e = seed['escape']
    frames = []
    for limit in (*LEVELS,e-1,e):
        group = component(grid,start,limit)
        def cell(i):
            if grid[i]==BLOCK:
                return 'L'
            if grid[i]>limit:
                return 'X'
            if reach['sides'][i]<=limit:
                return 'O'
            return 'S' if i in group else 'I'
        # 50 columns, 64 rows, north toward grid top. Anchor near row 64, column 162.
        cells = ''.join(cell(r*W+c) for r in range(20,84) for c in range(138,188))
        runs = ''.join(str(len(list(run)))+key for key,run in groupby(cells))
        frames.append(dict(limit=limit,runs=runs,n=len(group)))
    return dict(seed=[col-138,row-20],patch=seed['patch'],frames=frames)


MAIN_PIN = '3864386bcd6b1894603be72e963f14d61c1fb57c8cea79bd511aa54dbe137689'
FOLLOW_PLAN = '4f96720bb6f1cb9f8eb03321a8100f0d03575b9ab4c9e58a030aae2719156654'
PAIRS = [('20170928','20171029'),('20171001','20171101'),('20171004','20171104')]
LEVELS = (300,400,500,600,700)


def sizes(grid,site):
    r,c = site['sides']['rc']
    return [dict(n=len(component(grid,r*W+c,k)),outside=site['sides']['escape']<=k)
            for k in LEVELS]


def contrast(maps,series):
    out = []
    for a,b in PAIRS:
        early,late = (maps[t]['sites']['summit']['sides']['escape'] for t in (a,b))
        eligible = all(series[t][2]['n'] and not series[t][2]['outside'] for t in (a,b))
        differences = [y['n']-x['n'] for x,y in zip(series[a],series[b])]
        out.append(dict(dates=[a,b],eligible=eligible,changes=differences,
                        escape_change=late-early,passes=eligible and differences[2]<0 and late>early))
    return dict(pairs=out,passed=out[0]['passes'] and out[2]['passes'])


EXTRA_PIN = '1992225fafc1eedb6ea00a043aa4a4e819cfc69b4842ea74ff1534376bb005d5'


def pinned(suffix,pin):
    raw = (RESEARCH/('maud-rise'+suffix)).read_bytes()
    require(sha256(raw).hexdigest()==pin,'changed '+suffix)
    return raw


def load():
    pinned('-plan.md',PLAN)
    pinned('-followup.md',FOLLOW_PLAN)
    main = json.loads(pinned('.json',MAIN_PIN))
    follow = json.loads(pinned('-neighbors.json',EXTRA_PIN))
    require(main['plan_sha256']==PLAN and follow['plan_sha256']==FOLLOW_PLAN and
            follow['original_sha256']==MAIN_PIN,'plan lineage')
    require(set(main['maps'])=={y+d for y in YEARS for d in DATES},'original dates')
    require(set(follow['maps'])==set(PAIRS[0]+PAIRS[2]) and
            set(follow['series'])==set(sum(PAIRS,())) and follow['cutoffs']==list(LEVELS),'new dates')
    return {**main['maps'],**follow['maps']},follow['series']


def replay(maps,series):
    views = {}
    for stamp,expected in maps.items():
        actual,g,f = analyze(fetch(stamp),stamp)
        require(actual==expected,'source or calculation changed '+stamp)
        if stamp in series:
            site = actual['sites']['summit']
            require(sizes(g,site)==series[stamp],'component size '+stamp)
            views[stamp] = charts(g,f,site)
    return views


CHART_PIN = '2c92f77168bf05cd63d6eb0d2432b888fc4e9ae0ec4cd1916cdada82627aa764'


def chart_data():
    script = (ROOT/'docs/maud-rise.js').read_text()
    data = script.split('const views = ',1)[1].split(';',1)[0]
    require(sha256(data.encode()).hexdigest()==CHART_PIN,'chart data')
    return json.loads(data)


def overlap(views):
    """Post hoc. The first five frames contain the complete isolated patches."""
    rc = divmod(min(candidates(2.5))[1],W)
    shared = []
    for k in range(len(LEVELS)):
        sets = []
        for v in views.values():
            frame = v['frames'][k]
            cells = re.sub(r'(\d+)([SOIXL])',lambda m:m[2]*int(m[1]),frame['runs'])
            group = {(20+i//50,138+i%50) for i,key in enumerate(cells) if key=='S'}
            require(len(cells)==3200 and len(group)==frame['n'],'cropped component')
            sets.append(group)
        common = set.intersection(*sets)
        shared.append(dict(level=LEVELS[k],shared=len(common),includes_nearest=rc in common))
    return dict(nearest=rc,counts=shared)


def summary(maps,series):
    selected = {d:maps['2017'+d]['sites']['summit'] for d in DATES}
    def maxima(values):
        return [d for d,n in values.items() if n==max(values.values())]
    sizes50 = {d:a['cells50'] for d,a in selected.items() if not a['exterior50'] and a['cells50']}
    largest = maxima(sizes50)
    most = maxima({d:margin(a['sides']) for d,a in selected.items()})
    return dict(criteria={mode:evaluate(maps,mode) for mode in MODES},
                largest=largest,most_enclosed=most,same_unique_date=len(largest)==1 and largest==most,
                followup=contrast(maps,series))


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--live',action='store_true',help='Rebuild from 16 NSIDC maps in memory')
    args = parser.parse_args()
    maps,series = load()
    views = chart_data()
    if args.live:
        require(replay(maps,series)==views,'chart mismatch')
    print(json.dumps(dict(**summary(maps,series),exploratory_overlap=overlap(views)),indent=2))
