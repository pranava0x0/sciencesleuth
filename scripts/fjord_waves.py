"""Rebuild the fjord landslide wave page from its saved tables (standard library only).

Usage: python3 scripts/fjord_waves.py
"""
import csv
import hashlib
import html
import json
import math
from datetime import date, datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EVID = ROOT / 'data/evidence/fjord-waves'
DOCS = ROOT / 'docs'
GUESS_M = 37  # typical wave height across the 35 cases used to build the formula
FIRST_RUN_QUAKES, FIRST_RUN_QUAKE_ALARMS = 57, 5  # the first run kept only these totals
CHECKS = (10, 15, 20, 30, 60, 120, 240)  # minutes after the slide at which the sensors are scored


def read(name):
    with open(EVID / name, newline='') as f:
        return list(csv.DictReader(f))


SITES = {'tracy': 'tracy', 'dickson': 'dickson-sep', 'karrat': 'karrat', 'pedersen': 'pedersen'}
ARCHIVE_SHA256 = '40d14a259f1b1ea100de611deaaae1fd0b08df8b0762c532148ec8698da823ec'


def crossings(event, days):
    """Use the saved precision. None means unavailable, False means scored below or at threshold."""
    def values(row):
        if len(row['p']) != len(CHECKS):
            raise ValueError('missing checkpoint')
        for score in row['p']:
            if score is not None and (len(score) != 2 or not all(math.isfinite(x) for x in score)):
                raise ValueError('invalid score')
        return [score[0] if score is not None else None for score in row['p']]

    scores = values(event)
    baseline = [values(day) for day in days]
    flags = {}
    for i, minute in enumerate(CHECKS):
        available = [row[i] for row in baseline if row[i] is not None]
        flags[minute] = scores[i] > max(available) if scores[i] is not None and available else None
    return flags


def first_alarm(event, days, limit=30):
    return next((m for m, hit in crossings(event, days).items() if hit and m <= limit), None)


def identity(q, seen):
    """Catalog IDs were not saved. Refuse ambiguous or conflicting same-second records."""
    time = q['time']
    datetime.strptime(time, '%Y-%m-%dT%H:%M:%SZ')
    attrs = q['lat'], q['lon'], q['mag']
    if not all(map(math.isfinite, attrs)) or seen.setdefault(time, attrs) != attrs:
        raise ValueError('conflicting origin ' + time)
    return (time, *attrs)


def validate_pair(q, slide):
    strong = q['shaking_db'] is not None and q['shaking_db'] >= slide['shaking_db'] - 5
    flags = crossings(q, slide['days'])
    first = next((m for m, hit in flags.items() if hit), None)
    if strong is not q['strong'] or first != q['first_alarm_p']:
        raise ValueError('inconsistent stored classification ' + q['time'])
    if strong and any(flags[m] is None for m in (20, 30)):
        raise ValueError('incomplete strong control ' + q['time'])
    return flags


