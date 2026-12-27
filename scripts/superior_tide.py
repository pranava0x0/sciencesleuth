"""Lake Superior lunar-clock comparison. Standard library Python 3.9+."""
import argparse
from collections import Counter
from datetime import date, timedelta
from decimal import Decimal
from hashlib import sha256
import json
from math import atan2, cos, degrees, fsum, hypot, radians, sin
from pathlib import Path
import re
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT/'data/research'
PLAN = '27ddc08a0d67bbea1cc17d78caf50540a2b16c9024dc5ebe5ba33724a7fcb01e'
STATIONS = {
    '9099064': ('Duluth',46.77575,-92.092026),
    '9099004': ('Point Iroquois',46.484444,-84.63084),
    '9099090': ('Grand Marais, Lake Superior',47.748554,-90.34128),
    '9099018': ('Marquette C.G.',46.545555,-87.37861)
}
PAIRS = {'ends':('9099064','9099004'),'inner':('9099090','9099018')}
EPOCH = date(2018,1,1)
M2 = 28.9841042
SPEED = {'lunar':M2, 'solar':30., **{f'offset{k:+d}':M2+15*k/200 for k in range(-10,11) if k}}
METRICS = ('cc','cs','ss','cy','sy','yy')


def require(ok,reason):
    if not ok:
        raise ValueError(reason)


def url(code,year):
    return ('https://api.tidesandcurrents.noaa.gov/api/prod/datagetter?'
            f'begin_date={year}0101&end_date={year}1231&station={code}'
            '&product=hourly_height&datum=IGLD&time_zone=gmt&units=metric&format=json')


def parse(raw,code,year):
    data = json.loads(raw)
    meta = data['metadata']
    name,lat,lon = STATIONS[code]
    require(meta['id']==code and meta['name']==name and abs(float(meta['lat'])-lat)<.001
            and abs(float(meta['lon'])-lon)<.001, 'station metadata mismatch '+code)
    slots = [[] for _ in range(365*24)]
    for row in data['data']:
        m = re.fullmatch(r'(\d{4}-\d\d-\d\d) (\d\d):00',row['t'])
        require(m,'not hourly')
        day = date.fromisoformat(m[1])
        h = int(m[2])
        require(day.year==year and h<24,'outside calendar')
        flags,level = row['f'],row['v']
        require(re.fullmatch('[01],[01]',flags),'unknown flag')
        value = None
        if level and flags=='0,0':
            require(re.fullmatch(r'\d+(?:\.\d{1,3})?',level),'invalid level')
            value = int(1000*Decimal(level))
            require(170000<value<200000,'unexpected units')
        slots[(day-date(year,1,1)).days*24+h].append(value)
    counts = Counter('missing' if not x else 'duplicate' if len(x)>1 else
                     'flag_or_empty' if x[0] is None else 'valid' for x in slots)
    receipt = dict(name=name,url=url(code,year),bytes=len(raw),sha256=sha256(raw).hexdigest(),
                   rows=len(data['data']),slots=dict(counts))
    return receipt,[x[0] if len(x)==1 else None for x in slots]


def center(series):
    mean = fsum(series)/len(series)
    return [x-mean for x in series]


def paired(west,east,year):
    require(len(west)==len(east)==8760,'expected two full non-leap calendars')
    days = []
    for i in range(365):
        w,e = west[i*24:i*24+24],east[i*24:i*24+24]
        if None not in w and None not in e:
            d = date(year,1,1)+timedelta(days=i)
            days.append((d,center([a-b for a,b in zip(w,e)]),center(w),center(e)))
    return days


def products(days,speed,series=1):
    c,s,y = [],[],[]
    for d,*columns in days:
        start = (d-EPOCH).days*24
        angles = [radians((start+h)*speed % 360) for h in range(24)]
        c.extend(center([cos(t) for t in angles]))
        s.extend(center([sin(t) for t in angles]))
        y.extend(columns[series-1])
    def dot(x,z):
        return round(fsum(a*b for a,b in zip(x,z)),7)
    return dict(zip(METRICS,[dot(c,c),dot(c,s),dot(s,s),dot(c,y),dot(s,y),dot(y,y)]))


