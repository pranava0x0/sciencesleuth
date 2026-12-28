"""Cross-site missing-ring comparison from six pinned NOAA files."""
import argparse
from collections import Counter
from decimal import Decimal
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path
from statistics import median, mean
import subprocess

ROOT = Path(__file__).resolve().parents[1]
PLAN = ROOT / 'data/research/ring-gaps-plan.md'
PLAN_PIN = 'a6aa3fc50bfda263beab5fc7be8d8f9784377f68b7ff3b8ee531041ad6d8a8a3'
RANK_PIN = 'c5cbbcbd9bc0126f144f78b071433ab1570077096ca531c2125555a892147dbf'
RANKS = ROOT / 'data/research/ring-gaps-picks.json'
RECEIPT = ROOT / 'docs/data/ring-gaps.json'
BASE = 'https://www.ncei.noaa.gov/pub/data/paleo/treering/measurements/northamerica/usa/'
SITES = ['nm571','az501','nm572']
FILES = {
    'nm572.rwl': (723604, '558eee6d35ebf033b7a5a1bb1db7cf9f8fabe002bbbf463380017b963c2b0529'),
    'nm572-rwl-noaa.txt': (1826214, 'dea73f20a6d9c780920115e29eab9295999200826d1eff5b07d30c3fc396ce75'),
    'nm571.rwl': (25192, '80d9f41786bc72801a18f5709065f8471d09d16f292db7df2879780f710fdc59'),
    'nm571-rwl-noaa.txt': (30480, 'b2f7fac7b22fb87cc3cd8f326a02dd90cbef973331b8885f2d8e11803fa58c14'),
    'az501.rwl': (41643, '7a32e4d9350ab02638829250e5292fca7940b12f560c90fccb5d3c9c616286eb'),
    'az501-rwl-noaa.txt': (48058, '7c3ee9890a6a055e5e77beb3eec88d24adaabd3d156e6b450e02a7e2832d3243'),
}
DECADES = range(1800,1960,10)


def read(name):
    length, digest = FILES[name]
    b = subprocess.check_output(['curl','--proto','=https','-fsSL','--max-time','45',
                                 '--max-filesize',str(length), BASE+name])
    if len(b) != length or sha256(b).hexdigest() != digest:
        raise ValueError('Source changed '+name)
    return b.decode('latin1').splitlines()


def tucson(lines, headers=3):
    records, precision = {}, {}
    for line in lines[headers:]:
        if not line.strip():
            continue
        key, start = line[:8].strip(), int(line[8:12])
        if not key or key in precision:
            raise ValueError('Unexpected series continuation')
        series = records.setdefault(key,{})
        values = [int(line[i:i+6]) for i in range(12,len(line),6) if line[i:i+6].strip()]
        if values and values[-1] in (999,-9999):
            precision[key] = 10 if values.pop()==999 else 1
        for yr,v in enumerate(values,start):
            if yr in series or v in (999,-9999):
                raise ValueError('Check chronology or terminator')
            series[yr] = v
    if records.keys() != precision.keys():
        raise ValueError('Unterminated series')
    return {(k,y):v*precision[k] if v>=0 else v for k,s in records.items()
            for y,v in s.items() if 1800<=y<1960}


def tabular(lines):
    rows = iter(l for l in lines if l and not l.startswith('#'))
    head = next(rows).split('\t')
    keys = [k.removesuffix('_raw') for k in head[1:]]
    if head[0] != 'age_CE' or len(set(keys))!=len(keys):
        raise ValueError('Unexpected columns')
    data, years = {}, set()
    for row in rows:
        year, *cols = row.split('\t')
        y = int(year)
        if not 1800<=y<1960:
            continue
        if len(cols)!=len(keys) or y in years:
            raise ValueError('Bad tabular year')
        years.add(y)
        for key, value in zip(keys,cols):
            if value!='NA':
                n = Decimal(value)*1000
                if n!=int(n):
                    raise ValueError('Unexpected precision')
                data[key,y] = int(n)
    if len(years)!=160:
        raise ValueError('Incomplete period')
    return data


