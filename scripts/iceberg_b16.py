"""Check BYU's archived iceberg positions. No track files are saved."""
import argparse
from collections import Counter
from datetime import date, timedelta
from hashlib import sha256
from itertools import product
import json
from math import atan2, cos, hypot, radians, sin
from pathlib import Path
import re
from statistics import median
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1] / 'data/research'
PLAN = ROOT / 'iceberg-b16-plan.md'
RECEIPT = ROOT / 'iceberg-b16.json'
BASE = 'https://www.scp.byu.edu/data/iceberg/'
LIST = 'oscat/default.html'
COPY = 'ascat/b16.ascat'
PAD = ('b016','c015','c016','c024','d014','d015')
PLAIN = ('b16','c15','c16','c24','d14','d15')
MONTHS = {'September': (244,273), 'October': (274,304)}
SCOUT = '141e88bc8c0ee4b17abd06070e28dcecad453f26667a1acdbb1897e9b0f998a8'
PLAN_HASH = '5fb2c99e59a553a0091346a37866a9c6e7a94b6864349c13b4732093bb071f54'
B = {'b016':(-65.4419,125.4211), 'b16':(-65.3693,116.4176)}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def digest(raw):
    return sha256(raw).hexdigest()


def get(path):
    with urlopen(BASE+path, timeout=14) as response:
        require(response.status==200 and response.url==BASE+path, 'unexpected source')
        data = response.read(150001)
        require(0<len(data)<=150000, 'size limit')
        return data


def cohort(raw):
    stems = re.findall(r'href=["\x27]?([a-d][0-9]+)\.oscat(?=[>"\x27 ])',raw.decode('ascii'))
    pairs = sorted((x,y) for x,y in product(stems,repeat=2)
                   if len(x)>len(y) and x[0]==y[0] and int(x[1:])==int(y[1:]))
    require(len(stems)==len(set(stems))==28 and pairs==list(zip(PAD,PLAIN)), 'cohort changed')
    return sorted(stems)


def parse(raw):
    rows = {}
    for line,record in enumerate(raw.decode('ascii').splitlines(),1):
        parts = record.split()
        require(len(parts)==11 and parts[:6:2]==['lat:','lon:','day:']
                and parts[7::2]==['file:','backscat:'],f'bad row {line}')
        lat,lon,day,year,image,signal = (parts[i] for i in (1,3,5,6,8,10))
        day,year = int(day),int(year)
        require(1<=day<=366 and 1900<=year<=2100, 'bad date')
        if year!=2011 or not 244<=day<=304:
            continue
        require(day not in rows and -90<=float(lat)<=0 and -180<=float(lon)<=180
                and abs(float(signal))<1000 and re.fullmatch(r'[a-z]{4}-[\w.-]+',image),
                f'duplicate or invalid observation on day {day}')
        rows[day] = (line,(lat,lon,image,signal),record)
    require(rows,'missing window')
    return rows


def fingerprint(tracks,lo,hi):
    lines = []
    for stem in sorted(PAD+PLAIN):
        for day,(_,fields,_) in sorted(tracks[stem].items()):
            if lo<=day<=hi:
                label = (date(2011,1,1)+timedelta(days=day-1)).isoformat()
                lines.append(' '.join([stem,label,*fields])+'\n')
    return len(lines),digest(''.join(lines).encode('ascii'))


def point(row):
    return tuple(map(float,row[1][:2]))


def km(p,q):
    # Great-circle central angle from tangent and radial components.
    a,b,c,d = map(radians,(*p,*q))
    east = cos(c)*sin(d-b)
    north = cos(a)*sin(c)-sin(a)*cos(c)*cos(d-b)
    up = sin(a)*sin(c)+cos(a)*cos(c)*cos(d-b)
    return 6371*atan2(hypot(east,north),up)


def compare(a,b):
    days = sorted(a.keys() & b.keys())
    values = [km(point(a[k]),point(b[k])) for k in days]
    far = sum(v>100 for v in values)
    same = sum(a[k][1]==b[k][1] for k in days)
    return dict(n=len(days),over100=far,exact=same,
                km=[round(fn(values),6) for fn in (min,median,max)] if values else None)


def verdict(pairs):
    require(len(pairs)==len(PAD), 'incomplete design')
    if min(row['n'] for row in pairs)<7:
        return 'insufficient coverage'
    return 'unique' if [i for i,row in enumerate(pairs) if row['over100']>=7]==[0] else 'failed'


def month(tracks,lo,hi):
    data = {x:{k:v for k,v in rows.items() if lo<=k<=hi} for x,rows in tracks.items()}
    n,fp = fingerprint(tracks,lo,hi)
    stats = {}
    for x,rows in data.items():
        lines = [r[0] for r in rows.values()]
        stats[x] = dict(lines=[min(lines),max(lines)] if lines else None,
                        days=[k-lo+1 for k in sorted(rows)],
                        points=len({point(r) for r in rows.values()}),
                        signals=len({float(r[1][3]) for r in rows.values()}),
                        images=dict(Counter(r[1][2][:4] for r in rows.values())))
    matrix = {a+'/'+b:compare(data[a],data[b]) for a,b in product(PAD,PLAIN)}
    targets = [matrix[a+'/'+b] for a,b in zip(PAD,PLAIN)]
    shared = data['b016'].keys() & data['b16'].keys()
    fixed = sum(all(point(data[x][k])==p for x,p in B.items()) for k in shared)
    copy = data[COPY]
    src = data['b16']
    repeated = sum(src[k][2]==copy[k][2] for k in src.keys() & copy.keys())
    return dict(rows=n,sha256=fp,tracks=stats,comparisons=matrix,
                test=verdict(targets),both_fixed=fixed,identical_lines=repeated)


