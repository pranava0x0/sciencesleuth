"""Recount nearest edges with SciPy. Then cut before resizing, as a sensitivity."""
from io import BytesIO
import json
import sys

import numpy as np
from PIL import Image
from scipy.spatial.distance import cdist

from fragment_borders import DATA, require
from print_neighbors import get, sha


def pages(receipts):
    imgs = {}
    for r in receipts:
        require(r['public_domain'] and r['image'].startswith(
            'https://images.metmuseum.org/CRDImages/as/web-large/'),'source')
        raw = get(r['image'])
        require(sha(raw)==r['sha256'],'image changed')
        imgs[r['object']] = Image.open(BytesIO(raw)).convert('L')
    return imgs


def divide(imgs,shifted,first_cut):
    pieces = {}
    for obj,im in imgs.items():
        if not first_cut:
            full = im.resize((960,400),Image.Resampling.LANCZOS)
        for i in range(12):
            if i in (3,8):
                continue
            if first_cut:
                start,end = (round(j*im.width/12) for j in (i,i+1))
                native = im.crop((start,0,end,im.height))
                stripe = native.resize((80,400),Image.Resampling.LANCZOS)
            else:
                stripe = full.crop((80*i,0,80*i+80,400))
            dy = int(sha(f'shift/{obj}/{i}'.encode())[:8],16)%7-3 if shifted else 0
            a = np.asarray(stripe.crop((4,40+dy,76,360+dy)))
            pieces[sha(a.tobytes())] = ((obj,i),a)
    require(len(pieces)==100,'strip count')
    return pieces


def recount(pieces,mode,verify=None):
    keys = sorted(pieces)
    labels,images = zip(*(pieces[k] for k in keys))
    a = np.stack(images)
    cut = 0 if mode=='full' else 6
    offsets = range(-6,7) if mode=='search' else [0]
    scores = np.stack([cdist(a[:,cut:320-cut,-1],a[:,cut+s:320-cut+s,0],metric='cityblock')
                       for s in offsets])
    costs = scores.min(axis=0)
    np.fill_diagonal(costs,np.inf)
    def flag(side):
        return np.ptp(np.quantile(side,[.05,.95],axis=(1,2)),axis=0)<=20
    left,right = flag(a[:,:,:4]),flag(a[:,:,-4:])
    correct,wrong = [],[]
    for index,(obj,strip) in enumerate(sorted(labels)):
        i = labels.index((obj,strip))
        j = int(costs[i].argmin())
        cost = costs[i,j]
        outgoing = sorted(costs[i])[1]
        incoming = min(t for n,t in enumerate(costs[:,j]) if n!=i)
        offset = offsets[int(scores[:,i,j].argmin())]
        ok = cost*5<min(outgoing,incoming)*4 and not left[j] and not right[i]
        if verify is not None:
            row = verify[index]
            require(row[:2]==[obj,strip] and row[3:11]==[keys[i],left[i],right[i],*labels[j],
                    cost,outgoing,incoming] and row[15]==ok and (len(row)==17 or row[17]==offset),
                    'independent ranking failed')
        if ok:
            if labels[j]==(obj,strip+1):
                correct.append([obj,strip])
            else:
                wrong.append([obj,strip,*labels[j]])
    return dict(correct=len(correct),joins=correct,errors=wrong)


def run():
    result = {}
    for file in ('fragment-borders','fragment-alignment'):
        d = json.loads((DATA/(file+'.json')).read_text())
        imgs = pages(d['sources'])
        result[file] = {}
        for condition,trial in d['trials'].items():
            original,native = [divide(imgs,condition=='shifted',early) for early in (False,True)]
            modes = trial if 'full' in trial else {'full':trial}
            for mode,t in modes.items():
                recount(original,mode,t['rows'])
                result[file][condition+'_'+mode] = recount(native,mode)
    return result


if __name__=='__main__':
    result = run()
    if '--verify' in sys.argv:
        require(result==json.loads((DATA/'fragment-native.json').read_text()),'changed sensitivity')
        print('Independent costs, flags and native-cut results matched.')
    else:
        print(json.dumps(result,indent=2))
