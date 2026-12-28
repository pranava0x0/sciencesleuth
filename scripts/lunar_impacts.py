"""Offline replay of the indexed Apollo screen, scan comparison and site linkage."""
import argparse
from datetime import date
from hashlib import sha256
from itertools import combinations
import json
from math import atan2, cos, degrees, hypot, radians, sin, sqrt
from pathlib import Path
from statistics import median

ROOT = Path(__file__).resolve().parents[1]
FILE = ROOT/'data/research/lunar-impacts.json'
R = 1737.4
STATIONS = ('12','14','15','16')
RADII = (1735, R, 1738)
DAY = '1972-345'


def require(ok, message):
    if not ok:
        raise ValueError(message)


def basis(p):
    """Unit vectors pointing up, north and east at a lunar position."""
    a,b = map(radians,p)
    return ((cos(a)*cos(b),cos(a)*sin(b),sin(a)),
            (-sin(a)*cos(b),-sin(a)*sin(b),cos(a)),(-sin(b),cos(b),0))


def position(vector):
    x,y,z = vector
    require(hypot(x,y,z)>1e-12, 'undefined mean')
    return degrees(atan2(z,hypot(x,y))),degrees(atan2(y,x))


def mean(points):
    # Normalization is implicit when converting the sum back to angles.
    return position([sum(axis) for axis in zip(*(basis(p)[0] for p in points))])


def endpoint(p,km,az,radius=R):
    angle,t = km/radius,radians(az)
    return position([cos(angle)*u+sin(angle)*(cos(t)*n+sin(t)*e)
                     for u,n,e in zip(*basis(p))])


def inverse(p,q,radius=R):
    v = basis(q)[0]
    up,north,east = [sum(a*b for a,b in zip(axis,v)) for axis in basis(p)]
    return radius*atan2(hypot(north,east),up), degrees(atan2(east,north))%360


def distance(p,q,radius=R):
    return inverse(p,q,radius)[0]


def rank(p,sites):
    return sorted((distance(p,q),name) for name,q in sites.items())


def wrap(t):
    return (t+180)%360-180


def cycle(items,k):
    require(len(items)>1, 'insufficient rotation sample')
    return items[(items.index(k)+1)%len(items)]


def screen(events,stations,field):
    sites = {k:v[field] for k,v in events.items()}
    cells = []
    for col,s in enumerate(STATIONS):
        p = stations[s]
        filled = [k for k,v in events.items() if v['observations'][col] is not None]
        for k in filled:
            km,az = events[k]['observations'][col]
            q = sites[k]
            x = endpoint(p,km,az)
            supplied = inverse(p,q)
            (first,nearest),(second,runner) = rank(x,sites)[:2]
            limit = 5+km*radians(1)
            rotated = cycle(filled,k)
            control = distance(x,sites[rotated])
            errors = [distance(endpoint(p,km,az,r),q,r) for r in RADII]
            cells.append(dict(day=k,station=s,km=km,az=az,lat=x[0],lon=x[1],
                range_given_minus_calc=km-supplied[0],az_given_minus_calc=wrap(az-supplied[1]),
                final_az_residual=wrap(az-inverse(q,p)[1]-180),
                miss=errors[1],threshold=limit,flag=errors[1]>limit,rotated=rotated,
                rotated_miss=control,rotated_flag=control>limit,nearest=nearest,first=first,
                second=runner,runner_up=second,miss_1735=errors[0],flag_1735=errors[0]>limit,
                miss_1738=errors[2],flag_1738=errors[2]>limit))
    return cells


def link(points,candidates):
    """Only the station endpoints and candidate coordinates determine the ranking."""
    center = mean(points)
    (km,nearest),(second,runner) = rank(center,candidates)[:2]
    spread = max((distance(p,q) for p,q in combinations(points,2)),default=None)
    return dict(N=len(points),lat=center[0],lon=center[1],spread_max_pair_km=spread,
                nearest=nearest,km=km,runner=runner,second_km=second)


