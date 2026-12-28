"""Two-route pressure test. Python 3.9+, standard library. No network unless --live."""
import argparse
from collections import Counter
from hashlib import sha256
import json
import math
from pathlib import Path
import re
from statistics import mean, median
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'data/research'
ARCHIVE = DATA / 'tonga-arcs.json'
PLAN = '7edd5eea94a774732cfe61667e412e8b9d5dc2559b9d1c616bdb1ad350c97fa8'
HEADERS = '8a5a4c6b90a1e2cc88c72663c6c7212f1afee3b2ae47c0d59ba87d1470a2f419'
NEAR = 'cdn d10 d47 lr2 cbd'.split()
FAR = 'pda bal fuj rls jas miz'.split()
CODES = NEAR + 'brp elz byd ern'.split() + FAR
MODELS = ['path', 'flat', 'reverse']
ROUTES = {'short': 40, 'long': 90}
HOST = 'https://amrdcdata.ssec.wisc.edu/'
CIRCLE = math.tau * 6371


def require(ok, message):
    if not ok:
        raise ValueError(message)


def checked(path, digest):
    raw = path.read_bytes()
    require(sha256(raw).hexdigest() == digest, path.name)
    return raw


def pressure(raw):
    # Store only derived contrasts, in units of 0.05 hPa.
    samples = [[] for _ in range(31*144)]
    for line in raw.decode('ascii').splitlines()[2:]:
        cols = line.split()
        require(len(cols) == 11, 'column count')
        y, j, m, day, time = map(int, cols[:5])
        h, minute = divmod(time, 100)
        require(y == 2022 and m == 1 and j == day and 1 <= day <= 31 and
                0 <= h < 24 and minute < 60 and minute % 10 == 0, 'bad timestamp')
        require(re.fullmatch(r'\d+\.\d', cols[6]), 'pressure precision')
        samples[(day-1)*144 + h*6 + minute//10].append(int(cols[6].replace('.', '')))
    counts = Counter('absent' if not x else 'duplicate' if len(x)>1 else
                     'flag' if x[0]==4440 else 'valid' for x in samples)
    p = [x[0] if len(x)==1 and x[0]!=4440 else None for x in samples]
    series = [None]*len(p)
    for i in range(3,len(p)-3):
        if None not in (p[i-3],p[i],p[i+3]):
            series[i] = 2*p[i]-p[i-3]-p[i+3]
    return dict(counts), series


def fetch():
    rows = json.loads(checked(DATA/'ice-barometers.json', HEADERS))['rows']
    stations = {}
    for k in CODES:
        r = rows[k]
        require(r['read']==160 and r['url'].startswith(HOST+'dataset/') and
                r['url'].endswith('/10min-'+k+'202201q10.txt') and r['bytes']<=280000, k)
        with urlopen(r['url'],timeout=20) as response:
            require(response.status==200 and response.url==r['url'], k)
            raw = response.read(r['bytes']+1)
        require(len(raw)==r['bytes'] and sha256(raw[:160]).hexdigest()==r['sha256'], k)
        counts, series = pressure(raw)
        stations[k] = {a:r[a] for a in ('name','doi','url','position','bytes')}
        stations[k].update(sha256=sha256(raw).hexdigest(), slots=counts, contrast=series)
    return dict(credit='Antarctic Meteorological Research and Data Center, 2022 quality-controlled observations. AMRDC Data Repository. Accessed 2026-12-27.',
                license='https://creativecommons.org/licenses/by/4.0/',
                format='Position from January file header [latitude, east longitude]. SHA-256 covers complete source file. Derived 0.05 hPa pressure contrasts, 10-minute UTC slots from 2022-01-01 00:00. Null if unavailable.',
                plan_sha256=PLAN, header_receipt_sha256=HEADERS, stations=stations)


def load():
    checked(DATA/'tonga-arcs-plan.md', PLAN)
    return json.loads(checked(ARCHIVE,'123d629fc00b9d54f6b089c1886c9df0fd8727adbe01a6b074d11fbf5b9cc22f'))


def distance(position):
    a,b,c,d = map(math.radians, [-20.546,-175.390,*position])
    return 6371*math.acos(math.sin(a)*math.sin(c)+math.cos(a)*math.cos(c)*math.cos(b-d))


def schedule(stations, route):
    km = {k:distance(stations[k]['position']) for k in CODES}
    if route == 'long':
        km = {k:CIRCLE-v for k,v in km.items()}
    center = mean(km.values())
    return {k:[math.floor((269 + x / 18.9 + 5)/10) for x in (v,center,2*center-v)]
            for k,v in km.items()}


def eligible(keys):
    return len(keys)>=8 and len(set(keys)&set(NEAR))>=2 and len(set(keys)&set(FAR))>=2


def align(stations, ticks, day, width):
    scans = {}
    for k in CODES:
        traces = []
        for t in ticks[k]:
            i = (day-1)*144+t
            x = stations[k]['contrast'][i-width:i+width+1]
            require(len(x)==2*width+1,'edge')
            traces.append(x)
        if all(None not in x for x in traces):
            scans[k] = traces
    return scans


def score(scans, keys):
    out = {}
    for j,name in enumerate(MODELS):
        columns = list(zip(*(scans[k][j] for k in keys)))
        values = [median(points) for points in columns]
        best = max(values)
        wins = [i for i,x in enumerate(values) if x==best]
        out[name] = dict(peak=best/20, offsets=[(i-len(values)//2)*10 for i in wins],
                         positive=[sum(x>0 for x in columns[i]) for i in wins])
    return out


def summarize(rows):
    event = rows.get(15)
    others = [v['path']['peak'] for day,v in rows.items() if day!=15]
    result = {'dates':len(rows),'best_other':max(others,default=None),'pass':False}
    if event:
        # Describe the control rankings without changing any planned pass conditions.
        result['jan15_by_rule'] = {}
        for model in MODELS:
            peak = event[model]['peak']
            other = [row[model]['peak'] for day,row in rows.items() if day!=15]
            result['jan15_by_rule'][model] = dict(
                peak=peak, best_other=max(other,default=None),
                rank=1+sum(v>peak for v in other), tied_others=other.count(peak),
                at_least_030_hpa=peak>=.30)
        p = event['path']
        gates = dict(coverage=len(others)>=20, unique=all(p['peak']>v for v in others),
                     flat=p['peak']>event['flat']['peak'], reverse=p['peak']>event['reverse']['peak'],
                     amplitude=p['peak']>=.3, agreement=3*min(p['positive'])>=2*len(event['keys']))
        result.update(gates=gates, passed_dates=sum(v<p['peak'] for v in others),
                      tied_dates=sum(v==p['peak'] for v in others))
        result['pass'] = all(gates.values())
    return result


def analyze(stations, route):
    ticks = schedule(stations,route)
    scans = {i:align(stations,ticks,i,ROUTES[route]//10) for i in range(1,30)}
    rows = {i:dict(keys=list(v),**score(v,v)) for i,v in scans.items() if eligible(v)}
    result = dict(summary=summarize(rows), timing=ticks, rows=rows,
                  excluded={i:list(v) for i,v in scans.items() if i not in rows})
    if 15 in rows:
        for title,drop in [('without_near',NEAR),('without_far',FAR)]:
            keys = [k for k in scans[15] if k not in drop]
            result[title] = dict(keys=keys, scores=score(scans[15],keys) if len(keys)>=4 else None)
    keys = [k for k in CODES if rows and all(k in scans[i] for i in rows)]
    fixed = {i:dict(keys=keys,**score(scans[i],keys)) for i in rows} if len(keys)>=4 else {}
    result['fixed'] = dict(keys=keys,summary=summarize(fixed) if fixed else None,rows=fixed)
    # Post hoc, compare each eligible date to the event on identical station codes.
    paired = {}
    if 15 in rows:
        for day in rows:
            subset = [k for k in scans[15] if k in scans[day]]
            if day!=15 and eligible(subset):
                paired[day] = dict(keys=subset, peaks=[score(scans[i],subset)['path']['peak']
                                                       for i in (15,day)])
    result['paired'] = paired
    result['post_hoc_date_pairs'] = len(paired)
    return result


COAST_PLAN = '9af1f85e0b677e889bbcbb779c478a938502c7cb2e679c5d864ba621b79d1cc2'
COAST_FILE = DATA / 'tonga-coast.json'
COAST = {'1612340': ('Honolulu',21.303333,-157.86453),
         '9414290': ('San Francisco',37.806305,-122.46589),
         '9455920': ('Anchorage',61.2375,-149.8904)}


def coastal_series(records):
    slots = [[] for _ in range(5*240)]
    for x in records:
        m = re.fullmatch(r'2022-01-1([3-7]) ([0-2][0-9]):([0-5][0-9])', x['t'])
        require(m,'date')
        day,hour,minute = map(int,m.groups())
        require(minute%6==0 and hour<24, 'coastal time')
        value = None
        if x['f']=='0,0,0' and x['v']:
            require(re.fullmatch(r'[0-9]+[.][0-9]',x['v']), 'coastal pressure')
            value = int(x['v'].replace('.',''))
        slots[(day-3)*240+hour*10+minute//6].append(value)
    return [x[0] if len(x)==1 else None for x in slots]


def coast_fetch():
    out = {}
    for code,(name,lat,lon) in COAST.items():
        url = ('https://api.tidesandcurrents.noaa.gov/api/prod/datagetter?begin_date=20220113'
               '&end_date=20220117&station='+code+'&product=air_pressure&time_zone=gmt&units=metric&format=json')
        with urlopen(url,timeout=20) as response:
            require(response.status==200 and response.url==url, code)
            raw = response.read(90001)
        require(len(raw)<=90000, code)
        d = json.loads(raw)
        meta = d['metadata']
        require(meta['id']==code and meta['name']==name and abs(float(meta['lat'])-lat)<.0001
                and abs(float(meta['lon'])-lon)<.0001, 'station identity')
        out[code] = dict(name=name, position=[lat,lon], url=url, sha256=sha256(raw).hexdigest(),
                         bytes=len(raw), pressure=coastal_series(d['data']))
    return dict(credit='NOAA CO-OPS air pressure, January 13–17 2022, accessed 2026-12-27.',
                format='Six-minute UTC pressure in tenths of hPa from Jan 13 00:00. Null if absent, duplicated, empty or flagged. Position from NOAA station metadata [latitude, east longitude]. Hash covers entire air pressure response.',
                plan_sha256=COAST_PLAN,stations=out)


def coast_score(row):
    slot = math.floor((269+distance(row['position'])/18.9+3)/6)
    p = row['pressure']
    days = {}
    for day in range(13,18):
        middle = slot+240*(day-13)
        values = {}
        for i in range(middle-3,middle+4):
            if None not in (p[i-5],p[i],p[i+5]):
                values[6*(i-middle)] = (2*p[i]-p[i-5]-p[i+5])/20
        days[day] = None
        if len(values)==7:
            best = max(values.values())
            days[day] = dict(peak=best, offsets=[i for i,x in values.items() if x==best])
    ok = (all(days.values()) and days[15]['peak']>=.3 and
          all(x['peak']<days[15]['peak'] for k,x in days.items() if k!=15))
    return {'minutes':6*slot,'days':days,'pass':ok}


def coast_load():
    checked(DATA/'tonga-coast-plan.md',COAST_PLAN)
    return json.loads(checked(COAST_FILE,'4ff28cb8ce2aa4378e2f261d711bdb4a036ef78b8c2ae5c6e6e89d0607f2dbe9'))


def interactive(stations):
    out = {'names':{k:stations[k]['name'] for k in CODES},'near':NEAR,'far':FAR}
    for arc,span in ROUTES.items():
        ticks = schedule(stations,arc)
        out[arc] = dict(ticks=ticks, days=[align(stations,ticks,i,span//10) for i in range(1,30)])
    return json.dumps(out,separators=(',',':'))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--live',action='store_true')
    parser.add_argument('--full',action='store_true')
    parser.add_argument('--chart',action='store_true')
    args = parser.parse_args()
    data = load()
    coast = coast_load()
    if args.live:
        require(fetch()==data,'source change')
        require(coast_fetch()==coast,'coast source change')
        import sys
        observations = list(data['stations'].values()) + list(coast['stations'].values())
        slots = sum(len(x['contrast']) for x in data['stations'].values())
        slots += sum(len(x['pressure']) for x in coast['stations'].values())
        print(f"Matched {len(observations)} response hashes, {sum(x['bytes'] for x in observations)} bytes, "
              f"{slots} time slots including missing values.", file=sys.stderr)
    if args.chart:
        print(interactive(data['stations']))
        raise SystemExit
    print(json.dumps({'coast':{k:coast_score(r) for k,r in coast['stations'].items()}}))
    for arc in ROUTES:
        result = analyze(data['stations'],arc)
        if not args.full:
            result['event'] = result.pop('rows').get(15)
            result.pop('timing')
            if 'fixed' in result:
                result['fixed']['event'] = result['fixed'].pop('rows').get(15)
        print(json.dumps({arc:result}))
