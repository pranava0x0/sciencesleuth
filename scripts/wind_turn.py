"""Within-storm comparison of wind reach. Standard library, plus curl for live replay."""
import argparse
from collections import Counter
from datetime import datetime, timedelta
from fractions import Fraction
from hashlib import sha256
from itertools import combinations
import json
import math
from pathlib import Path
import re
from statistics import median
import subprocess

ROOT = Path(__file__).resolve().parents[1]
PLAN = ROOT / 'data/research/wind-turn-plan.md'
PIN = 'c507f00fc5154c61dafa1e4f9198c02dd618bb3398dfc72159b761f247f976bb'
CLOCK = ROOT / 'data/research/wind-turn-clock.md'
CLOCK_PIN = 'ded7985e946feb0f9ed366ba7b77cd8db645b4182cd116024e10d570d575b90b'
REPORT = ROOT / 'docs/data/wind-turn.json'
SOURCES = {
    'Atlantic': ('https://www.nhc.noaa.gov/data/hurdat/hurdat2-1851-2025-092326.txt',
                 7071568, '75202780ce56c8458f16fbef5fb8a026b99b00878dbb95c458211b3e6ef125b4'),
    'Pacific': ('https://www.nhc.noaa.gov/data/hurdat/hurdat2-nepac-1949-2025-092926.txt',
                4087516, 'caece626f7038db64a803a73f5985b563693f0130f3ff16b4b0a0a93c7aa0507')
}
STEP = timedelta(hours=6)


def download(name):
    url, size, digest = SOURCES[name]
    raw = subprocess.check_output(['curl', '--proto', '=https', '-fsSL', '--max-time', '50',
                                   '--max-filesize', str(size), url])
    if len(raw) != size or sha256(raw).hexdigest() != digest:
        raise ValueError('Source identity changed')
    return raw


def coordinate(value, axis):
    # Integer tenths of degrees, including for comparisons right on a cutoff.
    if not re.fullmatch(r'\d{1,3}\.\d[' + axis + ']', value):
        raise ValueError('Coordinate format')
    n = int(value[:-1].replace('.', ''))
    if n > (900 if axis == 'NS' else 1800):
        raise ValueError('Coordinate out of range')
    return -n if value[-1] in 'SW' else n


def storms(raw, name):
    lines = iter(raw.decode('ascii').splitlines())
    seen = set()
    for line in lines:
        sid, _, count, tail = map(str.strip, line.split(','))
        if (not re.fullmatch(r'(AL|EP|CP)\d{6}', sid) or tail or sid in seen or int(count) < 1
                or (sid.startswith('AL') != (name == 'Atlantic'))):
            raise ValueError('Bad storm header ' + sid)
        seen.add(sid)
        use = 2004 <= int(sid[-4:]) <= 2025
        track = {}
        for _ in range(int(count)):
            row = [v.strip() for v in next(lines, '').split(',')]
            if len(row) != 21 or not row[0].isdigit():
                raise ValueError('Bad row count ' + sid)
            if not use:
                continue
            t = datetime.strptime(row[0]+row[1], '%Y%m%d%H%M')
            if t in track:
                raise ValueError('Duplicate timestamp ' + sid)
            track[t] = (coordinate(row[4], 'NS'), coordinate(row[5], 'EW'),
                        row[3], int(row[6]), list(map(int, row[8:12])))
        if use:
            yield sid, track


def displacement(before, after):
    lat, lon = before[:2]
    y, x = after[:2]
    east = 6*((x-lon+1800) % 3600 - 1800)*math.cos(math.radians((lat+y)/20))
    return east, 6*(y-lat)


def fixes(track, counts):
    keep = []
    for t in sorted(track):
        _, _, status, wind, r = track[t]
        if t.minute or t.hour % 6:
            counts['off_cycle'] += 1
        elif status not in ('TS', 'HU') or wind < 40:
            counts['status_or_intensity'] += 1
        elif min(r) < 0 or not sum(r):
            counts['no_radii'] += 1
        elif t-STEP not in track or t+STEP not in track:
            counts['no_neighbors'] += 1
        else:
            e, n = displacement(track[t-STEP], track[t+STEP])
            if abs(e) < 60 or abs(e) < abs(n):
                counts['motion'] += 1
                continue
            keep.append(dict(time=t, east=round(e, 5), north=n, wind=wind, radii=r, latitude=track[t][0]/10))
            counts['eligible'] += 1
    return keep


def pair_key(pair):
    a, b = pair
    hours = (b['time']-a['time']) // timedelta(hours=1)
    return abs(a['wind']-b['wind']), hours, a['time'], b['time']


def select(points):
    opposite, same = [], []
    for pair in combinations(sorted(points, key=lambda p: p['time']), 2):
        gap, hours, *_ = pair_key(pair)
        if hours >= 24 and gap <= 15:
            (same if pair[0]['east']*pair[1]['east'] > 0 else opposite).append(pair)
    if not opposite:
        return None, None
    chosen = min(opposite, key=pair_key)
    target = pair_key(chosen)[1]
    control = min(same, default=None, key=lambda p: (abs(pair_key(p)[1]-target), pair_key(p)))
    return sorted(chosen, key=lambda p: p['east']), control


def score(point, rotated=False):
    ne, se, sw, nw = point['radii']
    side = ne + (se if rotated else nw)
    return Fraction(2*side, ne+se+sw+nw)-1


def contrast(pair, rotated=False):
    return score(pair[0], rotated)-score(pair[1], rotated)


