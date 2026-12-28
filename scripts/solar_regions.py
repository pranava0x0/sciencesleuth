"""October 2014 USAF/NOAA Solar Region Summaries. Python 3.9+, offline by default."""
import argparse
import datetime as dt
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import re
from statistics import median
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1]
LEDGER = ROOT/'data/research/solar-regions.json'
BASE = 'https://www.ngdc.noaa.gov/stp/space-weather/swpc-products/'
DAILY = BASE+'daily_reports/solar_region_summaries/2014/10/'
WEEKLY = BASE+'weekly_reports/PRFs_of_SGD/2014/10/'
DAYS = range(1,31)
STARTS = range(1,31,2)
LIMIT = 16384


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def digest(b):
    return sha256(b).hexdigest()


def encoded(obj):
    return (json.dumps(obj, sort_keys=True, indent=2, allow_nan=False)+'\n').encode()


def dates(day):
    issue = dt.date(2014,10,day)
    return issue, issue-dt.timedelta(days=1)


def parse(raw, day):
    """Section I only. Check both the issue and the preceding validity date."""
    require(len(raw) <= LIMIT, 'oversize daily file')
    issue, valid = dates(day)
    lines = [' '.join(line.split()) for line in raw.decode('ascii').splitlines()]
    month = 'Sep' if day == 1 else 'Oct'
    require(lines[:2] == [f':Product: 10{day:02}SRS.txt', f':Issued: 2014 Oct {day:02} 0030 UTC'],
            'wrong issue')
    header = f'I. Regions with Sunspots. Locations Valid at {valid.day:02}/2400Z'
    require(lines.count(header)==1 and
            f'Report compiled from data received at SWO on {valid.day:02} {month}' in lines,
            'wrong validity date')
    i = lines.index(header)
    sections = [j for j,s in enumerate(lines) if s.startswith(('IA. ', 'II. '))]
    require(len(sections)==2 and i+2 < sections[0] and lines[sections[0]].startswith('IA. ')
            and lines[sections[1]].startswith('II. '), 'missing section boundary')
    require(lines[i+1]=='Nmbr Location Lo Area Z LL NN Mag Type', 'unexpected column header')
    rows = []
    for line in lines[i+2:sections[0]]:
        fields = line.split()
        require(len(fields)==8 and re.fullmatch(r'[0-9]{4}',fields[0]) and
                re.fullmatch(r'[NS][0-9]{2}[EW][0-9]{2}',fields[1]) and
                re.fullmatch(r'[0-9]{3}',fields[2]), 'bad spot row')
        key, loc, lo = fields[:3]
        # Rotated locations in these summaries can extend beyond W90.
        lat = int(loc[1:3]) * (1 if loc[0]=='N' else -1)
        cmd = int(loc[4:]) * (1 if loc[3]=='W' else -1)
        require(abs(lat)<=90 and int(lo)<=360, 'coordinate outside range')
        rows.append([key,lat,cmd,int(lo)])
    require(len({v[0] for v in rows})==len(rows), 'duplicate key')
    return rows


def record(day, raw):
    rows = parse(raw,day)
    issue, valid = dates(day)
    return dict(issued=issue.isoformat(), valid_at_2400=valid.isoformat(), bytes=len(raw),
                sha256=digest(raw), fields_sha256=digest(json.dumps(rows,separators=(',',':')).encode()),
                rows=rows)


def match(left, right):
    """Inputs contain only (latitude, west-positive distance) pairs."""
    matrix = [[(y-u)**2 + (x+13-v)**2 for u,v in right] for y,x in left]
    decisions = []
    for i, costs in enumerate(matrix):
        if not costs:
            decisions.append(dict(top=None,pick=None,why=['empty']))
            continue
        col = sorted(range(len(costs)),key=costs.__getitem__)[0]
        best = costs[col]
        other = [v for j,v in enumerate(costs) if j!=col]
        rival = [row[col] for k,row in enumerate(matrix) if k!=i]
        a = min(other)-best if other else None
        b = min(rival)-best if rival else None
        reasons = []
        if best > 25:
            reasons.append('distance')
        if a is not None and a < 9:
            reasons.append('row margin')
        if b is not None and b < 9:
            reasons.append('column margin')
        decisions.append(dict(top=col,cost=best,rowgap=a,colgap=b,
                              pick=None if reasons else col,why=reasons))
    return decisions


