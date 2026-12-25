"""Rebuild the fjord landslide wave page from its saved tables (standard library only).

Usage: python3 scripts/fjord_waves.py
"""
import csv
import html
import json
import math
from datetime import date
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


def first_alarm(event, days, limit=30):
    """First check, up to the limit, at which the main score beats every ordinary day. Each score is [strength, rhythm in seconds]."""
    for i, minute in enumerate(CHECKS):
        ordinary = [d['p'][i][0] for d in days if d['p'][i]]
        if minute <= limit and event['p'][i] and ordinary and event['p'][i][0] > max(ordinary):
            return minute
    return None


def rerun():
    """Score the second run of the sensor test from its saved daily scores."""
    load = lambda path: json.loads(path.read_text())
    folder = EVID / 'sensor-rerun'
    slides, quakes = {}, []
    for path in sorted(folder.glob('*.json')):
        if path.stem == 'summary':
            continue
        data = load(path)
        if path.stem.startswith('quakes-'):
            quakes += [q for q in data if q['strong']]
            continue
        # Assapaat has two possible start times but is one slide.
        name = 'assapaat' if path.stem.startswith('assapaat') else path.stem
        slides.setdefault(name, {'kind': data['kind'], 'alarms': []})['alarms'].append(first_alarm(data, data['days']))
    # The script stored each earthquake's first alarm, scored against the ordinary days of the slide at the same stations.
    return slides, [q['first_alarm_p'] is not None and q['first_alarm_p'] <= 30 for q in quakes]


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
    first = lambda kind: [bool(r['first_alarm_min']) for r in sensors if r['outcome'] == kind]
    heights = [r for r in read('wave-heights.csv') if r['group'] == 'confined water']
    leads, near = read('lead-times.csv'), read('nearest-slopes.csv')
    readable = [r for r in slopes if r['result'] != 'unreadable']
    collapsed = [r for r in slopes if r['result'] == 'collapsed']
    years = slope_years(slopes)
    low, high = rate_range(len(collapsed), years)
    usable = [r for r in hidden if r['usable'] == 'yes']
    return {
        'sensors': {'waves': len(waves), 'waves_alarmed': sum(waves), 'no_wave': len(dry), 'no_wave_alarmed': sum(dry),
                    'strong_earthquakes': len(quakes), 'earthquakes_alarmed': sum(quakes), 'within_minutes': 30,
                    'first_run': {'waves': len(first('wave')), 'waves_alarmed': sum(first('wave')), 'no_wave': len(first('no wave')), 'no_wave_alarmed': sum(first('no wave')),
                                  'strong_earthquakes': FIRST_RUN_QUAKES, 'earthquakes_alarmed': FIRST_RUN_QUAKE_ALARMS}},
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
    low, mid, high = a['rate_per_year']
    title = 'Can anyone be warned before a landslide makes a giant wave?'
    old = (DOCS / 'wind-farm-stations.html').read_text()
    header = old[old.index('<header'):old.index('</header>') + 9]
    return f'''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{title} — Science Sleuth</title><meta name="description" content="We tested three ways to warn of giant waves made by landslides. In a small test, earthquake sensors picked up {s['waves_alarmed']} of {s['waves']} waves within {s['within_minutes']} minutes, with false alarms from about 1 in 10 strong earthquakes. Nothing we tried could say which slope would fall, or when."><link rel="stylesheet" href="style.css?v=7"><link rel="stylesheet" href="case.css"><style>.case>figure{{max-width:780px}}.case>ul{{max-width:780px;font-size:17px}}</style><link rel="stylesheet" href="navigation.css?v=1"></head><body>{header}<main class="case"><p class="category">Environment · Landslide waves</p>
<h2>{title}</h2>
<p><strong>Not yet, with the public data we tested.</strong> In a small test, earthquake sensors picked up {s['waves_alarmed']} of {s['waves']} landslide waves within {s['within_minutes']} minutes. About 1 in 10 strong earthquakes also set off a false alarm. Sensors could help people far away, but not those next to the slide. We found no reliable way to tell which slope will fall, or when.</p>
<figure><picture><source media="(max-width: 600px)" srcset="assets/ellsworth-collapse-mobile.jpg"><img src="assets/ellsworth-collapse.jpg" alt="Two satellite photos of the same valley in Alaska. In the first, a glacier runs unbroken past a steep slope. In the second, a wide fan of brown rock from the slope covers the glacier."></picture><figcaption>A slope beside Ellsworth Glacier, Alaska, on 1 September 2022 and on 13 October 2022, after it collapsed onto the ice. A map published in 2026, from 2019 to 2021 radar data, lists it as moving. Contains modified Copernicus Sentinel data 2022.</figcaption></figure>
<h3>The challenge</h3>
<p>A fjord is a deep, narrow arm of the sea between steep mountains. When part of a mountain falls in, the water is pushed up the opposite shore and along the fjord. In August 2025 a landslide in Tracy Arm, Alaska, sent water <a href="https://www.science.org/doi/10.1126/science.aec3187">481 meters up the fjord walls</a>. Ordinary tsunami warnings start with an earthquake, and these waves often have none. They can reach the nearest shore within minutes.</p>
<h3>The goal</h3>
<p>Find out how much warning is possible from data anyone can get: before a slope falls, or in the first minutes after.</p>
<h3>What we did</h3>
<ul><li><strong>Listened for the wave.</strong> Water in a fjord can slosh back and forth for hours, like water in a bathtub. The sloshing gently shakes the ground, and earthquake sensors record it. We looked for that slow rhythm after {s['waves']} landslides that made waves and {s['no_wave']} that did not.</li>
<li><strong>Tried to predict size and timing.</strong> We built simple formulas from 49 past cases, then tested them on 25 cases we had set aside. Not every case had the records needed for both tests.</li>
<li><strong>Watched moving slopes.</strong> US government scientists used satellite radar to map <a href="https://doi.org/10.5066/P1B64SZT">{a['mapped']} Alaska slopes that were moving between 2019 and 2021</a>. The map came out in 2026, so this test looks back; nobody had it as a warning. We compared satellite photos of each one, mostly from 2021 and 2026, to see which had collapsed.</li></ul>
<h3>What we found</h3>
<div class="connection"><table><thead><tr><th>Question</th><th>Result</th><th>Useful for warning?</th></tr></thead><tbody>
<tr><td>Can sensors pick up a wave within {s['within_minutes']} minutes?</td><td>{s['waves_alarmed']} of {s['waves']} waves detected. False alarms from {s['no_wave_alarmed']} of {s['no_wave']} slides without a wave, and from {s['earthquakes_alarmed']} of {s['strong_earthquakes']} earthquakes that shook the sensors about as hard as a slide, or harder.</td><td>Promising, for places far from the slide</td></tr>
<tr><td>Can the size of a slide predict the height of its wave?</td><td>{h['in_range']} of {h['cases']} heights fell in the predicted range, but the top of each range is about 12 times the bottom.</td><td>Only as a rough guide</td></tr>
<tr><td>Can warning signs, such as cracks, predict when a slope will fall?</td><td>For {t['in_range']} of {t['signs']} warning signs, the slope fell within the predicted time. We had set {t['needed']} as the pass mark.</td><td>No</td></tr>
<tr><td>Does a map of moving slopes show which will fall?</td><td>{a['collapsed']} of the {a['readable']} slopes we could check collapsed in about five years.</td><td>Not on its own</td></tr></tbody></table></div>
<p><strong>Thirty minutes is late.</strong> In water 300 meters deep a wave travels at roughly 200 km per hour, so it can cover about 100 km before the sensors pick it up.</p>
<p><strong>False alarms are at the limit we allowed.</strong> We had allowed 1 false alarm among the slides without a wave, and there was {s['no_wave_alarmed']}. After seeing the landslide results, but before checking earthquakes with this version of the test, we also set a limit of 1 false alarm for every 10 strong earthquakes. The result, {s['earthquakes_alarmed']} of {s['strong_earthquakes']}, is exactly that. It leaves out Karrat Fjord in Greenland, where a sensor lacked data. Two of three earthquakes set off false alarms there in our first run, so the true rate could be over the limit.</p>
<p><strong>We ran the sensor test twice.</strong> We had not kept the daily scores from the first run, so we repeated it and saved them. Both runs caught {s['waves_alarmed']} of {s['waves']} waves. The first had {['no', 'one'][f['no_wave_alarmed']]} false alarm from the {f['no_wave']} slides without a wave, and {f['earthquakes_alarmed']} from {f['strong_earthquakes']} earthquakes. We report the second run because anyone can check it.</p>
<p><strong>Being on the map is a weak warning.</strong> The one slope that collapsed was beside Ellsworth Glacier. <a href="https://www.alaskasnewssource.com/2022/09/20/scientists-intrigued-by-2-southeast-alaska-landslides-1-week/">News reports described it at the time</a>. <a href="https://nhess.copernicus.org/articles/25/2045/2025/">Earlier research</a> describes a moving slope beside this glacier, apparently the same one. It moved at about 80 meters a year in 2009, and about 30 meters in total from 2014 to 2021. The radar map listed it as one of the slowest, but that method can miss fast movement. Photos from 13 days before the collapse show no sudden speed-up.</p>
<p>One collapse is about 1 slope in {one_in(mid, 100)} each year. With only one to count, a plausible range is 1 in {one_in(high, 10)} to 1 in {one_in(low, 1000)}. We also checked {a['other_slides']} other Alaska slides since 2022 whose rough location is known. None is known to have begun on a mapped slope; the nearest was about {a['nearest_km']} km away. Only two were a fair test: the map probably could not have seen the others, or their exact position is unknown.</p>
<figure><picture><source media="(max-width: 600px)" srcset="assets/fjord-waves-mobile.svg"><img src="assets/fjord-waves.svg" alt="Chart of {h['cases']} landslide waves. {h['in_range']} of the {h['cases']} measured heights fall inside wide predicted ranges."></picture><figcaption>Each step along the bottom is ten times higher. On average the formula missed by a factor of {h['formula_miss']:.1f}, little better than guessing {h['guess_m']} meters every time ({h['guess_miss']:.1f}). One very small slide accounts for the difference.</figcaption></figure>
<h3>What this does not show</h3>
<ul><li>The sensor test is small. Our first version did not support a 30-minute claim. We designed this version knowing those results, so it needs to work on new slides before anyone relies on it.</li>
<li>Most of the {s['no_wave']} slides without a wave shook the ground much less than the slides with one, so they were an easier test. That is why we also checked earthquakes.</li>
<li>Collapses could be missed in the photos. An AI model compared them. We hid {a['hidden_usable']} known slides among them without saying how many or which, and it found {a['hidden_found']}. The true collapse rate could be higher.</li></ul>
<p><strong>What others had already done.</strong> The sloshing signal was known: a 2023 wave in Greenland <a href="https://www.science.org/doi/10.1126/science.adm9247">shook sensors around the world for nine days</a>, and a research team has presented <a href="https://meetingorganizer.copernicus.org/EGU26/session/56098">a live detector for one fjord</a>. Alaska researchers have a method to <a href="https://www.uaf.edu/news/new-detection-method-aims-to-warn-of-landslide-tsunamis.php">spot large landslides from their shaking within minutes</a>; that finds the slide, not the wave. Our part is counting hits and false alarms across several fjords, and checking what became of the mapped slopes. We found no earlier study that did either, though a search can miss one.</p>
<details><summary>Methods, data and limits</summary>
<p><strong>Sensors.</strong> We used five public stations per slide, about 50 to 1,100 km away. An alarm means the slow rhythm was stronger than on every ordinary day we checked at the same stations, 50 to 60 days for each slide. The missed wave was Taan Fiord, Alaska, in 2015. One of the hits, Karrat Fjord in Greenland, is weak: its alarm sounded at 20 minutes but not at 15 or 30. The false alarm among slides without a wave was Assapaat, Greenland, in 2021. It narrowly beat the strongest ordinary day at 15 minutes and was gone by 20. A second detector, written separately, confirmed only the two Dickson Fjord waves within 30 minutes, and Tracy Arm and Karrat at 60. It also gave two false alarms: a very narrow one for the slide at Peters Dome, Alaska, and one for a strong earthquake near Dickson Fjord. We did not keep the first run's lists of stations and earthquakes, so we cannot trace every difference between the runs. Two older Dickson Fjord waves are left out because their start times are unknown, and a 2014 slide at Mount La Perouse, Alaska, because only one station had data.</p>
<p><strong>Formulas.</strong> For slides into confined water, wave height is about 23 meters times the cube root of the volume in millions of cubic meters. One height, for Vaigat in Greenland, was itself calculated by earlier researchers and not measured. The timing score depends on how old accounts are read, and a second reading scored 11 of 14.</p>
<p><strong>Slopes.</strong> Clouds, snow or shadow hid {a['mapped'] - a['readable']} of the {a['mapped']} slopes. The rate uses {a['slope_years']:,} slope-years. Collapses much smaller than Ellsworth, about 10 million tons, are easy to miss at 10 meters per pixel. "No sudden speed-up" means less than about 3 meters of movement in the year before.</p>
<p><a href="data/fjord-waves.json">Main results as data</a>. <a href="https://github.com/pranava0x0/sciencesleuth/tree/main/data/evidence/fjord-waves">Input tables, daily sensor scores and code</a>. Sensor data: <a href="https://service.iris.edu/">EarthScope</a>. Photos: <a href="https://registry.opendata.aws/sentinel-2-l2a-cogs/">Sentinel-2</a>. This page was drafted with an AI assistant (Claude).</p></details>
<p><a href="./">← All investigations</a></p>
</main><footer><a href="./">Science Sleuth</a><span>Data checked 25 December 2026</span></footer><script src="navigation.js?v=1"></script></body></html>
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
