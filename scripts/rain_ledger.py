"""Replay the simulated Oxford rainfall dating test. Standard library, offline only.

Derived from Met Office historic station data.
Contains public sector information licensed under the Open Government Licence v3.0
"""
import argparse
import csv
import hashlib
import io
import json
import math
import re
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RECEIPT = ROOT / 'data/research/rain-ledger.json'
PAGE = ROOT / 'docs/rain-ledger.html'
TARGETS = tuple(range(1939, 1946))
CONTROLS = tuple(range(1925, 1932))
POOL = tuple(range(1932, 1952))
YEARS = {'Oxford': TARGETS + CONTROLS, 'Ross': POOL}
KEYS = {(s,y,m) for s, years in YEARS.items() for y in years for m in range(1,13)}
PLAN = 'bb75f6437a2fbfde88e0e59416647725e86460de831dffe7c181b157f99262fa'
CAPTURE = '6ba10b765d2cca1f8102bdc3f3f5e00014ebaec833a2602a5f68f8b69d1f99dd'
FINGERPRINT = '8272344837834350149'
CREDIT = 'Contains public sector information licensed under the Open Government Licence v3.0'


def require(ok, message):
    if not ok:
        raise ValueError(message)


def read_csv(raw):
    rows = csv.reader(io.StringIO(raw.decode('utf-8'), newline=''), strict=True)
    require(next(rows, None) == ['station','year','month','rain_mm'], 'CSV header')
    data = {}
    for station, year, month, value in rows:
        key = station, int(year), int(month)
        require(key in KEYS and key not in data, 'duplicate or unexpected station month')
        require(re.fullmatch(r'[0-9]+(?:\.[0-9])?', value), 'missing, flagged or malformed rainfall')
        data[key] = int(Decimal(value) * 10)
    require(data.keys() == KEYS, 'incomplete extract, withhold verdict')
    return data


def fingerprint(data):
    # The viewer cross-check sorts year and month numerically, not as strings.
    h = 14695981039346656037
    for (s,y,m), v in sorted(data.items()):
        for b in f'{s}|{y}|{m}|{v}\n'.encode('ascii'):
            h = ((h ^ b) * 1099511628211) & ((1 << 64) - 1)
    return str(h)


def ranks(values):
    """Assign one-based mean rank to each run of ties in sorted order."""
    order = sorted(range(len(values)), key=values.__getitem__)
    result = [0] * len(order)
    start = 0
    while start < len(order):
        stop = start + 1
        while stop < len(order) and values[order[stop]] == values[order[start]]:
            stop += 1
        for i in order[start:stop]:
            result[i] = (start + 1 + stop) / 2
        start = stop
    return result


def correlation(a, b):
    require(len(a) == len(b) > 1, 'unaligned months')
    mid = (len(a) + 1) / 2
    x, y = ([v - mid for v in z] for z in (a,b))
    norm = math.sqrt(sum(t*t for t in x) * sum(t*t for t in y))
    return sum(u*v for u,v in zip(x,y)) / norm if norm else None


def choose(best, second):
    # Apply both inclusive thresholds before rounding for display.
    return best > second and best >= .75 and Decimal(str(best)) - Decimal(str(second)) >= Decimal('.10')


def score(strip, archive):
    """No query year, adjacent strips or other decisions enter either method."""
    query = ranks(strip)
    scores = {year: correlation(query, ranks(other)) for year, other in archive.items()}
    gaps = {year: abs(sum(strip) - sum(other)) for year, other in archive.items()}
    nearest = [year for year in gaps if gaps[year] == min(gaps.values())]
    total_pick = nearest[0] if len(nearest) == 1 else None
    if None in scores.values():
        return None, None, total_pick
    # Preserve the original later-year-first display order. A tie never wins.
    order = sorted(scores, key=lambda y: (scores[y], y), reverse=True)
    a, b = order[:2]
    return scores, (a if choose(scores[a], scores[b]) else None), total_pick


