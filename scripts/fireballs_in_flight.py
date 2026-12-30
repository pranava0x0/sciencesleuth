"""Measure three fireballs that weather satellites photographed in flight (standard library only).

  python3 scripts/fireballs_in_flight.py          # rebuild results, charts and page
  python3 scripts/fireballs_in_flight.py --check  # exit 1 if the saved files are out of date

Input: raw pixel counts saved by scripts/fireballs_in_flight_fetch.py.
Method: a GOES satellite records its 16 colors (bands) one after another over about
1.3 seconds. A pixel spot that is absent ten minutes earlier and later, and that shifts
from band to band, is a moving object; shift divided by the time between bands is its speed
across the line of sight.
"""
import base64
import csv
import itertools
import json
import math
import statistics
import struct
import sys
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EVIDENCE = ROOT / 'data/evidence/fireballs-in-flight'
DOCS = ROOT / 'docs'

# Time, place, energy and height as listed by NASA's Jet Propulsion Laboratory (JPL).
# head_bands: bands that show the moving body, in the order the camera records them.
# second_spot: in 2025 band 5 shows two spots; the brighter one is the fixed flare point.
EVENTS = {
    '2020': dict(time='2020-10-23T20:51:38', satellite='goes16', satellite_longitude=-75.0, latitude=30.0, longitude=-71.9,
                 energy_kt=1.1, listed_height_km=48, head_bands=(6, 5, 2, 1, 3, 4)),
    '2021': dict(time='2021-12-10T01:19:05', satellite='goes17', satellite_longitude=-137.0, latitude=-47.5, longitude=172.6,
                 energy_kt=0.17, listed_height_km=27.5, head_bands=(6, 5, 2, 1, 3)),
    '2025': dict(time='2025-04-21T09:27:34', satellite='goes18', satellite_longitude=-137.0, latitude=-29.1, longitude=151.6,
                 energy_kt=0.082, listed_height_km=41, head_bands=(5, 2, 1, 3), second_spot=(5,)),
}
HIMAWARI = dict(longitude=140.7, frame='2021-12-10T01:10:00', segment=9)
# The closest other match in the search: Himawari-9 passed about 2.5 s before the listed time.
NEAR_MISS = dict(time='2024-06-18T13:51:19', latitude=44.3, longitude=173.2, height_km=35, frame='2024-06-18T13:50:00', segment=2, bands=(5, 6, 7, 12))

# Seconds between each band and band 9, from NOAA's documentation of the camera, and the
# speed (microradians per second) at which the camera's view sweeps across a scene.
BAND_TIME = {1: .179, 2: -.055, 3: .402, 4: .642, 5: -.359, 6: -.642, 7: .535, 8: .267, 9: 0, 10: -.267,
             11: -.535, 12: -.542, 13: .551, 14: .319, 15: -.256, 16: .579}
SWEEP = 24435.
BAND_NAME = {1: 'blue', 2: 'red', 3: 'near-infrared', 4: '1.4 µm', 5: '1.6 µm', 6: '2.2 µm', 7: '3.9 µm', 8: '6.2 µm',
             9: '6.9 µm', 10: '7.3 µm', 11: '8.4 µm', 12: '9.6 µm', 13: '10.3 µm', 14: '11.2 µm', 15: '12.3 µm', 16: '13.3 µm'}

PIXEL = 56   # microradians, the size of an infrared pixel
ROUNDING = 1 / math.sqrt(12)   # error made by rounding to a whole count
EQUATOR, POLE, ORBIT = 6378.137, 6356.7523, 42164.16   # km


# --- geometry -------------------------------------------------------------------------------

def position(latitude, longitude, height):
    """Earth-centered coordinates in km."""
    la, lo = math.radians(latitude), math.radians(longitude)
    e2 = 1 - (POLE / EQUATOR) ** 2
    n = EQUATOR / math.sqrt(1 - e2 * math.sin(la) ** 2)
    return ((n + height) * math.cos(la) * math.cos(lo), (n + height) * math.cos(la) * math.sin(lo), (n * (1 - e2) + height) * math.sin(la))


def place(point):
    """Latitude, longitude and height of Earth-centered coordinates."""
    x, y, z = point
    e2, flat, height = 1 - (POLE / EQUATOR) ** 2, math.hypot(x, y), 0.
    la = math.atan2(z, flat * (1 - e2))
    for _ in range(20):
        n = EQUATOR / math.sqrt(1 - e2 * math.sin(la) ** 2)
        height = flat / math.cos(la) - n
        la = math.atan2(z, flat * (1 - e2 * n / (n + height)))
    return math.degrees(la), math.degrees(math.atan2(y, x)), height


