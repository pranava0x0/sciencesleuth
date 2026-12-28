"""Recover river mile from wave lags. Python 3.9+, standard library only."""
import argparse
from collections import Counter
import csv
from datetime import datetime, timezone
from hashlib import sha256
import io
import json
from math import fsum, isfinite, sqrt
from pathlib import Path
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT/'data/research'
PLAN = 'bab8812751ff52f8c5d38d3eeedba7326d5923fd7029563ff10b779007e1d52c'
API = 'https://api.waterdata.usgs.gov/ogcapi/v0/collections/continuous/items'
# Station, discharge series, approximate latitude and longitude from the format check.
GAUGES = {
    'A': ('09380000','a62122d8ff094125b63bb2f73410b2b4',36.8643,-111.5879),
    'B': ('09402500','0429eab288064256afaebc2450146978',36.1014,-112.0863),
    'C': ('09404200','0202b5dd04de43289955a522a457479d',35.7736,-113.3635)
}
WINDOWS = ('2019-01','2019-06','2024-01','2024-06')
SPRING = ('2023-04','2024-04')
PAIRS = ('AB','AC','BC')
DAY = 96
LIMIT = 3*DAY
LAGS = range(-LIMIT,LIMIT+1)
N = 28*DAY
START = 4*DAY
STOP = 24*DAY
BLOCK = 5*DAY


def require(ok,msg):
    if not ok:
        raise ValueError(msg)


def url(key,month):
    first,last = (month+'-10',month[:4]+'-05-07') if month in SPRING else (month+'-01',month+'-28')
    return (f'{API}?f=csv&monitoring_location_id=USGS-{GAUGES[key][0]}&parameter_code=00060'
            f'&datetime={first}T00:00:00Z/{last}T23:45:00Z&limit=10000')


