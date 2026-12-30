#!/usr/bin/env python3
"""Draw the Adam's Bridge sand-movement chart from docs/data/adams-bridge/*.csv and summarise the numbers the page quotes.

  python3 scripts/adams_bridge_chart.py          # writes docs/assets/adams-bridge-overlap(.svg, -mobile.svg)
  python3 scripts/adams_bridge_chart.py --check  # prints the summary only
"""
import csv, json, os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, 'docs', 'data', 'adams-bridge')
LABELS = {1: '2 weeks', 17: '1 month', 46: '3 months', 121: '6 months', 300: '1 year', 431: '1½–2 years', 801: '2–4 years',
          1501: '4–7 years', 2601: '7–12 years', 4501: '12–20 years', 7501: '20–30 years', 11001: '30–41 years'}
CHANCE = 0.03    # overlap expected if sand were placed at random in the zone (printed by measure.py)


def rows(name):
    return list(csv.DictReader(open(os.path.join(DATA, name))))


def summary():
    over = [dict(label=LABELS[int(r['gap_from_days'])], pairs=int(r['pairs']), median=float(r['median_overlap']),
                 low=float(r['p10']), high=float(r['p90'])) for r in rows('overlap_by_gap.csv')]
    scenes = rows('scenes_T0.06.csv')
    years = [r for r in rows('years_T0.06.csv') if int(r['year']) >= 1988]
    num = lambda k: [int(r[k]) for r in years]
    a2020 = [float(r['area_ha']) for r in scenes if r['date'].startswith('2020')]
    return dict(scenes=len(scenes), scenes_1970s=sum(r['date'] < '1980' for r in scenes),
                first=scenes[0]['date'], last=scenes[-1]['date'], overlap=over,
                yearly_maps=len(years), gaps_200m=[min(num('gaps_ge200m')), max(num('gaps_ge200m'))],
                percent_of_length_with_land=[min(num('pct_of_length_with_land')), max(num('pct_of_length_with_land'))],
                widest_gap_m=[min(num('widest_gap_m')), max(num('widest_gap_m'))],
                area_2020_ha=[round(min(a2020)), round(max(a2020))])


def svg(over, mobile):
    w, h = (620, 760) if mobile else (1380, 560)
    left, right, top, bottom = (150, 30, 60, 70) if mobile else (90, 30, 60, 110)
    fs = 20 if mobile else 19
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" font-family="system-ui,sans-serif" font-size="{fs}">',
         f'<rect width="{w}" height="{h}" fill="#fff"/>',
         f'<text x="{left}" y="34" font-weight="600" fill="#1b1b1b">Share of island sand still in the same place</text>']
    n = len(over)
    if mobile:                       # horizontal bars, one row per time gap
        step = (h - top - bottom) / n
        x = lambda v: left + v * (w - left - right)
        for t in (0, .25, .5, .75, 1):
            o.append(f'<line x1="{x(t):.0f}" y1="{top}" x2="{x(t):.0f}" y2="{h - bottom}" stroke="#ddd"/>'
                     f'<text x="{x(t):.0f}" y="{h - bottom + 28}" text-anchor="middle" fill="#555">{t:.0%}</text>')
        for i, r in enumerate(over):
            y = top + step * (i + .5)
            o.append(f'<text x="{left - 10}" y="{y + 6:.0f}" text-anchor="end" fill="#333">{r["label"]}</text>'
                     f'<line x1="{x(r["low"]):.0f}" y1="{y:.0f}" x2="{x(r["high"]):.0f}" y2="{y:.0f}" stroke="#2f5d8a" stroke-width="5" opacity=".35"/>'
                     f'<circle cx="{x(r["median"]):.0f}" cy="{y:.0f}" r="8" fill="#2f5d8a"/>')
        o.append(f'<line x1="{x(CHANCE):.0f}" y1="{top}" x2="{x(CHANCE):.0f}" y2="{h - bottom}" stroke="#a23b2a" stroke-dasharray="6 5"/>')
    else:
        step = (w - left - right) / n
        y = lambda v: h - bottom - v * (h - top - bottom)
        for t in (0, .25, .5, .75, 1):
            o.append(f'<line x1="{left}" y1="{y(t):.0f}" x2="{w - right}" y2="{y(t):.0f}" stroke="#ddd"/>'
                     f'<text x="{left - 12}" y="{y(t) + 6:.0f}" text-anchor="end" fill="#555">{t:.0%}</text>')
        for i, r in enumerate(over):
            x = left + step * (i + .5)
            o.append(f'<line x1="{x:.0f}" y1="{y(r["low"]):.0f}" x2="{x:.0f}" y2="{y(r["high"]):.0f}" stroke="#2f5d8a" stroke-width="6" opacity=".35"/>'
                     f'<circle cx="{x:.0f}" cy="{y(r["median"]):.0f}" r="9" fill="#2f5d8a"/>'
                     f'<text x="{x:.0f}" y="{h - bottom + 30}" text-anchor="middle" fill="#333">{r["label"]}</text>')
        o.append(f'<line x1="{left}" y1="{y(CHANCE):.0f}" x2="{w - right}" y2="{y(CHANCE):.0f}" stroke="#a23b2a" stroke-dasharray="6 5"/>'
                 f'<text x="{w - right - 6}" y="{y(CHANCE) - 8:.0f}" text-anchor="end" fill="#a23b2a">expected by chance</text>'
                 f'<text x="{(left + w - right) / 2:.0f}" y="{h - 24}" text-anchor="middle" fill="#555">time between two satellite pictures</text>')
    return '\n'.join(o + ['</svg>'])


def strip():
    """Three of the six dated pictures, stacked, for the page's first figure."""
    from PIL import Image
    src = Image.open(os.path.join(ROOT, 'docs', 'assets', 'adams-bridge-six-dates.png'))
    rows6 = src.height // 6
    keep = [1, 2, 5]                 # 1988, 2006, 2026
    out = Image.new(src.mode, (src.width, rows6 * len(keep)))
    for i, k in enumerate(keep):
        out.paste(src.crop((0, k * rows6, src.width, (k + 1) * rows6)), (0, i * rows6))
    out.save(os.path.join(ROOT, 'docs', 'assets', 'adams-bridge-three-dates.png'), optimize=True)


if __name__ == '__main__':
    s = summary()
    print(json.dumps(s, indent=1))
    if '--check' not in sys.argv:
        for mobile in (False, True):
            name = 'adams-bridge-overlap' + ('-mobile' if mobile else '') + '.svg'
            open(os.path.join(ROOT, 'docs', 'assets', name), 'w').write(svg(s['overlap'], mobile))
        strip()
