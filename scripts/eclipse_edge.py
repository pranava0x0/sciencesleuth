"""Compare brightness laws in the 2023 annular eclipse. Standard library + curl."""
import argparse
from datetime import datetime, timedelta
from functools import lru_cache
from hashlib import sha256
import json
from math import acos, atan, cos, exp, hypot, pi, radians, sin, sqrt, tan
from pathlib import Path
from statistics import mean, median
import subprocess

ROOT = Path(__file__).resolve().parents[1]
PLAN = ROOT/'data/research/eclipse-edge-plan.md'
REPORT = ROOT/'docs/data/eclipse-edge.json'
PLAN_PIN = '5a741d0d1ff3a03cf82ee1cc83a6f3a979e11c306ef409bd6d4692afcead00a3'
SOURCE = 'https://www.ncei.noaa.gov/pub/data/uscrn/products/subhourly01/2023/CRNS0101-05-2023-'
ELEMENTS = 'https://eclipse.gsfc.nasa.gov/SEbeselm/SEbeselm2001/SE2023Oct14Abeselm.html'
ELEMENT_PIN = '2ced4f2d1abe6e94f33fa5919f4157e790e9741a7afb52660dc6d3104ce2ecdc'
PINS = {
    'UT_Torrey_7_E': ('53149','eaebbbb445c55a9937c01b9605f858f5fa7daaa9a25e8601d5cf70f8e05ee648'),
    'CO_Cortez_8_SE': ('03061','024200639fbcc1d291557be1bfd57fb6e41fec8da0fddc995cb191a50d43e43d'),
    'NM_Socorro_20_N': ('03048','6cb1071f5789598792ebb4feeef9888cc00bf5ac1a1b5c5ae388c3f7b18e44dd'),
    'NM_Las_Cruces_20_N': ('03074','89973f394e1fbce4a66302a0ff074264b3d65d6bcccd7cb88454ea2df59aca8f'),
    'AZ_Yuma_27_ENE': ('53154','b45d1745ef8cd6264dec5d66d55cf2ec6c5dd28e4c04a860528a9a3722818af4')
}
DAY_BYTES = 288*135
FIRST = 285*DAY_BYTES
LAST = FIRST + 3*DAY_BYTES - 1
DAYS = ('13','14','15')
EARLY, LATE = (890,895,900), (1155,1160,1165)
WINDOW = range(905,1141,5)
DT = 70.5


def fetch(url, limit, digest, byte_range=None):
    cmd = ['curl','--proto','=https','-fsSL','--max-time','45','--max-filesize',str(limit)]
    if byte_range:
        cmd.extend(['--range', byte_range])
    b = subprocess.check_output(cmd+[url])
    if sha256(b).hexdigest()!=digest:
        raise ValueError('Unexpected data hash for '+url)
    return b


def parse(b, station):
    rows = b.decode('ascii').splitlines()
    if len(b)!=3*DAY_BYTES or len(rows)!=864:
        raise ValueError('Partial or oversized response')
    locs, readings = set(), {d:{} for d in DAYS}
    for i,line in enumerate(rows,1):
        row=line.split()
        end=datetime(2023,10,13)+timedelta(minutes=5*i)
        if (len(row)!=23 or row[0]!=station or row[1]+row[2]!=end.strftime('%Y%m%d%H%M')):
            raise ValueError('Unexpected station or clock')
        locs.add((float(row[7]),float(row[6])))
        if end.day<=15:
            value=int(row[10])
            readings[row[1][-2:]][end.hour*60+end.minute]=value if row[11]=='0' and value>=0 else None
    if len(locs)!=1:
        raise ValueError('Station position changed')
    return locs.pop(),readings


# Eclipse Predictions by Fred Espenak, NASA's GSFC. Longitude positive east.
def direction(minutes, lat, lon):
    t = minutes/60 + DT/3600 - 18
    dec = radians(-8.24419-.014888*t+.000001*t*t)
    h = radians(93.50170+15.003533*t+lon-DT/239.34)
    phi = radians(lat)
    c = sin(dec)*sin(phi)+cos(dec)*cos(phi)*cos(h)
    return t,dec,h,phi,c