def read(raw,key,month):
    code,series,lat,lon = GAUGES[key]
    base = datetime.fromisoformat(month+('-10' if month in SPRING else '-01')+'T00:00:00+00:00')
    rows = list(csv.DictReader(io.StringIO(raw.decode())))
    require(0<len(rows)<10000,'empty response or pagination')
    extra = 0
    slots = [[] for _ in range(N)]
    for r in rows:
        require(r['monitoring_location_id']=='USGS-'+code and r['time_series_id']==series
                and r['parameter_code']=='00060' and r['statistic_id']=='00011'
                and r['unit_of_measure']=='ft^3/s' and abs(float(r['x'])-lon)<.001
                and abs(float(r['y'])-lat)<.001,'unexpected series '+key)
        t = datetime.fromisoformat(r['time'])
        dt = (t-base).total_seconds()
        require(t.tzinfo==timezone.utc and 0<=dt<900*N,'calendar mismatch')
        if dt%900:
            extra += 1
            continue
        v = r['value']
        try:
            value = float(v)
        except (ValueError,TypeError):
            value = None
        if r['approval_status']!='Approved' or r['qualifier']!='' or not value or not isfinite(value) or value<0:
            value = None
        slots[int(dt//900)].append(value)
    hist = Counter('missing' if not x else 'duplicate' if len(x)>1 else
                   'rejected' if x[0] is None else 'valid' for x in slots)
    record = [x[0] if len(x)==1 else None for x in slots]
    valid = [v for v in record if v is not None]
    meta = dict(url=url(key,month),bytes=len(raw),sha256=sha256(raw).hexdigest(),
                rows=len(rows),off_grid=extra,slots=dict(hist),mean_cfs=round(fsum(valid)/len(valid),5) if valid else None)
    return meta,record


def fetch(key,month):
    with urlopen(url(key,month),timeout=30) as response:
        require(response.status==200 and response.url==url(key,month),'unexpected API response')
        raw = response.read(1900001)
    require(len(raw)<=1900000,'oversized CSV')
    return raw


def adjust(flow):
    delta = [None]*len(flow)
    for i in range(12,len(flow)):
        if flow[i] is not None and flow[i-12] is not None:
            delta[i] = flow[i]-flow[i-12]
    for phase in range(DAY):
        ids = [i for i in range(phase,len(flow),DAY) if delta[i] is not None]
        mean = fsum(delta[i] for i in ids)/len(ids) if len(ids)>=20 else None
        for i in ids:
            delta[i] = delta[i]-mean if mean is not None else None
    return delta


def anchors(flow,adjusted,pair):
    x,y = pair
    valid = [v is not None and w is not None for v,w in zip(flow[y],adjusted[y])]
    bad = [0]
    for v in valid:
        bad.append(bad[-1]+int(not v))
    return [i for i in range(START,STOP) if flow[x][i] is not None and adjusted[x][i] is not None
            and bad[i+LIMIT+1]==bad[i-LIMIT]]


def corr(stats):
    n,sx,sy,xx,xy,yy = stats
    vx,vy = n*xx-sx*sx,n*yy-sy*sy
    if vx<=0 or vy<=0:
        return None
    return round((n*xy-sx*sy)/sqrt(vx*vy),10)


def curves(x,y,ids,omissions=True):
    # Center once for conditioning. Pool the four anchor blocks by sufficient statistics.
    ax = fsum(x[i] for i in ids)/len(ids)
    ay = fsum(y[i] for i in ids)/len(ids)
    by_block = [[i for i in ids if (i-START)//BLOCK==b] for b in range(4)]
    parts = []
    for idx in by_block:
        a = [x[i]-ax for i in idx]
        parts.append((idx,a,sum(a),sum(z*z for z in a)))
    out = [[] for _ in range(5 if omissions else 1)]
    for lag in LAGS:
        blocks = []
        for idx,a,sx,xx in parts:
            b = [y[i+lag]-ay for i in idx]
            blocks.append((len(idx),sx,sum(b),xx,sum(v*w for v,w in zip(a,b)),sum(z*z for z in b)))
        total = list(map(sum,zip(*blocks)))
        out[0].append(corr(total))
        if omissions:
            for j,block in enumerate(blocks):
                out[j+1].append(corr([t-v for t,v in zip(total,block)]))
    return out


def peak(curve):
    require(len(curve)==len(LAGS),'lag grid')
    if None in curve:
        return dict(status='constant',lag=None,passed=False)
    top = max(curve)
    best = [i for i,v in enumerate(curve) if v==top]
    near = [LAGS[i]/4 for i,v in enumerate(curve) if top-v<=.01000000001]
    if len(best)>1:
        return dict(status='tie',lag=None,r=top,peaks=[LAGS[i]/4 for i in best],passed=False)
    i = best[0]
    wrong = max(curve[:LIMIT+1])
    controls = {str(h):curve[i+h*4] for h in (-24,24) if 0<=i+h*4<len(curve)}
    passed = (0<LAGS[i]<LIMIT and top>=.5 and
              all(round(top-v,10)>=.05 for v in [wrong,*controls.values()]))
    return dict(status='unique',lag=LAGS[i]/4,r=top,near=[near[0],near[-1]],
                nonpositive=wrong,shift=controls,passed=passed)


def locate(peaks):
    ab,ac,bc = [peaks[p]['lag'] for p in PAIRS]
    mile = 225*ab/ac if ac and ab is not None else None
    closure = ab+bc-ac if None not in (ab,ac,bc) else None
    return dict(mile=mile,closure=closure)


def grade(peaks):
    prediction = locate(peaks)
    mile,closure = prediction['mile'],prediction['closure']
    error = abs(mile-87) if mile is not None else None
    passed = (all(p['passed'] for p in peaks.values()) and closure is not None
              and abs(closure)<=2 and error is not None and error<=10)
    return dict(**prediction,error=error,beats_midpoint=error is not None and error<25.5,passed=passed)


def collect(month,raw):
    files,flow = {},{}
    for key in GAUGES:
        files[key],flow[key] = read(raw[key],key,month)
    adjusted = {k:adjust(v) for k,v in flow.items()}
    pairs = {}
    for pair in PAIRS:
        x,y = pair
        ids = anchors(flow,adjusted,pair)
        info = dict(n=len(ids),blocks=[sum((i-START)//BLOCK==b for i in ids) for b in range(4)])
        pairs[pair] = info
        if len(ids)<1344 or any(files[k]['slots'].get('valid',0)<.95*N for k in pair):
            continue
        main,*omit = curves(adjusted[x],adjusted[y],ids)
        info.update(adjusted=main,raw=curves(flow[x],flow[y],ids,False)[0],omitted=[peak(c) for c in omit])
    return dict(files=files,pairs=pairs)


PINS = {
    'pulses':(PLAN,'1e6e93d4cfcbb7003d2e7ef22cdef6eb4ad67aece4e51106b5193f22017b279e'),
    'spring':('0eaae8df81a359ebd85f88d576dd1652f274efbe2a1c2528d69ed73ef0870f5e',
              '619742bf4598910ac3eb93d9cfc5471505bb55b4fe62fb6711aa6e65ad8f7319')
}


def load():
    data = {}
    for name,(plan,receipt) in PINS.items():
        require(sha256((BASE/f'canyon-{name}-plan.md').read_bytes()).hexdigest()==plan,'plan changed')
        raw = (BASE/f'canyon-{name}.json').read_bytes()
        require(sha256(raw).hexdigest()==receipt,'receipt changed')
        record = json.loads(raw)
        require(record['plan_sha256']==plan,'wrong plan')
        require(tuple(record['windows'])==(WINDOWS if name=='pulses' else SPRING),'windows changed')
        data.update(record['windows'])
    return data


def pairwise(x,y):
    """Post hoc. Each shift retains its own available anchors. No interpolation."""
    scores,counts = [],[]
    for lag in LAGS:
        pairs = [(x[i],y[i+lag]) for i in range(START,STOP)
                 if x[i] is not None and y[i+lag] is not None]
        counts.append(len(pairs))
        a,b = zip(*pairs)
        scores.append(corr((len(a),sum(a),sum(b),sum(z*z for z in a),
                            sum(u*v for u,v in pairs),sum(z*z for z in b))))
    return dict(min_n=min(counts),max_n=max(counts),peak=peak(scores))


def replay(windows,observer=None):
    extra = {}
    for month in ('2019-01','2023-04','2019-06','2024-01','2024-06','2024-04'):
        saved = windows[month]
        raw = {}
        for key in GAUGES:
            raw[key] = fetch(key,month)
            require(sha256(raw[key]).hexdigest()==saved['files'][key]['sha256'],'changed source '+month+key)
        require(collect(month,raw)==saved,'calculation changed '+month)
        if month in ('2019-01','2023-04'):
            residual = {k:adjust(read(v,k,month)[1]) for k,v in raw.items()}
            extra[month] = {a+b:pairwise(residual[a],residual[b]) for a,b in PAIRS}
        if observer:
            observer(month,raw,saved,extra.get(month))
    return extra


SENSITIVITY = 'be8e00e347b16a9f2da0aa2713165e11f838e0e8b746f8acdd9e3a394b251a3a'


def sensitivity():
    raw = (BASE/'canyon-sensitivity.json').read_bytes()
    require(sha256(raw).hexdigest()==SENSITIVITY,'changed sensitivity')
    record = json.loads(raw)
    require(record['sources']=={k:v[1] for k,v in PINS.items()},'sensitivity lineage')
    return record['windows']


def timing(peaks):
    """Spring prediction, in hours, unrounded."""
    ab,ac = peaks['AB']['lag'],peaks['AC']['lag']
    if ab is None or not ac:
        return dict(passed=False)
    fixed = ac*95.5/225
    uniform = ac*87/225
    diff = abs(ab-fixed)
    closure = locate(peaks)['closure']
    return dict(fixed=fixed,uniform=uniform,observed=ab,error=diff,uniform_error=abs(ab-uniform),
                median_error=abs(ab-18.25),passed=all(r['passed'] for r in peaks.values())
                and closure is not None and abs(closure)<=2 and diff<=1 and diff<abs(ab-uniform))


def score(pairs,method,omit=None):
    peaks = {}
    for key in PAIRS:
        row = pairs[key]
        if method in row:
            peaks[key] = peak(row[method]) if omit is None else row['omitted'][omit]
    if len(peaks)<3 or any(p['status']=='constant' for p in peaks.values()):
        return dict(peaks=peaks,mile=None,passed=None)
    return dict(peaks=peaks,**grade(peaks))


def summarize(windows):
    out = {}
    for month in WINDOWS+SPRING:
        pairs = windows[month]['pairs']
        adj = score(pairs,'adjusted')
        raw = score(pairs,'raw')
        spring = None
        if month in SPRING and adj['passed'] is not None:
            spring = timing(adj['peaks'])
        out[month] = dict(adjusted=adj,raw=raw,spring=spring,
                          omit=[score(pairs,'adjusted',i) for i in range(4)])
    def verdict(stamps):
        if any(out[t][m]['passed'] is None for t in stamps for m in ('adjusted','raw')):
            return None
        return all((out[t]['spring'] if t in SPRING else out[t]['adjusted'])['passed'] for t in stamps)
    order = sorted(WINDOWS,key=lambda w:windows[w]['files']['A']['mean_cfs'])
    low,high = [out[w]['adjusted']['peaks'].get('AC',{}).get('lag') for w in (order[0],order[-1])]
    return dict(windows=out,primary_passed=verdict(WINDOWS),spring_passed=verdict(SPRING),
                low=order[0],high=order[-1],high_shorter=high<low if None not in (high,low) else None)


def display(windows):
    views = {}
    for t,window in windows.items():
        pairs = window['pairs']
        views[t] = dict(anchors=pairs['AB']['n'])
        for mode in ('adjusted','raw'):
            peaks = score(pairs,mode)['peaks']
            views[t][mode] = dict(lags=[peaks.get(k,{}).get('lag') for k in PAIRS],
                                  curve=[round(x,6) for x in pairs['AC'][mode]])
    return views


def chart():
    src = (ROOT/'docs/canyon-pulses.js').read_text()
    return json.loads(src.split('const series = ',1)[1].split(';',1)[0])


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--live',action='store_true',help='Verify all 18 USGS CSVs and recompute')
    args = parser.parse_args()
    data = load()
    extra = sensitivity()
    require(display(data)==chart(),'display changed')
    if args.live:
        require(replay(data)==extra,'sensitivity changed')
    result = summarize(data)
    result['exploratory_only'] = {k:locate({p:x['peak'] for p,x in v.items()}) for k,v in extra.items()}
    print(json.dumps(result,indent=2))
