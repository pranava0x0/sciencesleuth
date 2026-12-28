"""Save small crops of public satellite images around three catalogued fireballs.

  python3 scripts/fireballs_in_flight_fetch.py

Reads NOAA's public archives (GOES-16, 17, 18 and Himawari-8, no account needed) with
range requests, so only the needed parts of each file are downloaded. Writes raw pixel
counts to data/evidence/fireballs-in-flight/. Needs NumPy and h5py (see
requirements-kepler.txt for the isolated environment; h5py is extra).
scripts/fireballs_in_flight.py turns the saved crops into results with the standard library.
"""
import bz2
import datetime as dt
import io
import json
import re
import struct
import urllib.parse
import urllib.request

import h5py
import numpy as np

from fireballs_in_flight import EVENTS, EVIDENCE, HIMAWARI, NEAR_MISS, scan_angles

HALF = 650e-6   # half width of the saved square, in radians seen from the satellite (about 25 km)
FRAMES = {'before': -10, 'event': 0, 'after': 10}
SWEEP_TIME = dt.timedelta(minutes=10)   # one full-disk picture


def get(url, headers=None):
    for attempt in range(4):
        try:
            return urllib.request.urlopen(urllib.request.Request(url, headers=headers or {}), timeout=120).read()
        except OSError:
            if attempt == 3:
                raise


class RemoteFile(io.RawIOBase):
    """Seekable read-only view of a web file, fetched in cached blocks."""
    BLOCK = 2 ** 19

    def __init__(self, url):
        self.url, self.pos, self.blocks = url, 0, {}
        head = urllib.request.urlopen(urllib.request.Request(url, method='HEAD'), timeout=60)
        self.size = int(head.headers['Content-Length'])

    def readable(self):
        return True

    def seekable(self):
        return True

    def tell(self):
        return self.pos

    def seek(self, offset, whence=0):
        self.pos = offset + (0, self.pos, self.size)[whence]
        return self.pos

    def readinto(self, buffer):
        want = min(len(buffer), self.size - self.pos)
        out = b''
        while len(out) < want:
            number, start = divmod(self.pos + len(out), self.BLOCK)
            if number not in self.blocks:
                first = number * self.BLOCK
                last = min(first + self.BLOCK, self.size) - 1
                self.blocks[number] = get(self.url, {'Range': f'bytes={first}-{last}'})
            out += self.blocks[number][start:start + want - len(out)]
        buffer[:want] = out
        self.pos += want
        return want


def listing(bucket, prefix):
    names, token = [], None
    while True:
        url = f'https://{bucket}.s3.amazonaws.com/?list-type=2&prefix={urllib.parse.quote(prefix)}'
        if token:
            url += '&continuation-token=' + urllib.parse.quote(token, safe='')
        text = get(url).decode()
        names += re.findall('<Key>(.*?)</Key>', text)
        more = re.search('<NextContinuationToken>(.*?)</', text)
        if not more:
            return names
        token = more[1]


def start_time(name):
    stamp = re.search(r'_s(\d{13})(\d)', name)
    return dt.datetime.strptime(stamp[1], '%Y%j%H%M%S') + dt.timedelta(seconds=int(stamp[2]) / 10)


def full_disk(satellite, moment):
    """Name of the full-disk file of each band whose ten-minute sweep includes the moment."""
    names = {}
    for hour in sorted({moment.replace(minute=0, second=0), (moment - SWEEP_TIME).replace(minute=0, second=0)}):
        for name in listing('noaa-' + satellite, f'ABI-L1b-RadF/{hour:%Y/%j/%H}/'):
            begun = start_time(name)
            if begun <= moment < begun + SWEEP_TIME:
                names[int(re.search(r'M\dC(\d\d)_', name)[1])] = name
    return names


def crop(satellite, name, centre):
    with h5py.File(RemoteFile(f'https://noaa-{satellite}.s3.amazonaws.com/{name}'), 'r') as f:
        def axis(key):
            return f[key][:] * float(f[key].attrs['scale_factor'][0]) + float(f[key].attrs['add_offset'][0])
        x, y = axis('x'), axis('y')
        i, j = np.where(abs(x - centre[0]) <= HALF)[0], np.where(abs(y - centre[1]) <= HALF)[0]
        window = np.s_[j[0]:j[-1] + 1, i[0]:i[-1] + 1]
        counts, quality = f['Rad'][window], f['DQF'][window].astype('u1')   # 255 marks empty space
        return {'file': name.rsplit('/', 1)[1], 'satellite_longitude': float(f['goes_imager_projection'].attrs['longitude_of_projection_origin'][0]),
                'x0': round(float(x[i[0]]) * 1e6, 2), 'y0': round(float(y[j[0]]) * 1e6, 2),
                'step': round(float(x[1] - x[0]) * 1e6, 3), 'columns': len(i),
                'flagged': sorted(int(v) for v in np.flatnonzero(quality.ravel() > 0)),
                'counts': [int(v) for v in counts.ravel()]}