def rerun():
    """Audit the frozen archive. Never infer a new waveform score from an archived one."""
    paths = sorted((EVID / 'sensor-rerun').glob('*.json'))
    digest = hashlib.sha256(b''.join(p.name.encode() + p.read_bytes() for p in paths)).hexdigest()
    if digest != ARCHIVE_SHA256:
        raise ValueError('archive changed, review inputs before recounting')
    data = {p.stem: json.loads(p.read_text()) for p in paths}
    summary = data['summary']
    slides = {}
    for key, kind, stations, n, shaking, first, _ in summary['slides']:
        row = data[key]
        actual = [row['id'], row['kind'], ' '.join(s[0] for s in row['stations']),
                  len(row['days']), row['shaking_db'], first_alarm(row, row['days'], 240)]
        if actual != [key, kind, stations, n, shaking, first]:
            raise ValueError('inconsistent slide ' + key)
        name = 'assapaat' if key.startswith('assapaat-') else key
        slide = slides.setdefault(name, {'kind': kind, 'alarms': [], 'persistent': [], 'by_origin': {}})
        flags = crossings(row, row['days'])
        if any(flags[m] is None for m in (20, 30)):
            raise ValueError('incomplete slide ' + key)
        slide['alarms'].append(first_alarm(row, row['days']))
        slide['persistent'].append(flags[20] and flags[30])
        slide['by_origin'][row['time']] = slide['alarms'][-1]

    events, pairs, seen = {}, [], {}
    all_later = 0
    for site, key in SITES.items():
        local = set()
        earliest = (datetime.fromisoformat(data[key]['time'][:-1]) +
                    timedelta(days=min(day['day'] for day in data[key]['days'])))
        rows = data['quakes-' + site]
        for q in rows:
            origin = identity(q, seen)
            if origin in local:
                raise ValueError('duplicate at ' + site)
            local.add(origin)
            flags = validate_pair(q, data[key])
            if q['strong']:
                all_later += earliest > datetime.fromisoformat(q['time'][:-1])
                pairs.append(flags)
                events.setdefault(origin, {})[site] = flags
        counts = summary['quakes'][site]
        if len(rows) != counts['all'] or sum(q['strong'] for q in rows) != counts['strong']:
            raise ValueError('inconsistent totals at ' + site)

    def alarm(flags):
        return any(flags[m] for m in CHECKS if m <= 30)

    totals = {
        'strong_earthquakes': len(events),
        'earthquakes_alarmed': sum(any(map(alarm, sites.values())) for sites in events.values()),
        'strong_site_pairs': len(pairs), 'pairs_alarmed': sum(map(alarm, pairs)),
        'pairs_with_all_reference_days_later': all_later,
        'pairs_by_minute': {str(m): {'scored': sum(f[m] is not None for f in pairs),
                                    'alarmed': sum(f[m] is True for f in pairs)} for m in CHECKS[:4]},
        'fixed_30_distinct': sum(any(f[30] for f in sites.values()) for sites in events.values()),
        'both_20_and_30': {
            'distinct': sum(any(f[20] and f[30] for f in sites.values()) for sites in events.values()),
            'waves': sum(any(s['persistent']) for s in slides.values() if s['kind'] == 'wave'),
            'no_wave': sum(any(s['persistent']) for s in slides.values() if s['kind'] == 'no wave')},
        'repeats': [{'time': k[0], 'lat': k[1], 'lon': k[2], 'mag': k[3],
                     'by_site': {site: alarm(f) for site, f in sites.items()}}
                    for k, sites in sorted(events.items()) if len(sites) > 1],
        'archive_sha256': digest,
    }
    totals['over_ten_percent'] = 10 * totals['earthquakes_alarmed'] > len(events)
    return slides, totals


def rate_range(events, years):
    """95% range of a yearly rate after exactly one event (Jeffreys prior: a gamma distribution, shape 1.5)."""
    if events != 1:
        raise ValueError('closed form written for one event')
    cdf = lambda x: math.erf(math.sqrt(x)) - 2 * math.sqrt(x / math.pi) * math.exp(-x)

    def solve(p):
        lo, hi = 0.0, 50.0
        for _ in range(200):
            mid = (lo + hi) / 2
            lo, hi = (mid, hi) if cdf(mid) < p else (lo, mid)
        return lo
    return solve(.025) / years, solve(.975) / years


def slope_years(rows):
    total = 0
    for r in rows:
        if r['result'] != 'unreadable':
            end = r['collapse_date'] or r['second_photo']
            total += (date.fromisoformat(end) - date.fromisoformat(r['first_photo'])).days / 365.25
    return total


def miss(rows, guess=None):
    """Average factor by which a prediction misses, up or down."""
    logs = [abs(math.log10((guess or float(r['predicted_m'])) / float(r['observed_m']))) for r in rows]
    return 10 ** (sum(logs) / len(logs))