def site(code):
    raw = tucson(read(code+'.rwl'), 0 if code=='nm572' else 3)
    tab = tabular(read(code+'-rwl-noaa.txt'))
    diffs = Counter((raw.get(k),tab.get(k)) for k in raw.keys()|tab.keys() if raw.get(k)!=tab.get(k))
    if diffs and (code!='nm571' or set(diffs)!={(-999,0)}):
        raise ValueError('Unreconciled width differences '+str(diffs.most_common(4)))
    return raw,tab,dict(values=len(raw), differences=diffs[-999,0],
                        negative_years=sorted(y for (s,y),v in raw.items() if v<0))


def complete(data, start, positive=False):
    rows = [[data.get((s,y),-1) for y in range(start,start+10)] for s in {s for s,y in data}]
    return [r for r in rows if min(r)>=int(positive)]


def rank(row):
    return [sum(v<x for v in row)+(1+row.count(x))/2 for x in row]


def profile(data, start, positive=False):
    rows = complete(data,start,positive)
    return dict(n=len(rows), ranks=list(map(median,zip(*(rank(r) for r in rows)))))


def choose(a,b):
    if min(a['n'],b['n'])<5:
        return {}
    x,y = a['ranks'],b['ranks']
    both = [(p+q)/2 for p,q in zip(x,y)]
    return dict(combined=both.index(min(both)), wide=both.index(max(both)),
                sandia=x.index(min(x)), catalina=y.index(min(y)))


def forecasts(sites):
    result = []
    for year in DECADES:
        row = dict(start=year)
        for name,index,positive in [('tucson',0,False),('tabular',1,False),('positive',0,True)]:
            profiles = [profile(src[index],year,positive) for src in sites]
            row[name] = dict(sites=profiles, picks=choose(*profiles))
        result.append(row)
    return dict(plan=PLAN_PIN, inputs=[src[2] for src in sites], decades=result)


GAUGE = 'https://www.ncei.noaa.gov/pub/data/ghcn/daily/all/USC00292785.dly'
GAUGE_PLAN = ROOT / 'data/research/ring-gaps-gauge.md'
GAUGE_PIN = '4565c1432151bd9734966a87bf038a8e75b704285a44b6eaefe969a974c64450'
FILE_PIN = 'b8a252a98783c47d7c22b5a024cedc72e2e3121a90aa31ea787a40ad6152d454'
RAIN_PIN = 'ce0a07966e3d76e819146bdfdec4f126d76a35e4f7a42392a0a0fd8bbe5101a0'


def season(records, year, months):
    from calendar import monthrange
    total = missing = presumed = flagged = trace = 0
    for month in months:
        y = year-int(month>=10)
        line = records.get((y,month))
        for i in range(monthrange(y,month)[1]):
            chunk = line[21+8*i:29+8*i] if line else '-9999   '
            value = int(chunk[:5])
            if value < 0:
                missing += 1
            elif chunk[6]!=' ':
                flagged += 1
            elif chunk[5]=='P':
                presumed += 1
            else:
                trace += chunk[5]=='T'
                total += value
    return dict(mm=None if missing+presumed+flagged else total/10,
                missing=missing, presumed=presumed, flagged=flagged, trace=trace)


def rain():
    b = subprocess.check_output(['curl','--proto','=https','-fsSL','--max-time','45',
                                 '--max-filesize','2000000',GAUGE])
    rows = [l for l in b.splitlines(keepends=True) if l[17:21]==b'PRCP' and 1939<=int(l[11:15])<=1959]
    if sha256(b''.join(rows)).hexdigest()!=RAIN_PIN:
        raise ValueError('Historical PRCP data changed')
    if sha256(b).hexdigest()!=FILE_PIN:
        print('Whole station file changed. Historical precipitation bytes still match.')
    obs = {}
    for line in rows:
        key = int(line[11:15]),int(line[15:17])
        if key in obs or len(line.rstrip(b'\r\n'))!=269 or not line.startswith(b'USC00292785'):
            raise ValueError('Unexpected station record')
        obs[key] = line.decode('ascii')
    return [dict(year=y, cool=season(obs,y,[10,11,12,1,2,3]), summer=season(obs,y,[7,8,9]))
            for y in range(1940,1960)]


