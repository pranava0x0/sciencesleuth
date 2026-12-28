"""Date simulated strips of Galileo's log. Offline replay uses only Python 3.9+."""
import argparse
from datetime import date, timedelta
from hashlib import sha256
import json
from math import cos, hypot, radians, sin
from pathlib import Path
import re
from urllib.parse import urlencode
from urllib.request import Request, urlopen

DATA = Path(__file__).resolve().parents[1]/'data/research'
FIRST = date(1609,12,1)
N = (date(1610,3,1)-FIRST).days+1
WIDTH = 17
DAYS = [FIRST+timedelta(days=i) for i in range(N+WIDTH-1)]
SCALE = 149597870.7/71492
WHEEL = '232ba7dd2bbf42225c48be6721b676e8c6c079dbd4588d2781dfa68adcb6f67f'
PINS = {
    'strips-plan.md':'3638f9cc75744ffe0076c6142df644c1ce7f3d692c6b1f3ebca6edaa01ead8d9',
    'strips-counts.json':'a57377bc73d0436b9de9267d39183fb06c7c03ebd1188fafab22ced4276d9920',
    'alias-plan.md':'94cb09dc6149b5c1e96c507b19bb3dc8085485ce5d0c7e5fad3e7c1f9bec7925'
}
MODES = ('forward','mirror','reverse','both')
MOONS = ('Io','Europa','Ganymede','Callisto')


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def ledger():
    for name,pin in PINS.items():
        raw = (DATA/('jupiter-'+name)).read_bytes()
        require(sha256(raw).hexdigest()==pin,name)
    d = json.loads((DATA/'jupiter-strips-counts.json').read_bytes())
    require(d['plan_sha256']==PINS['strips-plan.md'],'plan')
    return d


def engine(astro,hour):
    output = []
    for d in DAYS:
        t = astro.Time.Make(d.year,d.month,d.day,hour,0,0)
        j = astro.GeoVector(astro.Body.Jupiter,t,False)
        moons = astro.JupiterMoons(t.AddDays(-j.Length()/173.1446326846693))
        def east(m):
            return (j.x*m.y-j.y*m.x)/hypot(j.x,j.y)*SCALE
        output.append([round(east(m),6) for m in
                       (moons.io,moons.europa,moons.ganymede,moons.callisto)])
    return output