def tally(records):
    pairs = [r['pair'] for r in records]
    n = len(pairs)
    if not n:
        return dict(n=0, verdict='inconclusive')
    delta = [contrast(p) for p in pairs]
    axis = [contrast(p, True) for p in pairs]
    hits = sum(d > 0 for d in delta)
    controls = [sum(d*sign > 0 for d in axis) for sign in (1, -1)]
    passed = (hits*4 >= n*3 and median(delta) >= Fraction(1, 5)
              and 10*(hits-max(controls)) >= n)
    gaps = [abs(contrast(r['pair']))-abs(contrast(r['control'])) for r in records if r['control']]
    return dict(n=n, ranked=hits, ties=delta.count(0),
                switched=sum(score(a) > 0 > score(b) for a,b in pairs),
                median=round(float(median(delta)), 6), rotated=controls,
                west_first=sum(a['time'] < b['time'] for a,b in pairs),
                same_direction=dict(n=len(gaps), wins=sum(g > 0 for g in gaps), ties=gaps.count(0)),
                verdict='inconclusive' if n < 20 else ('pass' if passed else 'fail'))


def clock_stats(records):
    matched = [r for r in records if r.get('clock')]
    diffs = [contrast(r['pair'])-contrast(r['clock']['pair']) for r in matched]
    return dict(n=len(diffs), wins=sum(d > 0 for d in diffs), ties=diffs.count(0),
                excess=round(float(median(diffs)), 6) if diffs else None)


def summaries(records):
    def describe(rows):
        scores = tally(rows)
        del scores['verdict']
        return scores
    by_order = [[r for r in records if (r['pair'][0]['time'] < r['pair'][1]['time']) == early]
                for early in [True, False]]
    return dict(all=tally(records),
                positive=describe([r for r in records if all(min(p['radii']) > 0 for p in r['pair'])]),
                equal_wind=describe([r for r in records if r['pair'][0]['wind'] == r['pair'][1]['wind']]),
                west_first=describe(by_order[0]), east_first=describe(by_order[1]),
                clock=clock_stats(records),
                tighter=clock_stats([r for r in records if r.get('clock') and
                                     max(lat_gaps(r['pair'], r['clock']['pair'])) <= 50]))


def encode(items):
    return [dict(p, time=p['time'].isoformat(timespec='minutes')+'Z') for p in items]


def lat_gaps(a, b):
    return [abs(round(p['latitude']*10)-round(q['latitude']*10)) for p,q in zip(a,b)]


def match_clock(records, candidates):
    options = {}
    for r in records:
        a, b = r['pair']
        if a['time'] >= b['time']:
            continue
        hours = pair_key(r['pair'])[1]
        choices = []
        for sid, pair in candidates.get(hours, []):
            winds = [abs(p['wind']-q['wind']) for p,q in zip(r['pair'], pair)]
            lat = lat_gaps(r['pair'], pair)
            if max(winds) <= 10 and max(lat) <= 100:
                choices.append((sum(winds), sum(lat), sid, pair[0]['time'], pair))
        options[r['id']] = (len({c[2] for c in choices}), sorted(choices))
    used = set()
    for r in sorted(records, key=lambda v: (options.get(v['id'], (0,))[0], v['id'])):
        if r['id'] not in options:
            continue
        count, choices = options[r['id']]
        r['available'] = count
        for _, _, sid, _, pair in choices:
            if sid not in used:
                used.add(sid)
                r['clock'] = dict(id=sid, pair=encode(pair))
                break


def run(name, raw):
    url, size, digest = SOURCES[name]
    selected, counts, reasons, candidates = [], Counter(), Counter(), {}
    for sid, track in storms(raw, name):
        points = fixes(track, counts)
        pair, control = select(points)
        if not pair:
            signs = {p['east'] > 0 for p in points}
            reasons[['no_fixes','one_direction','unmatched'][len(signs)]] += 1
            if signs == {False}:
                for trial in combinations(points, 2):
                    gap, hours, *_ = pair_key(trial)
                    if hours >= 24 and gap <= 15:
                        candidates.setdefault(hours, []).append((sid, trial))
            continue
        selected.append(dict(id=sid, pair=pair, control=encode(control) if control else None))
    match_clock(selected, candidates)
    for record in selected:
        record['pair'] = encode(record['pair'])
    return dict(source=url, bytes=size, sha256=digest, fixes=dict(counts), excluded=dict(reasons),
                results=summaries(selected), records=selected)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--live', action='store_true', help='compare both complete files to saved results')
    mode.add_argument('--write', action='store_true', help='build the receipt from pinned files')
    args = parser.parse_args()
    if sha256(PLAN.read_bytes()).hexdigest() != PIN or sha256(CLOCK.read_bytes()).hexdigest() != CLOCK_PIN:
        raise SystemExit('Protocol changed')
    if args.live or args.write:
        actual = dict(plan=PIN, clock=CLOCK_PIN, basins={k:run(k, download(k)) for k in SOURCES})
        if args.write:
            REPORT.write_text(json.dumps(actual, indent=2)+'\n')
        elif actual != json.loads(REPORT.read_text()):
            raise SystemExit('Source replay mismatch')
    saved = json.loads(REPORT.read_text())
    if saved['plan'] != PIN or saved['clock'] != CLOCK_PIN or set(saved['basins']) != set(SOURCES):
        raise SystemExit('Receipt header mismatch')
    for name, data in saved['basins'].items():
        if ((data['source'], data['bytes'], data['sha256']) != SOURCES[name]
                or data['results'] != summaries(data['records'])):
            raise SystemExit('Pair replay mismatch')
        print(name, data['fixes'], data['excluded'], data['results'])


if __name__ == '__main__':
    main()
