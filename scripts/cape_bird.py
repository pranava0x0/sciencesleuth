"""Replay the fixed SCAR comparisons and separate exploratory checks."""
import json
from math import asin, atan2, cos, degrees, hypot, log, pi, radians, sin, sqrt, tan
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FILE = ROOT/'data/research/cape-bird.json'
RADIUS = 6371.0088


def point(dms):
    south,sm,east,em = dms
    if not (0 <= sm < 60 and 0 <= em < 60 and 0 < south < 90 and 0 < east < 180):
        raise ValueError('Expected south latitude and east longitude, degrees and minutes')
    return -(south+sm/60),east+em/60


def arc(start,end):
    a,x = map(radians,start)
    b,y = map(radians,end)
    h = sin((b-a)/2)**2 + cos(a)*cos(b)*sin((y-x)/2)**2
    km = 2*RADIUS*asin(sqrt(h))
    az = degrees(atan2(sin(y-x)*cos(b),cos(a)*sin(b)-sin(a)*cos(b)*cos(y-x)))%360
    return km,az


def decision(km,bearing,control):
    return dict(target=6<=km<=10 and 90<bearing<180,control=control<3)


def amended_head(head56,notice):
    """Compare the notice to the same printed origin, outside the fixed test."""
    if notice['feature']!='Bernacchi Head' or notice['schedule']!=14:
        raise ValueError('Expected the Bernacchi Head row of Schedule 14')
    lat,lon = notice['signed_decimal_lat_lon']
    if not (-90 < lat < 0 and 0 < lon < 180):
        raise ValueError('Expected signed decimal latitude south and longitude east')
    km,az = arc(head56,(lat,lon))
    distance_ok = 6<=km<=10
    direction_ok = 90<az<180
    return dict(km=round(km,4),bearing=round(az,3),distance_ok=distance_ok,
                direction_ok=direction_ok,target=distance_ok and direction_ok)


def rounding_bound(start,end):
    """Conditional on independent rounding to the nearest minute in each axis.

    From each printed point go along its parallel first, then its meridian.
    Each of those paths bounds the corresponding shortest arc from above.
    Subtract both upper bounds from the separation by the triangle inequality.
    """
    maximum_change = sum(RADIUS*radians(.5/60)*(1+cos(radians(lat))) for lat,_ in (start,end))
    return dict(max_change_km=round(maximum_change,4),
                min_separation_nmi=round((arc(start,end)[0]-maximum_change)/1.852,4))


def grid(lat,lon):
    """EPSG 5479, McMurdo Sound Lambert Conformal 2000, east/north in metres.

    Treat numerical latitude and longitude as RSRGD2000 for this overlay only.
    No historical datum transformation or ground position is implied.
    """
    f = 1/298.257222101  # GRS80
    e = sqrt(f*(2-f))
    def t(p):
        return tan(pi/4-p/2)*((1+e*sin(p))/(1-e*sin(p)))**(e/2)
    def m(p):
        return cos(p)/sqrt(1-(e*sin(p))**2)
    a,b = radians(-76-40/60),radians(-79-20/60)
    n = log(m(a)/m(b))/log(t(a)/t(b))
    k = 6378137*m(a)/(n*t(a)**n)
    theta = n*radians(lon-163)
    rho = k*t(radians(lat))**n
    return (7000000+rho*sin(theta),5000000+k*t(radians(-78))**n-rho*cos(theta))


def bounds(xy,corner,pad):
    """Extrema of Euclidean grid distance to points in an expanded 1 km square."""
    low,high = [],[]
    for v,c in zip(xy,corner):
        a,b = c-pad,c+1000+pad
        low.append(max(0,a-v,v-b))
        high.append(max(abs(v-a),abs(v-b)))
    return [round(hypot(*d)/1000,3) for d in (low,high)]


def crossings(chart):
    # Two printed graticule crosses check the manually read blue grid.
    # Image coordinates increase downwards from the sheet's top left.
    (x,y),(right,up) = chart['square_pixels_sw_ne']
    e,n = chart['square_sw_m']
    out = []
    for mark in chart['crosses']:
        u,v = mark['pixel']
        seen = e+1000*(u-x)/(right-x),n+1000*(y-v)/(y-up)
        expected = grid(*point(mark['dms']))
        out.append(round(hypot(*(a-b for a,b in zip(seen,expected))),1))
    return out


def island_checks(p):
    """Exploratory 1956 name points. Hold both latitudes and each island fixed."""
    comparisons = {}
    for island in ('beaufort56', 'franklin56'):
        destination = p[island]
        # On the sphere, aligning the longitudes minimizes the central angle
        # at fixed latitudes. This bound says nothing about the nearest shore.
        delta = abs(destination[0] - p['cape56'][0])
        row = dict(min_nmi_fixed_latitudes=round(RADIUS*radians(delta)/1.852, 2))
        for origin in ('cape56', 'hypothesis'):
            km, bearing = arc(p[origin], destination)
            row[origin] = dict(nmi=round(km/1.852, 2), bearing=round(bearing, 2))
        comparisons[island] = row
    return comparisons


def calculate(data):
    p = {name:point(dms) for name,dms in data['points'].items()}
    for name in ['cape','head']:
        if not p[name+'NZ']==p[name+'US']==p[name+'89']:
            raise ValueError('Comparison records disagree')
    if (p['cape81'],p['mount81']) != (p['cape89'],p['mount89']):
        raise ValueError('Recheck the later editions before sharing their diagram')
    lat,lon = p['cape56']
    p['hypothesis'] = lat,lon+1
    km,bearing = arc(p['head56'],p['headNZ'])
    control,_ = arc(p['cape56'],p['capeNZ'])
    arcs = {}
    for start,end in [('head56','headNZ'),('cape56','capeNZ'),('cape56','mount56'),
                      ('hypothesis','mount56'),('hypothesis','capeNZ'),
                      ('cape89','mount89'),('mount56','mount89'),('cape81','mount81')]:
        dist,az = arc(p[start],p[end])
        arcs[start+'_'+end] = dict(km=round(dist,4),bearing=round(az,3),nmi=round(dist/1.852,3))
    chart = data['chart']
    positions = {}
    for name in ('cape56','hypothesis','cape89','mount56','mount89'):
        xy = grid(*p[name])
        positions[name] = dict(grid_m=[round(v,1) for v in xy],
                               square_km=bounds(xy,chart['square_sw_m'],0),
                               expanded_km=bounds(xy,chart['square_sw_m'],1000))
    return dict(original=decision(km,bearing,control),arcs=arcs,overlay=positions,
                cross_errors_m=crossings(chart),
                rounding_1956=rounding_bound(p['cape56'],p['mount56']),
                separate_head56_to_nzgb2026=amended_head(p['head56'],data['sources']['NZGB']),
                exploratory_islands_1956=island_checks(p))


def verify():
    data = json.loads(FILE.read_text())
    if calculate(data)!=data['results']:
        raise ValueError('Cape Bird results have changed')
    return data


if __name__=='__main__':
    print(json.dumps(verify()['results'],indent=2))