def evaluate(decades, model='combined', variant='tucson'):
    trials = []
    for d in decades:
        picks = d[variant]['picks']
        if not picks or d['n']<20:
            continue
        z = d['zeros']
        if len(z)!=10 or not all(0<=v<=d['n'] for v in z):
            raise ValueError('Invalid zero counts')
        peak = z.index(max(z)) if max(z)>=2 and z.count(max(z))==1 else None
        i = picks[model]
        trials.append((i,peak,Fraction(z[i],d['n']),Fraction(sum(z)-z[i],9*d['n'])))
    if not trials:
        return dict(n=0)
    n = len(trials)
    hits = [sum((i+s)%10==peak for i,peak,*_ in trials) for s in range(10)]
    pick, rest = [mean(t[i] for t in trials) for i in (2,3)]
    counts = [r for r in decades if r[variant]['picks'] and r['n']>=20]
    caught = sum(r['zeros'][r[variant]['picks'][model]] for r in counts)
    total = sum(sum(r['zeros']) for r in counts)
    return dict(n=n, hits=hits, captured=caught, entries=total, picked=round(float(pick),7), rest=round(float(rest),7),
                meets_rules=n>=8 and hits[0]*2>=n and hits[0]>max(hits[1:]) and pick>0 and pick>=2*rest)


def summary(rows):
    tests = [r for r in rows if r['start']>=1860]
    for row in rows:
        if row['tucson']['picks']!=row['tabular']['picks']:
            raise ValueError('Disputed ranking winner')
    shifted_ranks = [r['start'] for r in rows
                     if r['tucson']['sites'][0]['ranks'] != r['tabular']['sites'][0]['ranks']]
    return dict(rank_differences=shifted_ranks, holdout=evaluate(tests), early=evaluate(rows[:6]),
                positive=evaluate(tests,variant='positive'),
                wide=evaluate(tests,'wide'), sandia=evaluate(tests,'sandia'),
                catalina=evaluate(tests,'catalina'))


def wetness(seasons):
    if [s['year'] for s in seasons]!=list(range(1940,1960)):
        raise ValueError('Expected both decades')
    ranks = {}
    for key in ['cool','summer']:
        values = [r[key]['mm'] for r in seasons]
        complete_values = [v for v in values if v is not None]
        ranks[key] = [None if v is None else 1+sum(u<v for u in complete_values) for v in values]
    return ranks


def build():
    pred = forecasts([site(code) for code in SITES[:2]])
    if pred != json.loads(RANKS.read_text()):
        raise ValueError('Prediction mismatch')
    target,_,audit = site('nm572')
    for d in pred['decades']:
        rows = complete(target,d['start'])
        d.update(n=len(rows), zeros=[c.count(0) for c in zip(*rows)] if rows else [0]*10)
    seasons = rain()
    return dict(picks=RANK_PIN, sources=FILES, target=audit, decades=pred['decades'],
                results=summary(pred['decades']), gauge_plan=GAUGE_PIN, station=FILE_PIN,
                precipitation=RAIN_PIN, seasons=seasons, wetness=wetness(seasons))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    group=parser.add_mutually_exclusive_group()
    group.add_argument('--write',action='store_true')
    group.add_argument('--live',action='store_true')
    args=parser.parse_args()
    for path,pin in [(RANKS,RANK_PIN),(PLAN,PLAN_PIN),(GAUGE_PLAN,GAUGE_PIN)]:
        if sha256(path.read_bytes()).hexdigest()!=pin:
            raise SystemExit('Plan or predictions changed')
    if args.write or args.live:
        current=json.dumps(build(),indent=2)+'\n'
        if args.write:
            RECEIPT.write_text(current)
        elif current!=RECEIPT.read_text():
            raise SystemExit('Live replay mismatch')
    result=json.loads(RECEIPT.read_text())
    if ([r['start'] for r in result['decades']]!=list(DECADES)
            or result['wetness']!=wetness(result['seasons'])
            or result['picks']!=RANK_PIN or result['precipitation']!=RAIN_PIN
            or result['gauge_plan']!=GAUGE_PIN or result['station']!=FILE_PIN
            or result['sources']!={k:list(v) for k,v in FILES.items()}):
        raise SystemExit('Receipt mismatch')
    for a,b in zip(json.loads(RANKS.read_text())['decades'],result['decades']):
        if any(a[k]!=b[k] for k in a):
            raise SystemExit('Frozen selection mismatch')
    if result['results']!=summary(result['decades']):
        raise SystemExit('Score mismatch')
    print(result['results'])
