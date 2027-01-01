"""Look for a glow left behind by fireballs in weather satellite heat pictures.

  python3 scripts/fireball_afterglow_measure.py

Needs numpy, scipy, h5py and fsspec with aiohttp (requirements-fireball-afterglow.txt) and the
network. Reads NOAA's public archives, keeps crops in data/raw/fireball-afterglow (not in git) and
writes data/evidence/fireball-afterglow/looks.csv and cases.json. scripts/fireball_afterglow.py
builds the page from those two files with the standard library alone.

Two lists are checked. "after": every picture taken 3 to 150 seconds after a fireball on NASA's
JPL list. "during": pictures taken from 3 seconds before to 20 seconds after a flash on NASA's lightning-detector
list (mapper-pairs.csv). For each picture the 9.6 µm band is compared with what the other heat
bands predict, which removes clouds and ground, and with the pictures before and after.
"""
import bz2
import csv
import datetime as dt
import functools
import hashlib
import json
import pickle
import re
import struct
import time
import urllib.error
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor

import fsspec
import h5py
import numpy as np
from scipy.ndimage import maximum_filter, median_filter

import fireballs_in_flight_search as search
from fireballs_in_flight import ROOT, scan_angles
from fireballs_in_flight_fetch import listing

EVIDENCE = ROOT / 'data/evidence/fireball-afterglow'
CACHE = ROOT / 'data/raw/fireball-afterglow'
BANDS = (8, 10, 11, 12, 13, 14, 15)
PIXEL, HALF, HEIGHT = 5.6e-5, .0045, 35   # radians, radians, km
CLOCK = 1.0   # seconds the GOES time model runs early, from the lightning detector
RADIUS = {'after': 750e-6, 'during': 500e-6}   # how far from the listed place to look
SHOWN = {('2026-03-17T12:56:42', 'goes19'): 1.2e-3, ('2025-06-22T14:37:02', 'himawari9'): 8e-4,
         ('2022-01-28T05:04:45', 'goes16'): 7e-4, ('2025-09-28T08:43:38.790000', 'goes18'): 4e-4}
# NASA's camera path for the March 2026 fireball: latitude, longitude, height at both ends.
OHIO = ((41.598, -82.109, 80.6), (41.229, -81.920, 49.0))


# --- finding and reading pictures -------------------------------------------------------------

@functools.lru_cache(None)
def names(satellite, product, hour):
    return [k for k in listing(f'noaa-{satellite}', f'ABI-L1b-Rad{product}/{hour:%Y/%j/%H}/')]


def span(name):
    clock = lambda a, b: dt.datetime.strptime(a, '%Y%j%H%M%S') + dt.timedelta(seconds=int(b) / 10)
    m = re.search(r'_s(\d{13})(\d)_e(\d{13})(\d)', name)
    return clock(m[1], m[2]), clock(m[3], m[4])


def hour(t):
    return t.replace(minute=0, second=0, microsecond=0)


def goes_pictures(satellite, product, moment):
    hours = sorted({hour(moment + dt.timedelta(minutes=m)) for m in (-32, 0, 32)})
    return sorted({span(k) for h in hours for k in names(satellite, product, h) if 'C12_' in k})


def around(pictures, i):
    """Start of the picture before, the picture itself and the one after; None where there is none."""
    return [pictures[j][0] if 0 <= j < len(pictures) else None for j in (i - 1, i, i + 1)]


