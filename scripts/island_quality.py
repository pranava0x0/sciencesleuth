"""Exploratory Landsat QA-only comparison. No credentials or imagery saved."""
from concurrent.futures import ThreadPoolExecutor
import json
import re
import struct
import subprocess
import sys
import zlib

import numpy as np
import island_holdout as study
from robert_reference import pack, decode
from robert_support import need, sha, get

PLAN = 'eda74fc38b0ad6b66a2f204b28b5686bfa44bb7cb7ff7a71be9635c14f77443a'
FILE = study.DATA/'island-quality.json'
EARTH = study.URL.replace('sentinel-2-l2a','landsat-c2-l2')
PC = EARTH.replace('earth-search.aws.element84.com/v1','planetarycomputer.microsoft.com/api/stac/v1')
ESA = study.URL.replace('earth-search.aws.element84.com/v1','stac.dataspace.copernicus.eu/v1') + '&fields=+id,-assets,-links,-geometry'
SENTINEL = PC.replace('landsat-c2-l2','sentinel-2-l2a')
HOST = 'https://landsateuwest.blob.core.windows.net/landsat-c2/level-2/standard/oli-tirs/2026/'


def catalog(url):
    raw = get(url,size=2200000)
    d = json.loads(raw)
    ids = sorted(f['id'] for f in d['features'])
    need(len(ids)==len(set(ids))==d['numberReturned'],'ambiguous inventory')
    if 'numberMatched' in d:
        need(len(ids)==d['numberMatched'],'partial inventory')
    else:
        need(not any(l['rel']=='next' for l in d['links']),'incomplete inventory')
    return d['features'],dict(url=url,sha256=sha(raw),bytes=len(raw),ids=ids)


def inventories():
    rows,pc = catalog(PC)
    _,earth = catalog(EARTH)
    _,esa = catalog(ESA)
    _,sentinel = catalog(SENTINEL)
    selected = [r for r in rows if r['properties']['proj:epsg']==32621]
    omitted = sorted(r['id'] for r in rows if r['properties']['proj:epsg']==32620)
    inventory = dict(pc=pc,earth=earth,esa=esa,sentinel=sentinel,other_zone=omitted)
    check_inventory(inventory,[r['id'] for r in selected])
    return sorted(selected,key=lambda r:r['id']),inventory


def check_inventory(inv,selected):
    need(len(selected)==16 and len(inv['other_zone'])==15 and
         sorted(selected+inv['other_zone'])==inv['pc']['ids']==inv['earth']['ids'],'scene mismatch')
    current = json.loads(study.FILE.read_text())['source']['scenes']
    expected = sorted(s['id'].split('_')[2] for s in current)
    for name in ('esa','sentinel'):
        dates = sorted(i.split('_')[2][:8] for i in inv[name]['ids'] if '_T21EUL_' in i)
        need(dates==expected,'Sentinel day mismatch')


def open_reader():
    # Anonymous data access per planetarycomputer.microsoft.com/docs/concepts/sas/.
    # Keep temporary query data out of process arguments, diagnostics and receipts.
    token = json.loads(get('https://planetarycomputer.microsoft.com/api/sas/v1/token/landsat-c2-l2',
                           size=8000))['token']
    need(re.fullmatch(r'[A-Za-z0-9%&+=:./_~-]+',token),'unexpected access response')

    def read(url,start,length):
        need(url.startswith(HOST) and re.fullmatch(r'[A-Za-z0-9_/]+_QA_PIXEL\.TIF',url[len(HOST):])
             and start>=0 and 0<length<=160000,'unexpected range')
        response = subprocess.run(['curl','-qsS','--max-time','18','--max-filesize',str(length),
                         '-r',f'{start}-{start+length-1}','-K','-','-w','%{http_code}'],
                         input=f'url = "{url}?{token}"\n'.encode(),capture_output=True)
        need(response.returncode==0 and response.stdout[-3:]==b'206'
             and len(response.stdout)==length+3,'range unavailable')
        return response.stdout[:-3]
    return read


