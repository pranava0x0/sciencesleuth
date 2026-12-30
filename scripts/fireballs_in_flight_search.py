"""Which listed fireballs happened while a weather satellite's camera was looking at them?

  python3 scripts/fireballs_in_flight_search.py

For every fireball in data/evidence/fireballs-in-flight/listed-fireballs.csv (times and places
from the JPL list) and every GOES or Himawari satellite that could see the place, this finds the
moment the camera passed over it and writes the gap in seconds to search.csv. Needs the
network (NOAA's public archives) but only the standard library.

GOES look times come from the start time in each file name plus the scan pattern in NOAA's
"ABI Time Model" tables. A check against the lightning mapper on the same satellite found these
about one second early. Himawari files record their own scan times.
"""
import bisect
import bz2
import csv
import datetime as dt
import functools
import math
import re
import struct
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor

from fireballs_in_flight import EQUATOR, EVIDENCE, ORBIT, scan_angles

LAYER = 35   # km: assumed height of a fireball
MATCH = 2    # seconds
PIXEL = 5.6e-5   # radians
# Satellite, longitude, first and last day used. GOES-16 sat elsewhere (89.5 west) until December 2017.
SATELLITES = [('goes16', -75.0, '2017-12-20', '2025-04-07'), ('goes17', -137.0, '2018-11-13', '2023-01-10'),
              ('goes18', -137.0, '2022-07-28', '2026-12-24'), ('goes19', -75.0, '2025-04-01', '2026-12-24'),
              ('himawari8', 140.7, '2015-07-07', '2022-12-13T05:00'), ('himawari9', 140.7, '2022-12-13T05:00', '2026-12-24')]
# First pixel row of each strip of the full disk, and seconds from file start to the strip's
# first pixel, for the three scan patterns used since 2017 (10-minute, faster, and 15-minute).
STRIPS = [0, 162, 416, 669, 923, 1177, 1431, 1685, 1939, 2192, 2446, 2700, 2954, 3208, 3461, 3715, 3969, 4223, 4477, 4731, 4984, 5238]
TEN = [2.07, 16.9, 26.87, 48.97] + [77.94 + 30 * i for i in range(17)] + [566.18]
FAST = [2.07, 10.32, 20.29, 37.98] + [65.59 + 30 * i for i in range(16)] + [525.56, 542.05]
FIFTEEN = [2.07 + 30 * i for i in range(22)]
US_STRIPS = [0, 230, 484, 738, 992, 1246]


def zenith_angle(latitude, longitude, satellite_longitude):
    """Degrees between straight up and the satellite, or None if it is below the horizon."""
    c = math.cos(math.radians(latitude)) * math.cos(math.radians(longitude - satellite_longitude))
    if c <= EQUATOR / ORBIT:
        return None
    distance = math.sqrt(ORBIT ** 2 + EQUATOR ** 2 - 2 * ORBIT * EQUATOR * c)
    return math.degrees(math.asin(min(1, ORBIT / distance * math.sqrt(1 - c * c))))


def goes_look(product, satellite, start, end, x, y):
    """Time a GOES camera looked along scan angles x, y in the picture begun at start."""
    if product == 'F':
        length = (end - start).total_seconds()
        table = FIFTEEN if length > 600 else FAST if length < 560 else TEN
        row = (.151844 - y) / PIXEL
        strip = max(0, bisect.bisect_right(STRIPS, row) - 1)
        return start + dt.timedelta(seconds=table[strip] + ((x + .151844) / PIXEL - 2712) * .00229)
    left = -.101332 if satellite in ('goes16', 'goes19') else -.069972
    row, column = (.128212 - y) / PIXEL, (x - left) / PIXEL
    if not (0 <= row < 1500 and 0 <= column < 2500):
        return None
    return start + dt.timedelta(seconds=.12 + column * .00229 + 30 * (bisect.bisect_right(US_STRIPS, row) - 1))


def get(url):
    for attempt in range(4):
        try:
            return urllib.request.urlopen(url, timeout=120).read()
        except urllib.error.HTTPError:
            raise
        except OSError:
            if attempt == 3:
                raise


@functools.lru_cache(None)
def goes_files(satellite, product, hour):
    """Start and end of every band 5 picture of one hour."""
    out, token = [], None
    while True:
        url = f'https://noaa-{satellite}.s3.amazonaws.com/?list-type=2&prefix=ABI-L1b-Rad{product}/{hour:%Y/%j/%H}/'
        text = get(url + ('&continuation-token=' + urllib.parse.quote(token, safe='') if token else '')).decode()
        for name in re.findall('<Key>(.*?)</Key>', text):
            stamp = re.search(r'-M\d+C05_G\d+_s(\d{13})(\d)_e(\d{13})(\d)', name)
            if stamp:
                clock = lambda a, b: dt.datetime.strptime(a, '%Y%j%H%M%S') + dt.timedelta(seconds=int(b) / 10)
                out.append((clock(stamp[1], stamp[2]), clock(stamp[3], stamp[4])))
        more = re.search('<NextContinuationToken>(.*?)</', text)
        if not more:
            return out
        token = more[1]