def looks_after(row, satellites=None):
    """Every picture that looked at the place 3 to 150 seconds after a listed fireball."""
    moment, la, lo = dt.datetime.fromisoformat(row['time_utc']), float(row['latitude']), float(row['longitude'])
    for satellite, longitude, first, last in (search.SATELLITES if satellites is None else satellites):
        angle = search.zenith_angle(la, lo, longitude)
        if angle is None or angle > 75 or not dt.datetime.fromisoformat(first) <= moment <= dt.datetime.fromisoformat(last):
            continue
        base = dict(test='after', time_utc=row['time_utc'], latitude=la, longitude=lo, satellite=satellite)
        if satellite.startswith('himawari'):
            xy = scan_angles(la, lo, HEIGHT, longitude, sweep='y')
            gap, _ = search.himawari_gap(satellite, moment, *xy)
            if gap is not None and 3 <= gap <= 150:
                slot = moment.replace(minute=moment.minute // 10 * 10, second=0)
                rough = lambda s: abs((s + dt.timedelta(seconds=600 * (.1535 - xy[1]) / .307 * .96 + 12) - moment).total_seconds() - gap)
                slot = min((slot + dt.timedelta(minutes=m) for m in (-10, 0, 10)), key=rough)
                yield dict(base, picture='full disk', seconds_after=round(gap, 1), xy=xy, starts=[slot + dt.timedelta(minutes=m) for m in (-10, 0, 10)])
            continue
        xy = scan_angles(la, lo, HEIGHT, longitude)
        for product, name in (('F', 'full disk'), ('C', 'US sector')):
            pictures = goes_pictures(satellite, product, moment)
            for i, (start, end) in enumerate(pictures):
                look = search.goes_look(product, satellite, start, end, *xy)
                gap = look and (look - moment).total_seconds() + CLOCK
                if gap is not None and 3 <= gap <= 150:
                    yield dict(base, picture=name, seconds_after=round(gap, 1), xy=xy, starts=around(pictures, i))


def look_during(row):
    moment, la, lo, satellite = dt.datetime.fromisoformat(row['time_utc']), float(row['latitude']), float(row['longitude']), row['satellite']
    product = 'F' if row['picture'] == 'full disk' else 'C'
    longitude = next(s[1] for s in search.SATELLITES if s[0] == satellite)
    xy = scan_angles(la, lo, 14, longitude)   # the list places flashes at about this height
    pictures = goes_pictures(satellite, product, moment)
    looks = [search.goes_look(product, satellite, *p, *xy) for p in pictures]
    i = min((i for i, t in enumerate(looks) if t), key=lambda i: abs((looks[i] - moment).total_seconds() + CLOCK))
    look = looks[i]
    return dict(test='during', time_utc=moment.isoformat(), latitude=la, longitude=lo, satellite=satellite, picture=row['picture'],
                seconds_after=round((look - moment).total_seconds() + CLOCK, 1), xy=xy, starts=around(pictures, i))


def goes_crop(satellite, name, xy):
    full = 'RadF' in name
    x0, y0 = (-.151844, .151844) if full else (-.101332 if satellite in ('goes16', 'goes19') else -.069972, .128212)
    columns, rows = (5424, 5424) if full else (2500, 1500)
    x, y = x0 + PIXEL * np.arange(columns), y0 - PIXEL * np.arange(rows)
    i, j = np.where(abs(x - xy[0]) <= HALF)[0], np.where(abs(y - xy[1]) <= HALF)[0]
    if min(len(i), len(j)) < 40:
        return None
    for attempt in range(4):
        try:
            with fsspec.open(f'https://noaa-{satellite}.s3.amazonaws.com/{name}', 'rb', block_size=2 ** 17, cache_type='blockcache') as f, h5py.File(f, 'r') as h:
                v = h['Rad']
                raw = v[j[0]:j[-1] + 1, i[0]:i[-1] + 1]
                value = np.where(raw == v.attrs['_FillValue'][0], np.nan, raw.astype('f4') * v.attrs['scale_factor'][0] + v.attrs['add_offset'][0])
            return dict(value=value, x=x[i], y=y[j])
        except OSError:
            if attempt == 3:
                raise
            time.sleep(1 + attempt)


def archived(address):
    """The file, or None if the archive does not have it. Other failures are retried, then raised."""
    for attempt in range(4):
        try:
            return search.get(address)
        except urllib.error.HTTPError as problem:
            if problem.code == 404:
                return None
            if attempt == 3:
                raise
            time.sleep(1 + attempt)


def himawari_crop(satellite, start, band, xy):
    row, values, ys = (.1535 - xy[1]) / .307 * 5500, [], []
    reach = HALF / PIXEL
    for part in sorted({int(min(5499, max(0, r)) // 550) + 1 for r in (row - reach, row + reach)}):
        address = (f'https://noaa-{satellite}.s3.amazonaws.com/AHI-L1b-FLDK/{start:%Y/%m/%d/%H%M}/HS_H{satellite[-1]:0>2}_'
                   f'{start:%Y%m%d_%H%M}_B{band:02d}_FLDK_R20_S')
        raw = archived(address + f'{part:02d}10.DAT.bz2')
        if raw is None and values:
            break
        raw = raw or archived(address + '0101.DAT.bz2')   # one file per picture in older years
        if raw is None:
            return None
        raw, blocks, at = bz2.decompress(raw), {}, 0
        for _ in range(struct.unpack('<H', raw[3:5])[0]):
            blocks[raw[at]] = at
            at += struct.unpack('<H', raw[at + 1:at + 3])[0]
        columns, lines = struct.unpack('<HH', raw[blocks[2] + 5:blocks[2] + 9])
        cfac, lfac, coff, loff = struct.unpack('<IIff', raw[blocks[3] + 11:blocks[3] + 27])
        wavelength, = struct.unpack('<d', raw[blocks[5] + 5:blocks[5] + 13])
        gain, offset = struct.unpack('<dd', raw[blocks[5] + 19:blocks[5] + 35])
        first = struct.unpack('<H', raw[blocks[7] + 5:blocks[7] + 7])[0]
        counts = np.frombuffer(raw, '<u2', columns * lines, struct.unpack('<I', raw[70:74])[0]).reshape(lines, columns)
        x = np.radians((np.arange(1, columns + 1) - coff) * 65536 / cfac)
        y = -np.radians((np.arange(first, first + lines) - loff) * 65536 / lfac)
        i, j = np.where(abs(x - xy[0]) <= HALF)[0], np.where(abs(y - xy[1]) <= HALF)[0]
        if len(j):
            c = counts[j[0]:j[-1] + 1, i[0]:i[-1] + 1].astype('f4')
            # to the GOES unit, mW per square meter, steradian and inverse centimeter
            values.append(np.where(c > 65530, np.nan, c * gain + offset) * wavelength ** 2 / 10)
            ys.append(y[j])
    return dict(value=np.concatenate(values), x=x[i], y=np.concatenate(ys))


def crops(task):
    look, band = task
    out = []
    for start in look['starts']:
        if start is None:
            out.append(None)
            continue
        if look['satellite'].startswith('himawari'):
            out.append(himawari_crop(look['satellite'], start, band, look['xy']))
        else:
            product = 'F' if look['picture'] == 'full disk' else 'C'
            name = [k for k in names(look['satellite'], product, hour(start)) if f'C{band:02d}_' in k and abs((span(k)[0] - start).total_seconds()) < 3]
            out.append(goes_crop(look['satellite'], name[0], look['xy']) if name else None)
    return out


def frames(look):
    made_from = repr(([round(v, 7) for v in look['xy']], [str(s) for s in look['starts']], HALF, BANDS))
    return CACHE / f"{look['test']}-{look['time_utc'].replace(':', '')}-{look['satellite']}-{hashlib.sha256(made_from.encode()).hexdigest()[:12]}.pkl"


# --- measuring --------------------------------------------------------------------------------

def spread(a):
    return 1.4826 * np.median(abs(a - np.median(a)))


def extra(frame, band=12):
    """What one band shows beyond a linear mix of the others: map and noise."""
    y = frame[band]['value']
    columns = [np.ones(y.size)]
    for b in BANDS:
        if b != band and frame.get(b) is not None:
            v = frame[b]['value']
            if v.shape != y.shape:
                return None
            columns.append(np.nan_to_num(v, nan=np.nanmedian(v)).ravel())
    a, flat = np.array(columns).T, np.nan_to_num(y, nan=np.nanmedian(y)).ravel()
    good = np.isfinite(y).ravel()
    use = good.copy()
    for _ in range(4):
        fit = np.linalg.lstsq(a[use], flat[use], rcond=None)[0]
        left = flat - a @ fit
        use = good & (abs(left) < 4 * spread(left[use]))
    left = np.where(good, left, 0).reshape(y.shape)
    left = left - median_filter(left, 15)
    return left, spread(left)


def score(maps, k, x, y, xy, radius):
    """Best value near the place, minus the brighter neighbor picture, and how often other places match it."""
    beside = [maps[j] for j in (k - 1, k + 1) if 0 <= j < len(maps) and maps[j] is not None]
    if not 0 <= k < len(maps) or maps[k] is None or not beside:
        return None
    d = maps[k] - np.maximum.reduce(beside + [np.zeros_like(maps[k])])
    n = int(radius / PIXEL)
    yy, xx = np.mgrid[-n:n + 1, -n:n + 1]
    top = maximum_filter(d, footprint=xx * xx + yy * yy <= n * n)
    row, column = np.argmin(abs(y - xy[1])), np.argmin(abs(x - xy[0]))
    best, random, others = top[row, column], np.random.default_rng(0), []
    while len(others) < 400:   # places whose circle does not touch the one tested
        a, b = random.integers(n, d.shape[0] - n), random.integers(n, d.shape[1] - n)
        if (a - row) ** 2 + (b - column) ** 2 > 4 * n * n:
            others.append(top[a, b])
    return round(float(best), 1), round(float(np.mean(np.array(others) >= best)), 4)


def spectrum(frame_list, mask, weight):
    """Extra light in every band over the glowing pixels, with the scatter of the same shape elsewhere."""
    rows, columns = np.where(mask)
    out = {}
    for b in BANDS:
        value = [f[b]['value'] if f.get(b) else None for f in frame_list]
        if value[1] is None or value[1].shape != mask.shape:
            continue
        beside = [v for i, v in enumerate(value) if i != 1 and v is not None and v.shape == value[1].shape]
        if not beside:
            continue
        d = np.nan_to_num(value[1] - sum(beside) / len(beside))

        def light(dy, dx):
            r, c = rows + dy, columns + dx
            top, left = max(0, r.min() - 6), max(0, c.min() - 6)
            box = d[top:r.max() + 7, left:c.max() + 7]
            around = np.ones(box.shape, bool)
            around[r - top, c - left] = False
            return (d[r, c] * weight[rows, columns]).sum() - np.median(box[around])
        random, others = np.random.default_rng(1), []
        while len(others) < 500:
            dy, dx = random.integers(-rows.min(), d.shape[0] - rows.max()), random.integers(-columns.min(), d.shape[1] - columns.max())
            if abs(dy) > np.ptp(rows) + 6 or abs(dx) > np.ptp(columns) + 6:
                others.append(light(dy, dx))
        out[str(b)] = [round(float(light(0, 0)), 2), round(float(spread(np.array(others))), 2)]
    return out


def path_check(x, y, mask, xy):
    """Distance of each glowing pixel from NASA's camera path, continued in a straight line, and the matching height."""
    a, b = np.array(OHIO)
    steps = np.arange(-.6, 2.6, .01)
    points = np.array([scan_angles(*(a + s * (b - a)), -75.0) for s in steps])
    distance, height = [], []
    for r, c in zip(*np.where(mask)):
        gap = np.hypot(points[:, 0] - x[c], points[:, 1] - y[r])
        distance.append(gap.min() / PIXEL)
        height.append(a[2] + steps[gap.argmin()] * (b[2] - a[2]))
    return dict(pixels=len(distance), farthest_from_path_pixels=round(max(distance), 1), height_km=[round(min(height)), round(max(height))],
                ends_in_view_microradians=[[round((p - q) * 1e6) for p, q in zip(scan_angles(*end, -75.0), xy)] for end in OHIO])


def measure(look):
    with open(frames(look), 'rb') as f:
        bands = pickle.load(f)
    frame_list = [{b: bands[b][i] for b in BANDS} for i in range(len(look['starts']))]
    k = 1
    row = {key: look[key] for key in ('test', 'time_utc', 'latitude', 'longitude', 'satellite', 'picture', 'seconds_after')}
    if frame_list[k][12] is None:
        return row, None
    x, y = frame_list[k][12]['x'], frame_list[k][12]['y']
    maps = [extra(f) if f[12] is not None and f[12]['value'].shape == (len(y), len(x)) else None for f in frame_list]
    ratio = [m and m[0] / m[1] for m in maps]
    for name, i in (('event', 1), ('before', 0), ('next', 2)):
        found = score(ratio, i, x, y, look['xy'], RADIUS[look['test']])
        row[f'{name}_score'], row[f'{name}_chance'] = found or ('', '')
    case = None
    radius = SHOWN.get((look['time_utc'], look['satellite']))
    if radius:
        near = np.hypot(*np.meshgrid(x - look['xy'][0], y - look['xy'][1])) < radius
        mask = (ratio[1] > 7) & near
        weight = np.where(mask, maps[1][0], 0)
        weight /= weight.sum()
        r, c = (int(round(float((weight * g).sum()))) for g in np.mgrid[:len(y), :len(x)])
        window = np.s_[r - 15:r + 16, c - 15:c + 16]
        case = dict(row, start_of_picture=look['starts'][1].isoformat(), pixels=int(mask.sum()), spectrum=spectrum(frame_list, mask, weight),
                    corner_microradians=[round(float(x[c - 15] - look['xy'][0]) * 1e6), round(float(y[r - 15] - look['xy'][1]) * 1e6)],
                    noise_ratio=[None if m is None else np.round(m[window], 1).tolist() for m in ratio],
                    radiance_9_6=[None if f[12] is None else np.round(f[12]['value'][window].astype(float), 2).tolist() for f in frame_list])
        if look['satellite'] == 'goes19':
            case['nasa_path'] = path_check(x, y, mask, look['xy'])
    return row, case


def main():
    CACHE.mkdir(parents=True, exist_ok=True)
    listed = list(csv.DictReader(open(ROOT / 'data/evidence/fireballs-in-flight/listed-fireballs.csv', newline='')))
    pairs = list(csv.DictReader(open(EVIDENCE / 'mapper-pairs.csv', newline='')))
    with ThreadPoolExecutor(24) as pool:
        looks = [k for found in pool.map(lambda r: list(looks_after(r)), listed) for k in found] + list(pool.map(look_during, pairs))
    measured = measure_all(looks)
    save_original(measured)


def measure_all(looks):
    CACHE.mkdir(parents=True, exist_ok=True)
    todo = [k for k in looks if not frames(k).exists()]
    print(len(looks), 'pictures to check,', len(todo), 'to download', flush=True)
    for chosen, workers in ([k for k in todo if k['satellite'].startswith('goes')], 32), ([k for k in todo if k['satellite'].startswith('hima')], 4):
        tasks = [(k, b) for k in chosen for b in BANDS]
        with ProcessPoolExecutor(workers) as pool:
            found = pool.map(crops, tasks)
            for k in chosen:
                bands = {b: next(found) for b in BANDS}
                partial = frames(k).with_suffix('.part')
                partial.write_bytes(pickle.dumps(bands))
                partial.replace(frames(k))
    with ProcessPoolExecutor(4) as pool:
        return list(pool.map(measure, looks))


def save_original(measured):
    with open(EVIDENCE / 'looks.csv', 'w', newline='') as f:
        writer = csv.DictWriter(f, ['test', 'time_utc', 'latitude', 'longitude', 'satellite', 'picture', 'seconds_after', 'event_score', 'event_chance',
                                    'before_score', 'before_chance', 'next_score', 'next_chance'], lineterminator='\n')
        writer.writeheader()
        writer.writerows(r for r, _ in measured)
    cases = {f"{c['time_utc'][:10]}": c for _, c in measured if c}
    (EVIDENCE / 'cases.json').write_text(json.dumps(cases) + '\n')
    for r, _ in measured:
        if r.get('event_score') and r['event_score'] >= 7 and r['event_chance'] <= .005:
            print(r)


if __name__ == '__main__':
    main()
