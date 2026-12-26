"""Post-review diagnostic after seeing the original Letter II result.
Preselect both EG scans cataloged under Letter I as same-object comparisons
regardless of orientation, and the other seven catalog objects as contrasts.
No inference of fibre identity, orientation, or independence of photographs.
"""
import json
from pathlib import Path
import sys

import numpy as np
from scipy import ndimage as nd
from papyrus_labels import IDS, photo, fit, get, sha

DATA = Path(__file__).resolve().parents[1]/'data/research'
QUERIES = {545445:('EG39_','EG40_'),545446:('EG38_',)}


def score(query,candidate):
    a,m = query
    b,n = candidate
    transform,controls = fit(a,b)
    y,x = np.mgrid[:320,:480]
    u,v = (np.stack([x,y,np.ones_like(y)],axis=-1)@transform).transpose(2,0,1)
    # Require all bilinear contributors to pass the independent candidate mask.
    keep = m & (x>=260) & (u>=260) & (nd.map_coordinates(
        n.astype(float),[v,u],order=1)>.999999)
    mapped = nd.map_coordinates(b,[v,u],order=1)
    value = None
    if keep.sum()>=500 and a[keep].std()>0 and mapped[keep].std()>0:
        value = round(float(np.corrcoef(a[keep],mapped[keep])[0,1]),6)
    return dict(pixels=int(keep.sum()),ncc=value,controls=controls)


def run():
    saved = json.loads((DATA/'papyrus-labels.json').read_text())
    candidates,queries,receipts = {},[],[]
    for obj,item in zip(IDS,saved['sources']):
        raw = get(item['api'])
        d = json.loads(raw)
        if d['objectID']!=obj or item['object']!=obj or d['isPublicDomain'] is not True:
            raise ValueError('collection changed')
        candidates[obj],image = photo(d['primaryImageSmall'],interior=True)
        if image!=item['primary']:
            raise ValueError('primary changed')
        receipts.append(dict(object=obj,metadata_sha256=sha(raw),image_sha256=image['sha256']))
        for prefix in QUERIES.get(obj,()):
            url, = [u for u in d['additionalImages'] if u.split('/')[-1].startswith(prefix)]
            array,receipt = photo(url.replace('/original/','/web-large/'),interior=True)
            if obj==545446 and receipt!=item['query']:
                raise ValueError('query changed')
            queries.append((obj,receipt,array))
    if len(candidates)!=8 or len(queries)!=3:
        raise ValueError('missing controls')
    return dict(sources=receipts,tests=[dict(object=obj,query=receipt,
        scores=[dict(object=i,**score(array,p)) for i,p in candidates.items()])
        for obj,receipt,array in queries])


if __name__=='__main__':
    result = run()
    if '--verify' in sys.argv:
        saved = json.loads((DATA/'papyrus-interiors.json').read_text())
        for a,b in zip(result['sources'],saved['sources']):
            if a.pop('metadata_sha256')!=b.pop('metadata_sha256'):
                print('Metadata drift',a['object'])
        if saved!=result:
            raise ValueError('comparison changed')
        print('Interior diagnostic matched.')
    else:
        print(json.dumps(result,indent=2,allow_nan=False))