def results():
    sensors, slopes, hidden = read('sensor-test.csv'), read('slopes.csv'), read('hidden-slides.csv')
    slides, quakes = rerun()
    hits = lambda kind: [any(a is not None for a in x['alarms']) for x in slides.values() if x['kind'] == kind]
    waves, dry = hits('wave'), hits('no wave')
    # Keep the archived either-clock rule. Change only the Assapaat window
    # for the source-aligned sensitivity check, never the other nine slides.
    assapaat = slides['assapaat']['by_origin']
    paper_origin = '2021-06-13T07:04:00Z'
    paper_dry = sum(any(s['alarms']) for name, s in slides.items()
                    if s['kind'] == 'no wave' and name != 'assapaat')
    paper_dry += assapaat[paper_origin] is not None
    first = lambda kind: [bool(r['first_alarm_min']) for r in sensors if r['outcome'] == kind]
    heights = [r for r in read('wave-heights.csv') if r['group'] == 'confined water']
    leads, near = read('lead-times.csv'), read('nearest-slopes.csv')
    readable = [r for r in slopes if r['result'] != 'unreadable']
    collapsed = [r for r in slopes if r['result'] == 'collapsed']
    years = slope_years(slopes)
    low, high = rate_range(len(collapsed), years)
    usable = [r for r in hidden if r['usable'] == 'yes']
    pilot = json.loads((EVID / 'tracy-pilot.json').read_text())['months'][0]
    return {
        'tracy_sequence': {'id': pilot['id'], 'delta30_db': pilot['delta30_db'],
                           'prior_peak_seconds': pilot['prior']['checks'][-1]['p']['seconds'],
                           'sequence_peak_seconds': pilot['sequence']['checks'][-1]['p']['seconds'],
                           'prior_db': pilot['prior']['checks'][-1]['p']['db'],
                           'sequence_db': pilot['sequence']['checks'][-1]['p']['db']},
        'sensors': {'waves': len(waves), 'waves_alarmed': sum(waves), 'no_wave': len(dry), 'no_wave_alarmed': sum(dry),
                    'no_wave_rule': 'archived_either_assapaat_clock',
                    'no_wave_alarmed_paper_alignment': paper_dry,
                    'assapaat_paper_origin': paper_origin,
                    'assapaat_first_alarm_minutes_by_origin': assapaat,
                    **quakes, 'within_minutes': 30,
                    'first_run': {'waves': len(first('wave')), 'waves_alarmed': sum(first('wave')), 'no_wave': len(first('no wave')), 'no_wave_alarmed': sum(first('no wave')),
                                  'strong_earthquake_tests': FIRST_RUN_QUAKES,
                                  'earthquake_tests_alarmed': FIRST_RUN_QUAKE_ALARMS,
                                  'distinct_earthquakes': None}},
        'heights': {'cases': len(heights), 'in_range': sum(float(r['low_m']) <= float(r['observed_m']) <= float(r['high_m']) for r in heights),
                    'formula_miss': round(miss(heights), 2), 'guess_m': GUESS_M, 'guess_miss': round(miss(heights, GUESS_M), 2)},
        'timing': {'signs': len(leads), 'in_range': sum(r['inside_predicted_range'] == 'yes' for r in leads), 'needed': 9},
        'slopes': {'mapped': len(slopes), 'readable': len(readable), 'collapsed': len(collapsed), 'slope_years': round(years),
                   'rate_per_year': [round(low, 6), round(len(collapsed) / years, 6), round(high, 6)],
                   'hidden_usable': len(usable), 'hidden_found': sum(r['viewer_mark'] == 'FAILED' for r in usable),
                   'other_slides': len(near), 'nearest_km': min(float(r['distance_km']) for r in near), 'others_within_500m': sum(float(r['distance_km']) <= .5 for r in near)},
    }


def chart(width):
    """Predicted range (bar) against the measured wave (dot), one row per case."""
    rows = sorted((r for r in read('wave-heights.csv') if r['group'] == 'confined water'), key=lambda r: -float(r['observed_m']))
    small = width < 500
    left, right, top, step = (140 if small else 190), width - 16, 62, 26
    size = 11 if small else 13
    x = lambda v: left + (math.log10(v) - math.log10(.5)) / (math.log10(700) - math.log10(.5)) * (right - left)
    bottom = top + step * len(rows)
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {bottom + 30}" role="img" font-family="system-ui,sans-serif" font-size="{size}">',
         f'<rect width="{width}" height="{bottom + 30}" fill="#fff"/>',
         '<text x="12" y="20" font-weight="600" fill="#1c1c1c">Wave height: predicted range and measured height</text>',
         f'<rect x="12" y="32" width="22" height="9" fill="#b9cfc4"/><text x="40" y="41" fill="#555">predicted range</text>'
         f'<circle cx="{150 if small else 170}" cy="37" r="4.5" fill="#a3472a"/><text x="{160 if small else 180}" y="41" fill="#555">measured</text>']
    for v in (1, 10, 100):
        o.append(f'<line x1="{x(v):.1f}" x2="{x(v):.1f}" y1="{top - 8}" y2="{bottom}" stroke="#dcdcdc"/><text x="{x(v):.1f}" y="{bottom + 18}" text-anchor="middle" fill="#555">{v} m</text>')
    for i, r in enumerate(rows):
        y, lo, hi = top + step * i + 8, float(r['low_m']), float(r['high_m'])
        o.append(f'<text x="{left - 8}" y="{y + 4}" text-anchor="end" fill="#333">{html.escape(r["case"].replace("Vaigat / Niiortuut", "Vaigat"))}</text>'
                 f'<rect x="{x(lo):.1f}" y="{y - 5}" width="{x(hi) - x(lo):.1f}" height="10" fill="#b9cfc4"/>'
                 f'<circle cx="{x(float(r["observed_m"])):.1f}" cy="{y}" r="4.5" fill="#a3472a"/>')
    return '\n'.join(o) + '\n</svg>\n'


