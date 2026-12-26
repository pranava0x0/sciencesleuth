"""Exploratory catalog cross-check. No reconstruction. Save measurements only."""
import io
import json
from pathlib import Path
import sys

import numpy as np
from PIL import Image
from scipy import ndimage as nd
from scipy.signal import fftconvolve
from print_neighbors import get, sha

IDS = range(545445,545453)
HOST = 'https://images.metmuseum.org/CRDImages/eg/web-large/'


def photo(url, *, interior=False):
    if not url.startswith(HOST):
        raise ValueError('unexpected collection')
    raw = get(url)
    rgb = Image.open(io.BytesIO(raw)).convert('RGB')
    a = np.asarray(rgb,dtype=float)
    # Warm paper extent, same rule for query and each candidate.
    y,x = np.nonzero(nd.uniform_filter(a[:,:,0]-a[:,:,2],9)>25)
    box = list(map(int,(x.min(),y.min(),x.max()+1,y.max()+1)))
    crop = rgb.crop(box).resize((480,320),Image.Resampling.BILINEAR)
    gray = np.asarray(crop.convert('L'),dtype=float)
    high = gray-nd.gaussian_filter(gray,3)
    colors = np.asarray(crop,dtype=float)
    neutral = (colors[:,:,0]-colors[:,:,2]<12)&(colors[:,:,0]<170)
    mask = nd.binary_opening(neutral,iterations=2)
    if interior:
        # Select separately in each photo. Reject dark or highly contrasted
        # neighborhoods, neutral backing and the 32-pixel perimeter.
        mask = (colors[:,:,0]-colors[:,:,2]>25) & (nd.minimum_filter(gray,5)>130)
        mask &= (nd.maximum_filter(gray,5)-nd.minimum_filter(gray,5)<40)
        mask[:32] = mask[-32:] = False
        mask[:,:32] = mask[:,-32:] = False
    return (high,mask),dict(url=url,sha256=sha(raw),
           size=list(rgb.size),bounds=box,bytes=len(raw))


def fit(query,candidate):
    # Estimate a map using only left-side high-frequency patches. Even
    # the search windows stop short of the centerline.
    controls = []
    for y in (60,160,260):
        for x in (50,100,150,195):
            a = query[y-24:y+24,x-24:x+24]
            a = a-a.mean()
            b = candidate[y-44:y+44,x-44:x+44]
            window = np.ones_like(a)
            def corr(k,v):
                return fftconvolve(k,v[::-1,::-1],mode='valid')
            var = corr(b*b,window)-corr(b,window)**2/a.size
            ncc = corr(b,a)/np.sqrt((a*a).sum()*np.maximum(1e-10,var))
            j,i = np.unravel_index(ncc.argmax(),ncc.shape)
            controls.append([x,y,1,int(x+i-20),int(y+j-20),round(float(ncc[j,i]),6)])
    c = np.array(controls)
    return np.linalg.lstsq(c[:,:3],c[:,3:5],rcond=None)[0],controls


def compare(query,candidate):
    a,m = query
    b,n = candidate
    matrix,controls = fit(a,b)
    y,x = np.mgrid[:320,:480]
    u,v = (np.stack([x,y,np.ones_like(y)],axis=-1)@matrix).transpose(2,0,1)
    mapped = nd.map_coordinates(b,[v,u],order=1)
    gaps = nd.map_coordinates(n,[v,u],order=0)
    test = (x>=260)&(x<460)&(y>=20)&(y<300)&(u>=0)&(u<479)&(v>=0)&(v<319)
    ratio = test.sum()/(200*280)
    if ratio<.7:
        raise ValueError('insufficient comparison area')
    def similarity(mask):
        return round(float(np.corrcoef(a[mask],mapped[mask])[0,1]),6)
    # Neutral dark patches can include ink or backing. They are a proxy,
    # not a segmentation of every tear.
    s = test & (y>=160)
    intersection = int((s&m&gaps).sum())
    union = int((s&(m|gaps)).sum())
    return dict(controls=controls,affine=matrix.round(7).tolist(),pixels=int(test.sum()),
                right_ncc=similarity(test),upper_right_ncc=similarity(test&(y<160)),
                lower_intersection=intersection,lower_union=union,
                lower_iou=round(intersection/union,6) if union else None)


def run():
    photos = {}
    sources = []
    for obj in IDS:
        api = f'https://collectionapi.metmuseum.org/public/collection/v1/objects/{obj}'
        raw = get(api)
        d = json.loads(raw)
        if d['objectID']!=obj or d['isPublicDomain'] is not True:
            raise ValueError('catalog or rights')
        photos[obj],receipt = photo(d['primaryImageSmall'])
        item = dict(object=obj,api=api,metadata_sha256=sha(raw),public_domain=True,
                    accession=d['accessionNumber'],title=d['title'],primary=receipt)
        if obj==545446:
            original, = [u for u in d['additionalImages'] if u.endswith('/EG38_22.3.520-crop.jpg')]
            item['additional'] = original
            query,item['query'] = photo(original.replace('/original/','/web-large/'))
        sources.append(item)
    return dict(sources=sources,tests=[dict(object=i,**compare(query,p)) for i,p in photos.items()])


if __name__=='__main__':
    result = run()
    if '--verify' in sys.argv:
        saved = json.loads((Path(__file__).resolve().parents[1]/'data/research/papyrus-labels.json').read_text())
        for a,b in zip(result['sources'],saved['sources']):
            if a.pop('metadata_sha256')!=b.pop('metadata_sha256'):
                print('Response drift',a['object'])
        if saved!=result:
            raise ValueError('different inputs or scores')
        print('Matched recorded metadata fields, pixels and scores.')
    else:
        print(json.dumps(result,indent=2,allow_nan=False))