def trial(query, strip, archive):
    scores, decision, total_pick = score(strip, archive)
    require(scores is not None, 'constant strip, abstain and withhold complete replay')
    first, second = sorted(scores, key=lambda y: (scores[y], y), reverse=True)[:2]
    truth = scores.get(query)
    position = None if truth is None else 1 + sum(v > truth for v in scores.values())
    outcome = ('abstain' if decision is None else 'correct' if decision == query else 'false match')
    return dict(query=query, first=first, rho=scores[first], second=second, rho2=scores[second],
                margin=scores[first]-scores[second], true_rank=position, true_rho=truth,
                total_nearest=total_pick, accepted=decision, outcome=outcome)


def summary(rows):
    require([r['query'] for r in rows] == list(TARGETS + CONTROLS), 'cohort drift')
    present, absent = rows[:len(TARGETS)], rows[len(TARGETS):]
    correct = sum(r['accepted'] == r['query'] for r in present)
    wrong = sum(r['accepted'] is not None for r in present) - correct
    false = sum(r['accepted'] is not None for r in absent)
    comparator = sum(r['total_nearest'] == r['query'] for r in present)
    return dict(targets=len(present), controls=len(absent),
                unique_first=sum(r['first'] == r['query'] and r['margin'] > 0 for r in present),
                correct=correct, wrong=wrong, abstained=len(present)-correct-wrong,
                false_controls=false, controls_rejected=len(absent)-false,
                total_correct=comparator, total_controls_assigned=sum(r['total_nearest'] is not None for r in absent),
                meets_rule=correct >= 5 and not (wrong or false) and correct > comparator)


def replay(raw):
    data = read_csv(raw)
    require(fingerprint(data) == FINGERPRINT and sum(data.values()) == 231133, 'different monthly values')
    runs = {}
    for n in (12, 6):
        def strip(s, y):
            return [data[s,y,m] for m in range(1,n+1)]
        archive = {y: strip('Ross', y) for y in POOL}
        rows = [trial(y, strip('Oxford', y), archive) for y in TARGETS + CONTROLS]
        # An explanatory example selected after scoring. Publish ordinal ranks only.
        example = [ranks(strip(s,y)) for s,y in [('Oxford',1940), ('Ross',1937), ('Ross',1940)]]
        runs[str(n)] = dict(summary=summary(rows), decisions=rows, example_ranks=example)
    return dict(source='Met Office historic station data, Oxford and Ross-on-Wye', credit=CREDIT,
                protocol_sha256=PLAN, original_extract_sha256=CAPTURE,
                fnv1a64=FINGERPRINT, sum_tenths_mm=sum(data.values()), runs=runs)


def verify():
    raw = RECEIPT.read_bytes()
    require(hashlib.sha256(raw).hexdigest() ==
            '5119c2df80df224253e51e173b9e1832680eacc18cd120f7de580dfff017e735', 'derived ledger drift')
    d = json.loads(raw)
    for n, run in d['runs'].items():
        rows = run['decisions']
        require(run['summary'] == summary(rows), 'summary drift')
        for r in rows:
            year = r['query']
            require(r['first'] in POOL and r['second'] in POOL and r['first'] != r['second'], 'leaders')
            require(-1 <= r['rho2'] <= r['rho'] <= 1 and r['margin'] == r['rho']-r['rho2'], 'scores')
            require(r['total_nearest'] in POOL or r['total_nearest'] is None, 'total comparator')
            decision = r['first'] if choose(r['rho'], r['rho2']) else None
            expected = 'abstain' if decision is None else 'correct' if decision == year else 'false match'
            require(r['accepted'] == decision and r['outcome'] == expected, 'decision')
            if year in TARGETS:
                require(1 <= r['true_rank'] <= len(POOL) and
                        (r['true_rank'] == 1) == (r['true_rho'] == r['rho']), 'target rank')
            else:
                require(r['true_rank'] is None and r['true_rho'] is None, 'control in pool')
        ox, old, same = run['example_ranks']
        for vector in (ox, old, same):
            require(len(vector) == int(n) and vector == ranks(vector), 'rank diagram')
        case = next(r for r in rows if r['query'] == 1940)
        require(correlation(ox, same) == case['true_rho'] and
                correlation(ox, old) == (case['rho'] if n == '6' else case['rho2']), 'diagram scores')
    return d