def fit(m):
    det = m['cc']*m['ss']-m['cs']**2
    require(det>0,'unidentified harmonic')
    a = (m['ss']*m['cy']-m['cs']*m['sy'])/det
    b = (m['cc']*m['sy']-m['cs']*m['cy'])/det
    return [a,b]


def acquire(year,codes):
    require(year in (1997,2006,2015,2018,2023,2025),'year')
    levels,files = {},{}
    for code in codes:
        link = url(code,year)
        with urlopen(link,timeout=30) as r:
            require(r.status==200 and r.url==link,'unexpected response')
            raw = r.read(800001)
        require(len(raw)<=800000,'oversize')
        files[code],levels[code] = parse(raw,code,year)
    return files,levels


def collect(year, folded=None):
    require(year in (2018,2023),'year')
    files,levels = acquire(year,STATIONS)
    records = {}
    for key,(w,e) in PAIRS.items():
        days = paired(levels[w],levels[e],year)
        if folded is not None:
            folded[key] = fold(days)
        months = []
        for month in range(1,13):
            group = [x for x in days if x[0].month==month]
            months.append(dict(n=len(group),days=[x[0].day for x in group],
                               lunar=products(group,M2)))
        grid = {k:products(days,v) for k,v in SPEED.items()}
        record = dict(west=w,east=e,n=len(days),months=months,grid=grid,
                      shores={k:products(days,M2,j) for j,k in [(2,w),(3,e)]})
        if year==2018:
            record['frozen'] = {k:fit(m) for k,m in grid.items()}
        records[key] = record
    return dict(year=year,accessed='2026-12-27',plan_sha256=PLAN,
                source='NOAA CO-OPS verified hourly heights, IGLD, GMT. Derived statistics only.',
                units='Daily centered mm. c and s are centered cosine and sine. Products are sums, y is west minus east or the indicated shore. Frozen coefficients are [cos, sin].',
                epoch='2018-01-01 00:00 UTC',degrees_per_hour=SPEED,files=files,pairs=records)


TRAIN = '24050e6ef139f0b6816add844568a2db4c680e14b232871e229c11786b8dad91'
SHIFT = ((date(2023,1,1)-EPOCH).days*24*M2)%360


def reset(coeff):
    # The restarted predictor uses angle theta minus the accumulated phase.
    a,b = coeff
    c,s = cos(radians(SHIFT)),sin(radians(SHIFT))
    return [a*c-b*s,a*s+b*c]


def phase(ab):
    return degrees(atan2(ab[1],ab[0]))%360


def separation(a,b):
    return abs((phase(a)-phase(b)+180)%360-180)


def gain(m,ab):
    a,b = ab
    return 2*(a*m['cy']+b*m['sy'])-a*a*m['cc']-2*a*b*m['cs']-b*b*m['ss']


def skill(m,ab):
    return gain(m,ab)/m['yy'] if m['yy'] else None


def quality(r):
    return r['n']>=300 and len(r['months'])==12 and min(x['n'] for x in r['months'])>=18


def describe(ab):
    return dict(amplitude_mm=hypot(*ab),phase_deg=phase(ab))


