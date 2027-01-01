"""Build the page on tones near 52 Hz in the Monterey Bay recordings (standard library only).

  python3 scripts/whale_52hz.py          # rebuild the results file and the page
  python3 scripts/whale_52hz.py --check  # exit 1 if the saved files are out of date

Input: data/evidence/whale-52hz/, written by scripts/whale_52hz_search.py.
"""
import csv
import datetime
import json
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EVIDENCE = ROOT / 'data/evidence/whale-52hz'
DOCS = ROOT / 'docs'
SERIES = ['2016-10-06', '2019-12-28']
MONTHS = 'January February March April May June July August September October November December'.split()
# Watkins and others (2004), Deep-Sea Research I 51, 1889-1901.
PUBLISHED = dict(pitch_hz=(50, 52), length_s=(3, 10), gap_s=(3, 30), side_tones_hz=(34.5, 69.25), carrier_hz=51.75)
BUSY = dict(low_hz=51.5, high_hz=52.75, tones=20)   # a busy half hour at the recurring pitch
GITHUB = 'https://github.com/pranava0x0/sciencesleuth/blob/main/'


def pct(values, q):
    values = sorted(values)
    k = (len(values) - 1) * q / 100
    lo = int(k)
    hi = min(lo + 1, len(values) - 1)
    return values[lo] + (values[hi] - values[lo]) * (k - lo)


def clock(seconds):
    return f'{int(seconds) // 3600:02d}:{int(seconds) % 3600 // 60:02d}'


def long_date(iso):
    y, m, d = iso.split('-')
    return f'{int(d)} {MONTHS[int(m) - 1]} {y}'


def side_tone(sound, low, high):
    """Strongest extra sound while calls are on, between two pitches, in units of the spread among random moments."""
    best = None
    for hz, on, mean, sd in zip(sound['hz'], sound['during_calls_db'], sound['random_mean_db'], sound['random_sd_db']):
        if low <= hz <= high and (best is None or (on - mean) / sd > best['times_random_spread']):
            best = dict(hz=round(hz, 1), extra_db=round(on - mean, 1), times_random_spread=round((on - mean) / sd, 1))
    return best