def fetch(url,limit,contact):
    require(re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+",contact or "") is not None,"live replay requires contact email")
    request = Request(url,headers={"User-Agent": f"ScienceSleuth-JupiterStrips/1.0 (contact: {contact})"})
    with urlopen(request,timeout=30) as response:
        require(response.status==200 and response.url==url,'source changed')
        raw = response.read(limit+1)
    require(len(raw)<=limit,'size')
    return raw


def horizons(contact):
    source,records = {},{}
    for code,name in zip([599,501,502,503,504],('Jupiter',*MOONS)):
        p = dict(COMMAND=str(code),CENTER='500@399',MAKE_EPHEM='YES',EPHEM_TYPE='OBSERVER',
                 START_TIME='1609-12-01 18:00',STOP_TIME='1610-03-17 18:01',STEP_SIZE='1d',
                 QUANTITIES='1,20',ANG_FORMAT='DEG',EXTRA_PREC='YES',CSV_FORMAT='YES')
        url = 'https://ssd.jpl.nasa.gov/api/horizons.api?format=text&'+urlencode(
            {k:"'"+v+"'" for k,v in p.items()})
        raw = fetch(url,60000,contact)
        text = raw.decode()
        require(f'Target body name: {name} ({code})' in text and
                'Center body name: Earth (399)' in text and 'Center-site name: GEOCENTRIC' in text
                and 'R.A.___(ICRF)' in text and 'Date__(UT)' in text,'Horizons target or frame')
        require(text.count('$$SOE')==text.count('$$EOE')==1,'missing block')
        block = text.split('$$SOE')[1].split('$$EOE')[0]
        version = re.search(r'Target body name:.*?\{source: (.*?)\}',text)[1]
        source[name] = dict(url=url,model=version,bytes=len(raw),sha256=sha256(raw).hexdigest(),
                            block_sha256=sha256(block.encode()).hexdigest())
        rows = block.strip().splitlines()
        require(len(rows)==len(DAYS),'row count')
        records[name] = []
        for d,line in zip(DAYS,rows):
            cols = line.strip().split(',')
            month = 'Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec'.split()[d.month-1]
            require(cols[0]==f'{d.year}-{month}-{d.day:02} 18:00','date')
            ra,dec,dist = map(float,cols[3:6])
            require(0<=ra<360 and abs(dec)<90 and 3<dist<7,'units')
            records[name].append((radians(ra),radians(dec),dist))
    # Project the moon's ICRF unit direction on Jupiter's east tangent.
    def project(i,m):
        ra,_,dist = records['Jupiter'][i]
        moon,dec,_ = records[m][i]
        return round(sin(moon-ra)*cos(dec)*dist*SCALE,6)
    return source,[[project(i,m) for m in MOONS] for i in range(len(DAYS))]


def visible(positions,cut=2,gap=1):
    def count(sign):
        row = sorted(sign*x for x in positions if sign*x>=cut)
        return int(bool(row))+sum(y-x>=gap for x,y in zip(row,row[1:]))
    return str(count(1))+str(count(-1))


def distance(x,y,total=False):
    de,dw = int(x[0])-int(y[0]),int(x[1])-int(y[1])
    return abs(de+dw) if total else abs(de)+abs(dw)


def contest(strip,sky,total=False):
    # No true date passed into the search. Keep contributions by original slot.
    require(len(strip)==WIDTH and len(sky)==len(DAYS),'calendar')
    for mode in MODES[:1] if total else MODES:
        for start in range(N):
            losses = {}
            for i,obs in enumerate(strip):
                if obs=='-':
                    continue
                j = WIDTH-1-i if mode in ('reverse','both') else i
                pred = sky[start+j]
                losses[i] = distance(obs,pred[::-1] if mode in ('mirror','both') else pred,total)
            yield (start,mode),losses


def summarize(strip,sky,total=False):
    losses = dict(contest(strip['counts'],sky,total))
    answer = DAYS.index(date.fromisoformat(strip['start']))
    truth = answer,'forward'
    nights = losses[truth]
    require(len(nights)>=8,'insufficient nights')
    scores = {k:sum(v.values()) for k,v in losses.items()}
    def best(keys):
        keys = list(keys)
        low = min(scores[k] for k in keys)
        return [low,[[DAYS[i].isoformat(),m] for i,m in keys if scores[i,m]==low]]
    def unique(i):
        adjusted = {k:v-losses[k][i] for k,v in scores.items()}
        return all(adjusted[truth]<v for k,v in adjusted.items() if k!=truth)
    failed = [i for i in nights if not unique(i)]
    better = sum(v<scores[truth] for v in scores.values())
    tied = sum(v==scores[truth] for v in scores.values())
    return dict(error=scores[truth],exact=sum(v==0 for v in nights.values()),
                nights=len(nights),rank=better+1,tied=tied,best=best(scores),
                other_start=best(k for k in scores if k[0]!=answer),
                by_mode={m:best(k for k in scores if k[1]==m) for m in (MODES[:1] if total else MODES)},
                failed_omission_offsets=failed,passed=not (better or tied!=1 or failed),
                neighbors=[[scores[answer+sign*lag,'forward'] for lag in (6,7,8)] for sign in (-1,1)])


def analyze(ledger,grids):
    out = {}
    for label,positions in grids.items():
        sky = list(map(visible,positions))
        ideal = [visible(x,1,0) for x in positions]
        results = []
        for strip in ledger['strips']:
            r = summarize(strip,sky)
            start = DAYS.index(date.fromisoformat(strip['start']))
            r['ideal'] = sum(distance(ideal[start+i],v) for i,v in enumerate(strip['counts']) if v!='-')
            if label in ('18','JPL'):
                r['total_only'] = summarize(strip,sky,True)
            results.append(r)
        out[label] = results
    return out


MODEL = '6c74c26c4aeedeaa4fd3f610543aaac8d94966b871fff7b4ad900796d3e903d0'
GAP_PLAN = 'd8a2698b1cc0756f9abdf441b3e6f6b6a69b553f131e7fba49f3e07802656e82'


def load():
    d = ledger()
    raw = (DATA/'jupiter-strips-model.json').read_bytes()
    require(sha256(raw).hexdigest()==MODEL,'model changed')
    require(sha256((DATA/'jupiter-gaps-plan.md').read_bytes()).hexdigest()==GAP_PLAN,'gap plan')
    model = json.loads(raw)
    require(model['pins']==PINS and model['wheel_sha256']==WHEEL,'model inputs')
    return d,model


def gap_search(strip,sky):
    from itertools import combinations
    from math import comb
    original = strip['counts']
    obs = [x for x in original if x!='-']
    masks = list(combinations(range(WIDTH),len(obs)))
    best,optimal,better,equal = 999,[],0,0
    truth = (DAYS.index(date.fromisoformat(strip['start'])),'forward')
    target = sum(distance(v,sky[truth[0]+i]) for i,v in enumerate(original) if v!='-')
    for start in range(N):
        for mode in MODES:
            order = list(range(WIDTH))
            if mode in ('reverse','both'):
                order.reverse()
            pred = [sky[start+i] for i in order]
            if mode in ('mirror','both'):
                pred = [v[::-1] for v in pred]
            errors = [[distance(x,v) for v in pred] for x in obs]
            for mask in masks:
                loss = sum(row[j] for row,j in zip(errors,mask))
                better += loss<target
                equal += loss==target
                if loss<=best:
                    if loss<best:
                        best,optimal = loss,[]
                    optimal.append(dict(start=str(DAYS[start]),mode=mode,
                        gaps=[i+1 for i in range(WIDTH) if i not in mask],
                        first_observed=str(DAYS[start+order[mask[0]]])))
    return dict(attempts=N*len(MODES)*comb(WIDTH,len(obs)),original=target,
                better=better,equal=equal,minimum=best,optimal=optimal)


def verify_sources(model,contact):
    src,positions = horizons(contact)
    for name,r in src.items():
        # Online response headers contain request times. Pin the exact numeric block.
        for key in ('model','url','block_sha256'):
            require(r[key]==model['horizons'][name][key],name+' '+key)
    require(positions==model['grids']['JPL'],'projection changed')


def verify_engine(astro,model):
    for h in (17,18,19):
        actual = engine(astro,h)
        expected = model['grids'][str(h)]
        for a,b in zip(actual,expected):
            require(max(abs(x-y) for x,y in zip(a,b))<.000002 and
                    visible(a)==visible(b) and visible(a,1,0)==visible(b,1,0),'engine changed')


def one_point(strip,sky):
    """Exploratory changes to one recorded count, preserving at least one point."""
    changes = []
    for i,value in enumerate(strip['counts']):
        if value=='-':
            continue
        for side in (0,1):
            for delta in (-1,1):
                counts = list(map(int,value))
                counts[side] += delta
                if min(counts)<0 or not 1<=sum(counts)<=4:
                    continue
                log = strip['counts'].copy()
                log[i] = ''.join(map(str,counts))
                scores = {k:sum(v.values()) for k,v in contest(log,sky)}
                low = min(scores.values())
                winners = [[str(DAYS[k]),m] for (k,m),v in scores.items() if v==low]
                changes.append(dict(offset=i,replacement=log[i],minimum=low,winners=winners))
    return dict(trials=len(changes),exceptions=[x for x in changes
                if x['winners']!=[[strip['start'],'forward']]])


def results(d,model):
    grids = model['grids']
    sky = list(map(visible,grids['18']))
    return dict(scores=analyze(d,grids),gaps=[gap_search(s,sky) for s in d['strips']],
                exploratory_changes=[one_point(s,sky) for s in d['strips']],
                crosscheck=dict(disagreements=sum(visible(row)!=v for row,v in zip(grids['JPL'],sky)),
                    max_radii=max(abs(x-y) for a,b in zip(grids['18'],grids['JPL']) for x,y in zip(a,b))))


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--live',action='store_true',help='Regenerate Horizons positions')
    parser.add_argument('--contact',help='Your contact email for the JPL live request User-Agent')
    parser.add_argument('--engine',action='store_true',help='Use installed astronomy-engine 2.1.19')
    parser.add_argument('--book',type=Path,help='Check a local copy of the original HTML without downloading')
    args = parser.parse_args()
    d,model = load()
    if args.live:
        verify_sources(model,args.contact)
    if args.book:
        require(sha256(args.book.read_bytes()).hexdigest()==d['sha256'],'Carlos edition changed')
    if args.engine:
        import astronomy
        from importlib.metadata import version
        require(version('astronomy-engine')=='2.1.19','engine version')
        verify_engine(astronomy,model)
    print(json.dumps(results(d,model),indent=2))