def analyze(a,b):
    coeff = a['frozen']
    require(coeff=={k:fit(v) for k,v in a['grid'].items()},'stale fit')
    annual = b['grid']['lunar']
    wave = coeff['lunar']
    scores = {k:skill(b['grid'][k],v) for k,v in coeff.items()}
    scores['reset'] = skill(annual,reset(wave))
    best = max((k for k in scores if k!='lunar'),key=scores.get)
    months,omit = [],[]
    for month in b['months']:
        m = month['lunar']
        rest = {k:annual[k]-m[k] for k in METRICS}
        months.append(skill(m,wave))
        omit.append(skill(rest,wave))
    wins = sum(x is not None and x>0 for x in months)
    hold = fit(annual)
    difference = separation(wave,hold)
    gates = dict(training=quality(a),holdout=quality(b),positive=scores['lunar']>0,
                 controls=scores['lunar']>scores[best],months=wins>=9,phase=difference<=30)
    shores = {}
    for label,r in [('2018',a),('2023',b)]:
        w,e = [fit(r['shores'][r[direction]]) for direction in ('west','east')]
        shores[label]=dict(west=describe(w),east=describe(e),apart_deg=separation(w,e))
    return dict(train=describe(wave),refit=describe(hold),phase_gap=difference,scores=scores,
                best_control=best,wins=wins,monthly=months,omit_month=omit,gates=gates,
                passed=all(gates.values()),shores=shores,
                opposed=all(v['apart_deg']>=120 for v in shores.values()))


def read(name,digest):
    raw=(DATA/name).read_bytes()
    require(sha256(raw).hexdigest()==digest,'changed '+name)
    return json.loads(raw)


TEST = '28e82414ca7518501ec1b2793835b7a70a6af9014d7abcfdefe7bd72bfca67c7'
NODE_PLAN = '91e50f61d2dce1dfa13dd809024208c45b97291270d37236a77751baba2e984c'
CYCLES = [('1997','2006'),('2015','2025')]


def node_collect():
    years = {}
    w,e = PAIRS['ends']
    def terms(days):
        return dict(n=len(days),lunar=products(days,M2),solar=products(days,30))
    for high,low in CYCLES:
        source = {}
        for stamp in (high,low):
            year = int(stamp)
            files,levels = acquire(year,[w,e])
            source[stamp] = days = paired(levels[w],levels[e],year)
            months = []
            for m in range(1,13):
                group = [x for x in days if x[0].month==m]
                months.append(dict(days=[x[0].day for x in group],**terms(group)))
            years[stamp] = dict(files=files,months=months,**terms(days))
        def calendar(x):
            return x[0].month,x[0].day
        common = set(map(calendar,source[high])) & set(map(calendar,source[low]))
        for stamp in (high,low):
            years[stamp]['common'] = terms([x for x in source[stamp] if calendar(x) in common])
    return dict(plan_sha256=NODE_PLAN,accessed='2026-12-27',
                source='NOAA CO-OPS verified hourly heights, IGLD, GMT. Duluth minus Point Iroquois.',
                units='Derived cross products as in superior-tide-fit.json. Common restricts to shared month/day positions within each pair.',
                years=years)


def amplitude(r,term='lunar',omit=None):
    m = r[term]
    if omit is not None:
        m = {k:m[k]-r['months'][omit][term][k] for k in METRICS}
    return hypot(*fit(m))


def compare(years):
    results = []
    for hi,lo in CYCLES:
        a,b = years[hi],years[lo]
        high,low = amplitude(a),amplitude(b)
        ratio = high/low
        n = a['common']['n']
        require(n==b['common']['n'],'calendar overlap')
        results.append(dict(years=[hi,lo],high=high,low=low,delta=high-low,ratio=ratio,
            closer=abs(ratio-1.038/.963)<abs(ratio-1),
            solar_delta=amplitude(a,'solar')-amplitude(b,'solar'),
            omit=[amplitude(a,omit=m)-amplitude(b,omit=m) for m in range(12)],
            common_days=n,common_delta=amplitude(a['common'])-amplitude(b['common']) if n>=250 else None,
            common_ratio=amplitude(a['common'])/amplitude(b['common']) if n>=250 else None))
    lunar = sum(p['delta'] for p in results)/2
    solar = sum(p['solar_delta'] for p in results)/2
    covered = {k:quality(r) for k,r in years.items()}
    eligible = all(covered.values())
    success = all(p['delta']>0 and min(p['omit'])>0 for p in results) and lunar>abs(solar)
    return dict(qualified=covered,pairs=results,lunar_mean=lunar,solar_mean=solar,
                passed=success if eligible else None)


