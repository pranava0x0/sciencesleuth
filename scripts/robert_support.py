"""Bounded Sentinel-2 coverage experiment. Output derived measurements only.

Use .venv-kepler/bin/python3 scripts/robert_support.py from the checkout.
"""
import hashlib
import json
import struct
import subprocess
import zlib

import numpy as np

SEARCH = ('https://earth-search.aws.element84.com/v1/search?collections=sentinel-2-l2a&bbox=-59.661,-62.371,-59.660,-62.370&datetime={year}-02-01T00:00:00Z/{year}-02-28T23:59:59Z&limit=100')
YEARS = (2023, 2024, 2025)
# One native block including Alfatar Peninsula. Projected grid in EPSG:32721.
COL, ROW = 6, 1
BANDS = {'red': ('B04', 10), 'nir': ('B08', 10), 'scl': ('SCL', 20)}


def need(ok, message):
    if not ok:
        raise ValueError(message)


def get(url, start=None, size=1_500_000):
    need(0 < size <= 2_200_000, 'excessive request')
    part = [] if start is None else ['-r', f'{start}-{start+size-1}']
    raw = subprocess.check_output(['curl', '-qfsS', '--max-time', '25',
                                   '--max-filesize', str(size), *part, '-w', '%{http_code}', url])
    status, data = raw[-3:], raw[:-3]
    need(status == (b'200' if start is None else b'206') and
         (start is None or len(data) == size), 'incomplete response')
    return data


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def unpack_block(raw, side, bits):
    dtype = '<u2' if bits == 16 else 'u1'
    n = side * side * bits // 8
    decoder = zlib.decompressobj()
    flat = decoder.decompress(raw, n+1)
    need(decoder.eof and len(flat) == n, 'bad raster block')
    # Undo horizontal differencing modulo the stored integer width.
    return np.cumsum(np.frombuffer(flat, dtype=dtype).reshape(side, side), axis=1, dtype=dtype)


def read_band(item, key):
    asset = item['assets'][key]
    name, step = BANDS[key]
    url = asset['href']
    need(url.startswith('https://sentinel-cogs.s3.us-west-2.amazonaws.com/') and
         url.endswith('/'+item['id']+'/'+name+'.tif'), 'unexpected source')
    need(asset['proj:transform'] == [step, 0, 300000, 0, -step, 3100000], 'grid mismatch')
    if step == 10:
        band = asset['raster:bands'][0]
        need((band['scale'], band['offset'], band['nodata']) == (.0001, -.1, 0), 'changed scale')
    h = get(url, 0, 16384)
    need(h[:8] == b'II*\x00\x08\x00\x00\x00', 'unexpected TIFF')
    count = struct.unpack_from('<H', h, 8)[0]
    fields = list(struct.iter_unpack('<HHII', h[10:10+12*count]))
    tags = {t: value for t, _, _, value in fields}
    side, width, bits = (1024, 10980, 16) if step == 10 else (512, 5490, 8)
    need([tags[t] for t in [256,257,258,259,277,317,322,323]] ==
         [width,width,bits,8,1,2,side,side], 'unsupported TIFF encoding')
    need([(t,k,n) for t,k,n,_ in fields if t in (324,325)] ==
         [(324,4,121),(325,4,121)], 'unexpected tile directory')
    offset, size = [struct.unpack_from('<I', h, tags[t]+4*(11*ROW+COL))[0] for t in (324,325)]
    raw = get(url, offset, size)
    return unpack_block(raw, side, bits), dict(url=url, header_sha256=sha(h), offset=offset,
                                               bytes=size, block_sha256=sha(raw))


def acquire(year):
    url = SEARCH.format(year=year)
    data = json.loads(get(url))
    need(data['numberMatched'] == len(data['features']) > 0, 'partial catalog')
    candidates = [f for f in data['features'] if '_21EUL_' in f['id']]
    key = lambda f: (f['properties']['eo:cloud_cover'], f['id'])
    # Second, exploratory selection uses only the scene classification layer.
    support = {}
    for f in sorted(candidates, key=key):
        need(f['properties']['proj:epsg']==32721, 'unexpected projection')
        scl, receipt = read_band(f, 'scl')
        support[f['id']] = (int(np.isin(scl,(4,5)).sum()), scl, receipt)
    best = min(candidates, key=lambda f: (-support[f['id']][0], key(f)))
    scenes, receipts = {}, {}
    for item in (min(candidates, key=key), best):
        name, prop = item['id'], item['properties']
        if name in scenes:
            continue
        need(prop['earthsearch:boa_offset_applied'] is True, 'changed processing')
        _, scl, classification = support[name]
        arrays, blocks = {'scl':scl}, {'scl':classification}
        for band in ('red','nir'):
            arrays[band], blocks[band] = read_band(item, band)
        scenes[name] = arrays
        receipts[name] = dict(baseline=prop['s2:processing_baseline'], boa_offset_applied=True, blocks=blocks)
    first = min(candidates, key=key)['id']
    union = np.logical_or.reduce([np.isin(scl,(4,5)) for _,scl,_ in support.values()])
    return scenes[first], scenes[best['id']], union, dict(search=url, candidates=sorted(map(key,candidates)),
             scene_choice=first, local_choice=best['id'], selected=receipts,
             local_support={k:dict(cells=n,receipt=r) for k,(n,_,r) in support.items()})


def measure(scene, subtract):
    red, nir = (scene[b].astype('i4')-subtract for b in ('red','nir'))
    classes = scene['scl'].repeat(2, axis=0).repeat(2, axis=1)
    ok = np.isin(classes, (4,5)) & (red > 0) & (nir > 0)
    return ok, (nir-red) / np.maximum(1, nir+red)


def compare(scenes, subtract):
    data = [measure(s, subtract) for s in scenes]
    common = np.logical_and.reduce([ok for ok, _ in data])
    def count(mask, index):
        return {'eligible': int(mask.sum()), 'above': [int((mask & (index > cut)).sum())
                                                       for cut in (.2,.3,.4)]}
    return {'subtract_dn': subtract, 'thresholds': [.2,.3,.4],
            'per_scene': [count(ok, x) for ok,x in data],
            'common': [count(common, x) for _,x in data],
            'paired': [dict(years=[YEARS[i],YEARS[j]], **paired(data[i],data[j]))
                       for i,j in [(0,1),(0,2),(1,2)]]}


def paired(a, b):
    ok = a[0] & b[0]
    p, q = (x[1] > .2 for x in (a,b))
    return dict(eligible=int(ok.sum()), gained=int((ok & ~p & q).sum()),
                lost=int((ok & p & ~q).sum()), persistent=int((ok & p & q).sum()))


def overlap(masks):
    return dict(union_by_year=[int(m.sum()) for m in masks],
                all_years=int(np.logical_and.reduce(masks).sum()),
                pairs=[dict(years=[YEARS[i], YEARS[j]], cells=int((masks[i]&masks[j]).sum()))
                       for i,j in [(0,1),(0,2),(1,2)]],
                annual_mask_sha256=[sha(np.packbits(m).tobytes()) for m in masks])


if __name__ == '__main__':
    scenes, local, masks, receipts = zip(*(acquire(y) for y in YEARS))
    print(json.dumps(dict(years=YEARS, grid=[361440,3079520,371680,3089760],
                          sources=receipts, classification_20m=overlap(masks),
                          local_checks=[compare(local,x) for x in (0,1000)],
                          checks=[compare(scenes,x) for x in (0,1000)]), indent=2))
