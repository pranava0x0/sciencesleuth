"""Independent date window. Print derived counts, masks and source receipts only."""
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import sys

import numpy as np
from scipy.ndimage import binary_erosion
from robert_support import get, need, sha
from robert_summer import SEARCH, acquire_scene, unpack
from robert_reference import decode
from robert_classes import decode as audit_block

DATA = Path(__file__).resolve().parents[1]/'data/research'
FILE = DATA/'island-holdout.json'
PINS = {
    'etching-island-plan-2026-12-26.md':'a0aa1895ef22ae0d7f798cb7f9083ed4dc838b8df9a91cd982ba128782bea25e',
    'robert-reference-masks.json':'2d6c4565aa1d84e52dca3c099a471951b2c9bd8f76c2a934de701b855bcdd5f6',
    'robert-summer.json':'83370e9371e6d9230e028663d80f94386fca60b01e28e4b08011ff2af8b099c2',
    'robert-classes.json':'96baf283b035735b1df060526ee449d76485eb28ac803ee3b0f839f547d1717f'}
URL = SEARCH.format(year=2026).replace('-59.661,-62.371,-59.660,-62.370',
                                     '-59.8,-62.5,-59.3,-62.2').replace('03-31','02-28')


def inputs():
    for file,digest in PINS.items():
        need(sha((DATA/file).read_bytes())==digest,'input changed')
    old = json.loads((DATA/'robert-summer.json').read_text())['sources'][-1]
    check = json.loads((DATA/'robert-classes.json').read_text())['audits'][-1]
    need(old['year']==check['year']==2025 and not check['additional'],'incomplete baseline')
    annual = {k:m for k,m in unpack(old).items() if k[:7] in ('2025-01','2025-02')}
    placements = json.loads((DATA/'robert-reference-masks.json').read_text())['placements']
    reference = [(p['shift_m'],decode(p['counts'],False)) for p in placements]
    need(len(annual)==18 and len(reference)==5 and np.count_nonzero(reference[0][1])==2735,'inventory')
    return annual,reference


def inventory(catalog):
    rows = catalog['features']
    need(len(rows)==catalog['numberMatched']==catalog['numberReturned']==len({r['id'] for r in rows}),
         'incomplete catalog')
    scenes = sorted((r for r in rows if '_21EUL_' in r['id']),key=lambda r:r['id'])
    need(len(scenes)==17,'tile inventory changed')
    return scenes


def acquire(ref):
    raw = get(URL,size=2200000)
    catalog = json.loads(raw)
    scenes = inventory(catalog)
    tail = None
    for link in catalog['links']:
        if link['rel']=='next':
            url = link['href']
            need(tail is None and url.startswith('https://earth-search.aws.element84.com/v1/search?'),
                 'unexpected continuation')
            extra = get(url)
            need(json.loads(extra)['features']==[],'partial inventory')
            tail = dict(url=url,sha256=sha(extra),bytes=len(extra),returned=0)
    def collect(s):
        item = acquire_scene(s)
        # Second read checks actual georeferencing, range identity and predictor.
        grid = audit_block(item)
        item['classes'] = np.bincount(grid[ref>0],minlength=12).tolist()
        return item
    with ThreadPoolExecutor(3) as pool:
        return dict(year=2026,url=URL,matched=len(catalog['features']),sha256=sha(raw),
                    bytes=len(raw),continuation=tail,scenes=list(pool.map(collect,scenes)))


def matched(hits,repeat):
    # Per block counts [dense total, dense repeats, sparse total, sparse repeats].
    dense,sparse = hits>=10,(hits>0)&(hits<10)
    def counts(mask):
        rows,cols = np.nonzero(mask)
        return np.bincount(52*(rows//10)+cols//10,minlength=52**2)
    matrix = np.stack([counts(x) for x in (dense,dense&repeat,sparse,sparse&repeat)],axis=1)
    kept = matrix[(matrix[:,0]>=2)&(matrix[:,2]>=2)]
    raw,paired = matrix.sum(axis=0),kept.sum(axis=0)
    result = dict(total=raw.tolist(),included=paired.tolist(),excluded=(raw-paired).tolist(),
                  blocks=len(kept),samples=kept.tolist(),directional=False)
    if min(raw[0],raw[2]):
        result['crude_pp'] = round(100*(raw[1]/raw[0]-raw[3]/raw[2]),6)
    if len(kept)>1:
        delta = 100*(kept[:,1]/kept[:,0]-kept[:,3]/kept[:,2])
        drop = (delta.sum()-delta)/(len(delta)-1)
        result.update(equal_block_pp=round(float(delta.mean()),6),
                      drop_range_pp=[round(float(x),6) for x in (drop.min(),drop.max())],
                      directional=bool(len(kept)>=10 and (drop.min()>0 or drop.max()<0)))
    return result


def overlap(years,mask):
    counts = [np.sum(list(days.values()),axis=0) for days in years]
    repeat = [n>=2 for n in counts]
    both = mask & repeat[0] & repeat[1]
    drop = {date:int((both & (n-layer>=2)).sum())
            for days,n in zip(years,counts) for date,layer in days.items()}
    return dict(cells=int(mask.sum()),dates=list(map(len,years)),
                repeated=[int((mask&r).sum()) for r in repeat],both=int(both.sum()),
                three=int((mask&(counts[0]>=3)&(counts[1]>=3)).sum()),
                without=drop,worst=min(drop.values()),passed=min(drop.values())>=100)


def analyze(source):
    old,reference = inputs()
    need(source['year']==2026 and source['url']==URL and len(source['scenes'])==17,'bad selection')
    new = unpack(source)
    need(all(k[:7] in ('2026-01','2026-02') for k in new),'outside window')
    ref = reference[0][1]
    for s in source['scenes']:
        v = s['classes']
        grid = unpack(dict(year=2026,scenes=[s]))[s['time'][:10]]
        need(len(v)==12 and sum(v)==2735 and v[4]+v[5]==(grid&(ref>0)).sum(),'class mismatch')
    years = (old,new)
    neighborhoods = [{d:binary_erosion(m,np.ones((3,3))) for d,m in y.items()} for y in years]
    return dict(placements=[dict(shift=shift,**overlap(years,h>0)) for shift,h in reference],
                neighborhood=overlap(neighborhoods,ref>0),
                daily={d:int((grid&(ref>0)).sum()) for days in years for d,grid in days.items()},
                matched=matched(ref,np.sum(list(new.values()),axis=0)>=2))


if __name__=='__main__':
    if sys.argv[1:]==['--acquire']:
        source = acquire(inputs()[1][0][1])
        print(json.dumps(dict(pins=PINS,credit='Contains modified Copernicus Sentinel data (2025–2026). '
            'Reference groups derived from Gray et al. (2025), doi:10.7488/ds/7945, CC BY 4.0.',
            source=source,results=analyze(source)),indent=2))
    elif len(sys.argv)==1:
        data = json.loads(FILE.read_text())
        need(data['pins']==PINS and analyze(data['source'])==data['results'],'replay failed')
        print('Repeat dates, exposure, neighborhoods and matched blocks verified')
    else:
        raise SystemExit('Use --acquire for live data, no arguments for offline verification.')