def predict(days):
    # Repeat the original coordinate-only shuffle so indices and ties are auditable.
    order = {d:sorted(rows,key=lambda row:digest(str((d,tuple(row[1:3]))).encode()))
             for d,rows in days.items()}
    predictions = {}
    for d in STARTS:
        a,b = [[tuple(v[1:3]) for v in order[t]] for t in (d,d+1)]
        predictions[d] = dict(base=match(a,b),
            removed=[match(a,b[:j]+b[j+1:]) for j in range(len(b))])
    return order,predictions


def grade(days,predictions):
    log, counts, repeats = {},Counter(),Counter()
    for d in STARTS:
        a,b = [[v[0] for v in days[t]] for t in (d,d+1)]
        entrants = sorted(set(b)-set(a))
        counts.update(left=len(a),right=len(b),entrants=len(entrants),candidates=len(a)*len(b),
                      all_deletion_candidates=len(a)*len(b)*(len(b)-1))
        results = []
        for i,trial in enumerate(predictions[d]['base']):
            key = a[i]
            pick = None if trial['pick'] is None else b[trial['pick']]
            present = key in b
            if present:
                verdict = 'correct' if pick==key else 'missed' if pick is None else 'wrong'
            else:
                verdict = 'rejected_orphan' if pick is None else 'false_orphan'
                counts['absent_candidates'] += len(b)
            counts[verdict] += 1
            row = {**trial,'id':key,'available':present,'pick':pick,'verdict':verdict}
            if present:
                repeats[key] += 1
                j = b.index(key)
                after = predictions[d]['removed'][j][i]['pick']
                row['after_removal'] = None if after is None else (b[:j]+b[j+1:])[after]
                counts['rejected_removed' if after is None else 'false_removed'] += 1
                counts['removed_alternatives'] += len(b)-1
                counts['graded_deletion_matrix_cells'] += len(a)*(len(b)-1)
            results.append(row)
        log[d] = dict(left=a,right=b,entrants=entrants,results=results)
    for k in ('wrong','false_orphan','false_removed'):
        counts[k] += 0
    counts['present'] = sum(repeats.values())
    counts['absent'] = counts['left']-counts['present']
    counts['recurring_ids'] = len(repeats)
    counts['pairs'] = len(log)
    return log,dict(counts)


def passed(c):
    return (c['pairs']==15 and c['present']>=30 and c['absent']>=5
            and c['correct']*4>=3*c['present'] and c['wrong']==c['false_orphan']==c['false_removed']==0
            and c['rejected_removed']==c['present'] and c['rejected_orphan']==c['absent'])


def wrap(x):
    return (x+180)%360-180


def residual(values, i):
    rest = values[:i]+values[i+1:]
    anchor = rest[0]
    center = median([anchor+wrap(v-anchor) for v in rest])
    return wrap(values[i]-center)


def check_day(rows):
    values = [(lo-cmd)%360 for _,_,cmd,lo in rows]
    checks = []
    for i,row in enumerate(rows):
        if len(rows)<4:
            checks.append(dict(id=row[0],tested=False))
            continue
        r = residual(values,i)
        altered = values.copy()
        altered[i] = (values[i]+15)%360
        injected = residual(altered,i)
        shifted = residual([(v+15)%360 for v in values],i)
        checks.append(dict(id=row[0],tested=True,meridian=values[i],residual=r,flag=abs(r)>2,
                           inject=injected,detected=abs(injected)>2,common=shifted,invariant=r==shifted))
    return checks