def geometry(minutes,lat,lon):
    t,d,h,phi,_ = direction(minutes,lat,lon)
    if not -3<=t<=3:
        raise ValueError('Outside Besselian validity')
    f = 1-1/298.257223563
    u = atan(f*tan(phi))
    a,b = cos(u),f*sin(u)
    xi = a*sin(h)
    eta = b*cos(d)-a*cos(h)*sin(d)
    zeta = b*sin(d)+a*cos(h)*cos(d)
    x = .169751+t*(.4585480+t*(.0000273-.0000049*t))
    y = .334837+t*(-.2413668+t*(.0000240+.0000030*t))
    l1 = .564311-.0000891*t-.0000103*t*t-zeta*.0046882
    l2 = .018083-.0000886*t-.0000103*t*t-zeta*.0046648
    sun = (l1+l2)/2
    return (x-xi)/sun, (y-eta)/sun, (l1-l2)/(2*sun)


@lru_cache(None)
def annuli(n):
    return [(r, r*(.4+.6*sqrt(1-r*r))) for r in ((i+.5)/n for i in range(n))]


def light(distance, radius, n=800):
    if min(radius,distance)<0 or n<=0:
        raise ValueError('Invalid geometry')
    if radius==0 or distance>=1+radius:
        return 1.,1.
    if radius>=1+distance:
        return 0.,0.
    area, weighted = 0.,0.
    rings = annuli(n)
    for r,w in rings:
        if distance+r<=radius:
            continue
        if abs(distance-r)>=radius:
            fraction=1.
        else:
            fraction=1-acos(max(-1,min(1,(distance**2+r*r-radius**2)/(2*distance*r))))/pi
        area += r*fraction
        weighted += w*fraction
    return area/(n/2),weighted/sum(w for r,w in rings)


def samples(end):
    return [end-5+.25+.5*i for i in range(10)]


def clear(end,loc):
    # Only the solar direction (not the shadow) extends into the early baseline.
    cs = [direction(m,*loc)[-1] for m in samples(end)]
    return mean(1098*c*exp(-.059/c) for c in cs)


def curves(loc,n=800):
    bins=[]
    for end in WINDOW:
        values=[]
        for t in samples(end):
            x,y,k=geometry(t,*loc)
            values.append(light(hypot(x,y),k,n))
        flat, dark=map(mean,zip(*values))
        x,y,k=geometry(end-2.5,*loc)
        bins.append([end,flat,dark,x,y,k])
    return bins


def score(rows, ratios):
    eligible=[(r,v) for r,v in zip(rows,ratios) if r[1]<=.90]
    good=[(r,v) for r,v in eligible if v is not None]
    shallow=[v-r[1] for r,v in good if r[1]>=.65]
    deep=[v-r[1] for r,v in good if r[1]<=.35]
    counts=dict(expected=len(eligible),good=len(good),shallow=len(shallow),deep=len(deep))
    if len(good)*10<9*len(eligible) or min(len(shallow),len(deep))<2:
        return dict(counts,eligible=False)
    def mae(i):
        return mean(abs(v-(r[i] if i else 1)) for r,v in good)
    return dict(counts,eligible=True,uniform=mae(1),rim=mae(2),none=mae(0),
                shallow_delta=mean(shallow),deep_delta=mean(deep))


def daily(obs,loc,rows):
    def factor(times):
        if all(obs[t] is not None and obs[t]>0 for t in times):
            return median(obs[t]/clear(t,loc) for t in times)
    a,b=factor(EARLY),factor(LATE)
    out=dict(early=a,late=b,available=sum(obs[r[0]] is not None and r[1]<=.90 for r in rows))
    if not a or not b:
        return out
    data=[obs[t]/clear(t,loc) if obs[t] is not None else None for t,*_ in rows]
    scales=[a+(b-a)*(t-EARLY[1])/(LATE[1]-EARLY[1]) for t,*_ in rows]
    out['ratios']=[v/s if v is not None else None for v,s in zip(data,scales)]
    out['primary']=score(rows,out['ratios'])
    for name,f in [('first',a),('last',b)]:
        out[name]=score(rows,[v/f if v is not None else None for v in data])
    return out


def collect():
    fetch(ELEMENTS,30000,ELEMENT_PIN)
    stations={}
    for name,(station,pin) in PINS.items():
        loc,obs=parse(fetch(SOURCE+name+'.txt',3*DAY_BYTES,pin,f'{FIRST}-{LAST}'),station)
        rows=curves(loc)
        days={d:daily(obs[d],loc,rows) for d in DAYS}
        stations[name]=dict(wban=station,sha256=pin,loc=loc,rows=rows,days=days)
    return stations


