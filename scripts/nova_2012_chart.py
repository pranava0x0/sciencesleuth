"""Draw the chart for nova-2012-rise.html from its published light curve (standard library only).

Usage: python3 scripts/nova_2012_chart.py
"""
import csv
import datetime as dt
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CSV = ROOT / 'docs/data/nova-2012-rise.csv'
ASSETS = ROOT / 'docs/assets'
START, END = dt.datetime(2012, 6, 28), dt.datetime(2012, 7, 11)
DISCOVERY = dt.datetime(2012, 7, 7, 11, 58)
LOW, HIGH = -3, 20
COLOURS = {'a': '#a23b1e', 'b': '#2f5d8a'}


def light_curve():
    with open(CSV, newline='') as f:
        return [dict(time=dt.datetime.fromisoformat(r['mid_utc']),
                     **{k: float(r[k]) for k in ('a_flux', 'a_err', 'b_flux', 'b_err')}) for r in csv.DictReader(f)]



def svg(rows, width, height, step):
    left, right, top, bottom = 62, 16, 84, 46
    x = lambda t: left + (t - START) / (END - START) * (width - left - right)
    y = lambda f: top + (HIGH - f) / (HIGH - LOW) * (height - top - bottom)
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}" '
           'font-family="system-ui,sans-serif" font-size="18">',
           f'<rect width="{width}" height="{height}" fill="#fff"/>',
           f'<text x="{left}" y="26" font-weight="600" fill="#1a1a1a">Brightness (1 = a magnitude 10 star)</text>']
    for i, (key, name) in enumerate((('a', 'STEREO-A'), ('b', 'STEREO-B'))):
        out.append(f'<circle cx="{left + 8 + i * 140}" cy="50" r="6" fill="{COLOURS[key]}"/>'
                   f'<text x="{left + 22 + i * 140}" y="56" fill="#1a1a1a">{name}</text>')
    for level in (0, 5, 10, 15, 20):
        out.append(f'<line x1="{left}" x2="{width - right}" y1="{y(level):.1f}" y2="{y(level):.1f}" '
                   f'stroke="{"#777" if level == 0 else "#ddd"}"/>')
        out.append(f'<text x="{left - 10}" y="{y(level) + 6:.1f}" text-anchor="end" fill="#444">{level}</text>')
    tick = START
    while tick < END:
        out.append(f'<line x1="{x(tick):.1f}" x2="{x(tick):.1f}" y1="{y(LOW):.1f}" y2="{y(LOW) + 6:.1f}" stroke="#777"/>')
        out.append(f'<text x="{x(tick):.1f}" y="{height - 14}" text-anchor="middle" fill="#444">{tick.day} {tick:%b}</text>')
        tick += dt.timedelta(days=step)
    out.append(f'<line x1="{x(DISCOVERY):.1f}" x2="{x(DISCOVERY):.1f}" y1="{top}" y2="{y(LOW):.1f}" stroke="#1a1a1a" '
               'stroke-width="2" stroke-dasharray="6 5"/>')
    out.append(f'<text x="{x(DISCOVERY) + 8:.1f}" y="{top + 16}" fill="#1a1a1a">Discovered</text>')
    for key, shift in (('b', 4), ('a', 0)):
        for r in rows:
            if START <= r['time'] < END:
                cx, flux, err = x(r['time']) + shift, r[key + '_flux'], r[key + '_err']
                out.append(f'<line x1="{cx:.1f}" x2="{cx:.1f}" y1="{y(flux + err):.1f}" y2="{y(flux - err):.1f}" '
                           f'stroke="{COLOURS[key]}" stroke-opacity=".45" stroke-width="2"/>')
                out.append(f'<circle cx="{cx:.1f}" cy="{y(flux):.1f}" r="4" fill="{COLOURS[key]}"/>')
    out.append('</svg>')
    return '\n'.join(out) + '\n'


if __name__ == '__main__':
    points = light_curve()
    (ASSETS / 'nova-2012-rise.svg').write_text(svg(points, 1100, 560, 1))
    (ASSETS / 'nova-2012-rise-mobile.svg').write_text(svg(points, 620, 560, 3))