def one_in(rate, step):
    return f'{round(1 / rate / step) * step:,}'


def page(d):
    s, h, t, a = d['sensors'], d['heights'], d['timing'], d['slopes']
    f = s['first_run']
    trial = d['tracy_sequence']
    both = s['both_20_and_30']
    event_rate = 100 * s['earthquakes_alarmed'] / s['strong_earthquakes']
    low, mid, high = a['rate_per_year']
    title = 'Can anyone be warned before a landslide makes a giant wave?'
    old = (DOCS / 'wind-farm-stations.html').read_text()
    header = old[old.index('<header'):old.index('</header>') + 9]
    return f'''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{title} — Science Sleuth</title><meta name="description" content="In a replay, {s['earthquakes_alarmed']} of {s['strong_earthquakes']} strong earthquakes triggered false alarms. The test exceeded its 10% limit and cannot show how much warning people would have had."><link rel="stylesheet" href="style.css?v=7"><link rel="stylesheet" href="case.css"><style>.case>figure{{max-width:780px}}.case>ul{{max-width:780px;font-size:17px}}</style><link rel="stylesheet" href="navigation.css?v=1"></head><body><a class="skip" href="#main">Skip to investigation</a>{header}<main id="main" class="case"><p class="category">Environment · Landslide waves</p>
<h2>{title}</h2>
<p><strong>Not yet, with the public data we tested.</strong> In a replay, sensors flagged {s['waves_alarmed']} of {s['waves']} waves by 30 minutes. But {s['earthquakes_alarmed']} of {s['strong_earthquakes']} distinct strong earthquakes also set off alarms ({event_rate:.2f}%), above our 10% limit. The replay used later data and cannot establish warning time.</p>
<h3>The challenge</h3>
<p>A fjord is a deep, narrow arm of the sea between steep mountains. When part of a mountain falls in, the water is pushed up the opposite shore and along the fjord. In August 2025 a landslide in Tracy Arm, Alaska, sent water <a href="https://www.science.org/doi/10.1126/science.aec3187">481 meters up the fjord walls</a>. Ordinary tsunami warnings start with an earthquake, and these waves often have none. They can reach the nearest shore within minutes.</p>
<h3>The goal</h3>
<p>Find out how much warning is possible from data anyone can get: before a slope falls, or in the first minutes after.</p>
<h3>What we did</h3>
<ul><li><strong>Listened for the wave.</strong> Water in a fjord can slosh back and forth for hours, like water in a bathtub. The sloshing gently shakes the ground, and earthquake sensors record it. We looked for that slow rhythm after {s['waves']} landslides that made waves and {s['no_wave']} that did not.</li>
<li><strong>Tried to predict size and timing.</strong> We built simple formulas from 49 past cases, then tested them on 25 cases we had set aside. Not every case had the records needed for both tests.</li>
<li><strong>Watched moving slopes.</strong> US government scientists used satellite radar to map <a href="https://doi.org/10.5066/P1B64SZT">{a['mapped']} Alaska slopes that were moving between 2019 and 2021</a>. The map came out in 2026, so this test looks back; nobody had it as a warning. We compared satellite photos of each one, mostly from 2021 and 2026, to see which had collapsed.</li></ul>
<h3>What we found</h3>
<div class="connection" role="region" aria-label="Warning tests" tabindex="0"><table><thead><tr><th scope="col">Question</th><th scope="col">Result</th><th scope="col">Useful for warning?</th></tr></thead><tbody>
<tr><td>Did the sensors flag waves by {s['within_minutes']} minutes?</td><td>{s['waves_alarmed']} of {s['waves']} waves detected. False alarms from {s['earthquakes_alarmed']} of {s['strong_earthquakes']} strong earthquakes. For slides without a wave, {s['no_wave_alarmed_paper_alignment']} of {s['no_wave']} using the published Assapaat time and {s['no_wave_alarmed']} of {s['no_wave']} under the archived rule.</td><td>No reliable warning demonstrated</td></tr>
<tr><td>Can the size of a slide predict the height of its wave?</td><td>{h['in_range']} of {h['cases']} heights fell in the predicted range, but the top of each range is about 12 times the bottom.</td><td>Only as a rough guide</td></tr>
<tr><td>Can warning signs, such as cracks, predict when a slope will fall?</td><td>For {t['in_range']} of {t['signs']} warning signs, the slope fell within the predicted time. We had set {t['needed']} as the pass mark.</td><td>No</td></tr>
<tr><td>Does a map of moving slopes show which will fall?</td><td>{a['collapsed']} of the {a['readable']} slopes we could check collapsed in about five years.</td><td>Not on its own</td></tr></tbody></table></div>
<p><strong>Thirty minutes is late.</strong> In water 300 meters deep a wave travels at roughly 200 km per hour, so it can cover about 100 km before the sensors pick it up.</p>
<p><strong>Why the result changed.</strong> We counted two earthquakes twice because each was tested at two sites. Counting each site separately gives {s['pairs_alarmed']} alarms in {s['strong_site_pairs']} site–earthquake pairs (10%). Counting each earthquake once if any qualifying site flagged it gives {s['earthquakes_alarmed']} in {s['strong_earthquakes']} ({event_rate:.2f}%). We withdraw the earlier conclusion that the test met the limit.</p>
<p><strong>Could a second check help?</strong> Only {s['fixed_30_distinct']} earthquakes triggered alarms at exactly 30 minutes. Requiring an alarm at the same site at both 20 and 30 minutes left {both['distinct']} earthquake alarm and no alarms for dry slides. But it also missed the Karrat and Pedersen waves, leaving just {both['waves']} of {s['waves']} waves. We tried this rule after seeing the results.</p>
<h3>What happened in a new earthquake test?</h3>
<p>We compared the strength of the rhythm near Tracy Arm during an earthquake sequence with its strength a day earlier. We used the same five stations at the same time of day. This time we cut the recordings off at each check and used only earlier data to establish the background.</p>
<p>On 1 January 2026, <a href="https://earthquake.usgs.gov/earthquakes/eventpage/{trial['id']}/executive">a magnitude 5.7 earthquake</a> was followed eight minutes later by <a href="https://earthquake.usgs.gov/earthquakes/eventpage/us7000rlum/executive">another of magnitude 5.3</a>. At 30 minutes the strongest rhythm during the sequence had a period of {trial['sequence_peak_seconds']} seconds and scored {trial['sequence_db']} decibels. The previous day’s peak was at {trial['prior_peak_seconds']} seconds and scored {trial['prior_db']} decibels. The difference of {trial['delta30_db']} decibels compares two different rhythms. At 15 and 20 minutes the sequence scored lower than the previous day. This one sequence cannot tell us how often earthquakes cause false alarms. We had no independent alarm threshold for this test.</p>
<h3>Can we tell which slope will fall?</h3>
<p><strong>Being on the map is a weak warning.</strong> The one slope that collapsed was beside Ellsworth Glacier. <a href="https://www.alaskasnewssource.com/2022/09/20/scientists-intrigued-by-2-southeast-alaska-landslides-1-week/">News reports described it at the time</a>. <a href="https://nhess.copernicus.org/articles/25/2045/2025/">Earlier research</a> describes a moving slope beside this glacier, apparently the same one. It moved at about 80 meters a year in 2009, and about 30 meters in total from 2014 to 2021. The radar map listed it as one of the slowest, but that method can miss fast movement. Photos from 13 days before the collapse show no sudden speed-up.</p>
<p>One collapse is about 1 slope in {one_in(mid, 100)} each year. With only one to count, a plausible range is 1 in {one_in(high, 10)} to 1 in {one_in(low, 1000)}. We also checked {a['other_slides']} other Alaska slides since 2022 whose rough location is known. None is known to have begun on a mapped slope; the nearest was about {a['nearest_km']} km away. Only two were a fair test: the map probably could not have seen the others, or their exact position is unknown.</p>
<figure><picture><source media="(max-width: 600px)" srcset="assets/fjord-waves-mobile.svg"><img src="assets/fjord-waves.svg" alt="Chart of {h['cases']} landslide waves. {h['in_range']} of the {h['cases']} measured heights fall inside wide predicted ranges."></picture><figcaption>Each step along the bottom is ten times higher. On average the formula missed by a factor of {h['formula_miss']:.1f}, little better than guessing {h['guess_m']} meters every time ({h['guess_miss']:.1f}). One very small slide accounts for the difference.</figcaption></figure>
<h3>What this does not show</h3>
<ul><li>The sensor test is small. Our first version did not support a 30-minute claim. We designed this version knowing those results, so it needs to work on new slides before anyone relies on it.</li>
<li>Most of the {s['no_wave']} slides without a wave shook the ground much less than the slides with one, so they were an easier test. That is why we also checked earthquakes.</li>
<li>Collapses could be missed in the photos. An AI model compared them. We hid {a['hidden_usable']} known slides among them without saying how many or which, and it found {a['hidden_found']}. The true collapse rate could be higher.</li></ul>
<p><strong>What others had already done.</strong> The sloshing signal was known: a 2023 wave in Greenland <a href="https://www.science.org/doi/10.1126/science.adm9247">shook sensors around the world for nine days</a>, and a research team has presented <a href="https://meetingorganizer.copernicus.org/EGU26/session/56098">a live detector for one fjord</a>. Alaska researchers have a method to <a href="https://www.uaf.edu/news/new-detection-method-aims-to-warn-of-landslide-tsunamis.php">spot large landslides from their shaking within minutes</a>; that finds the slide, not the wave. Our part is counting hits and false alarms across several fjords, and checking what became of the mapped slopes.</p>
<details><summary>Methods, data and limits</summary>
<p><strong>We ran the sensor test twice.</strong> The first run flagged 5 of 6 waves, {f['no_wave_alarmed']} of {f['no_wave']} dry slides and {f['earthquake_tests_alarmed']} of {f['strong_earthquake_tests']} strong earthquake tests. We cannot identify repeats in that run. Its Karrat result was 2 alarms in 3 tests. The second run retained no earthquake controls there. For one candidate earthquake, one station returned only one of the three required channels. We cannot estimate the false alarm rate there.</p>
<p><strong>Counting alarms.</strong> The second run checked at 10, 15, 20 and 30 minutes. A strong earthquake shook a site's sensors within 5 decibels of the slide or harder. We count an alarm at any available check. The numbers of strong pairs with scores were {', '.join(str(x['scored']) for x in s['pairs_by_minute'].values())}, respectively. The research notes place the 10% limit after the slides and before the earthquake checks. They leave the counting unit unclear.</p>
<p><strong>Timing matters.</strong> At <a href="https://www.usgs.gov/programs/landslide-hazards/science/2025-tracy-arm-landslide-generated-tsunami">Tracy Arm</a> the landslide began at 13:26 Coordinated Universal Time (UTC) on 10 August 2025. Its first crossing at 13:41 was 15 minutes after the slide. Actual warning time would depend on when the data arrived and when the wave reached each shore. The old code chose stations and centered signals using up to four hours after the slide. With too little background it could use later samples to limit extreme values. For {s['pairs_with_all_reference_days_later']} of the {s['strong_site_pairs']} strong pairs, every comparison day came after the earthquake. Only scores survive here, so we cannot reconstruct what a live service would have seen.</p>
<p><strong>New comparison.</strong> We looked for the first magnitude 5.3 to 7.5 earthquake each month from January through March 2026, 50 to 1,500 km from Tracy Arm. Only January qualified. Each recording had six hours of background and 30 minutes of follow-up. This was a historical comparison on new data. We did not test live delivery or a new landslide.</p>
<p><strong>Sensors.</strong> We used five public stations per slide, about 50 to 1,100 km away. An alarm means the slow rhythm was stronger than on every comparison day with a score at that checkpoint. We used 50 to 60 comparison days per slide. The missed wave was Taan Fiord, Alaska, in 2015. One of the hits, Karrat Fjord in Greenland, is weak: its alarm sounded at 20 minutes but not at 15 or 30. A second detector using the same records flagged only the two Dickson Fjord waves within 30 minutes, and Tracy Arm and Karrat at 60. It also gave two false alarms: a very narrow one for the slide at Peters Dome, Alaska, and one for a strong earthquake near Dickson Fjord. We did not keep the first run's lists of stations and earthquakes, so we cannot trace every difference between the runs. Only one station had data for a 2014 slide at Mount La Perouse, Alaska, so it was excluded.</p>
<p><strong>Which time for Assapaat?</strong> The <a href="https://link.springer.com/content/pdf/10.1007/s10346-022-01922-7.pdf#page=6">event paper</a> pairs 04:04 local time with 07:04 UTC on 13 June 2021. The authors tentatively link a weak magnitude 1.0 signal at two local and six regional stations to the slide. A <a href="https://www.geus.dk/Media/638140439061892019/2022-10-04D%20GEUS%20Notat%20Seismologiske%20data.pdf#page=3">survey summary</a> reports no detectable shaking. We use the paper’s explicit clock and station analysis. The detector never crossed by 30 minutes at 07:04. The archived test counted the slide once if either clock triggered an alarm. Only the alternate 06:04 window crossed, at 15 minutes.</p>
<p><strong>How precise are the other clocks?</strong> The <a href="https://www.usgs.gov/programs/landslide-hazards/science/2024-pedersen-glacier-lagoon-landslide-generated-tsunami">Pedersen findings</a> give 12:54:49 UTC. The archive starts at 12:54:00. Its only crossing by 30 minutes came at the 30-minute check. We would need the recordings to score 30 minutes from the published origin. The <a href="https://doi.org/10.1126/science.adm9247">September 2023 Dickson origin</a> is 12:35:03 UTC, three seconds after the archived 12:35:00. The October 2023 time of 16:50 UTC agrees with <a href="https://www.ipgp.fr/~mangeney/svennevig-etal-science-2024-SUPP1.pdf#page=64">Table S1</a>.</p>
<p><strong>Older Dickson slides.</strong> Both ran onto sea ice. For 2016 the table gives 04:10 UTC and <a href="https://www.ipgp.fr/~mangeney/svennevig-etal-science-2024-SUPP1.pdf#page=19">section S4</a> gives 04:12. For 2017 both give 08:10 UTC. The table reports disturbed ice attributed to a tsunami in 2017 and only a slide onto ice in 2016. The archive excluded those times from comparison days but saved no scores for either slide. We keep them outside the six-wave count because the wave evidence differs from the observed 2023 tsunamis.</p>
<p><strong>Formulas.</strong> For slides into confined water, wave height is about 23 meters times the cube root of the volume in millions of cubic meters. One height, for Vaigat in Greenland, was itself calculated by earlier researchers and not measured. The timing score depends on how old accounts are read, and a second reading scored 11 of 14.</p>
<p><strong>Slopes.</strong> Clouds, snow or shadow hid {a['mapped'] - a['readable']} of the {a['mapped']} slopes. The rate uses {a['slope_years']:,} slope-years. Collapses much smaller than Ellsworth, about 10 million tons, are easy to miss at 10 meters per pixel. "No sudden speed-up" means less than about 3 meters of movement in the year before.</p>
<p><a href="data/fjord-waves.json">Main results as data</a>. <a href="https://github.com/pranava0x0/sciencesleuth/tree/main/data/evidence/fjord-waves">Input tables, daily sensor scores and code</a>. Sensor data from <a href="https://service.earthscope.org/">EarthScope</a> and the <a href="https://earthquake.usgs.gov/fdsnws/event/1/">US Geological Survey earthquake catalog</a>. Photos: <a href="https://registry.opendata.aws/sentinel-2-l2a-cogs/">Sentinel-2</a>. Drafted and checked with AI assistance.</p></details>
<p><a href="./">← All investigations</a></p>
</main><footer><a href="./">Science Sleuth</a><span>Sensor analysis checked 26 December 2026</span></footer><script src="navigation.js?v=1"></script></body></html>
'''


def main():
    d = results()
    (DOCS / 'data/fjord-waves.json').write_text(json.dumps(d, indent=1) + '\n')
    (DOCS / 'assets/fjord-waves.svg').write_text(chart(760))
    (DOCS / 'assets/fjord-waves-mobile.svg').write_text(chart(360))
    (DOCS / 'fjord-waves.html').write_text(page(d))
    return d


if __name__ == '__main__':
    print(json.dumps(main(), indent=1))
