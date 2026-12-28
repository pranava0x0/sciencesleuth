"""Score unordered physical seams, then evaluate with a separate position key."""
import base64
from collections import Counter
from io import BytesIO
import json
from pathlib import Path
import sys
import zlib

import numpy as np
from PIL import Image
from scipy.spatial.distance import cdist
from print_neighbors import get, sha

DATA = Path(__file__).resolve().parents[1]/'data/research'
PLAN = 'a0aa1895ef22ae0d7f798cb7f9083ed4dc838b8df9a91cd982ba128782bea25e'
IDS = (337060,337725,362463,362794,362795,362796,362798,362799)
KEEP = tuple(i for i in range(12) if i not in (3,5))
FILE = DATA/'etching-edges.json'


def need(ok, message):
    if not ok:
        raise ValueError(message)


def check_sources(sources):
    need([s['object'] for s in sources]==list(IDS) and all(s['public_domain'] for s in sources),
         'wrong selection')
    prior = [r for name in ('print-neighbors','fragment-borders','fragment-alignment')
             for r in json.loads((DATA/(name+'.json')).read_text())['sources']]
    for k in ('object','accession','image','sha256'):
        need(len({s[k] for s in sources+prior})==38,'overlapping sources')


def acquire():
    pages,receipts = {},[]
    for obj in IDS:
        url = f'https://collectionapi.metmuseum.org/public/collection/v1/objects/{obj}'
        meta = get(url)
        d = json.loads(meta)
        photo = d['primaryImageSmall']
        need(d['objectID']==obj and d['isPublicDomain'] is True and 'Carceri' in d['title']
             and photo.startswith('https://images.metmuseum.org/CRDImages/dp/web-large/'),'source')
        raw = get(photo)
        im = Image.open(BytesIO(raw)).convert('L')
        pages[obj] = im
        receipts.append(dict(object=obj,url=url,accession=d['accessionNumber'],title=d['title'],
            public_domain=True,date=d['objectDate'],image=photo,size=list(im.size),
            metadata_sha256=sha(meta),bytes=len(raw),sha256=sha(raw)))
    check_sources(receipts)
    return pages, receipts


def geometry(obj,i,uneven):
    b = bytes.fromhex(sha(f'pier/{obj}/{i}'.encode()))
    return [2*(b[0]%9),2*(b[1]%9),b[2]%2] if uneven else [0,0,0]


def pieces(pages,uneven):
    pool,key = {},{}
    for obj,im in pages.items():
        for i in KEEP:
            left,right = (round(im.width*j/12) for j in (i,i+1))
            strip = im.crop((left,0,right,im.height)).resize((48,384),Image.Resampling.LANCZOS)
            top,end,turn = geometry(obj,i,uneven)
            a = np.asarray(strip)[top:384-end,2:-2].copy()
            if turn:
                a = a[::-1,::-1].copy()
            token = sha(a.tobytes())
            need(token not in pool,'identical strips')
            pool[token] = a
            key[token] = [obj,i,top,end,turn]
    return [pool[k] for k in sorted(pool)], [key[k] for k in sorted(pool)]


def candidates(n):
    a,b = np.triu_indices(2*n,1)
    ok = a//2!=b//2
    return a[ok],b[ok]


def encode(a):
    raw = a.tobytes()
    return dict(sha256=sha(raw),data=base64.b64encode(zlib.compress(raw,9)).decode())


def decode(item,dtype,count):
    size = np.dtype(dtype).itemsize*count
    z = zlib.decompressobj()
    raw = z.decompress(base64.b64decode(item['data'],validate=True),size+1)
    need(z.eof and not z.unused_data and len(raw)==size and sha(raw)==item['sha256'],'damaged scores')
    return np.frombuffer(raw,dtype)


def score(pool):
    # No position or orientation key. The same edge can face either way.
    traces,flat = [],[]
    for a in pool:
        mid = len(a)//2
        for edge in (a[::-1,:4],a[:,-1:-5:-1]):
            traces.append(edge[mid-166:mid+166,0])
            flat.append(bool(np.ptp(np.percentile(edge,[5,95]))<=20))
    bank = np.stack(traces)
    i,j = candidates(len(pool))
    best = np.full(len(i),2**31,dtype='<u4')
    shifts = np.zeros(len(i),dtype='i1')
    for d in range(-16,17):
        # Anchor on each side once. Store absolute error sums, denominator 600.
        matrix = cdist(bank[:,16:316],bank[:,16+d:316+d][:,::-1],metric='cityblock')
        error = (matrix[i,j]+matrix[j,i]).astype('<u4')
        if not d:
            fixed = error
        shifts[error<best] = d
        best = np.minimum(error,best)
    return dict(flat=flat,fixed=encode(fixed),search=encode(best),offset=encode(shifts))


