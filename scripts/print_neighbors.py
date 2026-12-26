"""Exploratory, label-blind edge retrieval on digital strips from public-domain Met prints.

Only the evaluator receives object IDs or strip positions. No media written.
"""
from collections import Counter
import hashlib
from io import BytesIO
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image

OBJECTS = (36545, 55647, 56682, 57067, 45025, 56591)
HOLDOUT = (45319, 45257, 55050, 36681)
N = 12
MISSING = {3, 8}  # zero-based


def sha(data):
    return hashlib.sha256(data).hexdigest()


def get(url):
    return subprocess.check_output(['curl', '-qfsSL', '--max-filesize', '1800000', '--max-time','25',url])


def source(object_id):
    url = f'https://collectionapi.metmuseum.org/public/collection/v1/objects/{object_id}'
    metadata = get(url)
    d = json.loads(metadata)
    photo = d['primaryImageSmall']
    if (d['objectID'] != object_id or d['isPublicDomain'] is not True or
            not photo.startswith('https://images.metmuseum.org/CRDImages/as/web-large/')):
        raise ValueError('unexpected image or rights')
    data = get(photo)
    with Image.open(BytesIO(data)) as im:
        size = list(im.size)
        pixels = np.asarray(im.convert('L').resize((960,400), Image.Resampling.LANCZOS))
    return pixels, dict(object=object_id, url=url, metadata_sha256=sha(metadata), public_domain=True,
                        title=d['title'], date=d['objectDate'], accession=d['accessionNumber'],
                        image=photo, size=size, sha256=sha(data))


def fragment(pages, gap, missing):
    truth, pieces = {}, {}
    for obj, pixels in pages.items():
        for i, strip in enumerate(np.hsplit(pixels,N)):
            if i in missing:
                continue
            # No border labels, coordinates or source metadata in the features.
            part = strip[40:-40, gap:strip.shape[1]-gap].copy()
            token = sha(part.tobytes())[:16]
            if token in truth:
                raise ValueError('nonunique piece')
            pieces[token], truth[token] = part, (obj, i)
    return pieces, truth


def rank(pieces, mode, ratio=1.0, *, audit=None):
    # Compare horizontal neighbours using only the facing edges. A reciprocal
    # best match is the acceptance rule. Ties do not qualify.
    ids = sorted(pieces)
    a = np.stack([pieces[k] for k in ids]).astype(float)
    def edge(x):
        if mode == 'tone':
            return x[:,:,0]
        if mode != 'strokes':
            raise ValueError(mode)
        # Changes along the edge suppress differences in paper brightness.
        return np.diff(x[:,:,:3].mean(axis=2),axis=1)
    right, left = edge(a[:,:,::-1]), edge(a)
    scores = np.abs(right[:,None,:] - left[None,:,:]).mean(axis=2)
    np.fill_diagonal(scores, np.inf)
    if audit is not None:
        # Hash every off-diagonal distance in sorted token order. Quantize
        # only the receipt, never the ranking or tie decisions.
        matrix = scores[~np.eye(len(ids), dtype=bool)]
        audit['matrix_sha256'] = sha(np.rint(matrix * 1e9).astype('<i8').tobytes())
        audit['distances'] = []
    picks = {}
    for i,j in enumerate(scores.argmin(axis=1)):
        s = scores[i,j]
        mutual = (s < ratio * np.partition(scores[i],1)[1] and
                  s < ratio * np.partition(scores[:,j],1)[1] and scores[:,j].argmin()==i)
        if audit is not None:
            alternatives = (np.delete(scores[i],j).min(), np.delete(scores[:,j],i).min())
            audit['distances'].append([ids[i], *[round(float(x),9) for x in (s,*alternatives)]])
        picks[ids[i]] = (ids[j], bool(mutual))
    return picks


def evaluate(picks, truth):
    labels = set(truth.values())
    if set(picks)!=set(truth):
        raise ValueError('incomplete predictions')
    counts = Counter()
    rows = []
    for token,(obj,i) in sorted(truth.items(),key=lambda pair:pair[1]):
        predicted, accepted = picks[token]
        other,j = truth[predicted]
        correct = (obj,i+1)==(other,j)
        kind = ('present' if (obj,i+1) in labels else 'terminal' if i==N-1 else 'withheld')
        counts[kind] += 1
        counts['top_correct'] += int(correct)
        counts['top_other_print'] += int(obj!=other)
        counts['accepted'] += int(accepted)
        counts['accepted_correct'] += int(accepted and correct)
        counts['accepted_false_'+kind] += int(accepted and not correct)
        rows.append([obj,i,other,j,kind,accepted,correct])
    return dict(counts=dict(sorted(counts.items())),rows=rows)


def measure(pieces, truth, mode, ratio=1.0):
    audit = {}
    predictions = rank(pieces,mode,ratio,audit=audit)
    values = {token:distances for token,*distances in audit['distances']}
    audit['distances'] = [values[t] for t in sorted(truth,key=truth.get)]
    return dict(**evaluate(predictions,truth), **audit)


def experiment(pages):
    for gap,missing in [(0,set()),(4,set()),(4,MISSING)]:
        pieces,truth = fragment(pages, gap, missing)
        for mode in ('tone','strokes'):
            yield dict(missing=sorted(missing),gap_each_side=gap,mode=mode,
                       **measure(pieces,truth,mode))


def held_out(pages):
    # Exploratory comparison on disjoint objects. No dated rule freeze.
    # Pass only if at least half the available
    # neighbours survive and there are no accepted false joins.
    features, truth = fragment(pages,4,MISSING)
    for margin in (1.0,0.8):
        result = measure(features,truth,'tone',margin)
        n = result['counts']
        passed = n['accepted']==n['accepted_correct'] and 2*n['accepted_correct']>=n['present']
        yield dict(ratio=margin, passed=passed, **result)


def verify_replay(saved, fresh):
    # Keep the original raw metadata checksum even when the API changes
    # unrelated metadata. Any difference in the recorded fields, pixels'
    # source files, calls or counts is a failed replay.
    if saved.keys()!=fresh.keys() or any(saved[k]!=fresh[k] for k in saved if k!='sources'):
        raise ValueError('different scores, predictions or settings')
    if len(saved['sources'])!=len(fresh['sources']):
        raise ValueError('incomplete source pool')
    drift = []
    for old,new in zip(saved['sources'],fresh['sources']):
        if {**new, 'metadata_sha256':old['metadata_sha256']}!=old:
            raise ValueError('source fields, rights or image file changed')
        if new['metadata_sha256']!=old['metadata_sha256']:
            drift.append(new['object'])
    return drift


if __name__ == '__main__':
    pages, receipts = {}, []
    for obj in OBJECTS:
        pages[obj], receipt = source(obj)
        receipts.append(receipt)
    fresh = {}
    for obj in HOLDOUT:
        fresh[obj], receipt = source(obj)
        receipts.append(receipt)
    output = dict(sources=receipts, held_out=list(held_out(fresh)),
                  fields=['object','piece','picked_object','picked_piece','status','mutual','correct'],
                  trials=list(experiment(pages)))
    if '--verify' in sys.argv:
        path = Path(__file__).resolve().parents[1]/'data/research/print-neighbors.json'
        changed = verify_replay(json.loads(path.read_text()),output)
        print('Matched images, selected fields, predictions and distances to nine decimal places. Metadata hash changes', changed)
    else:
        print(json.dumps(output,separators=(',',':')))