def directory(h,props):
    need(h[:4]==bytes((73,73,42,0)), "not classic TIFF")
    start, = struct.unpack_from('<I',h,4)
    n, = struct.unpack_from('<H',h,start)
    fields = {}
    for i in range(n):
        t,k,m,v = struct.unpack_from('<HHII',h,start+2+i*12)
        if t in (33550,33922,34735,324,325):
            fields[t] = struct.unpack_from('<'+str(m)+{3:'H',4:'I',12:'d'}[k],h,v)
        else:
            fields[t] = v
    need([fields[k] for k in (258,259,277,317,322,323)]==[16,8,1,1,256,256],'unsupported QA encoding')
    geo = fields[34735]
    codes = {geo[j]:geo[j+3] for j in range(4,len(geo),4) if geo[j+1]==0}
    need(codes[1025]==2 and codes[3072]==props['proj:epsg'] and fields[33550]==(30,30,0),'projection')
    # RasterPixelIsPoint tie point at sample center. STAC records the corner.
    transform = props['proj:transform']
    need(transform==[30,0,transform[2],0,-30,transform[5]] and
         fields[33922]==(0,0,0,transform[2]+15,transform[5]-15,0) and
         props['proj:shape']==[fields[257],fields[256]],'pixel grid')
    return fields


def clear(q):
    return (q & 255)==64


def cells(y,x,west,north):
    return (north-(3089760-20*y-10-10000000))//30,(361440+20*x+10-west)//30


def adjacent_zone(east,north,reverse=False):
    """Local UTM change of central meridian. Signed northings, WGS84.
    EPSG 9807, fourth-order Krüger series. Invert the short series by
    fixed point, retain conformal latitude, then shift longitude by 6°.
    """
    n = 1/(2*298.257223563-1)
    scale = .9996*6378137/(1+n)*(1+n**2/4+n**4/64)
    coeff = (n/2-2*n**2/3+5*n**3/16+41*n**4/180,
             13*n**2/48-3*n**3/5+557*n**4/1440,
             61*n**3/240-103*n**4/140,49561*n**4/161280)
    def delta(z):
        return sum(c*np.sin(2*i*z) for i,c in enumerate(coeff,1))
    z = (north+1j*(east-500000))/scale
    base = z
    for _ in range(6):
        base = z-delta(base)
    xi,eta = base.real,base.imag
    beta = np.arcsin(np.sin(xi)/np.cosh(eta))
    lon = np.arctan2(np.sinh(eta),np.cos(xi))+np.deg2rad(-6 if reverse else 6)
    other = np.arctanh(np.cos(beta)*np.sin(lon))
    point = np.arctan2(np.tan(beta),np.cos(lon))+1j*other
    xy = scale*(point+delta(point))
    return xy.imag+500000,xy.real