def diagram(run):
    ox, old, same = run['example_ranks']
    n = len(ox)
    months = 'Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec'.split()
    body = []
    for m, values in zip(months, zip(ox, old, same)):
        bars = ''.join(f'<td><span style="--length:{v/n*100:.2f}%">{v:g}</span></td>' for v in values)
        body.append(f'<tr><th scope="row">{m}</th>{bars}</tr>')
    labels = ('Month', 'Oxford<br>1940', 'Ross<br>1937', 'Ross<br>1940')
    header = ''.join(f'<th scope="col">{v}</th>' for v in labels)
    case = next(r for r in run['decisions'] if r['query'] == 1940)
    status = 'Correct' if case['accepted'] == 1940 else 'Wrong'
    return f"""<div class="sheet" data-length="{n}">
<div class="call"><p class="reading">{n} months · {status} date</p>
<p class="pick">Picked {case['accepted']}</p>
<p>Ross {case['first']} scored <strong>{case['rho']:.3f}</strong>. The runner-up, {case['second']}, scored {case['rho2']:.3f}.</p>
<p>The true year ranked <strong>{case['true_rank']} of 20</strong> with a score of {case['true_rho']:.3f}.</p></div>
<table><caption>Rainfall ranks over {n} months</caption><thead><tr>{header}</tr></thead>
<tbody>{chr(10).join(body)}</tbody></table></div>"""


def outcomes(run):
    n = len(run['example_ranks'][0])
    out = [f'<table class="choices"><caption>{n} months · All Oxford strips</caption>',
           '<thead><tr><th scope="col">Oxford<br>year</th><th scope="col">Top two<br>by score</th>'
           '<th scope="col">Decision<br>and total</th></tr></thead><tbody>']
    for r in run['decisions']:
        rank = f"Rank {r['true_rank']}" if r['true_rank'] else 'Absent'
        choice = 'Withheld' if r['accepted'] is None else f"{r['accepted']} · " + (
            'right' if r['outcome'] == 'correct' else 'wrong')
        out.append(f"""<tr><th scope="row">{r['query']}<small>{rank}</small></th>
<td>{r['first']} · {r['rho']:.3f}<br>{r['second']} · {r['rho2']:.3f}</td>
<td><strong>{choice}</strong><small>Total · {r['total_nearest'] or 'tie'}</small></td></tr>""")
    return '\n'.join(out + ['</tbody></table>'])


def render(page, d):
    for tag, fn, order in [('diagram',diagram,('6','12')), ('results',outcomes,('12','6'))]:
        start, end = f'<!-- {tag}:start -->', f'<!-- {tag}:end -->'
        before, rest = page.split(start)
        _, after = rest.split(end)
        content = '\n'.join(fn(d['runs'][n]) for n in order)
        page = before + start + '\n' + content + '\n' + end + after
    return page


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--csv', type=Path, help='local station,year,month,rain_mm CSV')
    args = parser.parse_args()
    saved = verify()
    page = PAGE.read_text()
    require(render(page, saved) == page, 'page drift')
    if args.csv:
        raw = args.csv.read_bytes()
        require(replay(raw) == saved, 'monthly replay disagrees')
        print('408 observations and all 28 decisions agree.')
        print('Original extract bytes.' if hashlib.sha256(raw).hexdigest() == CAPTURE else
              'Different CSV bytes. Selected numeric values agree by fingerprint.')
    else:
        print('Derived results and page agree. Supply --csv for the monthly replay.')


if __name__ == '__main__':
    main()