def live(fetch=get):
    sources = {}
    def read(path):
        raw = fetch(path)
        sources[path] = dict(bytes=len(raw),sha256=digest(raw))
        return raw
    stems = cohort(read(LIST))
    tracks = {x:parse(read('oscat/'+x+'.oscat')) for x in PAD+PLAIN}
    require(fingerprint(tracks,244,273)==(292,SCOUT),'September fingerprint differs')
    tracks[COPY] = parse(read(COPY))
    return dict(checked='2026-12-26',plan_sha256=PLAN_HASH,
                scout_note_sha256='71b8884fc0050a9e6e4b17a0ed97fcc881c97eae10e814908b42a390117723b2',
                source_base=BASE,credit='Brigham Young University, Scatterometer Climate Record Pathfinder',
                sources=sources,eligible=stems,september_reference={k:list(v) for k,v in B.items()},
                units='Month days are one-based. File line spans include endpoints. Coordinates are latitude and east longitude in degrees. Distance triples are minimum, median and maximum km. Rows and month hashes exclude the ASCAT-path comparison file.',
                windows={m:month(tracks,*bounds) for m,bounds in MONTHS.items()})


def pairs(w):
    return [w['comparisons'][a+'/'+b] for a,b in zip(PAD,PLAIN)]


def totals(w):
    targets = pairs(w)
    controls = [w['comparisons'][a+'/'+b] for i,a in enumerate(PAD)
                for j,b in enumerate(PLAIN) if i!=j]
    return dict(named=sum(x['n'] for x in targets),controls=sum(x['n'] for x in controls),
                far_controls=sum(x['over100'] for x in controls),
                min_control_km=min((x['km'][0] for x in controls if x['n']),default=None),
                exact=sum(x['exact'] for x in targets+controls),
                far_flags=sum(x['over100']>=7 for x in targets),
                exact_flags=sum(x['exact']>=7 for x in targets))


def chart(receipt):
    series = {}
    for label,w in receipt['windows'].items():
        rows = []
        for (a,b),pair in zip(zip(PAD,PLAIN),pairs(w)):
            x,y = (w['tracks'][k] for k in (a,b))
            rows.append(dict(names=[a.upper(),b.upper()],days=[x['days'],y['days']],
                             points=[x['points'],y['points']],km=pair['km'],n=pair['n']))
        series[label] = rows
    return series


def check(d):
    require(digest(PLAN.read_bytes())==d['plan_sha256']==PLAN_HASH,'plan changed')
    require(d['september_reference']=={k:list(v) for k,v in B.items()},'reference changed')
    require(d['windows']['September']['sha256']==SCOUT,'scout mismatch')
    for name,(lo,hi) in MONTHS.items():
        w = d['windows'][name]
        t = w['tracks']
        require(set(t)==set(PAD+PLAIN+(COPY,)) and len(w['comparisons'])==36,'coverage')
        require(sum(len(t[k]['days']) for k in PAD+PLAIN)==w['rows'],'row total')
        for key,track in t.items():
            days = track['days']
            first,last = track['lines']
            prefix = 'msfa' if key in PAD else 'oush'
            require(track['images']=={prefix:len(days)} and last-first+1==len(days),
                    'image or line mismatch')
            require(days==sorted(set(days)) and all(1<=x<=hi-lo+1 for x in days)
                    and sum(track['images'].values())==len(days)
                    and 1<=track['points']<=len(days) and 1<=track['signals']<=len(days),
                    'bad coverage')
        for a,b in product(PAD,PLAIN):
            item = w['comparisons'][a+'/'+b]
            n = len(set(t[a]['days']) & set(t[b]['days']))
            low,mid,high = item['km']
            far = item['over100']
            require(n==item['n'] and 0<=low<=mid<=high and item['exact']==0
                    and 0<=far<=n and (far==n)==(low>100) and (far==0)==(high<=100),
                    'inconsistent distance counts')
        require(verdict(pairs(w))==w['test'],'decision changed')
        target = pairs(w)[0]
        require(t[COPY]==t['b16'] and w['identical_lines']==len(t[COPY]['days']),'copy coverage')
        require(w['both_fixed']==target['n'] and all(t[k]['points']==1 for k in B)
                and target['km']==[round(km(*B.values()),6)]*3,'fixed positions')


def verify(online=False):
    raw = RECEIPT.read_bytes()
    require(digest(raw)=='ac71b628b4983cdfd20896f24112e32303c68f847e62bf097c0cf555891282e0',
            'receipt changed')
    recorded = json.loads(raw)
    check(recorded)
    if online:
        require(live()==recorded,'source bytes or measurements changed')
    return recorded


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--live',action='store_true',help='read the listing and 13 tracks in memory')
    options = parser.parse_args()
    data = verify(options.live)
    print('Live sources matched' if options.live else 'Offline receipt consistency only')
    for name,w in data['windows'].items():
        print(name,w['test'],totals(w))
        for a,b,result in zip(PAD,PLAIN,pairs(w)):
            print(a,b,result)