def replay(records):
    require(len(records)==30,'incomplete sample')
    days = {}
    for day,receipt in zip(DAYS,records):
        issue,valid = dates(day)
        rows = receipt['rows']
        require(receipt['issued']==issue.isoformat() and receipt['valid_at_2400']==valid.isoformat(),
                'duplicate or missing day')
        require(rows and len({r[0] for r in rows})==len(rows) and
                digest(json.dumps(rows,separators=(',',':')).encode())==receipt['fields_sha256'],
                'changed fields')
        days[day] = rows
    order,predictions = predict(days)
    grading,counts = grade(order,predictions)
    checks = {d:check_day(rows) for d,rows in order.items()}
    tested = [v for values in checks.values() for v in values if v['tested']]
    meridian = dict(rows=sum(map(len,days.values())),tested=len(tested),
                    untested_issue_days=[d for d in DAYS if len(order[d])<4],
                    flags=sum(v['flag'] for v in tested),detected=sum(v['detected'] for v in tested),
                    invariant=sum(v['invariant'] for v in tested))
    detail = dict(predictions=predictions,grading=grading,meridian=checks)
    return dict(linkage=counts,passed=passed(counts),meridian=meridian,
                controls_passed=bool(tested) and all(v['detected'] and v['invariant'] for v in tested),
                replay_sha256={key:digest(encoded(log)) for key,log in detail.items()}), detail


def fetch(url, limit):
    with urlopen(url, timeout=15) as response:
        require(response.status==200 and response.geturl()==url, 'unexpected source response')
        b = response.read(limit+1)
        require(len(b)<=limit, 'response over limit')
        return b


def verify(live=False):
    raw = LEDGER.read_bytes()
    require(digest(raw)=='aaff5babbc6e58f7693200df7404939ece930f61241dfbfb3fe0d0700158cd58',
            'ledger changed')
    ledger = json.loads(raw)
    protocol = LEDGER.with_suffix('.md').read_text().split('```text\n')[1].split('```')[0]
    require(digest(protocol.encode())==ledger['protocol_sha256'], 'protocol changed')
    records = ledger['daily']
    for day,item in enumerate(records,1):
        path = DAILY+f'201410{day:02}SRS.txt'
        require(item['url']==path,'daily URL')
        if live:
            b = fetch(path,LIMIT)
            current = record(day,b)
            require(all(item[k]==v for k,v in current.items()),'daily source drift')
            require(digest(b.replace(b'2400Z \n',b'2400Z\n'))==item['viewer_copy_sha256'],
                    'unexpected transcription change')
    for pdf,(number,page) in zip(ledger['weekly'],[(2040,10),(2042,8)]):
        path = WEEKLY+f'prf{number}.pdf'
        require(pdf['url']==path+f'#page={page}' and pdf['page']==page, 'weekly locator')
        if live:
            b = fetch(path,600000)
            require(len(b)==pdf['bytes'] and digest(b)==pdf['sha256'],'weekly source drift')
        for date,key,loc,lo in pdf['entries']:
            row, = [r for day in records if day['valid_at_2400']==date for r in day['rows'] if r[0]==key]
            lat,cmd = row[1:3]
            location = ('N' if lat>=0 else 'S')+f'{abs(lat):02}'+('W' if cmd>=0 else 'E')+f'{abs(cmd):02}'
            require((loc,lo)==(location,row[3]),'weekly transcription disagreement')
    result,details = replay(records)
    require(result==ledger['summary'],'frozen replay disagrees')
    return result,details


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--live', action='store_true', help='also check the 32 pinned NOAA responses in memory')
    parser.add_argument('--show',choices=('predictions','grading','meridian'),help='emit one full replay log')
    args = parser.parse_args()
    result,details = verify(args.live)
    print(encoded(details[args.show] if args.show else result).decode(),end='')
