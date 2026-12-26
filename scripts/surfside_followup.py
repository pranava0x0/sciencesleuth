"""Follow the June–August cohort to October 24. Only test the original repeat groups."""
from datetime import date
from hashlib import sha256
import json
import sys

import surfside_registers as base
from surfside_registers import require

RECEIPT = base.RECEIPT.with_name('surfside-followup.json')
PARENT = '04fc598b30f16175e004d26a9c8f533128306f3b0a248f9f2d32414df4ec9e82'
SUMMER = (0,1,3)  # Exclude the nested August 1–23 report.
LATER = (
    ('09--all-check-register-september-1-30-2024.pdf',
     '7a1036103c32dc65d152125fbe78179f7788fbc4d0dc816544d1e8f12231d0c4',
     date(2024,9,1), date(2024,9,30)),
    ('10--all-check-register-october-1-24-2024.pdf',
     '7190139ec0b0d35e641e953d46b54292d46602ef1c74910f4fbaba11bc4cfa45',
     date(2024,10,1), date(2024,10,24)),
)


def baseline():
    raw = base.RECEIPT.read_bytes()
    require(sha256(raw).hexdigest()==PARENT,'summer receipt changed')
    return base.validate(json.loads(raw))


def follow(summer, batches):
    """Return just the joint membership verdict for both cutoffs."""
    require(len(batches) == len(LATER), 'incomplete follow-up')
    require(all(sum(base.WINDOWS[i][0] <= r.when <= base.WINDOWS[i][1] for i in SUMMER) == 1
                for r in summer), 'outside summer windows')
    positive = tuple(r for r in summer if r.amount > 0 and r.kind == 'Regular')
    require(len({r.number for r in positive}) == len(positive), 'ambiguous summer checks')
    negative = tuple(r for r in summer if r.amount < 0)
    paired = dict(base.matches(positive, negative))
    groups = base.repeated(r for r in positive if r not in paired)
    frozen = {key: frozenset(rows) for key, rows in groups.items()}
    members = tuple(r for group in frozen.values() for r in group)

    # Removing checks cannot create a repeat. Only the frozen members need
    # comparison. Never link other summer checks to follow-up entries.
    instruments = {r.instrument() for r in members}
    seen = {r.instrument() for r in negative}
    offsets = []
    cutoff = base.WINDOWS[SUMMER[-1]][1]
    unchanged = True
    for rows, (_, _, start, end) in zip(batches, LATER):
        require(cutoff < start <= end and all(start <= r.when <= end for r in rows),
                'overlap or date outside follow-up')
        require(not any(r.amount > 0 and r.instrument() in instruments for r in rows),
                'ambiguous instrument')
        for r in rows:
            if r.amount < 0:
                require(r.instrument() not in seen, 'ambiguous reversal')
                seen.add(r.instrument())
                if r.instrument() in instruments:
                    offsets.append(r)
        cutoff = end
        # Compare whole sets, including groups that shrink but still repeat.
        removed = dict(base.matches(members, offsets))
        remaining = base.repeated(r for r in members if r not in removed)
        current = {key: frozenset(group) for key, group in remaining.items()}
        unchanged &= current == frozen
    return unchanged


def analyze():
    reference = baseline()
    summer = ()
    for i in SUMMER:
        rows, info = base.parse(i, base.fetch(base.FILES[i][0]))
        require(info == reference['reports'][i], 'summer report changed')
        summer += rows
    sample = dict(net_cents=base.total(summer), **base.screen(summer))
    require(sample == reference['sample'], 'summer replay mismatch')

    batches, reports = [], []
    for name, digest, start, end in LATER:
        raw = base.fetch(name)
        require(sha256(raw).hexdigest() == digest, 'changed follow-up PDF')
        rows = base.by_position(raw)
        other, window, summary, _ = base.by_line(raw)
        require(rows == other and window == (start, end), 'reader or date disagreement')
        base.reconcile(rows, window, summary)
        batches.append(rows)
        reports.append(dict(through=end.isoformat(), rows=len(rows)))
    return validate(dict(summer_through=base.WINDOWS[SUMMER[-1]][1].isoformat(),
                         groups=sample['after_groups'], checks=sample['after_checks'],
                         reports=reports, membership_unchanged=follow(summer, batches)))


def validate(d):
    """Only the reviewed projection can leave the replay, even on source drift."""
    sample = baseline()['sample']
    expected = dict(summer_through='2024-08-30', groups=25, checks=66,
                    reports=[dict(through='2024-09-30', rows=159),
                             dict(through='2024-10-24', rows=135)],
                    membership_unchanged=True)
    require((sample['after_groups'], sample['after_checks']) ==
            (expected['groups'], expected['checks']), 'summer cohort')
    # Compare JSON types too. Python equality alone accepts 1 for true.
    require(json.dumps(d, sort_keys=True, allow_nan=False) == json.dumps(expected, sort_keys=True),
            'unexpected public receipt')
    return expected


def main(args):
    require(args in ([], ['--live']), 'options')
    raw = RECEIPT.read_bytes()
    saved = validate(json.loads(raw))
    # Reject duplicate keys, hidden whitespace payloads and noncanonical encodings.
    require(raw == (json.dumps(saved, indent=2) + '\n').encode(), 'receipt encoding')
    if args:
        require(analyze() == saved, 'replay mismatch')
        print('Fixed cohort verified against both readers and printed summaries.')
    else:
        print('Public receipt verified. Use --live to check membership.')


def cli(args):
    try:
        main(args)
    except Exception:
        raise SystemExit('Follow-up verification failed. Diagnostics withheld.') from None


if __name__ == '__main__':
    cli(sys.argv[1:])