def summarize(items):
    if not items:
        return dict(n=0,verdict='inconclusive')
    n=len(items)
    wins=sum(t['rim']<t['uniform'] for t in items)
    signs=sum(t['shallow_delta']>0>t['deep_delta'] for t in items)
    uniform=mean(t['uniform'] for t in items)
    rim=mean(t['rim'] for t in items)
    reduction=1-rim/uniform if uniform else None
    passed=wins>=4 and signs>=3 and reduction is not None and reduction>=.20
    return dict(n=n,wins=wins,signs=signs,uniform=uniform,rim=rim,reduction=reduction,
                verdict='inconclusive' if n<4 else ('pass' if passed else 'fail'))


def compare(stations):
    out={}
    for model in ['primary','first','last']:
        subset={name:v['days']['14'][model] for name,v in stations.items()
                if v['days']['14'].get(model,{}).get('eligible')}
        out[model]=summarize(list(subset.values()))
        if model=='primary':
            out['omissions']={s:summarize([m for k,m in subset.items() if k!=s])
                              for s in subset}
    controls=[v['days'][d]['primary'] for v in stations.values() for d in ('13','15')
              if v['days'][d].get('primary',{}).get('eligible')]
    out['placebo']=dict(n=len(controls),no_eclipse_wins=sum(t['none']<min(t['uniform'],t['rim'])
                                                          for t in controls))
    return out


def tidy(obj):
    if isinstance(obj,float):
        return round(obj,9)
    if isinstance(obj,(list,tuple)):
        return [tidy(x) for x in obj]
    if isinstance(obj,dict):
        return {k:tidy(v) for k,v in obj.items()}
    return obj


def build():
    stations=tidy(collect())
    return dict(plan=PLAN_PIN,elements=ELEMENT_PIN,byte_range=[FIRST,LAST],
                stations=stations,results=compare(stations))


def check(data):
    if (data['plan']!=PLAN_PIN or data['elements']!=ELEMENT_PIN or data['byte_range']!=[FIRST,LAST]
            or set(data['stations'])!=set(PINS) or data['results']!=compare(data['stations'])):
        raise ValueError('Unexpected receipt or score')
    for name,s in data['stations'].items():
        if ((s['wban'],s['sha256'])!=PINS[name] or set(s['days'])!=set(DAYS)
                or [r[0] for r in s['rows']]!=list(WINDOW)):
            raise ValueError('Station or time mismatch')
        for row in s['rows']:
            if len(row)!=6 or not (0<=row[1]<=1 and 0<=row[2]<=1):
                raise ValueError('Invalid model')
        for u in s['days'].values():
            if u['early'] is None or u['late'] is None:
                if set(u)!={'early','late','available'}:
                    raise ValueError('Scored without baseline')
                continue
            if len(u['ratios'])!=len(WINDOW):
                raise ValueError('Missing time slots')
            if u['available']!=u['primary']['good']:
                raise ValueError('Coverage mismatch')
            for mode in ['primary','first','last']:
                ratios=[]
                for t,v in zip(WINDOW,u['ratios']):
                    factor=u['early']+(u['late']-u['early'])*(t-895)/265
                    den={'primary':factor,'first':u['early'],'last':u['late']}[mode]
                    ratios.append(v*factor/den if v is not None else None)
                replay=score(s['rows'],ratios)
                if set(replay)!=set(u[mode]) or any(abs(val-u[mode][key])>1e-7 for key,val in replay.items()):
                    raise ValueError('Derived errors disagree')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    group=parser.add_mutually_exclusive_group()
    group.add_argument('--write',action='store_true')
    group.add_argument('--live',action='store_true')
    args=parser.parse_args()
    if sha256(PLAN.read_bytes()).hexdigest()!=PLAN_PIN:
        raise SystemExit('Plan changed')
    if args.live or args.write:
        report=build()
        check(report)
        if args.write:
            REPORT.write_text(json.dumps(report,indent=2)+'\n')
        elif report!=json.loads(REPORT.read_text()):
            raise SystemExit('Live replay mismatch')
    data=json.loads(REPORT.read_text())
    check(data)
    print(data['results'])