def prune(edges):
    # At most two neighbors per strip. A connected component with as many
    # links as vertices is a cycle, including two links between two strips.
    seen = set()
    incident = {}
    for a,b in edges:
        need(a not in seen and b not in seen and a//2!=b//2,'invalid matching')
        seen.update((a,b))
        for node in (a//2,b//2):
            incident.setdefault(node,set()).add((a,b))
    kept = set()
    while incident:
        stack,vertices,links = [next(iter(incident))],set(),set()
        while stack:
            node = stack.pop()
            if node not in vertices:
                vertices.add(node)
                for edge in incident.pop(node):
                    links.add(edge)
                    stack.extend(k//2 for k in edge)
        if len(links)<len(vertices):
            kept.update(links)
    return sorted(kept)


def decide(matrix,flat):
    top = matrix.argmin(axis=1)
    second = np.partition(matrix,1,axis=1)[:,1]
    ordinary,passed = [],[]
    for i,j in enumerate(top.tolist()):
        if j<=i or top[j]!=i:
            continue
        rival = int(min(second[i],second[j]))
        cost = int(matrix[i,j])
        if cost<rival:
            ordinary.append((i,j))
        if 5*cost<4*rival and not (flat[i] or flat[j]):
            passed.append((i,j))
    return ordinary,passed,prune(passed)


def physical(key,e):
    obj,i,_,_,turn = key[e//2]
    return obj,i,(e%2)^turn


def evaluate(key,receipt):
    n = len(key)
    i,j = candidates(n)
    flat = receipt['flat']
    need(len(flat)==2*n and all(type(v)==bool for v in flat),'mask length')
    truth = {physical(key,e):e for e in range(2*n)}
    seams = {tuple(sorted((edge,truth[obj,k+1,0]))) for (obj,k,side),edge in truth.items()
             if side==1 and (obj,k+1,0) in truth}
    need(len(seams)==56,'wrong truth count')
    out = {}
    shift = decode(receipt['offset'],'i1',len(i))
    need(np.all((shift>=-16)&(shift<=16)),'bad offset')
    for name in ('fixed','search'):
        costs = decode(receipt[name],'<u4',len(i))
        need(costs.max()<=600*255,'bad cost')
        if name=='fixed':
            fixed = costs
        else:
            need((costs<=fixed).all(),'search omitted zero')
        matrix = np.full((2*n,2*n),10**9,dtype='i8')
        matrix[i,j] = matrix[j,i] = costs
        ordinary,passed,kept = decide(matrix,flat)
        correct = seams.intersection(kept)
        errors = set(kept)-seams
        per_sheet = []
        for obj in IDS:
            owned = {e for e in seams if physical(key,e[0])[0]==obj}
            per_sheet.append(dict(object=obj,hits=len(owned&correct),missed=len(owned-correct),
                wrong_ends=sum(physical(key,k)[0]==obj for e in errors for k in e)))
        out[name] = dict(mutual=len(ordinary),mutual_correct=len(seams.intersection(ordinary)),
            cycle_removed=len(passed)-len(kept),accepted=[list(e) for e in kept],
            errors=[list(e) for e in sorted(errors)],hits=len(correct),missed=len(seams-correct),
            per_sheet=per_sheet,passed=len(correct)>=28 and not errors)
    return out


def verify(data):
    need(sha((DATA/'etching-island-plan-2026-12-26.md').read_bytes())==data['plan']==PLAN,'plan')
    check_sources(data['sources'])
    for condition in ('even','uneven'):
        t = data[condition]
        expected = sorted([obj,i,*geometry(obj,i,condition=='uneven')] for obj in IDS for i in KEEP)
        need(sorted(t['key'])==expected,'key')
        need(evaluate(t['key'],t['scores'])==t['results'],'changed decisions')
    return data


def run():
    pages,sources = acquire()
    result = dict(plan=PLAN,sources=sources)
    for condition in ('even','uneven'):
        pool,key = pieces(pages,condition=='uneven')
        scores = score(pool)
        result[condition] = dict(key=key,scores=scores,results=evaluate(key,scores))
    return verify(result)


if __name__=='__main__':
    if sys.argv[1:]==['--acquire']:
        print(json.dumps(run(),indent=2))
    else:
        saved = verify(json.loads(FILE.read_text()))
        if sys.argv[1:]==['--live']:
            new = run()
            for a,b in zip(saved['sources'],new['sources']):
                if a.pop('metadata_sha256')!=b.pop('metadata_sha256'):
                    print('Metadata drift',a['object'])
            need(new==saved,'source or score changes')
        print('Etching receipts matched')