def scene(item,ref,read):
    p = item['properties']
    need(p['landsat:collection_category']=='T2' and p['proj:epsg'] in (32620,32621),'tier or zone')
    url = item['assets']['qa_pixel']['href'].split('?')[0]
    h = read(url,0,16384)
    fields = directory(h,p)
    height,width = p['proj:shape']
    west,north = int(p['proj:transform'][2]),int(p['proj:transform'][5])
    rr,cc = np.nonzero(ref)
    if p['proj:epsg']==32621:
        row,col = cells(rr,cc,west,north)
    else:
        east,up = adjacent_zone(361450+20*cc,3089750-20*rr-10000000)
        row = np.floor((north-up)/30).astype(int)
        col = np.floor((east-west)/30).astype(int)
    tiles = {}
    receipts = []
    def samples(dy,dx):
        r,c = row+dy,col+dx
        valid = (r>=0)&(r<height)&(c>=0)&(c<width)
        ids = (r//256)*((width+255)//256)+c//256
        values = np.ones(len(rr),dtype='<u2')  # outside = fill
        for i in sorted(set(map(int,ids[valid]))):
            if i not in tiles:
                off,size = fields[324][i],fields[325][i]
                raw = read(url,off,size)
                decoder = zlib.decompressobj()
                data = decoder.decompress(raw,131073)
                need(len(data)==131072 and decoder.eof and not decoder.unused_data,'tile length')
                tiles[i] = np.frombuffer(data,dtype='<u2').reshape(256,256)
                receipts.append(dict(index=i,start=off,size=size,sha256=sha(raw)))
            selected = valid & (ids==i)
            values[selected] = tiles[i][r[selected]%256,c[selected]%256]
        return values
    central = samples(0,0)
    good = clear(central)
    block = np.logical_and.reduce([clear(samples(i,j)) for i in (-1,0,1) for j in (-1,0,1)])
    def store(values):
        mask = np.zeros_like(ref,dtype=bool)
        mask[rr,cc] = values
        return pack(np.packbits(mask))
    return dict(id=item['id'],day=p['datetime'][:10],url=url,transform=p['proj:transform'],
                shape=p['proj:shape'],header_sha256=sha(h),blocks=receipts,
                footprint=store((central&1)==0),center=store(good),neighbors=store(block),
                unique_clear_pixels=len(set(zip(row[good],col[good]))))


def analyze(records,ref):
    results = {}
    for layer in ('footprint','center','neighbors'):
        days = {}
        for r in records:
            m = decode(r[layer])
            need(not (m&~ref).any(),'outside reference')
            if layer!='footprint':
                prev = 'center' if layer=='neighbors' else 'footprint'
                need(not (m&~decode(r[prev])).any(),'non-nested flags')
            days[r['day']] = days.get(r['day'],False)|m
        count = np.sum(list(days.values()),axis=0)
        drop = {k:int((count-v>=2).sum()) for k,v in sorted(days.items())}
        results[layer] = dict(once=int((count>=1).sum()),twice=int((count>=2).sum()),
            worst=min(drop.values()),without=drop,dates={k:int(m.sum()) for k,m in sorted(days.items())})
    results['passed'] = results['neighbors']['worst']>=100
    return results


if __name__=='__main__':
    need(sha((study.DATA/'island-quality-plan-2026-12-26.md').read_bytes())==PLAN,'plan')
    ref = study.inputs()[1][0][1]>0
    if sys.argv[1:]==['--extend']:
        # Exploratory only. Never change the frozen same-zone denominator.
        original = json.loads(FILE.read_text())
        rows,cat = catalog(PC)
        need(cat['ids']==original['inventory']['pc']['ids'],'catalog changed')
        other = [r for r in rows if r['properties']['proj:epsg']==32620]
        need(sorted(r['id'] for r in other)==original['inventory']['other_zone'],'extension coverage')
        reader = open_reader()
        with ThreadPoolExecutor(2) as pool:
            extra = list(pool.map(lambda item:scene(item,ref,reader),other))
        print(json.dumps(dict(parent_sha256=sha(FILE.read_bytes()),catalog=cat,records=extra,
            results=analyze(original['records']+extra,ref),credit=original['credit']),indent=2))
    elif sys.argv[1:]==['--acquire']:
        items,inv = inventories()
        reader = open_reader()
        with ThreadPoolExecutor(2) as pool:
            records = list(pool.map(lambda item:scene(item,ref,reader),items))
        print(json.dumps(dict(plan=PLAN,inventory=inv,records=records,results=analyze(records,ref),
            credit='USGS Landsat Collection 2. Reference derived from Gray et al. (2025), '
                   'doi:10.7488/ds/7945, CC BY 4.0. Contains modified Copernicus Sentinel data (2026).'),indent=2))
    else:
        data = json.loads(FILE.read_text())
        check_inventory(data['inventory'],[r['id'] for r in data['records']])
        need(data['plan']==PLAN and analyze(data['records'],ref)==data['results'],'receipt mismatch')
        extension = json.loads((study.DATA/'island-adjacent.json').read_text())
        need(extension['parent_sha256']==sha(FILE.read_bytes()) and
             sorted(r['id'] for r in extension['records'])==data['inventory']['other_zone']
             and analyze(data['records']+extension['records'],ref)==extension['results'],'extended masks')
        print('Landsat masks and inventory verified')
