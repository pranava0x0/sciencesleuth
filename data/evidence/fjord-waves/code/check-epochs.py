"""Read-only EarthScope epoch check. Does not establish sample availability."""
import hashlib
import json
import subprocess
from datetime import datetime, timedelta
from pathlib import Path

folder = Path(__file__).resolve().parents[1] / 'sensor-rerun'
summary = json.loads((folder / 'summary.json').read_text())
slides = {s[0]: json.loads((folder / (s[0] + '.json')).read_text()) for s in summary['slides']}
stations = {s[0] for slide in slides.values() for s in slide['stations']}
nets, codes = (','.join(sorted({s.split('.')[i] for s in stations})) for i in (0, 1))
url = (f'https://service.earthscope.org/fdsnws/station/1/query?net={nets}&sta={codes}'
       '&cha=LH?&level=channel&format=text&starttime=2015-10-17&endtime=2026-11-14')
raw = subprocess.check_output(['curl', '-qfsS', '--max-time', '25', '--max-filesize', '400000', url])
print(url, len(raw), hashlib.sha256(raw).hexdigest())
epochs = [line.split('|') for line in raw.decode().splitlines()[1:]]


def coverage(slide, time):
    t = datetime.fromisoformat(time[:19])
    for station, *_ in slide['stations']:
        channels = {}
        for f in epochs:
            if '.'.join(f[:2]) != station or float(f[14]) != 1:
                continue
            if datetime.fromisoformat(f[15][:19]) > t - timedelta(hours=6):
                continue
            if f[16] and datetime.fromisoformat(f[16][:19]) < t + timedelta(hours=4):
                continue
            channels.setdefault(f[2], set()).add(f[3][-1])
        if not any(set('ZNE') <= c or set('Z12') <= c for c in channels.values()):
            print('gap', slide['id'], time, station)
            yield 0
        else:
            yield 1


def report(name, checks):
    results = list(checks)
    print(name, sum(results), '/', len(results))


report('slide epochs', (v for s in slides.values() for v in coverage(s, s['time'])))
for site in summary['quakes']:
    rows = json.loads((folder / f'quakes-{site}.json').read_text())
    slide = slides['dickson-sep' if site == 'dickson' else site]
    report(site, (v for q in rows for v in coverage(slide, q['time'])))
for f in epochs:
    if f[1] == 'ICESG':
        print(f[0:4], f[15:])
