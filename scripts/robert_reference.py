"""Overlay a published thresholded WorldView-2 map with repeat observation masks."""
import base64
import zlib
import io
import json
from pathlib import Path
import subprocess
import sys

import numpy as np
from PIL import Image
from robert_summer import unpack, analyze
from robert_support import need, sha

DATA = Path(__file__).resolve().parents[1]/'data/research'
PROTOCOL = '1eef096ea3037b20a418684b4124f6fed0de4cd9a652b8e95e30c760ce3f5b13'
URL = ('https://datashare.ed.ac.uk/server/api/core/bitstreams/'
       '69074d7f-8f58-4cfb-a703-d94b5f54d580/content')
DIGEST = '83b28b1b37b46c64a4e2b00bf2e7f74eddb629d95338d6a11d8aa8462ca70a18'
X,Y = 361440,3089760
N = 512


def reference():
    raw = subprocess.check_output(['curl','-qfsSL','--max-filesize','5300000','--max-time','30',URL])
    need(sha(raw)==DIGEST, 'reference bytes changed')
    with Image.open(io.BytesIO(raw)) as im:
        tags = im.tag_v2
        geo = tags[34735]
        codes = {geo[i]:geo[i+3] for i in range(4,len(geo),4) if geo[i+1]==0}
        need(codes[3072]==32721 and codes[1025]==1 and codes[3076]==9001,'unexpected grid')
        need(np.allclose(tags[33550],(1.6,1.6,0),rtol=0,atol=1e-8)
             and np.allclose(tags[33922],(0,0,0,358825.6,3086851.2,0),rtol=0,atol=1e-8)
             and tags[42113].lower()=='nan' and im.mode=='F' and im.size==(4381,4903),'wrong raster')
        index = np.asarray(im)
    finite = np.isfinite(index)
    hit = finite & (index>.2)
    return np.nonzero(hit), dict(url=URL,sha256=DIGEST,bytes=len(raw),date='2023-02-06',
        epsg=32721,step=1.6,top_left=[358825.6,3086851.2],shape=list(index.shape),
        finite=int(finite.sum()),above=int(hit.sum()),minimum=float(index[finite].min()),
        maximum=float(index[finite].max()),credit='Gray et al. (2025), NDVI maps Robert Island, '
        '2013–2023. University of Edinburgh. doi:10.7488/ds/7945. CC BY 4.0. Derived counts.')


def bin_centers(rc,dx,dy):
    # Integer decimeters preserve equality at grid boundaries. Cells include
    # their west and north edges and exclude their east and south edges.
    r,c = rc
    west = 3588256 + dx*10
    north = 30868512 + dy*10
    col = (west+8+16*c-X*10)//200
    row = (Y*10-north+8+16*r)//200
    keep = (col>=0)&(col<N)&(row>=0)&(row<N)
    totals = np.bincount(row[keep]*N+col[keep],minlength=N*N).reshape(N,N)
    left = X*10+200*np.arange(N)
    top = Y*10-200*np.arange(N)
    inside = ((left>=west)&(left+200<=west+4381*16))[None,:] & (
        (top<=north)&(top-200>=north-4903*16))[:,None]
    return totals,inside


def summarize(hits,inside,dx,dy,masks):
    repeat = masks['all_summers'] & inside
    result = dict(shift_m=[dx,dy],inside=int(inside.sum()),repeat_inside=int(repeat.sum()),
                  centers_inside=int(hits[inside].sum()),tests=[])
    for t in (1,10):
        selected = inside & (hits>=t)
        result['tests'].append(dict(min_centers=t,cells=int(selected.sum()),
            **{k:int((mask & selected).sum()) for k,mask in masks.items()}))
    return result


SHIFTS = [(0,0),(20,0),(-20,0),(0,20),(0,-20)]
SAVE = DATA/'robert-reference-masks.json'


def pack(array):
    raw = array.tobytes()
    return dict(sha256=sha(raw),packed=base64.b64encode(zlib.compress(raw,9)).decode())


def decode(item, bits=True):
    size = N*N//8 if bits else N*N
    z = zlib.decompressobj()
    raw = z.decompress(base64.b64decode(item['packed'],validate=True),size+1)
    need(len(raw)==size and z.eof and not z.unused_data and sha(raw)==item['sha256'],'mask integrity')
    data = np.frombuffer(raw,'u1')
    return (np.unpackbits(data).astype(bool) if bits else data).reshape(N,N)


def support():
    need(sha((DATA/'alignment-protocol-2026-12-26.md').read_bytes())==PROTOCOL,'protocol changed')
    summer = json.loads((DATA/'robert-summer.json').read_text())
    need(summer['results']==analyze(summer['sources']),'summer counts changed')
    years = [unpack(s) for s in summer['sources']]
    counts = [np.sum(list(y.values()),axis=0) for y in years]
    nearest = min(years[0],key=lambda d:(abs(int((np.datetime64(d)-np.datetime64('2023-02-06'))
                                                /np.timedelta64(1,'D'))),d))
    masks = dict(nearest=years[0][nearest],
                 february=np.logical_or.reduce([m for d,m in years[0].items() if d[5:7]=='02']),
                 summer_2023=counts[0]>=2,all_summers=np.minimum.reduce(counts)>=2)
    return nearest,masks


def build():
    rc,receipt = reference()
    saved = json.loads((DATA/'robert-reference.json').read_text())
    need(receipt==saved['source'],'source mismatch')
    placements = []
    for dx,dy in SHIFTS:
        hits,inside = bin_centers(rc,dx,dy)
        selected = hits*inside
        need(selected.max()<=169,'too many centers')
        placements.append(dict(shift_m=[dx,dy],counts=pack(selected.astype('u1')),
                         inside=pack(np.packbits(inside)),
                         thresholds=[pack(np.packbits(selected>=t)) for t in (1,10)]))
    return dict(source_sha256=DIGEST,credit=receipt['credit'],
                license='https://creativecommons.org/licenses/by/4.0/',
                transform='20 m cells, clipped center counts and threshold masks. Row major. '
                          'Counts uint8, masks packed high bit first. zlib then Base64.',
                placements=placements)


def replay(ledger):
    nearest,masks = support()
    saved = json.loads((DATA/'robert-reference.json').read_text())
    need(saved['source']['sha256']==ledger['source_sha256']==DIGEST and
         saved['nearest']==nearest and saved['protocol']==PROTOCOL,'source or date mismatch')
    need([tuple(p['shift_m']) for p in ledger['placements']]==SHIFTS,'placements')
    comparisons = []
    for (x,y),p in zip(SHIFTS,ledger['placements']):
        hits,inside = decode(p['counts'],False),decode(p['inside'])
        _,rectangle = bin_centers((np.array([],int),)*2,x,y)
        need(np.array_equal(inside,rectangle) and not hits[~inside].any() and hits.max()<=169,'bounds')
        need(len(p['thresholds'])==2,'threshold count')
        for t,item in zip((1,10),p['thresholds']):
            need(np.array_equal(decode(item),hits>=t),'threshold mismatch')
        comparisons.append(summarize(hits,inside,x,y,masks))
    need(comparisons==saved['comparisons'],'overlay mismatch')
    return comparisons


if __name__=='__main__':
    if sys.argv[1:]==['--acquire']:
        ledger = build()
        replay(ledger)
        print(json.dumps(ledger,indent=2))
    elif sys.argv[1:] in ([],['--verify']):
        replay(json.loads(SAVE.read_text()))
        print('Five placements and both thresholds matched offline.')
    else:
        raise SystemExit('Use --acquire for live masks or --verify for offline.')