def himawari(moment, centre, half=2000e-6, number=8, band=12, segment=HIMAWARI['segment']):
    """One 2 km band of a Himawari satellite, the tenth of the disk that holds the place."""
    name = f'AHI-L1b-FLDK/{moment:%Y/%m/%d/%H%M}/HS_H{number:02d}_{moment:%Y%m%d_%H%M}_B{band:02d}_FLDK_R20_S{segment:02d}10.DAT.bz2'
    raw = bz2.decompress(get(f'https://noaa-himawari{number}.s3.amazonaws.com/{name}'))
    blocks, at = {}, 0
    for _ in range(struct.unpack('<H', raw[3:5])[0]):
        blocks[raw[at]] = at
        at += struct.unpack('<H', raw[at + 1:at + 3])[0]
    columns, lines = struct.unpack('<HH', raw[blocks[2] + 5:blocks[2] + 9])
    longitude = struct.unpack('<d', raw[blocks[3] + 3:blocks[3] + 11])[0]
    cfac, lfac, coff, loff = struct.unpack('<IIff', raw[blocks[3] + 11:blocks[3] + 27])
    gain = struct.unpack('<d', raw[blocks[5] + 19:blocks[5] + 27])[0]
    first = struct.unpack('<H', raw[blocks[7] + 5:blocks[7] + 7])[0]
    counts = np.frombuffer(raw, '<u2', columns * lines, struct.unpack('<I', raw[70:74])[0]).reshape(lines, columns)
    x = np.radians((np.arange(1, columns + 1) - coff) * 65536 / cfac)
    y = -np.radians((np.arange(first, first + lines) - loff) * 65536 / lfac)
    i, j = np.where(abs(x - centre[0]) <= half)[0], np.where(abs(y - centre[1]) <= half)[0]
    return {'file': name.rsplit('/', 1)[1], 'satellite_longitude': longitude, 'x0': round(float(x[i[0]]) * 1e6, 2), 'y0': round(float(y[j[0]]) * 1e6, 2),
            'step': round(float(x[1] - x[0]) * 1e6, 3), 'columns': len(i), 'flagged': [],
            'counts_fall_with_brightness': gain < 0,
            'counts': [int(v) for v in counts[j[0]:j[-1] + 1, i[0]:i[-1] + 1].ravel()]}


def lightning_mapper(satellite, moment, latitude, longitude):
    """Light detections within 1.5 degrees, from 1 s before to 4 s after: time, latitude, longitude, energy (fJ)."""
    rows, files = [], []
    for name in listing('noaa-' + satellite, f'GLM-L2-LCFA/{moment:%Y/%j/%H}/'):
        if not -25 <= (start_time(name) - moment).total_seconds() <= 5:
            continue
        files.append(name.rsplit('/', 1)[1])
        with h5py.File(io.BytesIO(get(f'https://noaa-{satellite}.s3.amazonaws.com/{name}')), 'r') as f:
            def values(key):
                v = f[key][:]
                if '_Unsigned' in f[key].attrs:
                    v = v.astype(v.dtype.str.replace('i', 'u'))
                return v * float(f[key].attrs['scale_factor'][0]) + float(f[key].attrs['add_offset'][0])
            units = f['product_time'].attrs['units'].decode()
            base = dt.datetime.fromisoformat(units.split('since ')[1][:19]) + dt.timedelta(seconds=float(f['product_time'][()]))
            t = values('event_time_offset') + (base - moment).total_seconds()
            la, lo, e = values('event_lat'), values('event_lon'), values('event_energy')
            keep = (abs(la - latitude) < 1.5) & (abs(lo - longitude) < 1.5) & (t > -1) & (t < 4)
            rows += [[round(float(a), 3), round(float(b), 3), round(float(c), 3), round(float(d) * 1e15, 1)] for a, b, c, d in zip(t[keep], la[keep], lo[keep], e[keep])]
    return {'files': files, 'columns': ['seconds after listed time', 'latitude', 'longitude', 'energy_fJ'], 'events': sorted(rows)}


def main():
    EVIDENCE.mkdir(parents=True, exist_ok=True)
    for key, event in EVENTS.items():
        moment = dt.datetime.fromisoformat(event['time'])
        satellite = event['satellite']
        centre = scan_angles(event['latitude'], event['longitude'], event['listed_height_km'], event['satellite_longitude'])
        saved = {'time': event['time'], 'satellite': satellite, 'bands': {str(b): {} for b in range(1, 17)}}
        for frame, minutes in FRAMES.items():
            names = full_disk(satellite, moment + dt.timedelta(minutes=minutes))
            assert len(names) == 16, (key, frame, sorted(names))
            for band, name in names.items():
                saved['bands'][str(band)][frame] = crop(satellite, name, centre)
            print(key, frame, 'saved', flush=True)
        if key == '2020':
            saved['lightning_mapper'] = lightning_mapper(satellite, moment, event['latitude'], event['longitude'])
        if key == '2021':
            other = scan_angles(event['latitude'], event['longitude'], event['listed_height_km'], HIMAWARI['longitude'], sweep='y')
            began = dt.datetime.fromisoformat(HIMAWARI['frame'])
            saved['himawari_band_12'] = {f: himawari(began + dt.timedelta(minutes=m), other) for f, m in FRAMES.items()}
        write(key, saved)
    centre = scan_angles(NEAR_MISS['latitude'], NEAR_MISS['longitude'], NEAR_MISS['height_km'], HIMAWARI['longitude'], sweep='y')
    began = dt.datetime.fromisoformat(NEAR_MISS['frame'])
    write('near-miss-2024', {'time': NEAR_MISS['time'], 'satellite': 'himawari9', 'bands': {
        str(b): {f: himawari(began + dt.timedelta(minutes=m), centre, HALF, 9, b, NEAR_MISS['segment']) for f, m in FRAMES.items()} for b in NEAR_MISS['bands']}})


def write(name, saved):
    (EVIDENCE / f'{name}.json').write_text(json.dumps(saved, separators=(',', ':')) + '\n')


if __name__ == '__main__':
    main()