def series(day):
    calls = json.loads((EVIDENCE / f'calls-{day}.json').read_text())['calls']
    sound = json.loads((EVIDENCE / f'sound-during-calls-{day}.json').read_text())
    # The series is the stretch of ten-minute blocks with at least eight tones each; stray tones outside it are left out.
    blocks = {}
    for c in calls:
        blocks[c['start_s'] // 600] = blocks.get(c['start_s'] // 600, 0) + 1
    busy = [k for k, n in blocks.items() if n >= 8]
    measured = len(calls)
    calls = [c for c in calls if min(busy) <= c['start_s'] // 600 <= max(busy)]
    starts = [c['start_s'] for c in calls]
    gaps = [b['start_s'] - a['start_s'] - a['length_s'] for a, b in zip(calls, calls[1:])]
    lengths = [c['length_s'] for c in calls]
    rise = [c['peak_hz'] - c['start_hz'] for c in calls]
    return dict(
        day=day, calls=len(calls), tones_measured_that_day=measured, first_utc=clock(starts[0]), last_utc=clock(starts[-1]), hours=round((starts[-1] - starts[0]) / 3600, 1),
        length_s=dict(median=round(statistics.median(lengths), 1), tenth=round(pct(lengths, 10), 1), ninetieth=round(pct(lengths, 90), 1)),
        silence_s=dict(median=round(statistics.median(gaps)), quarter=round(pct(gaps, 25)), three_quarters=round(pct(gaps, 75)), share_3_to_30_s=round(sum(3 <= g <= 30 for g in gaps) / len(gaps), 2)),
        pitch_hz=dict(start=round(statistics.median(c['start_hz'] for c in calls), 1), peak=round(statistics.median(c['peak_hz'] for c in calls), 1),
                      end=round(statistics.median(c['end_hz'] for c in calls), 1)),
        shape=dict(rises_then_falls=sum(c['peak_hz'] > c['start_hz'] and c['peak_hz'] > c['end_hz'] for c in calls),
                   only_falls=sum(c['end_hz'] < c['start_hz'] == c['peak_hz'] for c in calls),
                   only_rises=sum(c['end_hz'] == c['peak_hz'] > c['start_hz'] for c in calls),
                   flat=sum(c['start_hz'] == c['peak_hz'] == c['end_hz'] for c in calls)),
        typical_rise_hz=round(statistics.median(r for r in rise if r > 0), 1),
        db_over_noise=round(statistics.median(c['db_over_noise'] for c in calls)),
        side_tones=dict(below=side_tone(sound, 37, 41), above=side_tone(sound, 63, 68)),
        published_side_tones=dict(below=side_tone(sound, 33.5, 35.5), above=side_tone(sound, 68.3, 70.2)),
        overtones=dict(double=side_tone(sound, 102, 106), triple=side_tone(sound, 153, 159)))


def local_start(row):
    """Use fixed Pacific Standard Time throughout, including in summer."""
    return datetime.datetime.strptime(row['date'], '%Y%m%d') + datetime.timedelta(
        seconds=int(row.get('start_s', 0)) - 8 * 3600)


def separate_windows(rows):
    """Keep the strongest candidate first. Touching half-open windows are distinct."""
    from bisect import bisect_left
    starts, kept = [], []
    for row in sorted(rows, key=lambda r: (-int(r['tones']), local_start(r), float(r['pitch_hz']))):
        start = local_start(row)
        i = bisect_left(starts, start)
        if any(abs(start - other) < datetime.timedelta(minutes=30)
               for other in starts[max(0, i - 1):i + 1]):
            continue
        starts.insert(i, start)
        kept.append(row)
    return kept


def coverage():
    with open(EVIDENCE / 'days.csv', newline='') as fh:
        days = list(csv.DictReader(fh))
    with open(EVIDENCE / 'clusters.csv', newline='') as fh:
        flagged = list(csv.DictReader(fh))
    heard = [d for d in days if not d['note']]
    winter = [d for d in days if d['date'][4:6] in ('12', '01')]
    # One UTC recording spans two local dates. Only compare weekdays on fully covered dates.
    local_hours = {}
    for row in heard:
        if float(row['hours']) != 24:
            raise ValueError("Exact coverage intervals required for partial recordings")
        start = local_start(row)
        for offset in range(24):
            hour = start + datetime.timedelta(hours=offset)
            local_hours.setdefault(hour.strftime('%Y%m%d'), set()).add(hour.hour)
    full = {d for d, hours in local_hours.items() if len(hours) == 24}
    weekend = lambda d: datetime.datetime.strptime(d, '%Y%m%d').weekday() >= 5
    independent = separate_windows(flagged)
    # Apply the overlap rule to the target band separately so a louder, unrelated
    # pitch cannot remove its strongest observation.
    target = separate_windows(r for r in flagged if BUSY['low_hz'] <= float(r['pitch_hz'])
                              <= BUSY['high_hz'] and int(r['tones']) >= BUSY['tones'])
    busy, start = {}, {}
    for row in target:
        when = local_start(row)
        date = when.strftime('%Y%m%d')
        if date not in local_hours:
            raise ValueError("Tone outside recording coverage")
        if date not in busy:
            busy[date], start[date] = int(row['tones']), when.hour
    complete_busy = full.intersection(busy)
    years = sorted({d[:4] for d in busy})
    # Busy half hours at any pitch the search covers, to see whether the common pitch moves over the years.
    periods = {}
    for f in independent:
        if int(f['tones']) >= BUSY['tones']:
            year = str(local_start(f).year)
            span = next(p for p in ('2015-2018', '2019-2022', '2023-2026') if p[:4] <= year <= p[5:])
            row = periods.setdefault(span, dict(busy_half_hours_46_to_53_6_hz=0, of_them_in_band=0, pitches=[]))
            row['busy_half_hours_46_to_53_6_hz'] += 1
            row['of_them_in_band'] += BUSY['low_hz'] <= float(f['pitch_hz']) <= BUSY['high_hz']
            row['pitches'].append(float(f['pitch_hz']))
    for row in periods.values():
        row['most_common_pitch_hz'] = statistics.mode(sorted(row.pop('pitches')))
    calendar = sum(1 for n in range((datetime.date(int(days[-1]['date'][:4]), int(days[-1]['date'][4:6]), int(days[-1]['date'][6:])) - datetime.date(2015, 8, 1)).days + 1)
                   if (datetime.date(2015, 8, 1) + datetime.timedelta(n)).month in (8, 9, 10, 11, 2))
    other = len(heard) - sum(not d['note'] for d in winter)
    return dict(first_day=days[0]['date'], last_day=days[-1]['date'], days_analysed=len(heard), hours=round(sum(float(d['hours']) for d in heard)),
                days_not_in_archive=len(days) - len(heard), december_january_days_analysed=sum(not d['note'] for d in winter),
                december_january_days_not_in_archive=sum(bool(d['note']) for d in winter),
                other_days_analysed=other, other_days_in_calendar=calendar, candidate_windows=len(flagged),
                flagged_half_hours=len(independent), local_dates=len(local_hours), full_local_days=len(full),
                full_local_busy_days=len(complete_busy), full_local_weekends=sum(map(weekend, full)),
                full_local_busy_weekends=sum(map(weekend, complete_busy)),
                time_basis='Fixed PST (UTC minus eight hours) for window starts. Recording files use UTC.',
                busy_rule=BUSY, busy_days=len(busy), busy_days_by_year={y: sum(d[:4] == y for d in busy) for y in years},
                busy_days_on_weekends=sum(weekend(d) for d in busy), local_dates_on_weekends=sum(map(weekend, local_hours)),
                clearest_series_weekday=datetime.date(2019, 12, 28).strftime('%A'),
                busiest_days=sum(n >= 30 for n in busy.values()), busiest_days_on_weekends=sum(weekend(d) for d, n in busy.items() if n >= 30),
                busy_half_hours_starting_8_to_12_pacific_standard_time=sum(8 <= start[d] < 12 for d in busy),
                pitch_by_period=dict(sorted(periods.items())), busy_days_list=sorted(busy),
                most_tones_in_half_hour_51_to_53_hz={day: {d['date']: max([int(f['tones']) for f in flagged if f['date'] == d['date'] and 51 <= float(f['pitch_hz']) <= 53], default=0)
                                                           for d in heard if abs((datetime.datetime.strptime(d['date'], '%Y%m%d').date() - datetime.date.fromisoformat(day)).days) <= 2} for day in SERIES})


def reviewed():
    with open(EVIDENCE / 'pictures-reviewed.csv', newline='') as fh:
        rows = list(csv.DictReader(fh))
    kinds = {}
    for r in rows:
        kinds[r['kind']] = kinds.get(r['kind'], 0) + 1
    return dict(pictures=len(rows), by_kind=kinds)


def results():
    planted = json.loads((EVIDENCE / 'planted-calls.json').read_text())
    return dict(status='No convincing evidence of the whale. The closest match may be a machine. Unconfirmed. Not reviewed by a whale scientist.', published=PUBLISHED,
                series=[series(day) for day in SERIES], coverage=coverage(), pictures_reviewed=reviewed(), planted_call_test=planted)


def page(r):
    a, b = r['series']
    c = r['coverage']
    k = r['pictures_reviewed']['by_kind']
    found = {row['loudness_db_vs_noise_in_45_to_55_hz']: row for row in r['planted_call_test']['results']}

    def tones(s, key):
        t = s[key]
        return ' and '.join(f"{t[n]['hz']} Hz ({t[n]['extra_db']:+.1f} dB, {t[n]['times_random_spread']} times the random spread)" for n in t)

    rows = [
        ('Pitch', '50 to 52 Hz; one call measured 51.75 Hz. It had fallen to about 50 Hz by 2004.', *(f"{s['pitch_hz']['start']} to {s['pitch_hz']['peak']} Hz" for s in (a, b)), 'In range, but no lower than in the 1990s'),
        ('Length of a call', '3 to 10 seconds', *(f"{s['length_s']['median']} s (most between {s['length_s']['tenth']} and {s['length_s']['ninetieth']})" for s in (a, b)), 'Fits, but we kept only tones of 2.5 to 14 seconds'),
        ('Silence between calls', '3 to 30 seconds', *(f"{s['silence_s']['median']} s (half between {s['silence_s']['quarter']} and {s['silence_s']['three_quarters']}); {s['silence_s']['share_3_to_30_s']:.0%} within 3 to 30 s" for s in (a, b)), 'Mostly fits'),
        ('Length of a series', '30 minutes to several hours', *(f"{s['hours']} hours, {s['calls']} tones" for s in (a, b)), 'Fits'),
        ('Season', 'August to February, mostly December and January', 'October', 'December', 'Fits, but we searched only August to February'),
        ('Pitch during a call', 'Falls by up to 2 Hz', *(f"Of {s['calls']}: {s['shape']['rises_then_falls']} rise and fall back, {s['shape']['only_falls']} only fall, {s['shape']['only_rises']} only rise, {s['shape']['flat']} flat" for s in (a, b)), 'Does not clearly fit'),
        ('Fainter tones beside the main one', '34.5 and 69.25 Hz, about 17 Hz either side', *(f"{s['side_tones']['above']['hz']} Hz, about 14 Hz above; a weaker one at {s['side_tones']['below']['hz']} Hz" for s in (a, b)), 'Does not fit'),
    ]
    table = ''.join('<tr>' + ''.join(f'<td>{v}</td>' for v in row) + '</tr>' for row in rows)
    near = '; '.join(', '.join(f"{int(d[6:])} {MONTHS[int(d[4:6]) - 1]} {d[:4]}: {n}" for d, n in days.items()) for days in c['most_tones_in_half_hour_51_to_53_hz'].values())
    by_year = ', '.join(f'{y}: {n}' for y, n in c['busy_days_by_year'].items())
    pitch = ' '.join(f"{n['of_them_in_band']} of {n['busy_half_hours_46_to_53_6_hz']} in {span.replace('-', ' to ')} lie between {c['busy_rule']['low_hz']} and {c['busy_rule']['high_hz']} Hz (most common pitch {n['most_common_pitch_hz']} Hz)." for span, n in c['pitch_by_period'].items())
    with open(EVIDENCE / 'pictures-reviewed.csv', newline='') as source:
        hooks = sum('hooks' in row['what_the_picture_shows'] for row in csv.DictReader(source))
    dashes, machine = k.get('dashes', 0) + k.get('dashes with steady tone', 0), k.get('machine', 0) + k.get('ship', 0) + k.get('steady line', 0)
    return f'''<!doctype html><html lang="en"><head><meta name="robots" content="noindex, nofollow, noarchive, nosnippet, noimageindex"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Is the 52-hertz whale still calling off California? — Science Sleuth</title><link rel="stylesheet" href="style.css?v=8"><link rel="stylesheet" href="case.css"><link rel="stylesheet" href="navigation.css?v=3"><style>.case p{{max-width:780px}}.case .table-wrap{{margin:18px 0}}.case .table-wrap td{{min-width:110px}}</style></head><body>
<header class="site-header"><h1><a href="./">Science Sleuth</a></h1><details class="site-menu"><summary>Menu</summary><nav aria-label="Main menu"><a href="./">All investigations</a><a href="./?category=spending">Spending</a><a href="./?category=science">Science</a><a href="./?category=documents">Documents</a></nav></details></header><main class="case"><p class="category">Environment · Ocean sound</p>
<h2>Is the 52-hertz whale still calling off California?</h2>
<p><strong>We found no convincing evidence of it. The closest match may be a machine.</strong> A public underwater microphone off Monterey, California, records rows of short tones near 52 hertz (Hz). Their length, spacing and season fit the published calls of the “52-hertz whale”, a single animal whose calls resemble a blue or fin whale’s but are much higher. Their side tones do not fit, and their pitch shape does not clearly fit. The search flagged {c['busy_days']} of {c['local_dates']:,} local dates with recordings for tones at this pitch, from {min(c['busy_days_by_year'])} to {max(c['busy_days_by_year'])}. Of {r['pictures_reviewed']['pictures']} pictures we checked, {dashes} show such rows and {machine} show the steady or wandering lines typical of ships and machines, some at the same pitch. We have not identified the source. No whale scientist has reviewed this.</p>
<figure><picture><source media="(max-width:600px)" srcset="assets/whale-52hz-{b['day']}-mobile.png"><img src="assets/whale-52hz-{b['day']}.png" alt="Picture of sound against time. A row of short bright dashes sits at 52 Hz, about 20 seconds apart. A fainter wavering line runs near 65 Hz."></picture><figcaption>Ten minutes of the clearest series, on {long_date(b['day'])}. Brighter means louder than usual for that pitch. The vertical streak is a click.</figcaption></figure>
<h3>The challenge</h3>
<p>From 1989 on, US Navy microphones followed one whale whose calls were near 52 Hz. Blue whales call at 10 to 40 Hz and fin whales near 20 Hz. <a href="https://apps.dtic.mil/sti/tr/pdf/ADA429410.pdf">William Watkins and colleagues described twelve years of its calls in 2004</a>: one source, moving through the north-east Pacific each autumn and winter. The species is still unknown. We found no published search for it in recordings made after 2015.</p>
<h3>The goal</h3>
<p>Search a long public recording for calls like the ones Watkins described.</p>
<h3>The approach</h3>
<p>The Monterey Bay Aquarium Research Institute has kept a microphone on the sea floor since 2015 and <a href="https://registry.opendata.aws/pacific-sound/">publishes the sound</a>. We analysed {c['days_analysed']:,} days ({c['hours']:,} hours): every December and January day in the archive from {c['first_day'][:4]} to {c['last_day'][:4]}, and {c['other_days_analysed']} of the {c['other_days_in_calendar']:,} days in August to November and February. A program listed every tone lasting 3 to 14 seconds between 44.5 and 56 Hz, then flagged half hours with eight or more similar tones at one pitch. Before removing overlaps we looked at pictures of {r['pictures_reviewed']['pictures']} flagged half hours, taken from the top of the list by tone count with a preference for half hours that had few tones at other pitches. We did not look at the rest.</p>
<h3>The results</h3>
<p><strong>Two series look like the published calls.</strong> On {long_date(a['day'])} and {long_date(b['day'])} the tones ran for {a['hours']} and {b['hours']} hours. They fit the published calls in length, spacing, series length and season.</p>
<div class="table-wrap"><table><thead><tr><th>Feature</th><th>Published calls (Watkins 2004)</th><th>{long_date(a['day'])}, {a['first_utc']} to {a['last_utc']} UTC</th><th>{long_date(b['day'])}, {b['first_utc']} to {b['last_utc']} UTC</th><th>Verdict</th></tr></thead><tbody>{table}</tbody></table></div>
<p><strong>Similar sounds turn up on many other days.</strong> The search flagged {c['busy_days']} days with a half hour of {c['busy_rule']['tones']} or more tones centred between {c['busy_rule']['low_hz']} and {c['busy_rule']['high_hz']} Hz (by year, {by_year}). These are counts by a program, and they mix sources. Of the {r['pictures_reviewed']['pictures']} pictures we checked, {dashes} show rows of short tones like the two series, {k.get('dashes with steady tone', 0)} of them joined to a steady tone at the same pitch. {machine} show steady or wandering lines, typical of a ship or machine. On {hooks} of those days hooks and arches repeat among several steady lines at once.</p>
<figure><picture><source media="(max-width:600px)" srcset="assets/whale-52hz-2019-01-29-mobile.png"><img src="assets/whale-52hz-2019-01-29.png" alt="Picture of sound against time. Several steady horizontal lines between 50 and 67 Hz, with repeated hooks and arches rising from them."></picture><figcaption>Ten minutes on 29 January 2019. Steady lines at several pitches at once are typical of machinery. The hooks near 52 Hz repeat at about the same rhythm as the short tones above.</figcaption></figure>
<h3>Why we doubt it is the whale</h3>
<p><strong>No falling pitch.</strong> The whale’s pitch fell by about 2 Hz, to near 50 Hz, by 2004, and blue whale calls have fallen for decades. Counting busy half hours at any pitch from 46 to 53.6 Hz, {pitch} We see no fall as fast as the whale’s. Smaller changes, or a mix of sources, could be hidden.</p>
<p><strong>Time of day and week.</strong> On {c['busy_half_hours_starting_8_to_12_pacific_standard_time']} of the {c['busy_days']} flagged days the busiest half hour starts between 8 a.m. and noon, Pacific Standard Time. We have all 24 hours for {c['full_local_days']:,} local dates. Weekends account for {c['full_local_weekends']} of those dates and {c['full_local_busy_weekends']} of the {c['full_local_busy_days']} flagged dates with full coverage. These counts alone cannot tell us whether the source follows a work schedule.</p>
<p><strong>Machine tones nearby.</strong> Some days show the short tones joined to a steady tone at the same pitch, or mixed with several steady tones.</p>
<p><strong>Side tones.</strong> The published calls have fainter tones about 17 Hz above and below the main tone. These have one about 14 Hz above, near 65 Hz, which wavers and is sometimes present between tones. A tone about 13 Hz below, near 39 Hz, is clear in {a['day'][:4]} and marginal in {b['day'][:4]}.</p>
<p><strong>Shape.</strong> Watkins described calls that fall in pitch. Here {a['shape']['only_falls'] / a['calls']:.0%} ({a['day'][:4]}) and {b['shape']['only_falls'] / b['calls']:.0%} ({b['day'][:4]}) of the tones only fall. More rise and fall back, typically by {a['typical_rise_hz']} Hz. Our measure of shape is coarse: it reads pitch in steps of a quarter of a hertz from four-second slices, and noise can make a steady tone look as if it rises and falls. The pictures do show arches.</p>
<h3>What is new and what is not</h3>
<p>The whale and its calls are known. We add that this public recording holds sounds that pass a simple test for the whale’s call, and the reasons to doubt them. Anyone who searches these recordings for the whale will meet them. We searched research papers, GitHub, the institute’s pages and X on 29 December 2026 and found no report of the tone or of any search of these recordings for this whale. The institute’s scientists know this microphone far better than we do and may already know the source.</p>
<h3>What this does not show</h3>
<p>We have not identified a machine, and we have not compared the tones with recordings of known ones. One microphone gives no direction, so we cannot tell whether a source moved. The counts by year, hour and weekday come from the program, not from pictures, and mix sources. We cannot rule out that a few of the series come from an animal. We skipped most days outside December and January, and all of March to July. A practice test shows the search misses faint calls: of {found[12]['planted']} made-up calls added to a real day, it found {found[12]['found']} when they were well above the background noise, {found[0]['found']} when equal to it and {found[-6]['found']} when below it ({found[12]['matched_by_tones_already_there']} would match by chance). This analysis was done with AI tools. A first version of the search misread the sound files; an independent review caught it, and every day was analysed again.</p>
<details><summary>How the tones were measured</summary><p>Sound is cut into two-second slices and each slice is split by pitch. For each pitch we subtract its median over the surrounding seven and a half minutes, which removes steady tones, and then the median across pitches, which removes clicks. A tone is a run of 3 to 14 seconds that stands at least 7 decibels (dB) above what is left and stays within 1.5 Hz. A half hour is flagged when it has eight or more tones within half a hertz of one pitch, each 3.5 to 11 seconds long, at least 8 dB up and between 46 and 53.6 Hz.</p><p>For the two series we measured each tone again, in four-second slices, against the noise at nearby pitches. A series is the run of ten-minute blocks with eight or more tones each. Typical tones stood {a['db_over_noise']} dB ({a['day'][:4]}) and {b['db_over_noise']} dB ({b['day'][:4]}) above the noise. To look for side tones we averaged the sound during the first four seconds of every tone and compared it with 200 sets of the same number of random moments. Side tones: {a['day'][:4]}, {tones(a, 'side_tones')}; {b['day'][:4]}, {tones(b, 'side_tones')}. At the published side-tone pitches: {a['day'][:4]}, {tones(a, 'published_side_tones')}; {b['day'][:4]}, {tones(b, 'published_side_tones')}. At twice and three times the main pitch: {a['day'][:4]}, {tones(a, 'overtones')}; {b['day'][:4]}, {tones(b, 'overtones')}.</p></details>
<details><summary>Days covered</summary><p>{c['days_analysed']:,} days analysed between {c['first_day'][:4]} and {c['last_day'][:4]}: {c['december_january_days_analysed']} in December and January and {c['other_days_analysed']} in August to November and February. {c['days_not_in_archive']} of the days we asked for are not in the archive, {c['december_january_days_not_in_archive']} of them in December or January. The daily files start at midnight UTC. For the counts by day and pitch we used the local start time, eight hours behind UTC year round. Some local dates have only part of a recording. Of {c['candidate_windows']:,} candidate half hours, {c['flagged_half_hours']:,} remain after we keep the one with the most tones first and discard any that overlap it, repeating until none overlap. We applied the same rule separately within the target pitch range. A source can still recur in separate windows. Most tones at 51 to 53 Hz in any half hour on the original UTC recording dates and the recordings within two days of them: {near}.</p></details>
<details><summary>Data and code</summary><p>Recordings: <a href="https://www.mbari.org/data/passive-acoustic-data/">Monterey Bay Aquarium Research Institute</a>, Pacific Ocean Sound Recordings, 2 kHz daily files, read 29 December 2026. Published calls: Watkins, Daher, George and Rodriguez, “Twelve years of tracking 52-Hz whale calls from a unique source in the North Pacific”, Deep-Sea Research I 51 (2004), 1889–1901.</p><p><a href="data/whale-52hz.json" download>Results (JSON)</a> · <a href="{GITHUB}data/evidence/whale-52hz/calls-{a['day']}.json">Every tone, {a['day'][:4]}</a> · <a href="{GITHUB}data/evidence/whale-52hz/calls-{b['day']}.json">Every tone, {b['day'][:4]}</a> · <a href="{GITHUB}data/evidence/whale-52hz/days.csv">Every day tried (CSV)</a> · <a href="{GITHUB}data/evidence/whale-52hz/clusters.csv">Flagged half hours (CSV)</a> · <a href="{GITHUB}data/evidence/whale-52hz/pictures-reviewed.csv">Pictures we looked at (CSV)</a> · <a href="{GITHUB}data/evidence/whale-52hz/planted-calls.json">Practice test</a> · <a href="{GITHUB}scripts/whale_52hz_search.py">Search script</a> · <a href="{GITHUB}scripts/whale_52hz.py">Page script</a></p></details>
<p><a href="./">← All investigations</a></p>
</main><footer><a href="./">Science Sleuth</a><span>Data retrieved 29 December 2026</span></footer><script src="navigation.js?v=3"></script></body></html>
'''


def outputs():
    r = results()
    return {DOCS / 'data/whale-52hz.json': json.dumps(r, indent=1, ensure_ascii=False) + '\n', DOCS / 'whale-52hz.html': page(r)}


def main(check=False):
    current = True
    for path, text in outputs().items():
        if check:
            same = path.exists() and path.read_text(encoding='utf-8') == text
            current &= same
            if not same:
                print('Out of date:', path.relative_to(ROOT))
        else:
            path.write_text(text, encoding='utf-8')
    return current


if __name__ == '__main__':
    sys.exit(0 if main(check='--check' in sys.argv) else 1)
