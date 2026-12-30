"""Draw the charts for m49-novae.html from its published data (standard library only).

Usage: python3 scripts/m49_novae_chart.py
"""
import datetime as dt
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / 'docs/data/m49-novae.json'
ASSETS = ROOT / 'docs/assets'
START, END = dt.datetime(2026, 2, 18), dt.datetime(2026, 3, 14)
UNIT = 10 ** ((31.4 - 24) / 2.5)  # flux of a magnitude 24 star, nJy
LOW, HIGH = -2, 4
COLOURS = {'g': '#1f7a5c', 'r': '#a23b1e'}
SIZES = (('m49-novae.svg', (1100, 520, 2)), ('m49-novae-mobile.svg', (620, 900, 1)))


def panel(points, title, x0, y0, width, height):
    x = lambda t: x0 + (t - START) / (END - START) * width
    y = lambda f: y0 + (HIGH - f) / (HIGH - LOW) * height
    out = [f'<text x="{x0}" y="{y0 - 14}" font-weight="600" fill="#1a1a1a">{title}</text>']
    for level in range(LOW, HIGH + 1):
        out.append(f'<line x1="{x0}" x2="{x0 + width}" y1="{y(level):.1f}" y2="{y(level):.1f}" stroke="{"#777" if level == 0 else "#ddd"}"/>'
                   f'<text x="{x0 - 10}" y="{y(level) + 6:.1f}" text-anchor="end" fill="#444">{str(level).replace("-", "−")}</text>')
    for tick in (dt.datetime(2026, 2, 20), dt.datetime(2026, 2, 27), dt.datetime(2026, 3, 6), dt.datetime(2026, 3, 13)):
        out.append(f'<line x1="{x(tick):.1f}" x2="{x(tick):.1f}" y1="{y0 + height}" y2="{y0 + height + 6}" stroke="#777"/>'
                   f'<text x="{x(tick):.1f}" y="{y0 + height + 28}" text-anchor="middle" fill="#444">{tick.day} {tick:%b}</text>')
    for source in ('decam', 'rubin'):
        for p in points[source]:
            when = dt.datetime.fromisoformat(p['utc_mid'])
            if p['filter'] not in COLOURS or not START <= when < END:
                continue
            colour, flux, err = COLOURS[p['filter']], p['flux'] / UNIT, p['err'] / UNIT
            cx = x(when) + (5 if p['filter'] == 'r' else -5) + (7 if source == 'decam' else 0)
            out.append(f'<line x1="{cx:.1f}" x2="{cx:.1f}" y1="{y(flux + err):.1f}" y2="{y(flux - err):.1f}" stroke="{colour}" stroke-width="2"/>')
            out.append(f'<circle cx="{cx:.1f}" cy="{y(flux):.1f}" r="5.5" fill="{"#fff" if source == "decam" else colour}" stroke="{colour}" stroke-width="2"/>')
    return out


def svg(objects, width, height, columns):
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}" '
           'font-family="system-ui,sans-serif" font-size="18">', f'<rect width="{width}" height="{height}" fill="#fff"/>',
           '<text x="16" y="26" font-weight="600" fill="#1a1a1a">Brightness (1 = a magnitude 24 star)</text>']
    legend = [('Rubin, green', 'g', 1), ('Rubin, red', 'r', 1), ('Second telescope, green', 'g', 0), ('Second telescope, red', 'r', 0)]
    for i, (name, band, solid) in enumerate(legend):
        lx, ly = (24 + (0, 150, 290, 545)[i], 54) if columns == 2 else (24 + 180 * (i % 2) + (85 if i == 3 else 0), 54 + 26 * (i // 2))
        out.append(f'<circle cx="{lx}" cy="{ly}" r="5.5" fill="{COLOURS[band] if solid else "#fff"}" stroke="{COLOURS[band]}" stroke-width="2"/>'
                   f'<text x="{lx + 14}" y="{ly + 6}" fill="#1a1a1a">{name}</text>')
    names = (('candidate1', 'Brighter candidate'), ('candidate2', 'Fainter candidate'))
    for i, (key, title) in enumerate(names):
        box = (52 + i * 550, 120, 480, 350) if columns == 2 else (52, 140 + i * 390, 540, 300)
        out += panel(objects[key], title, *box)
    return '\n'.join(out + ['</svg>']) + '\n'


if __name__ == '__main__':
    stars = json.loads(DATA.read_text())['objects']
    for name, size in SIZES:
        (ASSETS / name).write_text(svg(stars, *size))
