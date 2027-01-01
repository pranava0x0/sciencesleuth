"""Prospective check of the afterglow rule. Run with a complete new JPL event list.

python3 scripts/fireball_holdout.py FILE.csv
Use the same UTC time, latitude and longitude columns as listed-fireballs.csv.
Use every located event in the fixed window, including events without usable
pictures. Do not combine with the original sample. Save the list with the output.
The event and both controls must all have scores for a paired comparison.
"""
import csv
import datetime as dt
import hashlib
import io
import json
import math
import sys
from pathlib import Path

START = dt.datetime(2027, 1, 2)
END = dt.datetime(2028, 1, 1)
# Keep the original afterglow viewing geometry. Confirm satellite availability
# in archive listings, and keep events without images in the coverage count.
SATELLITES = [(key, lon, START.isoformat(), END.isoformat())
              for key, lon in [('goes18', -137.0), ('goes19', -75.0), ('himawari9', 140.7)]]


def selected(data):
    events = {}
    for row in csv.DictReader(io.StringIO(data.decode('utf-8-sig'))):
        moment = dt.datetime.fromisoformat(row['time_utc'])
        if moment.tzinfo:
            moment = moment.astimezone(dt.timezone.utc).replace(tzinfo=None)
        if not START <= moment < END:
            continue
        lat, lon = float(row['latitude']), float(row['longitude'])
        if not (-90 <= lat <= 90 and -180 <= lon <= 180) or moment in events:
            raise ValueError('Invalid position or duplicate event')
        events[moment] = dict(time_utc=moment.isoformat(), latitude=lat, longitude=lon)
    if not events:
        raise ValueError('No independent events available in the fixed date range')
    return [events[t] for t in sorted(events)]


def summary(events, rows):
    times = {e['time_utc'] for e in events}
    seen, usable = set(), set()
    hits = {side: set() for side in ('before', 'event', 'next')}
    for row in rows:
        t = row['time_utc']
        key = (t, row['satellite'], row['picture'], row['seconds_after'])
        if t not in times or key in seen or row['test'] != 'after' or not 3 <= float(row['seconds_after']) <= 150:
            raise ValueError('Unexpected or repeated observation')
        seen.add(key)
        if any(row.get(side + suffix) in ('', None) for side in hits for suffix in ('_score', '_chance')):
            continue
        usable.add(t)
        for side in hits:
            score, chance = float(row[side + '_score']), float(row[side + '_chance'])
            if not math.isfinite(score) or not 0 <= chance <= 1:
                raise ValueError('Invalid score or comparison fraction')
            if score >= 20 and chance <= .005:
                hits[side].add(t)
    return dict(listed=len(times), paired_events=len(usable), unscored_events=len(times - usable),
                events_passing={side: len(items) for side, items in hits.items()})


def main(path):
    data = path.read_bytes()
    events = selected(data)
    import fireball_afterglow_measure as measure
    looks = [look for event in events for look in measure.looks_after(event, SATELLITES)]
    rows = [row for row, _ in measure.measure_all(looks)]
    counts = summary(events, rows)
    digest = hashlib.sha256(data).hexdigest()
    output = measure.CACHE / f'holdout-{digest}.json'
    with output.open('x') as f:
        json.dump(dict(input_sha256=digest, events=events, pictures=rows, summary=counts),
                  f, allow_nan=False, indent=2)
    print(counts)


if __name__ == '__main__':
    main(Path(sys.argv[1]))
