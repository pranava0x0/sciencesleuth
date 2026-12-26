"""Calibrate shape matching across two photographs, without claiming a historical join."""
import hashlib
from io import BytesIO
import json
from pathlib import Path
import subprocess
import sys

import numpy as np
from PIL import Image
from scipy import ndimage as nd

CACHE = Path(__file__).resolve().parents[1]/'data/raw/new/shred-met/heqanakht'
# Interior of each mount, excluding scale, frame and accession label.
WINDOWS = [(60,205,1510,1130), (55,215,1580,1170)]
# Evaluation key from mirrored mount layout, numbering each view left to right.
# Reviewed by eye before scoring. This is not a curator-supplied label.
INITIAL_KEY = {1:3, 3:2, 6:1}
# The large upper-right patch starts to the left of both small lower-right
# patches. It is fourth by left edge. Corrected after the first score.
VISIBLE = {1:3, 3:2, 4:1}


def pieces(photo, window, threshold):
    x,y,u,v = window
    blue = photo[y:v,x:u,2]
    mask = nd.binary_closing(blue < threshold, iterations=3)
    labels, _ = nd.label(mask)
    parts = []
    for label, box in enumerate(nd.find_objects(labels),1):
        segment = labels[box]==label
        if segment.sum()<5000:
            continue
        segment = nd.binary_fill_holes(segment)
        # Nearest-neighbour normalization suppresses location, absolute size
        # and aspect ratio. Coordinates only assign display labels afterwards.
        rows,cols = [(np.arange(128)+.5)*dim/128 for dim in segment.shape]
        binary = segment[np.ix_(rows.astype(int),cols.astype(int))]
        bounds = (box[1].start+x, box[0].start+y, box[1].stop+x, box[0].stop+y)
        parts.append((bounds,binary,int(segment.sum())))
    parts.sort(key=lambda p:p[0][0])
    return [(binary,area) for _,binary,area in parts], [b for b,_,_ in parts]


def layout_key(bounds):
    # Independent check on visual labels only. Never supplied to similarities.
    centers = []
    for side, (x,y,u,v) in zip(bounds,WINDOWS):
        centers.append(np.array([[((l+r)/2-x)/(u-x), ((t+b)/2-y)/(v-y)] for l,t,r,b in side]))
    front,back = centers
    back[:,0] = 1-back[:,0]
    dist = np.linalg.norm(front[:,None]-back[None,:],axis=2)
    return {int(i)+1:j+1 for j,i in enumerate(dist.argmin(axis=0)) if dist[i,j]<.08}



def similarities(front, back, mode):
    def score(a,b):
        if mode=='area':
            return min(a[1],b[1])/max(a[1],b[1])
        f = a[0]
        g = np.fliplr(b[0]) if mode=='mirror' else b[0]
        return (f&g).sum()/(f|g).sum()
    return np.array([[score(a,b) for b in back] for a in front])


def decide(scores):
    # A near tie in either direction is an abstention.
    choices = {}
    for i,j in enumerate(scores.argmax(axis=1)):
        best = scores[i,j]
        if (best>=.85 and best-np.delete(scores[i],j).max()>=.05 and
                best-np.delete(scores[:,j],i).max()>=.05):
            choices[i+1] = int(j+1)
    return choices


def assess(scores):
    calls = decide(scores)
    removed = []
    for col in range(scores.shape[1]):
        ids = [c+1 for c in range(scores.shape[1]) if c!=col]
        reduced = decide(scores[:,np.array(ids)-1])
        wrong = [i for i,j in reduced.items() if VISIBLE.get(i)!=ids[j-1]]
        removed.append(dict(removed=col+1, false_fronts=wrong, calls=len(reduced)))
    return dict(scores=scores.round(4).tolist(), calls=calls, complete=calls==VISIBLE,
                false_fronts=[i for i,j in calls.items() if VISIBLE.get(i)!=j], drop_one=removed)


def run(remote=False):
    saved = json.loads((CACHE.parents[3]/'research/heqanakht-faces.json').read_text())
    if not remote:
        manifest = json.loads((CACHE/'acquisition.json').read_text())
        if manifest['object_id']!=545452 or manifest['isPublicDomain'] is not True:
            raise ValueError('object or rights mismatch')
        if manifest['api_sha256'] != saved['api_sha256']:
            raise ValueError('metadata changed')
    photos = []
    for s in saved['images']:
        if remote:
            if not s['url'].startswith('https://images.metmuseum.org/CRDImages/eg/original/'):
                raise ValueError('unexpected host')
            raw = subprocess.check_output(['curl','-qfsSL','--max-time','20','--max-filesize','1000000',s['url']])
        else:
            raw = (CACHE/s['file']).read_bytes()
        if hashlib.sha256(raw).hexdigest()!=s['remote_sha256' if remote else 'sha256']:
            raise ValueError('image file changed')
        rgb = Image.open(BytesIO(raw)).convert('RGB')
        if list(rgb.size)!=s['dimensions'] or hashlib.sha256(rgb.tobytes()).hexdigest()!=s['rgb_sha256']:
            raise ValueError('decoded pixels changed')
        photos.append(np.asarray(rgb))
    trials = []
    for threshold in (190,180,200):
        (front,back),bounds = zip(*(pieces(p,w,threshold) for p,w in zip(photos,WINDOWS)))
        trial = dict(blue_below=threshold, components=[len(front),len(back)])
        if trial['components']==[6,3]:
            trial.update(bounds=bounds,layout_check=layout_key(bounds))
            for mode in ('mirror','unreflected','area'):
                trial[mode] = assess(similarities(front,back,mode))
        trials.append(trial)
    return dict(object=saved['object'], api=saved['api'], api_sha256=saved['api_sha256'],
                images=saved['images'], windows=WINDOWS, initial_key=INITIAL_KEY,
                correction='Initial grading counted the large upper-right patch as sixth. Its left edge ranks fourth.',
                visual_key=VISIBLE,trials=trials)


if __name__=='__main__':
    print(json.dumps(run('--remote' in sys.argv),indent=2))