def analyze(d):
    stations = d['stations']
    events = {v['day']:v for v in d['events']}
    catalog = {v['label']:v['position'] for v in d['catalog']}
    truth = {date.fromisoformat(v['date']).strftime('%Y-%j'):v['label'] for v in d['catalog']}
    require(set(stations)==set(STATIONS) and len(events)==len(d['events'])==9 and
            len(catalog)==len(d['catalog'])==9 and list(events)==sorted(truth), 'cohort')
    for v in events.values():
        require(len(v['observations'])==4 and all(pair is None or
                (len(pair)==2 and 0<pair[0]<5500 and 0<=pair[1]<360)
                for pair in v['observations']), 'bad station slot')
    camera = {name:[lat,east-360] for name,(lat,east) in d['camera_east'].items()}
    require(set(camera)=={k for k in catalog if k.endswith('SIVB')} and
            all(distance(p,catalog[k])<1e-7 for k,p in camera.items()), 'camera catalog mismatch')
    checks = {field:screen(events,stations,field) for field in ('indexed','printed')}
    groups = {}
    for field,cells in checks.items():
        groups[field] = {}
        for group in ('12 14','15 16'):
            rows = [c for c in cells if c['station'] in group.split()]
            groups[field][group] = dict(n=len(rows),nearest_same=sum(c['nearest']==c['day'] for c in rows),
                **{key:sum(c[key] for c in rows) for key in ('flag','flag_1735','flag_1738','rotated_flag')})
        for cell in cells:
            cell['catalog_miss'] = distance((cell['lat'],cell['lon']),catalog[truth[cell['day']]])
    points = {k:{s:endpoint(stations[s],*pair) for s,pair in zip(STATIONS,v['observations'])
                 if pair is not None} for k,v in events.items()}
    scored = [k for k in events if points[k]]
    links, diagnostics = {},{}
    for k in scored:
        ps = list(points[k].values())
        hit = link(ps,catalog)
        rotated = truth[cycle(scored,k)]
        hit.update(dated=truth[k],date_match=hit['nearest']==truth[k],rotated=rotated,
                   rotated_km=distance(mean(ps),catalog[rotated]),rotated_match=hit['nearest']==rotated)
        links[k] = hit
        radii = [(stations[s],pair[0]) for s,pair in zip(STATIONS,events[k]['observations']) if pair]
        rms = sorted((sqrt(sum((distance(p,q)-r)**2 for p,r in radii)/len(radii)),label)
                     for label,q in catalog.items())
        omissions = {s:link([x for t,x in points[k].items() if t!=s],catalog)
                     for s in points[k] if len(ps)>1}
        diagnostics[k] = dict(ranges_top_two=rms[:2],omit=omissions,
                              camera=link(ps,camera) if truth[k] in camera else None)
    target = points[DAY]
    alternate = d['alternate_index']
    other = points['1972-350'].copy()
    other['12'] = endpoint(stations['12'],*alternate['day350_station12'])
    return dict(groups=groups,checks=checks,links=links,diagnostics=diagnostics,
        median_km=median(h['km'] for h in links.values()),
        unscored=[k for k in events if not points[k]],
        pairs={g:link([target[s] for s in g.split()],catalog) for g in ('12 14','15 16')},
        day345_offsets={field:distance(events[DAY][field],camera[truth[DAY]]) for field in ('indexed','printed')},
        alternate_misses=[[distance(p,q) for p in target.values()] for q in alternate['day345']],
        alternate_day350=link(list(other.values()),catalog))


def rounded(obj):
    if isinstance(obj,dict):
        return {k:rounded(v) for k,v in obj.items()}
    if isinstance(obj,(tuple,list)):
        return [rounded(v) for v in obj]
    return round(obj,6) if isinstance(obj,float) else obj


def diagram(data):
    """All nonempty selections, projected from the camera site at 40 units/km."""
    sites = {c['label']:c['position'] for c in data['catalog']}
    paths = next(v for v in data['events'] if v['day']==DAY)['observations']
    pts = {s:endpoint(data['stations'][s],*pair) for s,pair in zip(STATIONS,paths)}
    out = {}
    for size in range(1,len(pts)+1):
        for subset in combinations(STATIONS,size):
            value = link([pts[s] for s in subset],sites)
            require((value['nearest'],value['runner'])==('Apollo 17 SIVB','Apollo 15 SIVB'),
                    'diagram labels')
            d,b = inverse(sites[value['nearest']],(value['lat'],value['lon']))
            out['-'.join(subset)] = dict(x=round(80+40*d*sin(radians(b)),2),
                y=round(78-40*d*cos(radians(b)),2),km=f"{value['km']:.2f}",
                second=f"{value['second_km']:.2f}")
    return out


def verify():
    raw = FILE.read_bytes()
    require(sha256(raw).hexdigest()=='33fd0e2bed1727c279e40e99060b561ff29369be1faa5d966ddd8fa761dd1a3c','changed receipt')
    data = json.loads(raw)
    result = rounded(analyze(data))
    require({k:v for k,v in result.items() if k not in ('checks','diagnostics')}==data['results'],
            'summary drift')
    return data,result


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--full',action='store_true',help='include all station tests and sensitivities')
    args = parser.parse_args()
    data,result = verify()
    print(json.dumps(result if args.full else data['results'],indent=2,allow_nan=False))
