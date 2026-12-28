"""Reproduce the Antarctic temperature clock with just the Python standard library."""
import argparse
from collections import defaultdict
import csv
from datetime import datetime, timedelta
import gzip
from hashlib import sha256
import io
import json
from math import atan2, degrees, hypot
from pathlib import Path
import re
from statistics import median
from urllib.request import Request, urlopen
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
NOTE = ROOT / 'data/research/antarctic-clock-plan.md'
DATA = ROOT / 'data/research/antarctic-clock.json'
PLAN = '64429dcd40fb4647238475044b40175acdcb0c990f8cca6133c3c405e88dd1bc'
BASE = 'https://noaa-isd-pds.s3.amazonaws.com/'
BAS = 'https://legacy.bas.ac.uk/met/metlog/stations.list.html'
YEARS = ('2019', '2022')
START = {'summer':12,'winter':6}
WMO = ('89002','89022','89034','89062','89512','89532','89542','89564','89571','89606','89664')
SPAN = 'bytes=2400000-2499999'


def require(ok, why):
    if not ok:
        raise ValueError(why)


def digest(data):
    return sha256(data).hexdigest()


def read(url, span=None):
    request = Request(url, headers={'Range':span} if span else {})
    with urlopen(request,timeout=15) as r:
        require(r.url==url and r.status==(206 if span else 200),'wrong source')
        if span:
            require(r.headers['Content-Range'].startswith('bytes 2400000-2499999/'),'wrong span')
        data = r.read(150001)
        require(0<len(data)<=150000 and (not span or len(data)==100000),'size')
        return data


def roster(raw):
    rows = re.findall(r'<tr><td>(.*?)</td><td>(\d{5})</td><td>([-.\d]+)</td><td>([.\d]+)</td>',
                      raw.decode('latin1'))
    require(len(rows)==30,'BAS table changed')
    return {code:[-float(lat),float(lon)] for _,code,lon,lat in rows if 67.5<=float(lat)<90}


def listing(xml,year):
    root = ET.fromstring(xml)
    require(root.findtext('{*}IsTruncated')=='false','partial listing')
    result = defaultdict(list)
    for node in root.findall('{*}Contents'):
        key = node.findtext('{*}Key')
        match = re.fullmatch(f'isd-lite/data/{year}/(89[0-9]{{3}})0-[0-9]{{5}}-{year}.gz',key)
        if match:
            result[match[1]].append(key)
    return result


def stations(raw,bas,indices):
    eligible = sorted(w for w in bas if all(len(indices[y].get(w,[]))==1 for y in YEARS))
    require(tuple(eligible)==WMO,'unexpected station selection')
    history = {}
    for row in csv.reader(raw.decode('latin1').splitlines()[1:-1]):
        if len(row)==11:
            key = '-'.join(row[:2])
            if key in history:
                require(key[:5] not in WMO,'duplicate station metadata')
            history[key] = row
    result = {}
    for w in WMO:
        keys = [indices[year][w][0].split('/')[-1][:12] for year in YEARS]
        require(keys[0]==keys[1] and keys[0] in history,'history key')
        row = history[keys[0]]
        pos = list(map(float,row[6:8]))
        require(-90<pos[0]<=-67.5 and abs(pos[0]-bas[w][0])<1 and
                abs(pos[1]-bas[w][1])<5 and row[9]<='20190610' and row[10]>='20221231',
                'station mismatch')
        result[w] = dict(key=keys[0],name=row[2],position=pos,bas=bas[w])
    return result


def slots(year,month):
    midnight = datetime(int(year),month,11)
    return [midnight+timedelta(hours=6*i) for i in range(-2,84)]


def decode(raw,year):
    with gzip.GzipFile(fileobj=io.BytesIO(raw)) as stream:
        text = stream.read(800001)
    require(0<len(text)<=800000,'decompressed size')
    rows = defaultdict(list)
    for line in text.decode('ascii').splitlines():
        fields = line.split()
        require(len(fields)==12 and fields[0]==year,'malformed record')
        stamp = datetime(*map(int,fields[:4]))
        value = int(fields[4])
        require(value==-9999 or -1000<=value<=500,'temperature')
        rows[stamp].append(value)
    def one(t):
        values = rows.get(t,[])
        if len(values)>1:
            return 'duplicate'
        if not values:
            return None
        return values[0]
    return {season:[one(t) for t in slots(year,m)] for season,m in START.items()}


