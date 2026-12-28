"""Count repeat support from native Sentinel-2 scene classes. No reflectance fit."""
import base64
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
import json
from pathlib import Path
import sys
import zlib

import numpy as np
from scipy.ndimage import binary_erosion
import robert_support as base

ROOT = Path(__file__).resolve().parents[1]
PROTOCOL = '7ebb49ba01a3c981fa27ff2587dd2b2cef05ce6cccd9c4a06b1103fc454c2506'
SEARCH = base.SEARCH.replace('02-01T','01-01T').replace('02-28T','03-31T')
FILE = ROOT/'data/research/robert-summer.json'


def acquire_scene(scene):
    p = scene['properties']
    base.need(p['proj:epsg']==32721, 'wrong projection')
    grid, block = base.read_band(scene, 'scl')
    base.need(grid.max()<=11, 'invalid classification')
    mask = np.isin(grid,[4,5])
    raw = np.packbits(mask).tobytes()
    return dict(id=scene['id'], time=p['datetime'], baseline=p['s2:processing_baseline'],
                block=block, cells=int(mask.sum()), mask_sha256=base.sha(raw),
                packed=base64.b64encode(zlib.compress(raw,9)).decode())


def acquire(year):
    url = SEARCH.format(year=year)
    raw = base.get(url)
    data = json.loads(raw)
    items = data['features']
    base.need(0 < len(items) == data['numberMatched'] == len({i['id'] for i in items})
              and len(items)==data['numberReturned'], 'partial catalog')
    # Earth Search sometimes links to an empty final page even under limit.
    tail = None
    for link in data['links']:
        if link['rel']=='next':
            page = link['href']
            base.need(tail is None and page.startswith('https://earth-search.aws.element84.com/v1/search?'),
                      'unexpected continuation')
            extra = base.get(page)
            base.need(json.loads(extra)['features']==[], 'incomplete search')
            tail = dict(url=page,sha256=base.sha(extra),bytes=len(extra),returned=0)
    chosen = sorted((f for f in items if '_21EUL_' in f['id']),key=lambda f:f['id'])
    base.need(0<len(chosen)<=40, 'unexpected scene count')
    with ThreadPoolExecutor(3) as pool:
        scenes = list(pool.map(acquire_scene,chosen))
    return dict(year=year,url=url,search_sha256=base.sha(raw),search_bytes=len(raw),
                matched=len(items),continuation=tail,scenes=scenes)


def unpack(season):
    year = season['year']
    days = {}
    seen = set()
    for s in season['scenes']:
        dt = datetime.fromisoformat(s['time'].replace('Z','+00:00'))
        base.need(dt.utcoffset() is not None and dt.utcoffset().total_seconds()==0
                  and dt.year==year and dt.month<=3 and s['id'] not in seen
                  and '_21EUL_'+dt.strftime('%Y%m%d')+'_' in s['id'], 'date or tile changed')
        seen.add(s['id'])
        raw = zlib.decompress(base64.b64decode(s['packed'],validate=True))
        base.need(len(raw)==32768 and base.sha(raw)==s['mask_sha256'], 'bad mask')
        mask = np.unpackbits(np.frombuffer(raw,'u1')).reshape(512,512).astype(bool)
        base.need(int(mask.sum())==s['cells'], 'bad count')
        key = dt.date().isoformat()
        days[key] = days.get(key,False) | mask
    base.need(bool(days),'no days')
    return days


def summarize(years, interior=False):
    counts = []
    for days in years:
        layers = [binary_erosion(m,np.ones((3,3))) if interior else m for m in days.values()]
        counts.append(np.sum(layers,axis=0))
    least = np.minimum.reduce(counts)
    common = least>=2
    remaining = {}
    for days,n in zip(years,counts):
        for date,m in days.items():
            layer = binary_erosion(m,np.ones((3,3))) if interior else m
            remaining[date] = int((common & (n-layer>=2)).sum())
    return dict(dates=list(map(len,years)),
                per_year=[[int((c>=t).sum()) for t in (1,2,3)] for c in counts],
                common=[int((least>=t).sum()) for t in (1,2,3)],
                common2_sha256=base.sha(np.packbits(common).tobytes()),
                passes=bool(common.sum()>=100),without_day=remaining)


def analyze(sources):
    base.need([s['year'] for s in sources]==list(base.YEARS),'wrong years')
    years = [unpack(s) for s in sources]
    feb = [{d:m for d,m in year.items() if '02-01'<=d[5:]<='02-28'} for year in years]
    original = json.loads((ROOT/'data/research/robert-support.json').read_text())
    for s,old in zip(sources,original['sources']):
        hashes = {r['id']:r['block']['block_sha256'] for r in s['scenes']
                  if '02-01'<=r['time'][5:10]<='02-28'}
        base.need(hashes=={k:v['receipt']['block_sha256'] for k,v in old['local_support'].items()},
                  'February inputs changed')
    return dict(february=summarize(feb),summer=summarize(years),interior=summarize(years,True))


if __name__=='__main__':
    base.need(base.sha((ROOT/'data/research/summer-fragment-protocol-2026-12-26.md').read_bytes())==PROTOCOL,
              'protocol changed')
    if sys.argv[1:]==['--acquire']:
        data = [acquire(y) for y in base.YEARS]
        print(json.dumps(dict(protocol=PROTOCOL,credit='Contains modified Copernicus Sentinel data (2023–2025)',
                              epsg=32721,bounds=[361440,3079520,371680,3089760],step_m=20,
                              thresholds=[1,2,3],sources=data,results=analyze(data)),indent=2))
    elif len(sys.argv)==1:
        saved = json.loads(FILE.read_text())
        base.need(saved['protocol']==PROTOCOL and analyze(saved['sources'])==saved['results'],'changed counts')
        print('Matched seasonal counts, February block hashes, masks and deletion checks.')
    else:
        raise SystemExit('Use --acquire for network, no arguments for offline checks.')