def satellite_position(longitude):
    lo = math.radians(longitude)
    return ORBIT * math.cos(lo), ORBIT * math.sin(lo), 0.


def scan_angles(latitude, longitude, height, satellite_longitude, sweep='x'):
    """Direction of a place seen from the satellite, in radians east and north."""
    x, y, z = position(latitude, longitude, height)
    lo = math.radians(satellite_longitude)
    toward, east = ORBIT - (x * math.cos(lo) + y * math.sin(lo)), -x * math.sin(lo) + y * math.cos(lo)
    distance = math.sqrt(toward ** 2 + east ** 2 + z ** 2)
    if sweep == 'x':
        return math.asin(east / distance), math.atan(z / toward)
    return math.atan(east / toward), math.asin(z / distance)


def line_of_sight(x, y, satellite_longitude, sweep='x'):
    """Unit vector from the satellite along scan angles x, y (the inverse of scan_angles)."""
    if sweep == 'x':
        toward, east, north = math.cos(x) * math.cos(y), math.sin(x), math.cos(x) * math.sin(y)
    else:
        toward, east, north = math.cos(x) * math.cos(y), math.sin(x) * math.cos(y), math.sin(y)
    lo = math.radians(satellite_longitude)
    return -toward * math.cos(lo) - east * math.sin(lo), -toward * math.sin(lo) + east * math.cos(lo), north


def meeting_point(p, u, q, v):
    """Midpoint and gap (km) where two lines of sight pass closest."""
    dot = lambda a, b: sum(i * j for i, j in zip(a, b))
    w = [a - b for a, b in zip(p, q)]
    b, d, e = dot(u, v), dot(u, w), dot(v, w)
    s, t = (b * e - d) / (1 - b * b), (e - b * d) / (1 - b * b)
    one, two = [a + s * i for a, i in zip(p, u)], [a + t * i for a, i in zip(q, v)]
    return [(i + j) / 2 for i, j in zip(one, two)], math.dist(one, two)


# --- spots ----------------------------------------------------------------------------------