def himawari_gap(satellite, moment, x, y):
    """Seconds from the fireball to the nearest look, read from the scan times in the file."""
    best = None
    for shift in (-1, 0, 1):
        began = moment.replace(minute=moment.minute // 10 * 10, second=0) + dt.timedelta(minutes=10 * shift)
        rough = began + dt.timedelta(seconds=600 * (.1535 - y) / .307 * .96 + 12)
        gap = (rough - moment).total_seconds()
        if abs(gap) <= 50:   # close enough to be worth reading the exact times
            row = (.1535 - y) / .307 * 5500
            name = f'AHI-L1b-FLDK/{began:%Y/%m/%d/%H%M}/HS_H{satellite[-1]:0>2}_{began:%Y%m%d_%H%M}_B12_FLDK_R20_S'
            for part in (f'{int(row // 550) + 1:02d}10', '0101'):   # ten parts, or one file in older years
                try:
                    raw = bz2.decompress(get(f'https://noaa-{satellite}.s3.amazonaws.com/{name}{part}.DAT.bz2'))
                    break
                except urllib.error.HTTPError:
                    continue
            else:
                return None, 'file missing'
            blocks, at = {}, 0
            for _ in range(struct.unpack('<H', raw[3:5])[0]):
                blocks[raw[at]] = at
                at += struct.unpack('<H', raw[at + 1:at + 3])[0]
            at = blocks[9]
            times = [struct.unpack('<Hd', raw[at + 5 + 10 * i:at + 15 + 10 * i]) for i in range(struct.unpack('<H', raw[at + 3:at + 5])[0])]
            pairs = [(line, (dt.datetime(1858, 11, 17) + dt.timedelta(days=day) - moment).total_seconds()) for line, day in times]
            gap = pairs[0][1] if row <= pairs[0][0] else pairs[-1][1]
            for (line, early), (after, late) in zip(pairs, pairs[1:]):
                if line <= row < after:
                    gap = early + (late - early) * (row - line) / (after - line)
        if best is None or abs(gap) < abs(best):
            best = gap
    return best, 'full disk'


def goes_gap(satellite, moment, x, y):
    best, view = None, 'no picture found'
    for product, name in (('F', 'full disk'), ('C', 'US sector')):
        for hour in {(moment + dt.timedelta(minutes=m)).replace(minute=0, second=0) for m in (-15, 2)}:
            for start, end in goes_files(satellite, product, hour):
                look = goes_look(product, satellite, start, end, x, y)
                gap = look and (look - moment).total_seconds()
                if gap is not None and (best is None or abs(gap) < abs(best)):
                    best, view = gap, name
    return best, view


def search(row):
    moment, latitude, longitude = dt.datetime.fromisoformat(row['time_utc']), float(row['latitude']), float(row['longitude'])
    out = []
    for satellite, satellite_longitude, first, last in SATELLITES:
        angle = zenith_angle(latitude, longitude, satellite_longitude)
        if angle is None or angle > 84 or not dt.datetime.fromisoformat(first) <= moment <= dt.datetime.fromisoformat(last):
            continue
        himawari = satellite.startswith('himawari')
        x, y = scan_angles(latitude, longitude, LAYER, satellite_longitude, sweep='y' if himawari else 'x')
        gap, view = (himawari_gap if himawari else goes_gap)(satellite, moment, x, y)
        out.append([row['time_utc'], row['latitude'], row['longitude'], satellite, round(angle), view, '' if gap is None else round(gap, 1),
                    'yes' if gap is not None and abs(gap) <= MATCH else 'no'])
    return out


def main():
    with open(EVIDENCE / 'listed-fireballs.csv', newline='') as f:
        listed = list(csv.DictReader(f))
    with ThreadPoolExecutor(12) as pool:
        rows = [r for found in pool.map(search, listed) for r in found]
    with open(EVIDENCE / 'search.csv', 'w', newline='') as f:
        writer = csv.writer(f, lineterminator='\n')
        writer.writerow(['time_utc', 'latitude', 'longitude', 'satellite', 'degrees_from_overhead', 'picture', 'camera_minus_fireball_s', 'within_2_s'])
        writer.writerows(rows)
    print(len(listed), 'fireballs,', len(rows), 'pairings')


if __name__ == '__main__':
    main()