def acquire(fetch=read):
    bas_raw = fetch(BAS)
    bas = roster(bas_raw)
    indices = {year:listing(fetch(BASE+'?list-type=2&prefix=isd-lite/data/'+year+'/89'),year)
               for year in YEARS}
    hist = fetch(BASE+'isd-history.csv',SPAN)
    sites = stations(hist,bas,indices)
    tracks = {}
    for year in YEARS:
        tracks[year] = {}
        for w in WMO:
            key = indices[year][w][0]
            raw = fetch(BASE+key)
            tracks[year][w] = dict(path=key,bytes=len(raw),sha256=digest(raw),**decode(raw,year))
    return dict(plan_sha256=PLAN,accessed_utc='2026-12-27',base=BASE,bas_url=BAS,
                bas_sha256=digest(bas_raw),history_path='isd-history.csv',history_range=SPAN,
                history_span_sha256=digest(hist),bas_eligible=sorted(bas),
                format='Derived NOAA ISD-Lite subset. Each vector starts 10 December or 10 June at 12 UTC, every six hours to the 21st center date at 18 UTC inclusive. Tenths Celsius. Null absent, -9999 missing, duplicate excluded. Coordinates latitude then east longitude.',
                stations=sites,tracks=tracks)


def wrap(deg):
    return (deg+180)%360-180


def estimate(samples):
    """No station identity, location or reference longitude enters this estimator."""
    require(len(samples)==86 and all(t in (None,'duplicate') or
            (type(t) is int and (t==-9999 or -1000<=t<=500)) for t in samples),'bad temperature grid')
    days = []
    sx = sy = 0
    for i in range(21):
        z = samples[4*i:4*i+6]
        if any(v in (None,-9999,'duplicate') for v in z):
            continue
        days.append(i+1)
        a,b,c,d,e,f = z
        sx += 2*c-a-e
        sy += 2*d-b-f
    peak = degrees(atan2(sy,sx))%360/15 if sx or sy else None
    return dict(days=days,n=len(days),amplitude=hypot(sx,sy)/(40*len(days)) if days else None,
                peak=peak,longitude=wrap(210-15*peak) if peak is not None else None)


def error(est,truth):
    return None if est is None else abs(wrap(est-truth))


def counts(values,order,sites,field):
    def hits(season,shift=0):
        total = 0
        for i,w in enumerate(order):
            lon = sites[order[(i+shift)%len(order)]][field][1]
            diff = error(values[w][season]['longitude'],lon)
            total += diff is not None and diff<=30
        return total
    n = len(order)
    summer,winter = hits('summer'),hits('winter')
    shifts = [hits('summer',k) for k in range(1,n)]
    null = median(shifts) if shifts else None
    status = 'insufficient' if n<6 else ('pass' if summer>max(n/2,winter,null) else 'fail')
    return dict(summer=summer,winter=winter,shifts=shifts,median=null,status=status)


def analyze(data):
    sites = data['stations']
    require(tuple(sorted(sites))==WMO and set(data['tracks'])==set(YEARS),'cohort')
    results = {}
    for y in YEARS:
        values = {}
        for w in WMO:
            station = data['tracks'][y][w]
            require(station['path']==f"isd-lite/data/{y}/{sites[w]['key']}-{y}.gz",'source identity')
            values[w] = {}
            for name in START:
                row = estimate(station[name])
                row['error'] = error(row['longitude'],sites[w]['position'][1])
                values[w][name] = row
        paired = [w for w in WMO if all(v['n']>=14 for v in values[w].values())]
        results[y] = dict(paired=paired,noaa=counts(values,paired,sites,'position'),
                          bas=counts(values,paired,sites,'bas'),values=values)
    return results


# Separate post hoc source diagnostic. It cannot enter the clock estimator.
FULL = 'https://noaa-global-hourly-pds.s3.amazonaws.com/2022/'
GAP = ROOT / 'data/research/antarctic-clock-gap.json'
GAP_NOTE = ROOT / 'data/research/antarctic-clock-gap-plan.md'
GAP_PLAN = '19c6a8f445b32ccb72db6316612acf0587987ea0efe07716df4a0375e9ca06fc'


def segment(url,span):
    with urlopen(Request(url,headers={'Range':'bytes='+span}),timeout=15) as r:
        require(r.url==url and r.status==206,'no partial response')
        match = re.fullmatch(r'bytes (\d+)-(\d+)/(\d+)',r.headers.get('Content-Range',''))
        require(match,'no span')
        start,end,size = map(int,match.groups())
        require((start,end)==((0,1200) if span=='0-1200' else (size-160000,size-1)),'bad span')
        raw = r.read(160001)
        require(len(raw)==end-start+1,'short range')
        return raw,dict(first=start,last=end,size=size,sha256=digest(raw))