def local_median(values, columns, reach=7):
    """Median of the surrounding square, to take out slow cloud changes."""
    rows, out = len(values) // columns, []
    for j in range(rows):
        lines = range(max(0, j - reach), min(rows, j + reach + 1))
        for i in range(columns):
            a, b = max(0, i - reach), min(columns, i + reach + 1)
            box = sorted(v for k in lines for v in values[k * columns + a:k * columns + b])
            out.append(box[len(box) // 2])
    return out


def split(group, excess, columns):
    """Divide a group of pixels among its peaks: each pixel goes uphill to the peak it leads to."""
    members, peaks = set(group), {}
    for start in group:
        k = start
        while True:
            near = [k + a * columns + b for a in (-1, 0, 1) for b in (-1, 0, 1) if 0 <= k % columns + b < columns]
            top = max((n for n in near if n in members), key=lambda n: excess[n])
            if excess[top] <= excess[k]:
                break
            k = top
        peaks.setdefault(k, []).append(start)
    return list(peaks.values())


def find_spots(band, threshold=5., edge=4., separate_peaks=False):
    """Groups of pixels brighter than in both neighboring frames, strongest first.

    Radiance is a straight-line function of the raw count, so counts suffice here. It rises
    with the count on GOES and falls on Himawari. Positions are in microradians."""
    columns, sign = band['event']['columns'], -1 if band['event'].get('counts_fall_with_brightness') else 1
    now, before, after = ([sign * v for v in band[f]['counts']] for f in ('event', 'before', 'after'))
    excess = [a - max(b, c) for a, b, c in zip(now, before, after, strict=True)]
    excess = [a - b for a, b in zip(excess, local_median(excess, columns))]
    middle = statistics.median(excess)
    noise = 1.4826 * statistics.median(abs(v - middle) for v in excess)
    if not noise:   # Dark scene: most pixels have the same whole number, so use the spread of the middle 98%.
        cut = len(excess) // 100
        noise = statistics.pstdev(sorted(excess)[cut:-cut])
    noise = max(noise, ROUNDING)
    bright = {k for k, v in enumerate(excess) if (v - middle) / noise >= edge}
    groups = []
    while bright:
        group, todo = [], [bright.pop()]
        while todo:
            k = todo.pop()
            group.append(k)
            j, i = divmod(k, columns)
            near = {(j + a) * columns + i + b for a, b in ((0, 1), (0, -1), (1, 0), (-1, 0)) if 0 <= i + b < columns}
            todo += near & bright
            bright -= near
        groups += split(group, excess, columns) if separate_peaks else [group]
    spots = []
    for group in groups:
        strength = max((excess[k] - middle) / noise for k in group)
        if strength < threshold:
            continue
        total, step = sum(excess[k] for k in group), band['event']['step']
        x = band['event']['x0'] + step * sum(excess[k] * (k % columns) for k in group) / total
        y = band['event']['y0'] - step * sum(excess[k] * (k // columns) for k in group) / total
        flagged = set(band['event']['flagged'])
        spots.append(dict(x=x, y=y, strength=strength, pixels=len(group), flagged=bool(flagged & set(group)),
                          error=max(.25 * step, .6 * step * noise * math.sqrt(len(group)) / total)))
    return sorted(spots, key=lambda s: -s['strength'])


def straight_line(times, spots):
    """Weighted fit of position against time: velocity, its error, fit quality."""
    weights = [1 / s['error'] ** 2 for s in spots]
    total = sum(weights)
    mean = lambda values: sum(w * v for w, v in zip(weights, values)) / total
    t0, chi2, velocity, starts = mean(times), 0., [], []
    spread = sum(w * (t - t0) ** 2 for w, t in zip(weights, times))
    for axis in 'xy':
        values = [s[axis] for s in spots]
        middle = mean(values)
        slope = sum(w * (t - t0) * v for w, t, v in zip(weights, times, values)) / spread
        velocity.append(slope)
        starts.append(middle - slope * t0)
        chi2 += sum(w * (v - middle - slope * (t - t0)) ** 2 for w, t, v in zip(weights, times, values))
    freedom = 2 * len(spots) - 4
    return dict(velocity=velocity, start=starts, chi2=chi2, freedom=freedom, error=math.sqrt(max(1, chi2 / freedom) / spread))


def measure(key, saved):
    event = EVENTS[key]
    centre = [1e6 * a for a in scan_angles(event['latitude'], event['longitude'], event['listed_height_km'], event['satellite_longitude'])]
    look = lambda band, spot: BAND_TIME[band] + (spot['x'] - centre[0]) / SWEEP
    second = event.get('second_spot', ())
    everything = {int(b): [s for s in find_spots(frames, separate_peaks=int(b) in second) if math.hypot(s['x'] - centre[0], s['y'] - centre[1]) < 450] for b, frames in saved['bands'].items()}
    head = {b: everything[b][1 if b in second else 0] for b in event['head_bands']}
    order = sorted(head, key=lambda b: look(b, head[b]))
    spots = [head[b] for b in order]
    fit = straight_line([look(b, head[b]) for b in order], spots)
    # Would another order of the band times fit as well?
    shuffled = sorted(straight_line([BAND_TIME[b] + (s['x'] - centre[0]) / SWEEP for b, s in zip(p, spots)], spots)['chi2'] for p in itertools.permutations(order))
    distance = math.dist(position(event['latitude'], event['longitude'], event['listed_height_km']), satellite_position(event['satellite_longitude']))
    rate = math.hypot(*fit['velocity'])
    steps = [math.hypot(b['x'] - a['x'], b['y'] - a['y']) / (look(n, b) - look(m, a)) * distance * 1e-6
             for (m, a), (n, b) in itertools.pairwise(zip(order, spots))]
    # How far each unused spot lies behind the moving front, along its path.
    def behind(band, spot):
        t = look(band, spot)
        return sum((start + v * t - spot[axis]) * v for axis, start, v in zip('xy', fit['start'], fit['velocity'])) / rate
    # Lowest and highest speed from any four or more of the bands.
    subsets = [[b for b in order if b in chosen] for n in range(4, len(order) + 1) for chosen in itertools.combinations(order, n)]
    rates = [math.hypot(*straight_line([look(b, head[b]) for b in chosen], [head[b] for b in chosen])['velocity']) for chosen in subsets]
    rounded = lambda s: dict(x=round(s['x'] - centre[0], 1), y=round(s['y'] - centre[1], 1), strength=round(s['strength'], 1), pixels=s['pixels'], flagged=s['flagged'])
    return dict(
        time_utc=event['time'], satellite=event['satellite'].upper().replace('GOES', 'GOES-'), latitude=event['latitude'], longitude=event['longitude'],
        energy_tons_tnt=round(event['energy_kt'] * 1000), distance_km=round(distance),
        speed_across_view_km_s=round(rate * distance * 1e-6, 1), speed_error_km_s=round(fit['error'] * distance * 1e-6, 1),
        speed_range_any_four_bands_km_s=[round(v * distance * 1e-6, 1) for v in (min(rates), max(rates))],
        speed_between_bands_km_s=[round(v, 1) for v in steps],
        head_bands=order, fit_chi2=round(fit['chi2'], 1), fit_degrees_of_freedom=fit['freedom'],
        orders_fitting_as_well=sum(c <= fit['chi2'] * 1.0001 for c in shuffled), orders_tried=len(shuffled), second_best_chi2=round(shuffled[1], 1),
        bands_with_spot=[b for b in sorted(everything, key=BAND_TIME.get) if everything[b]],
        spots={str(b): dict(seconds_from_band_9=BAND_TIME[b], color=BAND_NAME[b], head=rounded(head[b]) if b in head else None,
                            behind_front=round(behind(b, everything[b][0])) if everything[b] and b not in head else None, all=[rounded(s) for s in everything[b][:3]])
               for b in sorted(everything, key=BAND_TIME.get)}), everything


def height_2021(saved, everything_near):
    """Height from two satellites: the Himawari-8 spot with each early GOES-17 position.

    The two cameras did not look at exactly the same instant, so the early bands are each
    tried and the spread is reported."""
    event = EVENTS['2021']
    centre = [1e6 * a for a in scan_angles(event['latitude'], event['longitude'], event['listed_height_km'], HIMAWARI['longitude'], sweep='y')]
    spot = min((s for s in find_spots(saved['himawari_band_12']) if s['strength'] >= 8), key=lambda s: math.hypot(s['x'] - centre[0], s['y'] - centre[1]))
    tries = {}
    for band in (6, 12, 5):
        seen = everything_near[band][0]
        point, gap = meeting_point(satellite_position(event['satellite_longitude']), line_of_sight(seen['x'] * 1e-6, seen['y'] * 1e-6, event['satellite_longitude']),
                                   satellite_position(HIMAWARI['longitude']), line_of_sight(spot['x'] * 1e-6, spot['y'] * 1e-6, HIMAWARI['longitude'], sweep='y'))
        latitude, longitude, height = place(point)
        tries[str(band)] = dict(latitude=round(latitude, 2), longitude=round(longitude % 360, 2), height_km=round(height, 1), lines_miss_by_km=round(gap, 1))
    return dict(goes_band=tries, himawari_spot=dict(strength=round(spot['strength'], 1), pixels=spot['pixels']), listed_height_km=event['listed_height_km'])


def mapper_2020(saved):
    rows = saved['lightning_mapper']['events']
    return dict(detections=len(rows), first_s=rows[0][0], last_s=rows[-1][0])


def search_table():
    """Counts from the list search (scripts/fireballs_in_flight_search.py)."""
    with open(EVIDENCE / 'search.csv', newline='') as f:
        rows = list(csv.DictReader(f))
    counts = {}
    for name in ('goes', 'himawari'):
        chosen = [r for r in rows if r['satellite'].startswith(name)]
        counts[name] = dict(pairings=len(chosen), within_2_s=[f"{r['time_utc']} {r['satellite']}" for r in chosen if r['within_2_s'] == 'yes'])
    return counts


def near_miss():
    """Spots near the listed place in the Himawari-9 pictures of June 2024, per band."""
    bands = json.loads((EVIDENCE / 'near-miss-2024.json').read_text())['bands']
    centre = [1e6 * a for a in scan_angles(NEAR_MISS['latitude'], NEAR_MISS['longitude'], NEAR_MISS['height_km'], HIMAWARI['longitude'], sweep='y')]
    return {b: sum(math.hypot(s['x'] - centre[0], s['y'] - centre[1]) < 450 for s in find_spots(frames)) for b, frames in bands.items()}


def results():
    saved = {k: json.loads((EVIDENCE / f'{k}.json').read_text()) for k in EVENTS}
    out, spots = {}, {}
    for key in EVENTS:
        out[key], spots[key] = measure(key, saved[key])
    out['2021']['two_satellite_position'] = height_2021(saved['2021'], spots['2021'])
    out['2020']['lightning_mapper'] = mapper_2020(saved['2020'])
    return out, saved



# --- pictures -------------------------------------------------------------------------------

def png(pixels, columns):
    """Grayscale PNG as a data address; pixels are 0 to 255 in reading order."""
    rows = b''.join(b'\0' + bytes(pixels[k:k + columns]) for k in range(0, len(pixels), columns))
    chunk = lambda name, data: struct.pack('>I', len(data)) + name + data + struct.pack('>I', zlib.crc32(name + data))
    data = (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', columns, len(pixels) // columns, 8, 0, 0, 0, 0))
            + chunk(b'IDAT', zlib.compress(rows, 9)) + chunk(b'IEND', b''))
    return 'data:image/png;base64,' + base64.b64encode(data).decode()


VIEW = 330   # half width of each picture, microradians (each picture is about 25 km across)
MIDDLE = {'2020': (-20, -185), '2021': (-140, -100), '2025': (210, 10)}   # center of the pictures, from the listed place


def panel(key, band, frame, x, y, size, first):
    """One picture, with thin lines crossing where the fireball was first seen."""
    event = EVENTS[key]
    zero = [1e6 * a for a in scan_angles(event['latitude'], event['longitude'], event['listed_height_km'], event['satellite_longitude'])]
    view = band['event']
    columns, step = view['columns'], view['step']
    middle = [z + m for z, m in zip(zero, MIDDLE[key])]
    unusable = set(band['after']['flagged'])   # looking past the edge of the Earth
    ordinary = sorted(v for k, v in enumerate(band['after']['counts']) if k not in unusable)
    low = ordinary[len(ordinary) // 50]
    brightest = max(v for k, v in enumerate(view['counts']) if k not in unusable)
    # One scale for the picture taken during the fireball and the one ten minutes later.
    high = max(ordinary[-1 - len(ordinary) // 200], low + .35 * (brightest - low), low + 1)
    shades = [round(255 * min(1, max(0, (v - low) / (high - low)))) for v in (low if k in unusable else v for k, v in enumerate(band[frame]['counts']))]
    scale = size / (2 * VIEW)
    left = x + size / 2 + (view['x0'] - step / 2 - middle[0]) * scale
    top = y + size / 2 - (view['y0'] + step / 2 - middle[1]) * scale
    wide, high_px = columns * step * scale, len(shades) // columns * step * scale
    fx, fy = x + size / 2 + (first['x'] - MIDDLE[key][0]) * scale, y + size / 2 - (first['y'] - MIDDLE[key][1]) * scale
    return (f'<svg x="{x}" y="{y}" width="{size}" height="{size}" viewBox="{x} {y} {size} {size}"><rect x="{x}" y="{y}" width="{size}" height="{size}" fill="#000"/>'
            f'<image x="{left:.1f}" y="{top:.1f}" width="{wide:.1f}" height="{high_px:.1f}" preserveAspectRatio="none" image-rendering="pixelated" href="{png(shades, columns)}"/>'
            f'<path d="M{x} {fy:.1f}H{x + size}M{fx:.1f} {y}V{y + size}" stroke="#ff9d2e" stroke-width="1" stroke-opacity=".75" fill="none"/></svg>')


ROWS = {'2020': ('23 October 2020, Atlantic, south-west of Bermuda', (6, 5, 2, 1, 3)),
        '2021': ('10 December 2021, Pacific, south-east of New Zealand', (6, 5, 2, 1, 3)),
        '2025': ('21 April 2025, eastern Australia', (5, 2, 1, 3))}


def chart(saved, found, phone=False):
    size, gap, across = (112, 12, 3) if phone else (112, 12, 6)
    width = across * size + (across - 1) * gap
    body, y = [], 0
    for key, (title, bands) in ROWS.items():
        y += 24
        body.append(f'<text x="0" y="{y - 6}" font-size="{14 if phone else 17}" font-weight="600">{title.replace('October', 'Oct').replace('December', 'Dec') if phone else title}</text>')
        chosen = [bands[0], bands[2] if len(bands) > 4 else bands[1], bands[-1]] if phone else list(bands)
        first = found[key]['spots'][str(bands[0])]['head']
        start = BAND_TIME[bands[0]]
        cells = [(b, 'event', f'{BAND_NAME[b]}, {BAND_TIME[b] - start:.1f} s') for b in chosen]
        if not phone:
            cells.append((bands[0], 'after', f'{BAND_NAME[bands[0]]}, 10 min later'))
        for n, (b, frame, label) in enumerate(cells):
            x = n * (size + gap)
            body.append(panel(key, saved[key]['bands'][str(b)], frame, x, y, size, first))
            body.append(f'<text x="{x}" y="{y + size + 15}" font-size="12">{label}</text>')
        y += size + 32
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {y - 10}" width="{width}" height="{y - 10}" font-family="-apple-system,BlinkMacSystemFont,Segoe UI,sans-serif" fill="#222">'
            '<rect width="100%" height="100%" fill="#fff"/>' + '\n'.join(body) + '</svg>\n')


# --- page -----------------------------------------------------------------------------------

def page(found, search):
    a, b, c = found['2020'], found['2021'], found['2025']
    # The 2020 fit is poor (several overexposed colors), so the page gives a range instead of one value.
    span = '{:.0f} to {:.0f}'.format(*a['speed_range_any_four_bands_km_s'])
    speed = lambda e: span if e is a else f"{e['speed_across_view_km_s']:.0f}"
    heights = sorted(t['height_km'] for t in b['two_satellite_position']['goes_band'].values())
    mapper = a['lightning_mapper']
    names = {'2020': '23 Oct 2020, 20:51:38<br><span class="sm">Atlantic, south-west of Bermuda (30.0° N, 71.9° W)</span>',
             '2021': '10 Dec 2021, 01:19:05<br><span class="sm">Pacific, south-east of New Zealand (47.5° S, 172.6° E)</span>',
             '2025': '21 Apr 2025, 09:27:34<br><span class="sm">Eastern Australia (29.1° S, 151.6° E)</span>'}
    seen = ''.join(f"<tr><td>{names[k]}</td><td>{e['energy_tons_tnt']:,}</td><td>{e['satellite']}</td><td>{len(e['bands_with_spot'])} of 16</td><td>{speed(e)}</td></tr>" for k, e in found.items())
    def band_row(b_):
        cells = []
        for e in found.values():
            s = e['spots'][str(b_)]
            spot = s['head'] or (s['all'][0] if s['all'] else None)
            cells.append('<td>no spot</td>' if not spot else f"<td>{spot['x']:+.0f}, {spot['y']:+.0f} ({'moving' if s['head'] else 'glow' if s['behind_front'] > PIXEL else 'near front'}{', overexposed' if spot['flagged'] else ''})</td>")
        return f"<tr><td>{BAND_NAME[b_]} (band {b_})</td><td>{BAND_TIME[b_] - BAND_TIME[6]:.2f}</td>{''.join(cells)}</tr>"
    bands = ''.join(band_row(n) for n in sorted(BAND_TIME, key=BAND_TIME.get))
    fits = ''.join(f"<tr><td>{e['time_utc'][:10]}</td><td>{len(e['head_bands'])}</td><td>{e['speed_across_view_km_s']} ± {e['speed_error_km_s']}</td><td>{', '.join(str(v) for v in e['speed_between_bands_km_s'])}</td>"
                   f"<td>{e['fit_chi2']} for {e['fit_degrees_of_freedom']}</td><td>{e['orders_fitting_as_well']} of {e['orders_tried']}</td></tr>" for e in found.values())
    return f'''<!doctype html><html lang="en"><head><meta name="robots" content="noindex, nofollow, noarchive, nosnippet, noimageindex"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Did weather satellites photograph fireballs in flight? — Science Sleuth</title><link rel="stylesheet" href="style.css?v=8"><link rel="stylesheet" href="case.css"><link rel="stylesheet" href="navigation.css?v=3"><style>.sm{{font-size:12px;color:var(--muted)}}.case p{{max-width:780px}}.case .table-wrap{{margin:18px 0}}.case .table-wrap td{{min-width:90px}}</style></head><body>
<header class="site-header"><h1><a href="./">Science Sleuth</a></h1><details class="site-menu"><summary>Menu</summary><nav aria-label="Main menu"><a href="./">All investigations</a><a href="./?category=spending">Spending</a><a href="./?category=science">Science</a><a href="./?category=documents">Documents</a></nav></details></header><main class="case"><p class="category">Space · Satellite pictures</p>
<h2>Did weather satellites photograph fireballs in flight?</h2>
<p><strong>Yes, at least three.</strong> US weather satellites took pictures of three large fireballs while they were still crossing the sky: over the Atlantic in 2020, near New Zealand in 2021 and over Australia in 2025. The pictures let us estimate how fast each one moved across the satellite’s view: {speed(a)} kilometers per second in 2020, about {speed(b)} in 2021 and about {speed(c)} in 2025. (Ten kilometers per second is about 22,000 miles per hour.) NASA already listed all three fireballs, but with no speed. We found no earlier report of these pictures.</p>
<figure><picture><source media="(max-width:600px)" srcset="assets/fireballs-in-flight-mobile.svg"><img src="assets/fireballs-in-flight.svg" alt="Rows of small satellite pictures, one row per fireball. In each row a bright spot moves away from the point where it was first seen, within about one second. Ten minutes later the spot is gone."></picture><figcaption>Each square is about 25 km wide. Orange lines cross where the moving fireball was first recorded, and times count from that picture. The 1.4 µm picture used for 2020 is not shown. In the 2025 row, the brighter spot in the first picture is a flare that stayed in place; the fireball had already moved to the crossing. Its last pictures are very faint, and the speckle around it is camera noise.</figcaption></figure>
<h3>The challenge</h3>
<p>A fireball is a piece of space rock that burns up in the air. It lasts a few seconds, usually over ocean or empty land. US government sensors detect the flash, and NASA’s Jet Propulsion Laboratory <a href="https://cneos.jpl.nasa.gov/fireballs/">lists the time, place and energy</a>. Many entries have no speed, and a speed helps show where the rock came from. Weather satellites photograph a whole side of the Earth every ten minutes, but they scan it in strips, so a fireball shows up only if the camera is looking at that spot during those few seconds.</p>
<h3>The goal</h3>
<p>Find fireballs that a weather satellite caught by chance, and estimate their speed from the pictures.</p>
<h3>The approach</h3>
<p>We found the 2020 fireball by accident while looking for something else. We then went through NASA’s list, from July 2015 on for the Japanese satellites and December 2017 on for the US ones, worked out when each satellite’s camera passed over each place, and opened the pictures where the two times nearly matched.</p>
<p>The speed comes from a detail of the camera. It records 16 colors of light, visible and infrared, one after another, spread over about 1.3 seconds. Something standing still appears in the same place in every color. Something moving appears in a slightly different place each time. The distance between those places, divided by the time between them, is the speed.</p>
<h3>The results</h3>
<p>We checked {search['goes']['pairings']} pairings of a listed fireball with a US satellite that could see it. In three, the camera passed over the place within about two seconds of the fireball, and all three pictures show it: a bright spot that is absent ten minutes before and after. We also checked {search['himawari']['pairings']} pairings with Japan’s Himawari satellites. One of them matched, for the 2021 fireball. The next closest, in June 2024, was about 2.5 seconds early and showed no clear fireball. Our estimate of the US camera’s timing was off by about a second, so we may have missed others.</p>
<div class="table-wrap"><table><thead><tr><th>Date and time (UTC) and place</th><th>Energy, tons of TNT</th><th>Satellite</th><th>Colors showing the fireball or its glow</th><th>Speed across the view, km/s</th></tr></thead><tbody>{seen}</tbody></table></div>
<p>The 2020 fireball is the clearest: it shows in all 16 colors, and a separate lightning detector on the same satellite recorded its flash. The 2021 fireball may also appear in a picture from Japan’s Himawari-8 satellite. If so, two viewpoints put it about {(heights[0] + heights[-1]) / 2:.0f} km above the ground, close to NASA’s {b['two_satellite_position']['listed_height_km']} km. The 2025 fireball was <a href="https://www.abc.net.au/news/2025-04-22/green-flash-likely-meteor-not-lyrids-shower-over-qld-nsw/105200466">seen by many people in Australia</a>.</p>
<p>In 2020 several later infrared (heat) pictures, and in 2021 one, show a glow left behind after the bright front had moved on. In 2025 a glow stayed at one point throughout. We followed this up in <a href="fireball-afterglow.html">a search for warm trails after other fireballs</a>.</p>
<h3>What is new and what is not</h3>
<p>The fireballs were already known. The method is known too: the University of Wisconsin’s satellite blog <a href="https://cimss.ssec.wisc.edu/satellite-blog/archives/42759">showed another meteor in this camera’s colors in 2021</a>, and <a href="https://arxiv.org/abs/2406.13710">a 2024 paper</a> measured aircraft speeds the same way with other satellites. What we add is the pictures of these three fireballs, their speeds across the view, and the height check for one. We searched the web, research papers and X, signed in, and found no earlier report. Someone else may still have noticed them. After this page went up, <a href="https://github.com/Megachesya/bolide-2020-10-23">another AI-assisted project</a> independently published the 2020 fireball in all 16 colors, on 29 December 2026.</p>
<h3>What this does not show</h3>
<p>One satellite sees only sideways movement, so the true speeds could be much higher. An astronomer’s early estimate for the 2025 fireball, <a href="https://www.abc.net.au/news/2025-04-22/green-flash-likely-meteor-not-lyrids-shower-over-qld-nsw/105200466">reported by ABC News</a>, was 40 to 60 km/s. The pictures do not give the direction of entry or where the rocks came from. The 2020 fireball was so bright that it overexposed several colors, so we give a range for its speed: the lowest and highest results from any four or more of its six usable colors. The 2025 speed rests on four colors, two of them very faint. This analysis was done with AI tools, and a second AI model repeated it with its own code. No meteor scientist has reviewed it.</p>
<details><summary>Position of the spot in each color</summary><p>Positions are in microradians east and north of the place NASA lists, as seen from the satellite; one microradian is about 40 meters there. “Moving” marks the colors used for the speed. “Glow” marks spots more than one pixel (56 microradians) behind the moving front. “Near front” marks spots close to it that we did not use, because the heat pictures mix the front with its glow.</p><div class="table-wrap"><table><thead><tr><th>Color</th><th>Seconds after first color</th><th>2020</th><th>2021</th><th>2025</th></tr></thead><tbody>{bands}</tbody></table></div></details>
<details><summary>How the speed was measured</summary><p>For each color we subtract the brighter of the pictures ten minutes earlier and later, take out slow cloud changes, and keep groups of pixels at least five times brighter than the noise. The brightness-weighted center of each group is its position. A straight line fitted to position against time gives the speed. Time offsets between colors come from NOAA’s documentation of the camera.</p><p>As a test, we shuffled the color times into every possible order. The true order fits best each time. That is weak evidence for 2025, which has only 24 possible orders, and for 2020, where the second-best order fits nearly as well (a misfit of {a['second_best_chi2']} against {a['fit_chi2']}).</p><div class="table-wrap"><table><thead><tr><th>Fireball</th><th>Colors used</th><th>Speed, km/s</th><th>Speed between successive colors, km/s</th><th>Misfit (chi-squared) for degrees of freedom</th><th>Orders that fit as well</th></tr></thead><tbody>{fits}</tbody></table></div><p>The ± values assume steady motion, which the 2020 and 2025 fits do not support well. For 2020 the table shows the fit to all six colors. Fits to any four or more of them give {span} km/s, the range quoted above. In 2025 the 1.6 µm picture shows two spots. The brighter one sits where the heat colors also show a fixed glow, so we treat it as a flare and use the second spot.</p><p><strong>Height in 2021.</strong> We draw a line from each satellite to its spot and find where the lines pass closest. The first three GOES-17 colors give {heights[0]} to {heights[-1]} km. The Himawari-8 spot is {b['two_satellite_position']['himawari_spot']['pixels']} pixels in one color (9.6 µm). An unrelated spot this bright would land in the right place by chance about 1 to 3 percent of the time, by a separate estimate that is not in the published code.</p><p><strong>Lightning detector in 2020.</strong> It recorded {mapper['detections']:,} detections from {mapper['first_s']:.1f} to {mapper['last_s']:.1f} seconds after the listed time, along the same path as the camera’s spots but 0.9 seconds later than our estimate of the camera time. We have not explained that offset. It does not affect the speeds, which depend only on the time between colors.</p></details>
<details><summary>Other searches</summary><p>A search of NASA’s <a href="https://neo-bolide.ndc.nasa.gov/">list of fireballs seen by the lightning detectors</a> found four more in flight, two of them less certain. They are not analyzed on this page. About 35 spacecraft and rocket re-entries gave nothing new. We checked 12 large fireballs for dust trails. The only real trail we found had already been published. The check also missed a trail that was already known, so it could have missed others. One streak that looked like a dust trail over New Zealand in 2022 turned out to be low cloud.</p><p>We did not check NASA’s fireball website for pictures of these three, or most social media.</p></details>
<details><summary>Data and code</summary><p>Pictures: NOAA’s public archives of <a href="https://registry.opendata.aws/noaa-goes/">GOES-16, 17 and 18</a> and <a href="https://registry.opendata.aws/noaa-himawari/">Himawari-8</a>. Fireball list: <a href="https://cneos.jpl.nasa.gov/fireballs/">NASA Jet Propulsion Laboratory</a>, copy of 18 December 2026.</p><p><a href="data/fireballs-in-flight.json" download>All measurements (JSON)</a> · <a href="https://github.com/pranava0x0/sciencesleuth/blob/main/data/evidence/fireballs-in-flight/search.csv">Every pairing checked (CSV)</a> · <a href="https://github.com/pranava0x0/sciencesleuth/blob/main/scripts/fireballs_in_flight_search.py">Search script</a> · <a href="https://github.com/pranava0x0/sciencesleuth/tree/main/data/evidence/fireballs-in-flight">Saved picture crops</a> · <a href="https://github.com/pranava0x0/sciencesleuth/blob/main/scripts/fireballs_in_flight_fetch.py">Download script</a> · <a href="https://github.com/pranava0x0/sciencesleuth/blob/main/scripts/fireballs_in_flight.py">Analysis script</a></p></details>
<p><a href="./">← All investigations</a></p>
</main><footer><a href="./">Science Sleuth</a><span>Data retrieved 24 December 2026</span></footer><script src="navigation.js?v=3"></script></body></html>
'''


def outputs():
    found, saved = results()
    search = search_table()
    record = dict(found, search=search, near_miss_2024_spots_by_band=near_miss())
    return {DOCS / 'data/fireballs-in-flight.json': json.dumps(record, indent=1, ensure_ascii=False) + '\n',
            DOCS / 'assets/fireballs-in-flight.svg': chart(saved, found),
            DOCS / 'assets/fireballs-in-flight-mobile.svg': chart(saved, found, phone=True),
            DOCS / 'fireballs-in-flight.html': page(found, search)}


def main(check=False):
    current = True
    for path, text in outputs().items():
        if check:
            same = path.exists() and path.read_text(encoding='utf-8') == text
            current &= same
            if not same:
                print('Out of date:', path.relative_to(ROOT))
        else:
            path.write_text(text, encoding='utf-8')
    return current


if __name__ == '__main__':
    sys.exit(0 if main(check='--check' in sys.argv) else 1)
