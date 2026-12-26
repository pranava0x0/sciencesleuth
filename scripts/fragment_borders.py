"""Test a one-sided border veto on fresh Met originals. Never save image data."""
import json
from pathlib import Path
import sys
from collections import Counter
import numpy as np
from print_neighbors import source, sha


ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT/'data/research'
PROTOCOL = '7ebb49ba01a3c981fa27ff2587dd2b2cef05ce6cccd9c4a06b1103fc454c2506'
FOLLOW = '1eef096ea3037b20a418684b4124f6fed0de4cd9a652b8e95e30c760ce3f5b13'
IDS = range(36546,36556)
NEW_IDS = range(36556,36566)
POSITIONS = sorted(set(range(12))-{3,8})


def require(condition, message):
    if not condition:
        raise ValueError(message)


def disjoint(old, new, group=IDS):
    require([r['object'] for r in new]==list(group) and all(r['public_domain'] for r in new),
            'unexpected print selection')
    for field in ('object','accession','image','sha256'):
        require(len({r[field] for r in old+new})==len(old)+len(new), 'source overlap')


def prepare(pages, shifted):
    pieces, truth = {}, {}
    for obj, page in pages.items():
        for i in POSITIONS:
            jitter = int(sha(f'shift/{obj}/{i}'.encode())[:8],16)%7-3 if shifted else 0
            strip = page[40+jitter:360+jitter,80*i+4:80*i+76].copy()
            token = sha(strip.tobytes())
            require(token not in pieces and strip.shape==(320,72),'duplicate or missing pixels')
            pieces[token] = strip
            truth[token] = (obj,i,jitter)
    return pieces,truth


def uniform(strip):
    # A separate decision for each side. No comparison with any other piece.
    return [bool(np.diff(np.percentile(side,[5,95]))[0]<=20)
            for side in (strip[:,:4],strip[:,-4:])]


def freeze(pieces):
    flags = {k:uniform(pieces[k]) for k in sorted(pieces)}
    return flags,sha(json.dumps(flags,separators=(',',':')).encode())


def rank(pieces, mode="full", offsets=None):
    keys = sorted(pieces)
    a = np.stack([pieces[k] for k in keys]).astype(np.int16)
    # Denominator is constant within a comparison. Use integers so exact margin ties fail.
    require(mode in ('full','trim','search'),'unknown comparison')
    width = 0 if mode=='full' else 6
    candidates = range(-6,7) if mode=='search' else (0,)
    left = a[None,:,:,0]
    right = a[:,None,width:320-width,-1]
    costs = np.stack([np.abs(right-left[:,:,width+d:320-width+d]).sum(axis=2)
                      for d in candidates])
    shifts = costs.argmin(axis=0)+candidates[0]
    sums = costs.min(axis=0)
    np.fill_diagonal(sums,10**9)
    scores = {}
    for i,j in enumerate(sums.argmin(axis=1)):
        if offsets is not None:
            offsets[keys[i]] = int(shifts[i,j])
        scores[keys[i]] = (keys[j],int(sums[i,j]),int(np.delete(sums[i],j).min()),
                           int(np.delete(sums[:,j],i).min()))
    return scores


def grade(truth,flags,scores):
    counts = {k:Counter() for k in ('ordinary','strict','veto','ideal')}
    confusion = Counter()
    rows = []
    for k,(obj,i,shift) in sorted(truth.items(),key=lambda pair:pair[1]):
        for prediction,label in zip(flags[k],(i==0,i==11)):
            confusion[('true_' if label==prediction else 'false_')+
                      ('terminal' if prediction else 'interior')] += 1
        winner,cost,outgoing,incoming = scores[k]
        other,j,_ = truth[winner]
        correct = obj==other and j==i+1
        kind = 'terminal' if i==11 else 'withheld' if i+1 not in POSITIONS else 'available'
        rival = min(outgoing,incoming)
        strict = 5*cost < 4*rival
        accepts = [cost<rival,strict,strict and not (flags[k][1] or flags[winner][0]),
                   strict and i!=11 and j!=0]
        for stats,yes in zip(counts.values(),accepts):
            if yes:
                stats['correct' if correct else 'false_'+kind] += 1
                if not correct and obj!=other:
                    stats['cross_object'] += 1
        rows.append([obj,i,shift,k,*flags[k],other,j,cost,outgoing,incoming,kind,correct,*accepts])
    for k,stats in counts.items():
        stats['passed'] = stats['correct']>=35 and not sum(
            stats['false_'+t] for t in ('terminal','withheld','available'))
    return dict(border=confusion,rules=counts,rows=rows)


def compare(pieces,truth,flags,digest):
    result = {}
    for mode in ('full','trim','search'):
        shifts = {}
        scores = rank(pieces,mode,shifts)
        trial = grade(truth,flags,scores)
        correct = exact = 0
        for row in trial['rows']:
            token = row[3]
            offset = shifts[token]
            if row[12] and row[15]:
                correct += 1
                exact += offset==truth[token][2]-truth[scores[token][0]][2]
            row.append(offset)
        trial.update(cost_denominator=320 if mode=='full' else 308, exact_offsets=exact,
                     accepted_correct=correct,flags_sha256=digest)
        result[mode] = trial
    return result


def run(follow=False):
    require(sha((DATA/'summer-fragment-protocol-2026-12-26.md').read_bytes())==PROTOCOL,'protocol drift')
    pages, receipts = {}, []
    group = NEW_IDS if follow else IDS
    old = json.loads((DATA/'print-neighbors.json').read_text())['sources']
    if follow:
        require(sha((DATA/'alignment-protocol-2026-12-26.md').read_bytes())==FOLLOW,'follow-up drift')
        old += json.loads((DATA/'fragment-borders.json').read_text())['sources']
    for obj in group:
        pages[obj], receipt = source(obj)
        receipts.append(receipt)
    disjoint(old,receipts,group)
    prepared = {}
    for shift in (False,True):
        pieces, truth = prepare(pages,shift)
        flags,digest = freeze(pieces)
        prepared['shifted' if shift else 'aligned'] = (pieces,truth,flags,digest)
    # Both independent sets of flags are fixed before either set of costs.
    fields = ('object strip shift token low_left low_right picked_object picked_strip '
              'cost outgoing incoming kind correct ordinary strict veto ideal').split()
    if follow:
        trials = {k:compare(*v) for k,v in prepared.items()}
        shifted = trials['shifted']
        rescue = (all(t['search']['rules']['veto']['passed'] for t in trials.values())
                  and all(shifted['search']['accepted_correct']>shifted[c]['accepted_correct']
                          for c in ('full','trim')))
        return dict(protocol=FOLLOW,sources=receipts,fields=fields+['offset'],trials=trials,rescue=rescue)
    trials = {k:dict(flags_sha256=h,**grade(t,f,rank(p))) for k,(p,t,f,h) in prepared.items()}
    return dict(protocol=PROTOCOL,sources=receipts,fields=fields,cost_denominator=320,trials=trials)


if __name__=='__main__':
    follow = '--follow' in sys.argv
    fresh = run(follow)
    if '--verify' in sys.argv:
        saved = json.loads((DATA/('fragment-alignment.json' if follow else 'fragment-borders.json')).read_text())
        changed = []
        for old,new in zip(saved['sources'],fresh['sources']):
            if old['metadata_sha256']!=new['metadata_sha256']:
                changed.append(new['object'])
                new['metadata_sha256']=old['metadata_sha256']
        require(fresh==saved,'receipt, prediction or score changed')
        print('Matched image bytes, selected fields, flags and costs. Metadata drift',changed)
    else:
        print(json.dumps(fresh,indent=2))