def diagnose(header,tail,station):
    names = next(csv.reader([header.splitlines()[0].decode('ascii')]))
    require(names[:2]==['STATION','DATE'] and 'TMP' in names,'bad header')
    temps = []
    for row in csv.reader(tail.split(b'\n',1)[1].decode('utf8').splitlines(),strict=True):
        require(len(names)==len(row) and row[0]==station,'unverified hourly source')
        t = datetime.fromisoformat(row[1])
        temp = row[names.index('TMP')].split(',')[0]
        require(t.year==2022 and re.fullmatch(r'[+-]\d{4}',temp),'hourly schema')
        temps.append((t,abs(int(temp))!=9999))
    require(temps and all(a[0]<=b[0] for a,b in zip(temps,temps[1:])), 'unsorted tail')
    dates = [datetime(2022,12,i) for i in (15,16,17)]
    half = timedelta(minutes=30)
    record = dict(first=temps[0][0].isoformat(),last=temps[-1][0].isoformat())
    if temps[0][0]>=dates[0]-half or temps[-1][0]<=dates[-1]+half:
        return dict(**record,counts=None)
    counts = []
    for day in dates:
        exact = [ok for t,ok in temps if t==day]
        counts.append([len(exact),sum(exact),sum(abs(t-day)<=half for t,_ in temps)])
    return dict(**record,counts=counts)


def gap_live(data):
    out = {}
    for w in WMO:
        station = data['stations'][w]['key'].replace('-','')
        url = FULL+station+'.csv'
        head,h = segment(url,'0-1200')
        tail,t = segment(url,'-160000')
        require(h['size']==t['size'],'different versions')
        out[w] = dict(url=url,header=h,tail=t,**diagnose(head,tail,station))
    return dict(plan_sha256=GAP_PLAN,accessed_utc='2026-12-27',
                format='NOAA Global Hourly. Inclusive byte ranges, zero based. First and last complete parsed timestamps in tail. Counts in order Dec 15, 16, 17 at 00 UTC. Triples are exact rows, exact rows with nonmissing TMP, all rows within plus or minus 30 minutes. Null if not bracketed.',
                sites=out)


def verify(live=False):
    for file,checksum in [(DATA,'e6ad36c85b25a051ffb3149266d2436bb20fc6f18c1159b08025a770eb570dcc'),
                          (GAP,'0e8059a7e453a1b0010bbc82e41a1a0df2c0ed547b9b320cc215edffe24c2b3c'),
                          (NOTE,PLAN),(GAP_NOTE,GAP_PLAN)]:
        require(digest(file.read_bytes())==checksum, 'changed '+file.name)
    data,gap = (json.loads(path.read_text()) for path in (DATA,GAP))
    require(data['plan_sha256']==PLAN and gap['plan_sha256']==GAP_PLAN,'plan')
    if live:
        require(acquire()==data,'Lite source or metadata changed')
        require(gap_live(data)==gap,'full archive changed')
    return data,gap,analyze(data)


def gap_summary(data,gap):
    require(set(gap['sites'])==set(WMO),'diagnostic cohort')
    out = []
    for day in (15,16,17):
        slot = slots(2022,12).index(datetime(2022,12,day))
        lite = [data['tracks']['2022'][w]['summer'][slot] for w in WMO]
        rows = [v['counts'][day-15] for v in gap['sites'].values() if v['counts'] is not None]
        out.append(dict(day=day,lite_absent=lite.count(None),covered=len(rows),
                        exact=sum(q[0]>0 for q in rows),temperature=sum(q[1]>0 for q in rows),
                        half_hour=sum(q[2]>0 for q in rows)))
    return out


def chart(data,results):
    series = {}
    for year,v in results.items():
        require(tuple(v['paired'])==WMO,'station selection changed')
        series[year] = {}
        for season in START:
            series[year][season] = [
                dict(wmo=w,actual=data['stations'][w]['position'][1],
                     **{k:round(z,6) for k,z in v['values'][w][season].items() if k!='days'})
                for w in WMO]
    return series


def summary(results):
    output = {}
    for year,v in results.items():
        metrics = {}
        for k in START:
            rows = [v['values'][w][k] for w in v['paired']]
            errors = [r['error'] for r in rows if r['error'] is not None]
            metrics[k] = dict(complete=sum(r['n'] for r in rows),
                              median_error=median(errors) if errors else None,
                              weak=sum(r['amplitude']<.25 for r in rows),
                              within_15=sum(e<=15 for e in errors))
        output[year] = dict(paired=v['paired'],noaa=v['noaa'],bas=v['bas'],metrics=metrics)
    return output


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--live',action='store_true',help='compare pinned sources in memory')
    parser.add_argument('--full',action='store_true',help='include station scores and valid day indices')
    args = parser.parse_args()
    d,g,r = verify(args.live)
    print(json.dumps(dict(replay='live' if args.live else 'offline',
                          results=r if args.full else summary(r),gap=gap_summary(d,g)),
                     indent=2,allow_nan=False))
