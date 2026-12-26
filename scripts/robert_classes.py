"""Post-hoc coverage audit, including a wider catalog and independent TIFF reader."""
from concurrent.futures import ThreadPoolExecutor
import json
import struct
import sys
import zlib

import numpy as np
from robert_reference import reference, bin_centers, DATA
from robert_summer import SEARCH, unpack, acquire_scene
from robert_support import get, need, sha


def wider(season):
    url = SEARCH.format(year=season['year']).replace('-59.661,-62.371,-59.660,-62.370',
                                                     '-59.8,-62.5,-59.3,-62.2')
    pages,items = [],{}
    total = None
    for _ in range(4):
        need(url.startswith('https://earth-search.aws.element84.com/v1/search?'),'source')
        raw = get(url,size=2200000)
        data = json.loads(raw)
        if total is None:
            total = data['numberMatched']
        need(total==data['numberMatched']==int(total) and len(data['features'])==data['numberReturned'],
             'catalog drift')
        pages.append(dict(url=url,sha256=sha(raw),bytes=len(raw),returned=data['numberReturned']))
        for f in data['features']:
            need(f['id'] not in items,'overlapping pages')
            items[f['id']] = f
        if len(items)==total:
            break
        url, = [l['href'] for l in data['links'] if l['rel']=='next']
    need(len(items)==total,'partial search')
    ids = {k for k in items if '_21EUL_' in k}
    saved = {s['id'] for s in season['scenes']}
    need(saved<=ids and len(ids-saved)<=5,'unexpected coverage change')
    return dict(pages=pages,tile_scenes=len(ids),
                additional=[acquire_scene(items[k]) for k in sorted(ids-saved)])


def decode(scene):
    b = scene['block']
    url = b['url']
    need(url.startswith('https://sentinel-cogs.s3.us-west-2.amazonaws.com/') and
         url.endswith('/'+scene['id']+'/SCL.tif'),'unexpected URL')
    header = get(url,0,16384)
    need(sha(header)==b['header_sha256'],'changed header')
    def read(fmt,index):
        return struct.unpack_from('<'+fmt,header,index)
    start, = read('I',4)
    n, = read('H',start)
    directory = dict()
    for i in range(n):
        key,kind,count,address = read('HHII',start+2+i*12)
        if key in (33550,33922,34735,324,325):
            directory[key] = read(str(count)+{3:'H',4:'I',12:'d'}[kind],address)
    codes = directory[34735]
    geo = {codes[i]:codes[i+3] for i in range(4,len(codes),4) if codes[i+1]==0}
    need(geo[3072]==32721 and geo[1025]==1 and directory[33550]==(20,20,0)
         and directory[33922]==(0,0,0,300000,3100000,0),'GeoTIFF grid mismatch')
    need(directory[324][17]==b['offset'] and directory[325][17]==b['bytes']<=300000,'tile address')
    block = get(url,b['offset'],b['bytes'])
    need(sha(block)==b['block_sha256'],'changed bytes')
    # Decode predictor row by row along columns, independent of cumsum.
    grid = np.frombuffer(zlib.decompress(block),dtype='u1').reshape(512,512).copy()
    for col in range(1,512):
        grid[:,col] += grid[:,col-1]
    need(grid.max()<=11 and sha(np.packbits((grid==4)|(grid==5)).tobytes())==scene['mask_sha256'],
         'class mismatch')
    return grid


def run():
    seasons = json.loads((DATA/'robert-summer.json').read_text())['sources']
    rc,_ = reference()
    hits,inside = bin_centers(rc,0,0)
    positive = (hits>=1)&inside
    audits,counts = [],[]
    for season in seasons:
        audit = wider(season)
        scenes = season['scenes']+audit['additional']
        days = unpack(dict(season,scenes=scenes))
        count = np.sum(list(days.values()),axis=0)
        counts.append(count)
        with ThreadPoolExecutor(3) as pool:
            histograms = {s['id']:np.bincount(grid[positive],minlength=12).tolist()
                          for s,grid in zip(scenes,pool.map(decode,scenes))}
        audit.update(year=season['year'],classes_on_reference=histograms,
                     reference_by_days=np.bincount(count[positive]).tolist(),
                     two_dates=int((count>=2).sum()))
        audits.append(audit)
    least = np.minimum.reduce(counts)
    return dict(credit='Contains modified Copernicus Sentinel data (2023–2025). '
                'Reference selection derived from Gray et al. (2025), doi:10.7488/ds/7945, CC BY 4.0.',
                audits=audits,common2=int((least>=2).sum()),
                reference_common2=int(((least>=2)&positive).sum()))


if __name__=='__main__':
    result = run()
    if '--verify' in sys.argv:
        need(result==json.loads((DATA/'robert-classes.json').read_text()),'comparison changed')
        print('Reproduced wider coverage, georeferencing, masks and class counts.')
    else:
        print(json.dumps(result,indent=2))