def quarters(years):
    """Descriptive only. Fit one quarter alone, then omit it and refit."""
    def amp(year,q,exclude):
        months = years[year]['months']
        selected = [m['lunar'] for i,m in enumerate(months) if (i//3==q)!=exclude]
        return hypot(*fit({k:fsum(x[k] for x in selected) for k in METRICS}))
    return {hi:{name:[amp(hi,q,exclude)-amp(lo,q,exclude) for q in range(4)]
                for name,exclude in [('only',False),('omit',True)]} for hi,lo in CYCLES}


def fold(days):
    """Display only. Pool complete days by M2 phase since the start of 2023."""
    bins = [[] for _ in range(24)]
    for d,y,*_ in days:
        start = (d-EPOCH).days*24
        angles = [(start+i)*M2%360 for i in range(24)]
        c = center([cos(radians(x)) for x in angles])
        s = center([sin(radians(x)) for x in angles])
        for theta,row in zip(angles,zip(y,c,s)):
            bins[int(((theta-SHIFT)%360)//15)].append(row)
    return [dict(n=len(group),**{k:round(fsum(v)/len(group),9)
                                for k,v in zip(('y','c','s'),zip(*group))}) for group in bins]


NODE_HASH = '539fc0ccce142566d4c5e4dd0b980f702e5666a63c8122e993174865b6ad506b'


def display(train,test,bins):
    return dict(shift=SHIFT, speed=M2, pairs={k:dict(
        wave=train['pairs'][k]['frozen']['lunar'], stats=test['pairs'][k]['grid']['lunar'],
        days=test['pairs'][k]['n'], bins=bins[k]) for k in PAIRS})


def payload(x):
    return json.dumps(x,separators=(',',':'))


CHART = '7ab0a94b9ec4cb718afd725440574e822ef22cfff12d0904e1b92b30a202a6aa'


def load():
    for name,digest in [('tide',PLAN),('nodes',NODE_PLAN)]:
        path = DATA/f'superior-{name}-plan.md'
        require(sha256(path.read_bytes()).hexdigest()==digest,'changed plan')
    a = read('superior-tide-fit.json',TRAIN)
    b = read('superior-tide-holdout.json',TEST)
    c = read('superior-nodes.json',NODE_HASH)
    require(a['plan_sha256']==b['plan_sha256']==PLAN and c['plan_sha256']==NODE_PLAN,'plan')
    require(a['degrees_per_hour']==b['degrees_per_hour']==SPEED,'speed grid')
    return a,b,c


def chart():
    page=(ROOT/'docs/superior-tide.html').read_text()
    raw=re.search(r'id="fold">(.+?)</script>',page)[1]
    require(sha256(raw.encode()).hexdigest()==CHART,'chart changed')
    return json.loads(raw)


def verify(actual,expected):
    # Allow small differences in platform trig functions. All file hashes stay exact.
    if isinstance(expected,dict):
        require(actual.keys()==expected.keys(),'fields')
        for k,v in expected.items():
            verify(actual[k],v)
    elif isinstance(expected,list):
        require(len(actual)==len(expected),'list length')
        for x,y in zip(actual,expected):
            verify(x,y)
    elif isinstance(expected,float):
        require(abs(actual-expected)<1e-6,'numeric drift')
    else:
        require(actual==expected,'source or metadata changed')


def live(a,b,c):
    bins = {}
    verify(collect(2018),a)
    verify(collect(2023,bins),b)
    verify(node_collect(),c)
    verify(display(a,b,bins),chart())


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--live',action='store_true',help='Recheck 16 NOAA records including the chart bins')
    args = parser.parse_args()
    a,b,c = load()
    if args.live:
        live(a,b,c)
    print(json.dumps(dict(reset_degrees=SHIFT,
                          scores={k:analyze(a['pairs'][k],b['pairs'][k]) for k in PAIRS},
                          nodal=compare(c['years']), exploratory_quarters=quarters(c['years'])),indent=2))
